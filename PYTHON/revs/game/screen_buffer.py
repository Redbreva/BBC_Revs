"""Category: Screen buffer."""

from ..harness import routine
from .. import symbols as S
from ..symbols import P, Q, R, T, U, V, UU, backgroundColour, dashDataOffset


def _ptr(m, zp):
    """The address held in the zero-page pair zp, zp + 1."""
    return m[zp] | (m[zp + 1] << 8)


@routine()
def CheckDashData(g):
    """Return C set if offset Y in dash data block UU points to dash data
    (Y <> dashDataOffset for the block), clear if not. A and X preserved."""
    m = g.m
    m[T], m[U] = g.a, g.x
    x = m[UU]
    g.cmp(g.nz(g.y), m[dashDataOffset + x])
    if g.z:
        g.c = 0
    g.a = g.nz(m[T])
    g.x = g.nz(m[U])


@routine()
def CopyDashData(g):
    """Copy the 41 dash data blocks from the game code to screen memory
    (A bit 7 clear) or back again (bit 7 set)."""
    m = g.m
    m[T] = g.a
    for x in (3, 2, 1, 0):                  # (Q P) and (S R) from dashDataAddress
        a = m[P + x] = m[S.dashDataAddress + x]
    x = 0
    while True:
        y = 79
        a = g.nz(0)
        m[V] = 0
        while True:
            g.bit(a, m[T])
            if not g.n:
                a = m[(_ptr(m, R) + y) & 0xFFFF] = m[(_ptr(m, P) + y) & 0xFFFF]
            a = m[(_ptr(m, P) + y) & 0xFFFF] = m[(_ptr(m, R) + y) & 0xFFFF]
            m[V] = g.inc(m[V])
            y = g.dec(y)
            a = y
            g.cmp(a, m[dashDataOffset + x])
            if g.z:
                break
        g.c = 1
        a = m[R] = g.sbc(m[R], m[V])
        if not g.c:
            m[S.S] = g.dec(m[S.S])
        g.c = 0
        a = m[P] = g.adc(m[P], 0x80)
        if g.c:
            m[Q] = g.inc(m[Q])
        x = g.inc(x)
        g.cmp(x, 41)
        if g.z:
            break
    g.a, g.x, g.y = a, x, y


@routine()
def SetMarker(g):
    """SetMarker+3 with A = the track line of verge buffer entry X."""
    g.a = g.nz(g.m[S.yVergeRight + g.x])
    SetMarker_plus3(g)


@routine("SetMarker", offset=3)
def SetMarker_plus3(g):
    """SetMarker+6 with track line A and upper limit Y."""
    g.m[V] = g.y
    g.y = g.nz(g.a)
    SetMarker_plus6(g)


@routine("SetMarker", offset=6)
def SetMarker_plus6(g):
    """If blockOffset <= Y < V and byte Y of the dash data block at (Q P) is
    zero, set it to the marker &AA. Returns Y = V."""
    m = g.m
    y = g.y
    g.cmp(y, m[V])
    if not g.c:
        g.cmp(y, m[S.blockOffset])
        if g.c:
            addr = (_ptr(m, P) + y) & 0xFFFF
            g.a = g.nz(m[addr])
            if g.a == 0:
                g.a = g.nz(0xAA)
                m[addr] = 0xAA
    g.y = g.nz(m[V])


@routine()
def ResetTrackLines(g):
    """Push the verge edges off screen on track lines 0 to horizonLine, and
    clear the background colour of all 80 track lines."""
    m = g.m
    x = m[S.horizonLine]
    while True:
        m[S.leftVergeStart + x] = 0x80
        m[S.leftTrackStart + x] = 0x80
        m[S.rightVergeStart + x] = 0x80
        m[S.rightGrassStart + x] = 0x80
        x = g.dec(x)
        if g.n:
            break
    x = 79
    while True:
        m[backgroundColour + x] = 0
        x = g.dec(x)
        if g.n:
            break
    g.a, g.x = 0, x


@routine()
def SetBackground(g):
    """Set the horizon line's background colour from whether the verges at
    the horizon are on screen, then give every track line without a colour
    the colour of the line above it (green on the first)."""
    m = g.m
    x = m[S.horizonListIndex]
    y = m[S.horizonLine]
    g.c = 0
    a = g.adc(m[S.xVergeLeftHi + x], 20)
    colour = 0x23
    if g.n:
        g.c = 0
        a = g.adc(m[S.xVergeRightHi + x], 20)
        if not g.n:
            colour = 0x20
    a = g.nz(colour)
    m[backgroundColour + y] = a
    a = g.nz(0x21)
    y = 79
    while True:
        # A carries over from line to line: an empty line takes the colour
        # of the last non-empty line above it
        x = g.nz(m[backgroundColour + y])
        if x:
            a = x
        m[backgroundColour + y] = a
        y = g.dec(y)
        if g.n:
            break
    g.a, g.x, g.y = a, x, y
