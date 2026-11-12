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
from revs.key_strip import KeyStrip, PAUSE_BUTTON
from revs import extras, gamedata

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
    print("Revs needs the original game data (two Acornsoft files and two fonts, about 70 KB),\n"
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


def toggle_fullscreen(window) -> None:
    if pygame.display.is_fullscreen():
        window.set_windowed()
    else:
        window.set_fullscreen(True)


def main():
    files = find_data()
    if files is None:
        sys.exit(1)
    pygame.mixer.pre_init(22050, -16, 1, 512)
    pygame.init()
    screen = pygame.display.set_mode(WIN, pygame.RESIZABLE)
    window = pygame.Window.from_display_module()
    window.minimum_size = (MIN_W, MIN_W * WIN[1] // WIN[0])
    last_size = WIN
    strip = KeyStrip()
    clock = pygame.time.Clock()

    font = files["mos_font.bin"].read_bytes()
    oracle = "--oracle" in sys.argv
    extras.RETURN_AS_SPACE = extras.CAS = True
    mc = (boot_revs if oracle else boot_native)(files["Revs2.bin"].parent, font=font)
    extras.apply(mc)
    mc.on_sound = BBCSound()
    teletext = video.Teletext(files["teletext_font.bin"].read_bytes())
    frame = {}
    mc.on_frame = lambda m, start, log: frame.update(start=start, log=log)

    Harness(mc, native=not oracle).boot()           # the converted routines, from the boot on
    pygame.display.set_caption("Acornsoft REVS" + (" (6502 oracle)" if oracle else ""))

    pad = Pad()
    limit = int(os.environ.get("REVS_FRAMES", "0"))     # for automated smoke tests
    held: dict[int, int] = {}
    while True:
        if limit and mc.frames >= limit:
            return
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return
            if e.type == pygame.VIDEORESIZE and not pygame.display.is_fullscreen():
                # Keep the window's proportions: follow whichever side moved more
                ew, eh = e.w, e.h
                if abs(ew - last_size[0]) / WIN[0] >= abs(eh - last_size[1]) / WIN[1]:
                    eh = round(ew * WIN[1] / WIN[0])
                else:
                    ew = round(eh * WIN[0] / WIN[1])
                if (ew, eh) != (e.w, e.h):
                    window.size = (ew, eh)
                last_size = (ew, eh)
            if e.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                cx, cy, cw, ch, gh, k = layout(screen)
                x, y = e.pos
                on = cx <= x < cx + cw and cy + gh <= y < cy + ch
                strip.hover = strip.button_at((x - cx) / k) if on else None
                if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and strip.hover is not None:
                    if strip.click(strip.hover, mc.mem) == "fullscreen":
                        toggle_fullscreen(window)
            elif e.type == pygame.WINDOWLEAVE:
                strip.hover = None
            pad.handle_event(e)
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_q and e.mod & pygame.KMOD_META:
                    return
                if e.key == pygame.K_f and e.mod & pygame.KMOD_META:
                    toggle_fullscreen(window)
                    continue
                if e.key == pygame.K_p and not e.mod & (pygame.KMOD_SHIFT | pygame.KMOD_META) \
                        and not mc.ula_ctrl & 0x02:
                    strip.click(PAUSE_BUTTON, mc.mem)   # P: pause or resume, on the track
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
        mc.keys_down = set(held.values()) | pad.update(mc) | strip.tick()
        strip.joystick = pad.connected

        mc.run_frame()                              # one 50 Hz BBC frame
        surf = video.render(mc, frame["start"], frame["log"], teletext)
        screen = pygame.display.get_surface()
        cx, cy, cw, ch, gh, k = layout(screen)
        screen.fill((0, 0, 0))
        pic, px = picture(mc, surf, (cw, gh))
        screen.blit(pic, (cx + px, cy))
        screen.blit(strip.surface(mc.mem, (cw, ch - gh)), (cx, cy + gh))
        pygame.display.flip()
        clock.tick(50)


if __name__ == "__main__":
    sys.exit(main())
