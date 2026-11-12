"""
The Revs+ loader: the loading screen and the track menu that the disc's BASIC
program ($.REVSPLUS) shows before the game itself is loaded.

The BASIC shows the loading screen (PLUSCRN, a mode 7 screen) for a moment,
then builds the menu in mode 7 with PRINT and VDU, waits for a track number
(1 to 6, or SHIFT and 1 to 5), marks it, waits for SPACE, and loads that
track and the game. Here the same characters are written to a mode 7 screen
by a small VDU writer, line for line as the BASIC writes them, and the
window shows it with the game's teletext renderer.
"""

from __future__ import annotations

# The menu's tracks, in the order of its keys 1 to 6
TRACKS = ["BrandsHatch", "DoningtonPark", "Nurburgring", "OultonPark", "Silverstone",
          "Snetterton"]
NAMES = ["BRANDS HATCH", "DONINGTON PARK", "NURBURGRING", "OULTON PARK", "SILVERSTONE",
         "SNETTERTON"]
SCREEN = 0x7C00
LOADING_FRAMES = 150                        # FOR X=0 TO 10000:NEXT, about three seconds


class Mode7Writer:
    """Enough of the BBC's VDU drivers in mode 7 for the menu: characters at
    the cursor (wrapping at the end of a line), newlines and TAB."""

    def __init__(self, mem: bytearray):
        self.mem = mem
        self.x = self.y = 0
        mem[SCREEN:SCREEN + 1000] = bytes([32]) * 1000     # MODE 7 clears the screen

    def vdu(self, *codes: int):
        for c in codes:
            self.mem[SCREEN + self.y * 40 + self.x] = c
            self.x += 1
            if self.x == 40:
                self.x, self.y = 0, self.y + 1

    def text(self, s: str):
        self.vdu(*s.encode("ascii"))

    def newline(self, n: int = 1):
        self.x, self.y = 0, self.y + n

    def tab(self, x: int, y: int):
        self.x, self.y = x, y


def loading_screen(mem: bytearray, pluscrn: bytes):
    """*LOAD PLUSCRN: the loading screen, straight into mode 7 screen memory."""
    mem[SCREEN:SCREEN + len(pluscrn)] = pluscrn


def menu(mem: bytearray) -> Mode7Writer:
    """Lines 60 to 220 of $.REVSPLUS: the menu."""
    w = Mode7Writer(mem)
    w.newline(2)                                            # 80 PRINT'
    w.vdu(151, *[185] * 39)                                 # 90
    for _ in range(2):                                      # 100-130
        w.vdu(141, 133, 32, 32, 32, 32, 82, 131, 69, 134, 86, 130, 83, 32, 32, 32, 133, 82,
              131, 69, 134, 86, 130, 83, 32, 32, 32, 133, 82, 131, 69, 134, 86, 130, 83)
        w.newline()
    w.vdu(151, *[185] * 39)                                 # 140
    w.newline(3)                                            # 150 PRINT''
    w.vdu(134, 136)                                         # 160
    w.text("    PRESS")
    w.newline(2)
    for i, name in enumerate(NAMES, 1):                     # 170-220
        w.vdu(32, 32, 32, 32, 32, 132, 157, 134)
        w.text(f"{i}  ")
        w.vdu(156, 131)
        w.text(f"       {name}")
        w.newline(2)
    return w


def choose(w: Mode7Writer, number: int):
    """Lines 260 and 270: mark the choice (1 to 6) and ask for SPACE."""
    w.tab(5, 9 + 2 * number)
    w.vdu(129, 157, 131)
    w.tab(0, 24)
    w.vdu(134)
    w.text("     PRESS SPACE BAR TO CONTINUE")


def key_number(ch: str) -> int | None:
    """Line 240: the menu number for a typed character (1 to 6, or SHIFT
    and 1 to 5, the characters 33 to 37), or None."""
    a = ord(ch) if len(ch) == 1 else 0
    if 48 < a < 55:
        return a - 48
    if 32 < a < 38:
        return a - 32
    return None
