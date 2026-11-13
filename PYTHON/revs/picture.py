"""
The picture: the screen bytes the game draws and the BBC displays, kept
apart from the game's memory.

On the BBC the screen is part of memory, and memory near it does double
duty: the custom screen's one-colour "sky" rows hold the game's variables,
tables and code, the mode 7 screen (&7C00) holds code while driving (the
code CopyDashData moves there), and what the CRTC never displays holds the
track data and more code. Here the picture has a buffer of its own, `scr`
(mc.scr, g.scr), at the same addresses, and only the picture is in it:

  * BITMAP: the custom screen's displayed picture on the track, the mode 4
    text lines (&5A80-&5E3F) and the mode 5 track view and dashboard
    (&6700-&7AFF; DrawTrackView starts at &6700, and the track palette comes
    in two lines into that character row). The sky rows between them
    (&5E40-&66FF) are shown in one colour, so the renderer's reading them
    changes nothing in the picture; they stay the game's memory.
  * MODE7: the mode 7 screen (&7C00-&7FFF) in the menus.

The routines that draw (and the few that read the picture back: the rev
counter's line buffer, the tyres, the surface flags under the car) use
g.scr; the BBC model's MOS writes mode 7 into mc.scr; the renderers read it.
A routine that can write past a band works out where each address lives
(in_bitmap): PrintCharacter's characters on the last text line run on into
the sky rows, over the game's variables there, as on the BBC.

Like revs/code_vars.py, the buffer is plain in the game and mirrored where
original 6502 code runs beside the Python (verify, only=): there scr *is*
the game's memory, as on the BBC, so verify compares all of it as before.

In the plain game the boot builds the screen in memory (it loads and moves
the dashboard image there), so separate() moves the BITMAP bands into scr
when the boot is done and clears them from memory; scr starts as a copy of
memory, so the mode 7 screen is there from the start.
"""

from __future__ import annotations

BITMAP = ((0x5A80, 0x5E40), (0x6700, 0x7B00))
MODE7 = (0x7C00, 0x8000)


def in_bitmap(addr: int) -> bool:
    return 0x5A80 <= addr < 0x5E40 or 0x6700 <= addr < 0x7B00


def make(mc, mirrored: bool):
    """Give the machine its picture buffer: the memory itself (mirrored),
    or a buffer of its own (plain)."""
    if mirrored:
        mc.scr = mc.mem
    elif getattr(mc, "scr", mc.mem) is mc.mem:
        mc.scr = bytearray(mc.mem)
    return mc.scr


def separate(mc):
    """The boot is done (plain buffer): take the bitmap picture out of the
    game's memory into scr."""
    if mc.scr is mc.mem or getattr(mc, "picture_separate", False):
        return
    for lo, hi in BITMAP:
        mc.scr[lo:hi] = mc.mem[lo:hi]
        mc.mem[lo:hi] = bytes(hi - lo)
    mc.picture_separate = True


def read(mc, addr: int, size: int) -> bytes:
    """size bytes at addr as the BBC holds them: the picture's from scr,
    the rest from memory."""
    if mc.scr is mc.mem or not getattr(mc, "picture_separate", False):
        return bytes(mc.mem[addr:addr + size])
    return bytes((mc.scr if in_bitmap(a) else mc.mem)[a] for a in range(addr, addr + size))
