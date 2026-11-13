"""
Turns BBC screen memory into a picture, the way the Video ULA and 6845 do.

Bitmap modes are drawn scanline by scanline, replaying the ULA writes that
were logged during the frame, so the Revs custom screen (mode 4 text on top,
"blue sky" made of program code, mode 5 track and dashboard, with palette
switches at the horizon and at the dashboard) comes out as on a real machine.

Mode 7 is drawn as teletext (colours, double height, mosaic graphics).
"""

from __future__ import annotations

import pygame

from ..picture import BITMAP

from .machine import CYCLES_PER_LINE

W, H = 320, 256                         # one BBC frame in mode 4 pixels

RGB = [(0, 0, 0), (255, 0, 0), (0, 255, 0), (255, 255, 0),
       (0, 0, 255), (255, 0, 255), (0, 255, 255), (255, 255, 255)]


def _slots(byte: int, ppb: int) -> list[int]:
    """Palette slot for each pixel of a screen byte: the ULA shifts the byte
    left once per pixel (filling with 1s) and uses bits 7, 5, 3, 1."""
    out = []
    for k in range(ppb):
        s = ((byte << k) | ((1 << k) - 1)) & 0xFF
        out.append(((s >> 4) & 8) | ((s >> 3) & 4) | ((s >> 2) & 2) | ((s >> 1) & 1))
    return out


_SLOTS = {ppb: [_slots(b, ppb) for b in range(256)] for ppb in (2, 4, 8)}
_tables: dict = {}


def _table(ppb: int, palette: tuple) -> list[bytes]:
    """256 entries of 8 RGB pixels (24 bytes) for one ULA mode and palette."""
    key = (ppb, palette)
    t = _tables.get(key)
    if t is None:
        cols = [bytes(RGB[p & 7]) for p in palette]
        rep = 8 // ppb
        t = [b"".join(cols[s] * rep for s in _SLOTS[ppb][b]) for b in range(256)]
        if len(_tables) > 64:
            _tables.clear()
        _tables[key] = t
    return t


def picture_memory(mc):
    """What the CRTC reads: the picture buffer for the displayed bands (the
    custom screen's sky rows, shown in one colour, are the game's memory, as
    is anything else outside the picture). On the BBC, and whenever the
    picture is not kept apart (revs/picture.py), that is just the memory."""
    if mc.scr is mc.mem or not getattr(mc, "picture_separate", False):
        return mc.mem
    view = bytearray(mc.mem)
    for lo, hi in BITMAP:
        view[lo:hi] = mc.scr[lo:hi]
    return view


def render_bitmap(mc, start, log) -> pygame.Surface:
    """Draw one frame of a bitmap mode from the machine's memory."""
    frame_cycle, (ctrl, palette) = start
    palette = list(palette)
    crtc = mc.crtc
    rows = crtc[6]
    bytes_per_row = crtc[1]
    addr0 = ((crtc[12] << 8) | crtc[13]) * 8
    # Scanlines between vertical sync and the top of the displayed picture
    # of the next field. The System VIA sees the END of the sync pulse (CA1 is
    # negative-edge), and the pulse is R3's high nibble scanlines long, so the
    # frame's cycle stamps start that many lines after the pulse began.
    sync_lines = (crtc[3] >> 4) or 16
    picture_top = (crtc[4] + 1 - crtc[7]) * 8 + crtc[5]
    top_line = picture_top - sync_lines
    # ... and where the picture sits on a standard 256-line frame (mode 4/5
    # starts 40 lines after the sync pulse begins)
    y_offset = picture_top - 40
    mem = picture_memory(mc)
    out = bytearray(W * H * 3)
    li = 0
    nlog = len(log)
    table = None
    for line in range(rows * 8):
        cyc = frame_cycle + (top_line + line) * CYCLES_PER_LINE
        changed = table is None
        while li < nlog and log[li][0] <= cyc:
            _, reg, v = log[li]
            if reg == 0:
                ctrl = v
            else:
                palette[v >> 4] = (v & 15) ^ 7
            li += 1
            changed = True
        if changed:
            table = _table(2 << ((ctrl >> 2) & 3) if not ctrl & 0x10 else 8, tuple(palette))
        y = line + y_offset
        if not 0 <= y < H:
            continue
        a = addr0 + (line >> 3) * bytes_per_row * 8 + (line & 7)
        if a + bytes_per_row * 8 <= 0x8000:
            row = mem[a:a + bytes_per_row * 8:8]
        else:
            row = bytes(mem[x if x < 0x8000 else x - 0x2800]
                        for x in range(a, a + bytes_per_row * 8, 8))
        o = y * W * 3
        out[o:o + W * 3] = b"".join(map(table.__getitem__, row))[:W * 3]
    return pygame.image.frombuffer(bytes(out), (W, H), "RGB")


# ------------------------------------------------------------------- teletext

CELL_W, CELL_H = 12, 20
TT_W, TT_H = 40 * CELL_W, 25 * CELL_H


class Teletext:
    """SAA5050 teletext renderer. `font` is 96 characters (codes 32..127) of
    ten 6-bit rows each; without one a system font stands in."""

    def __init__(self, font: bytes | None = None):
        self.font = font
        self.cache: dict = {}
        self.fallback = None

    def _glyph(self, code: int, fg, bg, part: int) -> pygame.Surface:
        """part: 0 = normal height, 1 = top half, 2 = bottom half."""
        key = (code, fg, bg, part)
        s = self.cache.get(key)
        if s is not None:
            return s
        s = pygame.Surface((CELL_W, CELL_H))
        s.fill(bg)
        big = pygame.Surface((CELL_W, CELL_H if part == 0 else CELL_H * 2))
        big.fill(bg)
        if self.font and 32 <= code < 128:
            rows = self.font[(code - 32) * 10:(code - 32) * 10 + 10]
            sy = big.get_height() // 20             # height of one half-row

            def on(c, r):
                return 0 <= r < 10 and 0 <= c < 6 and bool(rows[r] & (32 >> c))

            # Each dot becomes 2x2, and the SAA5050's "character rounding"
            # fills in the corner of an empty dot that sits inside a diagonal
            for r in range(10):
                for c in range(6):
                    for dy in (0, 1):
                        for dx in (0, 1):
                            sx, sr = (1 if dx else -1), (1 if dy else -1)
                            lit = on(c, r) or (on(c + sx, r) and on(c, r + sr)
                                               and not on(c + sx, r + sr))
                            if lit:
                                big.fill(fg, (c * 2 + dx, (r * 2 + dy) * sy, 1, sy))
        else:
            if self.fallback is None:
                self.fallback = pygame.font.SysFont("menlo,couriernew,monospace", 17, bold=True)
            g = self.fallback.render(chr(code), False, fg)
            g = pygame.transform.scale(g, (CELL_W, big.get_height() - 2))
            big.blit(g, (0, 0))
        s.blit(big, (0, 0) if part < 2 else (0, -CELL_H))
        self.cache[key] = s
        return s

    def _mosaic(self, code: int, fg, bg, separated: bool) -> pygame.Surface:
        key = ("g", code, fg, bg, separated)
        s = self.cache.get(key)
        if s is not None:
            return s
        s = pygame.Surface((CELL_W, CELL_H))
        s.fill(bg)
        bits = (code & 0x1F) | ((code & 0x40) >> 1)
        ys = (0, 6, 14, 20)
        for i in range(6):
            if bits & (1 << i):
                x0, y0, y1 = (i & 1) * 6, ys[i >> 1], ys[(i >> 1) + 1]
                r = pygame.Rect(x0, y0, 6, y1 - y0)
                if separated:
                    r = pygame.Rect(x0 + 2, y0, 4, y1 - y0 - 2)
                s.fill(fg, r)
        self.cache[key] = s
        return s

    def render(self, mem, base: int = 0x7C00) -> pygame.Surface:
        surf = pygame.Surface((TT_W, TT_H))
        double_rows: set[int] = set()       # rows that are the bottom half
        for y in range(25):
            fg, bg = RGB[7], RGB[0]
            graphics = separated = double = hold = False
            held = 32
            row_has_double = False
            bottom = y in double_rows
            for x in range(40):
                c = mem[base + y * 40 + x] & 0x7F
                cell = None
                if c < 32:
                    # set-at controls take effect in this cell
                    if c == 12:
                        double = False
                    elif c == 29:
                        bg = fg
                    elif c == 28:
                        bg = RGB[0]
                    elif c == 30:
                        hold = True
                    elif c == 25:
                        separated = False
                    elif c == 26:
                        separated = True
                    shown = held if (hold and graphics) else 32
                    if shown != 32:
                        cell = self._mosaic(shown, fg, bg, separated)
                    else:
                        cell = self._glyph(32, fg, bg, 0)
                    # set-after controls take effect from the next cell
                    if 1 <= c <= 7:
                        fg, graphics, held = RGB[c], False, 32
                    elif 17 <= c <= 23:
                        fg, graphics = RGB[c - 16], True
                    elif c == 13:
                        double = row_has_double = True
                    elif c == 31:
                        hold = False
                elif graphics and (c & 0x20):
                    held = c
                    cell = self._mosaic(c, fg, bg, separated)
                else:
                    if double:
                        cell = self._glyph(c, fg, bg, 2 if bottom else 1)
                    elif bottom:
                        cell = self._glyph(32, fg, bg, 0)
                    else:
                        cell = self._glyph(c, fg, bg, 0)
                surf.blit(cell, (x * CELL_W, y * CELL_H))
            if row_has_double and not bottom:
                double_rows.add(y + 1)
        return surf


def render(mc, start, log, teletext: Teletext) -> pygame.Surface:
    """One finished frame, as a surface (320x256 bitmap or 480x500 teletext)."""
    # Drawn in the mode the ULA is in at the end of the frame: the CRTC
    # registers used for the picture are those at the end too. (A frame that
    # began on the track and ended in mode 7, on the way to the menus, was
    # drawn as a bitmap from mode 7's screen address, which runs past the end
    # of memory, and the window crashed.)
    if mc.ula_ctrl & 0x02:
        return teletext.render(mc.scr)
    return render_bitmap(mc, start, log)
