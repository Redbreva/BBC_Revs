"""Categories: Drawing the track, Drawing pixels, Dashboard."""

from ..harness import routine
from .. import symbols as S
from ..symbols import P, Q, T, V, backgroundColour


@routine()
def CheckVergeOnScreen(g):
    """Shift into bit 7 of V whether the X-th verge's yaw angle x has
    |x| >= 20 (set: off screen) or not (clear: on screen)."""
    m = g.m
    g.c = 0
    g.a = g.adc(m[S.xVergeRightHi + g.x], 20)
    g.cmp(g.a, 40)
    m[V] = g.ror(m[V])


@routine()
def UpdateBackground(g):
    """Update the background colour of track line Y for a verge edge drawn
    off the left of the screen (or of line Y - 1, if the edge is off the
    left-hand side)."""
    m = g.m
    y = g.y
    a = g.nz(m[S.vergeOnScreenEdge])
    write = True
    if g.n:
        y = g.dec(y)
        a = g.nz(m[backgroundColour + y])
        if a:
            write = False
        else:
            a = g.nz(m[S.backgroundLeft])
    else:
        a = g.nz(m[S.backgroundRight])
    if write:
        g.cmp(y, 80)
        if not g.c:
            x = g.x = g.nz(m[S.playerSideways])
            g.cmp(x, 40)
            if g.c:
                m[T] = a
                g.cmp(g.nz(a & 3), 3)
                a = g.nz(m[T])
                if not g.c:
                    a = g.nz(a & 0xFC)
            m[backgroundColour + y] = a
    g.a, g.y = a, y


@routine("GetScreenAddress", offset=-2)
def GetScreenAddress_minus2(g):
    """GetScreenAddress with A a character column (0 to 39)."""
    g.a = g.asl(g.asl(g.a))
    GetScreenAddress(g)


@routine()
def GetScreenAddress(g):
    """Set (Q P) to the address of the character block containing pixel
    (A, Y), and Y to the pixel row within it."""
    m = g.m
    m[P] = g.a
    g.nz(0)
    m[P] = g.asl(m[P])
    m[Q] = g.rol(0)
    x = g.nz(g.lsr(g.lsr(g.lsr(g.nz(g.y)))))
    g.c = 0
    m[P] = g.adc(m[S.yLookupLo + x], m[P])
    m[Q] = g.adc(m[S.yLookupHi + x], m[Q])
    g.a = g.y = g.nz(g.nz(g.y) & 7)
    g.x = x


@routine()
def EraseRevCounter(g):
    """Erase the rev counter needle by putting back the screen bytes saved
    in the line buffer."""
    m = g.m
    x = g.nz(m[S.lineBufferSize])
    if x == 0:
        g.x = x
        return
    x = g.dec(x)
    while True:
        m[P] = m[S.lineBufferAddrLo + x]
        m[Q] = m[S.lineBufferAddrHi + x]
        a = m[S.lineBufferPixel + x]
        m[m[P] | (m[Q] << 8)] = a
        x = g.dec(x)
        if g.n:
            break
    m[S.lineBufferSize] = 0
    g.a, g.x, g.y = a, x, 0
