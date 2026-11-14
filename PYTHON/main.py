"""
Acornsoft REVS (BBC Model B, 1985) - Python conversion, work in progress.

Every routine of the game is Python, each proved against the original 6502
code by tools/verify.py. The window runs them on the native runner
(revs/native.py): a model of the BBC's timers, screen, sound and MOS calls
with no 6502 core. tools/native_check.py proves it gives the same results,
frame for frame, as running the same Python on the 6502 reference oracle.

    ../.venv/bin/python main.py             # the native runner
    ../.venv/bin/python main.py --oracle    # the same Python on the 6502 oracle

The original game data is not part of this repository: install_data.py
fetches it into Data/ (main.py offers to run it on the first start).
Double-click "Play Revs.command" to play without a terminal.

Keys are the original ones (see ../docs/CONTROLS.md): S throttle, A brake, L and ;
steer, Q and TAB change gear, T start engine, SPACE amplify steering.
The arrow keys are also mapped: Up/Down = throttle/brake, Left/Right = steer.
SHIFT and a digit is SHIFT and that function key (SHIFT+0 is SHIFT-f0, pit stop),
SHIFT and the right arrow restarts, P pauses and resumes, Cmd+F is full screen.
Computer assisted steering (from Revs+) is SHIFT+6 on, SHIFT+3 off.
See ../docs/CONTROLS.md.
A game controller is used automatically if one is connected (see revs/pad.py).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pygame

from revs.oracle import video
from revs.oracle.machine import boot_revs
from revs.native import boot_native
from revs.bbc_sound import BBCSound
from revs import game  # noqa: F401  (registers the converted routines)
from revs.harness import Harness
from revs.pad import Pad
from revs.key_strip import AUTO_NEXT, CAS_BUTTON, KeyStrip, PAUSE_BUTTON, WINDOW
from revs.track_map import TrackMap
from revs.autodrive import AutoDriver
from revs.hires import HiResRenderer, HiResSound
from revs import extras, gamedata, loader

K = pygame
# pygame key -> BBC INKEY number (the positive form of the negative INKEY value)
INKEY = {
    K.K_SPACE: 99, K.K_RETURN: 74, K.K_TAB: 97, K.K_ESCAPE: 113, K.K_DELETE: 90,
    K.K_BACKSPACE: 90, K.K_LSHIFT: 1, K.K_RSHIFT: 1, K.K_LCTRL: 2, K.K_RCTRL: 2,
    K.K_1: 49, K.K_2: 50, K.K_3: 18, K.K_4: 19, K.K_5: 20, K.K_6: 53, K.K_7: 37,
    K.K_8: 22, K.K_9: 39, K.K_0: 40,
    K.K_a: 66, K.K_b: 101, K.K_c: 83, K.K_d: 51, K.K_e: 35, K.K_f: 68, K.K_g: 84,
    K.K_h: 85, K.K_i: 38, K.K_j: 70, K.K_k: 71, K.K_l: 87, K.K_m: 102, K.K_n: 86,
    K.K_o: 55, K.K_p: 56, K.K_q: 17, K.K_r: 52, K.K_s: 82, K.K_t: 36, K.K_u: 54,
    K.K_v: 100, K.K_w: 34, K.K_x: 67, K.K_y: 69, K.K_z: 98,
    K.K_SEMICOLON: 88, K.K_QUOTE: 73, K.K_COMMA: 103, K.K_PERIOD: 104, K.K_SLASH: 105,
    K.K_F10: 33,                                    # f0 on the BBC
    K.K_F1: 114, K.K_F2: 115, K.K_F3: 116, K.K_F4: 21, K.K_F5: 117, K.K_F6: 118,
    K.K_F7: 23, K.K_END: 106,                       # COPY
    # Modern alternatives
    K.K_UP: 82, K.K_DOWN: 66, K.K_LEFT: 87, K.K_RIGHT: 88,
}
# The BBC had no numeric keypad: make it act as the top-row digits and RETURN
for _pad, _top in ((K.K_KP0, K.K_0), (K.K_KP1, K.K_1), (K.K_KP2, K.K_2), (K.K_KP3, K.K_3),
                   (K.K_KP4, K.K_4), (K.K_KP5, K.K_5), (K.K_KP6, K.K_6), (K.K_KP7, K.K_7),
                   (K.K_KP8, K.K_8), (K.K_KP9, K.K_9), (K.K_KP_ENTER, K.K_RETURN),
                   (K.K_KP_PERIOD, K.K_PERIOD)):
    INKEY[_pad] = INKEY[_top]
# The BBC's own right-arrow key (used with SHIFT by the game) is on Page Down
INKEY[K.K_PAGEDOWN] = 122
# With SHIFT held, some Mac keys stand for other BBC keys. The game reads its
# function keys only with SHIFT (SHIFT-f0 pit stop, and so on), so SHIFT and a
# digit is SHIFT and that function key (no fn needed); and SHIFT and the right
# arrow is the BBC's own SHIFT and right arrow, restart (the arrow alone steers)
SHIFTED = {K.K_0: 33, K.K_1: 114, K.K_2: 115, K.K_3: 116, K.K_4: 21, K.K_5: 117,
           K.K_6: 118, K.K_7: 23, K.K_8: 119, K.K_9: 120, K.K_RIGHT: 122}

# The window: the game's picture above the key strip. A full BBC frame (256
# lines) would be 960x720 here, shown 4:3 as on a monitor; the driving screen
# is only its 208 displayed lines (26 character rows), so the window is cut to
# those, and the menus (mode 7, a full 4:3 frame) sit centred within it.
# Resizing keeps these proportions.
FRAME_W, FRAME_H = 960, 720
PICTURE_LINES = 208
GAME_W, GAME_H = FRAME_W, round(FRAME_H * PICTURE_LINES / 256)
STRIP_H = 64
WIN = (GAME_W, GAME_H + STRIP_H)
MIN_W = 480


def find_data() -> dict[str, Path] | None:
    """The game data files, offering to download them if they are missing."""
    files = gamedata.find()
    if files:
        return files
    print("Revs needs the original game data (the Acornsoft files, the Revs+ tracks and two fonts,\n"
          "about 85 KB),\n"
          "downloaded from Mark Moxon's Revs source and jsbeeb on GitHub into Data/.")
    try:
        answer = input("Download it now? [Y/n] ").strip().lower()
    except EOFError:
        answer = "n"
    if answer not in ("", "y", "yes"):
        print("Not downloaded. Run install_data.py to fetch it.")
        return None
    import install_data
    try:
        install_data.install()
    except install_data.DataError as e:
        print(f"Failed: {e}")
        return None
    return gamedata.find()


def layout(screen) -> tuple[int, int, int, int, int, float]:
    """Where the content goes in the window: left, top, width, height, the
    game screen's height (the strip is below it), and the scale."""
    w, h = screen.get_size()
    k = min(w / WIN[0], h / WIN[1])
    cw, ch = round(WIN[0] * k), round(WIN[1] * k)
    return (w - cw) // 2, (h - ch) // 2, cw, ch, round(GAME_H * k), k


def picture(mc, surf: pygame.Surface, size: tuple[int, int]) -> tuple[pygame.Surface, int]:
    """The frame scaled into the game area (size): a bitmap frame cut to the
    lines the CRTC displays, mode 7 kept 4:3. Returns it and its x offset."""
    gw, gh = size
    if surf.get_size() != (video.W, video.H):        # mode 7
        tw = round(gh * 4 / 3)
        return pygame.transform.scale(surf, (tw, gh)), (gw - tw) // 2
    crtc = mc.crtc
    top = (crtc[4] + 1 - crtc[7]) * 8 + crtc[5] - 40  # as video.render_bitmap places it
    top = max(0, min(top, video.H - 1))
    lines = max(1, min(crtc[6] * 8, video.H - top))
    return pygame.transform.scale(surf.subsurface((0, top, video.W, lines)), (gw, gh)), 0


def lock_aspect(w: int, h: int):
    """On a Mac, have the window keep the proportions w:h while it is being
    dragged (NSWindow contentAspectRatio), as the Rust version's does; the
    VIDEORESIZE handling below only corrects the size once the drag ends.
    Elsewhere, or if anything here fails, that correction is all there is."""
    if sys.platform != "darwin":
        return
    try:
        import ctypes
        import ctypes.util
        cap = pygame.display.get_wm_info()["window"]
        get = ctypes.pythonapi.PyCapsule_GetPointer
        get.restype, get.argtypes = ctypes.c_void_p, [ctypes.py_object, ctypes.c_char_p]
        nswindow = get(cap, b"window")
        objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]

        class NSSize(ctypes.Structure):
            _fields_ = [("width", ctypes.c_double), ("height", ctypes.c_double)]
        send = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, NSSize)(
            ("objc_msgSend", objc))
        send(nswindow, objc.sel_registerName(b"setContentAspectRatio:"), NSSize(w, h))
    except Exception:
        pass


class Window:
    """The window: the picture above the key strip, kept in proportion, with
    full screen and the strip's buttons. Shared by the loader and the game."""

    def __init__(self, teletext):
        self.screen = pygame.display.set_mode(WIN, pygame.RESIZABLE)
        self.window = pygame.Window.from_display_module()
        self.window.minimum_size = (MIN_W, MIN_W * WIN[1] // WIN[0])
        lock_aspect(*WIN)
        self.last_size = WIN
        self.strip = KeyStrip()
        self.clock = pygame.time.Clock()
        self.teletext = teletext

    def toggle_fullscreen(self):
        if pygame.display.is_fullscreen():
            self.window.set_windowed()
        else:
            self.window.set_fullscreen(True)

    def handle(self, e, mem) -> str | None:
        """The window's own events. Returns "quit", "tracks" (back to the
        track menu) or None."""
        if e.type == pygame.QUIT:
            return "quit"
        if e.type == pygame.VIDEORESIZE and not pygame.display.is_fullscreen():
            # Keep the window's proportions: follow whichever side moved more
            ew, eh = e.w, e.h
            if abs(ew - self.last_size[0]) / WIN[0] >= abs(eh - self.last_size[1]) / WIN[1]:
                eh = round(ew * WIN[1] / WIN[0])
            else:
                ew = round(eh * WIN[0] / WIN[1])
            if (ew, eh) != (e.w, e.h):
                self.window.size = (ew, eh)
            self.last_size = (ew, eh)
        elif e.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
            cx, cy, cw, ch, gh, k = layout(self.screen)
            x, y = e.pos
            on = cx <= x < cx + cw and cy + gh <= y < cy + ch
            self.strip.hover = self.strip.button_at((x - cx) / k) if on else None
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.strip.hover is not None:
                action = self.strip.click(self.strip.hover, mem)
                if action == "fullscreen":
                    self.toggle_fullscreen()
                elif action in ("tracks", "map", "autodrive", "hires"):
                    return action
        elif e.type == pygame.WINDOWLEAVE:
            self.strip.hover = None
        elif e.type == pygame.KEYDOWN and e.mod & pygame.KMOD_META:
            if e.key == pygame.K_q:
                return "quit"
            if e.key == pygame.K_f:
                self.toggle_fullscreen()
            if e.key == pygame.K_t:
                return "tracks"
        return None

    def show(self, mc, surf: pygame.Surface, mem, overlay=None, hires=None):
        """Draw a frame (the picture from mc's CRTC, or mode 7) and the strip,
        at 50 frames a second. overlay(screen, picture_rect) draws over the
        picture (the track map); hires(size), if given, draws the picture
        itself (the Hi-Res view) in place of the BBC's."""
        self.screen = pygame.display.get_surface()
        cx, cy, cw, ch, gh, k = layout(self.screen)
        self.screen.fill((0, 0, 0))
        if hires:
            pic, px = hires((cw, gh)), 0
        else:
            pic, px = picture(mc, surf, (cw, gh))
        self.screen.blit(pic, (cx + px, cy))
        if overlay:
            overlay(self.screen, pygame.Rect(cx + px, cy, *pic.get_size()))
        self.screen.blit(self.strip.surface(mem, (cw, ch - gh)), (cx, cy + gh))
        pygame.display.flip()
        self.clock.tick(50)


_label_font: dict = {}


def auto_label(screen: pygame.Surface, rect: pygame.Rect, level: str):
    """"Self-driving: <level> (D)" in the top left of the sky, below the
    text lines."""
    size = max(10, rect.h // 26)
    font = _label_font.get(size)
    if font is None:
        font = _label_font[size] = pygame.font.SysFont("Lucida Grande", size)
    text = font.render(f"Self-driving: {level}", True, (255, 255, 255))
    x, y = rect.x + rect.w // 40, rect.y + rect.h * 30 // 208
    pad = size // 4
    box = pygame.Surface((text.get_width() + 2 * pad, text.get_height() + 2 * pad), pygame.SRCALPHA)
    box.fill((0, 0, 0, 140))
    screen.blit(box, (x, y))
    screen.blit(text, (x + pad, y + pad))


def run_loader(win: Window, files, loading_screen: bool = True) -> str | None:
    """The Revs+ loader: its loading screen (on the first start), then the
    track menu. Returns the chosen track, or None to quit."""
    win.strip.loader = True                 # (only Full Screen works here)
    try:
        return _run_loader(win, files, loading_screen)
    finally:
        win.strip.loader = False


def _run_loader(win: Window, files, loading_screen: bool) -> str | None:
    mem = bytearray(0x10000)
    loader.loading_screen(mem, files["PLUSCRN.bin"].read_bytes())
    stage, frames, number, w = "loading", 0, None, None
    if not loading_screen:
        stage, w = "menu", loader.menu(mem)
    while True:
        for e in pygame.event.get():
            action = win.handle(e, mem)
            if action == "quit":
                return None
            if e.type != pygame.KEYDOWN or e.mod & pygame.KMOD_META:
                continue
            if stage == "loading":
                frames = loader.LOADING_FRAMES          # a key skips the loading screen
            elif stage == "menu" and number is None:
                number = loader.key_number(e.unicode)
                if number is None and e.key in (pygame.K_KP1, pygame.K_KP2, pygame.K_KP3,
                                                pygame.K_KP4, pygame.K_KP5, pygame.K_KP6):
                    number = e.key - pygame.K_KP1 + 1
                if number is not None:
                    loader.choose(w, number)
            elif number is not None and e.key in (pygame.K_SPACE, pygame.K_RETURN,
                                                  pygame.K_KP_ENTER):
                return loader.TRACKS[number - 1]
        if stage == "loading":
            frames += 1
            if frames >= loader.LOADING_FRAMES:
                stage, w = "menu", loader.menu(mem)
        win.show(None, win.teletext.render(mem), mem)


def play(win: Window, files, track: str) -> str:
    """Play the game on the given track. Returns "quit" or "tracks"."""
    font = files["mos_font.bin"].read_bytes()
    oracle = "--oracle" in sys.argv
    extras.RETURN_AS_SPACE = extras.CAS = extras.REVSPLUS_DRIFT = True
    mc = (boot_revs if oracle else boot_native)(files["Revs2.bin"].parent, font=font, track=track)
    extras.apply(mc)
    bbc_sound = mc.on_sound = BBCSound()
    frame = {}
    mc.on_frame = lambda m, start, log: frame.update(start=start, log=log)

    Harness(mc, native=not oracle).boot()           # the converted routines, from the boot on
    pygame.display.set_caption("Acornsoft REVS" + (" (6502 oracle)" if oracle else ""))

    strip = win.strip
    pad = Pad()
    limit = int(os.environ.get("REVS_FRAMES", "0"))     # for automated smoke tests
    held: dict[int, int] = {}
    track_map = TrackMap()                          # M (or the strip): the track map
    auto = None                                     # D (or the strip): the self-driving tutorial
    WINDOW["map"], WINDOW["auto"] = False, None
    hires_view = HiResRenderer()                    # F12 (or the strip): the Hi-Res view
    hires_sound = HiResSound()                      # ... and its engine sound

    def toggle_map():
        WINDOW["map"] = not WINDOW["map"]

    def next_auto():
        """Off, Novice, Competent, Pro, off (revs/autodrive.py)."""
        nonlocal auto
        level = AUTO_NEXT[WINDOW["auto"]]
        level = None if level == "Off" else level
        WINDOW["auto"] = level
        auto = AutoDriver(mc, level) if level else None
    try:
        while True:
            if limit and mc.frames >= limit:
                return "quit"
            for e in pygame.event.get():
                action = win.handle(e, mc.mem)
                if action == "map":
                    toggle_map()
                elif action == "autodrive":
                    next_auto()
                elif action == "hires":
                    WINDOW["hires"] = not WINDOW["hires"]
                elif action:
                    return action
                pad.handle_event(e)
                if e.type == pygame.KEYDOWN:
                    if e.mod & pygame.KMOD_META:
                        continue
                    if e.key == pygame.K_m and not e.mod & pygame.KMOD_SHIFT \
                            and not mc.ula_ctrl & 0x02:
                        toggle_map()
                    if e.key == pygame.K_F12:
                        WINDOW["hires"] = not WINDOW["hires"]
                        continue
                    if e.key == pygame.K_d and not e.mod & pygame.KMOD_SHIFT \
                            and not mc.ula_ctrl & 0x02:
                        next_auto()
                        continue
                    if e.key == pygame.K_p and not e.mod & pygame.KMOD_SHIFT \
                            and not mc.ula_ctrl & 0x02:
                        strip.click(PAUSE_BUTTON, mc.mem)   # P: pause or resume, on the track
                    if e.key == pygame.K_c and not e.mod & pygame.KMOD_SHIFT \
                            and not mc.ula_ctrl & 0x02:
                        strip.click(CAS_BUTTON, mc.mem)     # C: CAS on or off, on the track
                    code = SHIFTED.get(e.key) if e.mod & pygame.KMOD_SHIFT else None
                    code = code or INKEY.get(e.key)
                    if code:
                        held[e.key] = code
                    if e.unicode and (e.unicode.isprintable() or e.unicode in "\r\x7f\x08"):
                        ch = ord(e.unicode.upper())
                        mc.key_buffer.append(127 if ch == 8 else ch)
                        del mc.key_buffer[:-8]
                elif e.type == pygame.KEYUP:
                    held.pop(e.key, None)
            # The self-driver drives as a controller would, in place of the pad
            driver_keys = auto.update(mc) if auto else pad.update(mc)
            mc.keys_down = set(held.values()) | driver_keys | strip.tick()
            strip.joystick = pad.connected

            mc.run_frame()                              # one 50 Hz BBC frame
            on_track = not mc.ula_ctrl & 0x02
            hires_sound.update(mc, bbc_sound, WINDOW["hires"] and on_track)

            def overlay(screen, rect):
                if WINDOW["map"]:
                    track_map.draw(screen, rect, mc.mem)
                if auto:
                    auto_label(screen, rect, auto.level)
            hires = WINDOW["hires"] and on_track
            win.show(mc, None if hires else video.render(mc, frame["start"], frame["log"],
                                                         win.teletext), mc.mem,
                     overlay if on_track and (WINDOW["map"] or auto) else None,
                     (lambda size: hires_view.frame(mc, size)) if hires else None)
    finally:
        # Leaving the track (Change Track, ⌘T, quit): silence what is still
        # sounding, or the engine note carries on through the menus until
        # the next track's engine starts
        hires_sound.stop(bbc_sound)
        bbc_sound.silence()
        mc.on_sound = None


def main():
    files = find_data()
    if files is None:
        sys.exit(1)
    pygame.mixer.pre_init(22050, -16, 1, 512)
    pygame.init()
    pygame.display.set_caption("Acornsoft REVS")
    win = Window(video.Teletext(files["teletext_font.bin"].read_bytes()))
    track = os.environ.get("REVS_TRACK")           # (for automated smoke tests)
    first = True
    while True:
        if not track:
            track = run_loader(win, files, loading_screen=first)
            if track is None:
                return
        first = False
        if play(win, files, track) == "quit":
            return
        track = None


if __name__ == "__main__":
    sys.exit(main())
