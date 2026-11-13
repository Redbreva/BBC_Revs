"""
Where this build keeps the game's workspace, for tools/equiv_check.py.

The workspace is every variable the source lays out with SKIP, compared
variable by variable with release 1.10's. One of them is picture: the
dashboard image in dashData42 (&6C00-&7724, in the displayed mode 5 band),
which this build keeps in its picture buffer (revs/picture.py) once the boot
has moved it there. read_state reads each variable where it now is.
"""

from __future__ import annotations

from . import picture, symbols as S


def read_state(mc, names) -> bytes:
    return b"".join(picture.read(mc, getattr(S, n), size) for n, size in names)
