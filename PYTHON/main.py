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

Keys are the original ones (see CONTROLS.md): S throttle, A brake, L and ;
steer, Q and TAB change gear, T start engine, SPACE amplify steering.
The arrow keys are also mapped: Up/Down = throttle/brake, Left/Right = steer.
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
from revs.harness import Harness, ROUTINES
from revs.pad import Pad
from revs import gamedata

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

SCALE = 3
WIN = (video.W * SCALE, video.H * SCALE)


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


def main():
    files = find_data()
    if files is None:
        sys.exit(1)
    pygame.mixer.pre_init(22050, -16, 1, 512)
    pygame.init()
    screen = pygame.display.set_mode(WIN, pygame.RESIZABLE)
    clock = pygame.time.Clock()

    font = files["mos_font.bin"].read_bytes()
    oracle = "--oracle" in sys.argv
    mc = (boot_revs if oracle else boot_native)(files["Revs2.bin"].parent, font=font)
    mc.on_sound = BBCSound()
    teletext = video.Teletext(files["teletext_font.bin"].read_bytes())
    frame = {}
    mc.on_frame = lambda m, start, log: frame.update(start=start, log=log)

    Harness(mc, native=not oracle).boot()           # the converted routines, from the boot on
    pygame.display.set_caption(
        f"Acornsoft REVS - all {len(ROUTINES)} routine entry points running as Python, "
        + ("on the 6502 oracle" if oracle else "native (no 6502)"))

    pad = Pad()
    limit = int(os.environ.get("REVS_FRAMES", "0"))     # for automated smoke tests
    held: dict[int, int] = {}
    while True:
        if limit and mc.frames >= limit:
            return
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return
            pad.handle_event(e)
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_q and e.mod & pygame.KMOD_META:
                    return
                code = INKEY.get(e.key)
                if code:
                    held[e.key] = code
                if e.unicode and (e.unicode.isprintable() or e.unicode in "\r\x7f\x08"):
                    ch = ord(e.unicode.upper())
                    mc.key_buffer.append(127 if ch == 8 else ch)
                    del mc.key_buffer[:-8]
            elif e.type == pygame.KEYUP:
                held.pop(e.key, None)
        mc.keys_down = set(held.values()) | pad.update(mc)

        mc.run_frame()                              # one 50 Hz BBC frame
        surf = video.render(mc, frame["start"], frame["log"], teletext)
        w, h = screen.get_size()
        s = min(w / 4, h / 3)
        tw, th = int(4 * s), int(3 * s)
        screen.fill((0, 0, 0))
        screen.blit(pygame.transform.scale(surf, (tw, th)), ((w - tw) // 2, (h - th) // 2))
        pygame.display.flip()
        clock.tick(50)


if __name__ == "__main__":
    sys.exit(main())
