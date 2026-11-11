"""Categories: Drawing the track, Drawing pixels, Dashboard."""

from ..harness import routine
from .. import symbols as S
from ..symbols import P, Q, T, U, V, backgroundColour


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


@routine()
def MapSegmentsToLines(g):
    """Fill leftSegment or rightSegment (low byte of the table in A) with
    the verge buffer entry for each track line, working from entry X to
    entry Y - 1, and move vergeDepthOfField past any hidden entries."""
    m = g.m
    m[S.maps5 + 1] = g.a                    # self-modifying: the STA's table
    m[S.vergeBufferEnd] = g.y
    m[U] = g.y = g.dec(g.y)
    CheckVergeOnScreen(g)
    table = m[S.maps5 + 1] | (m[S.maps5 + 2] << 8)
    x = g.x
    y = m[S.horizonLine]
    step = "maps7"
    while True:
        if step == "maps1":
            g.nz(m[V])
            if g.n:
                g.x = x
                CheckVergeOnScreen(g)
            step = "maps2"
        if step == "maps2":
            a = g.nz(m[S.yVergeRight + x])
            g.cmp(a, 80)
            if g.c:
                step = "maps9"
            else:
                g.bit(a, m[V])
                hidden = False
                if g.n:
                    g.cmp(a, m[S.yVergeRight + 1 + x])
                    hidden = g.z
                if not hidden:
                    g.cmp(a, m[S.N])
                    hidden = g.c
                if hidden:
                    step = "maps14"
                else:
                    step = "maps4"
        if step == "maps9":
            a = g.nz(m[S.yVergeRight + x])
            if not g.n:
                g.cmp(a, m[S.N])
                if g.c:
                    a = g.nz(m[S.N])
                    m[S.yVergeRight + x] = a
            x = g.nz(g.nz(x) | 0x80)
            a = g.nz(0)
            step = "maps4"
        if step == "maps14":
            a = g.nz(0x80 | m[S.vergeDataRight + x])
            m[S.vergeDataRight + x] = a
            step = "maps8"
        if step == "maps4":
            m[S.RR] = a
            a = g.nz(x)
            while True:                     # maps6 / maps5
                g.cmp(y, m[S.RR])
                if g.z:
                    break
                m[table + y] = a
                y = g.dec(y)
            step = "maps7"
        if step == "maps7":
            m[S.N] = y
            step = "maps8"
        if step == "maps8":
            x = g.inc(x)
            if g.n:
                break
            g.cmp(x, m[U])
            step = "maps1" if not g.c else "maps9"
    x = m[S.vergeDepthOfField]
    while True:
        a = g.nz(m[S.vergeDataRight + x])
        if not g.n:
            break
        x = g.inc(x)
        g.cmp(x, m[U])
        if g.c:
            break
    m[S.vergeDepthOfField] = x
    g.a, g.x, g.y = a, x, y


@routine()
def SetVergeBackground(g):
    """Starting at verge buffer entry A, set the background colour of each
    track line whose verge crosses the left edge of the screen, using the
    bit mask in X. Returns Y = the line above the furthest such entry."""
    m = g.m
    m[S.GG] = g.x
    m[U] = g.a
    m[S.vergeBufferEnd] = g.dec(m[S.vergeBufferEnd])
    a = g.nz(m[S.playerSideways])
    g.cmp(a, 40)
    x, y = g.x, g.y
    if not g.c:
        while True:                         # sver8
            x = g.nz(m[U])
            g.cmp(x, m[S.vergeBufferEnd])
            if g.c:
                break
            # sver1
            y = g.nz(m[S.yVergeRight + x])
            g.cmp(y, 80)
            if not g.c:
                a = g.nz(m[S.vergeDataRight + x])
                if not g.n:
                    a = g.nz(m[S.GG])
                    g.cmp(a, 0x14)
                    if g.z:
                        m[S.W] = m[S.xVergeRightHi + x]
                        a = m[S.xVergeRightHi + 16 + x]
                    else:
                        m[S.W] = m[S.xVergeRightHi + 16 + x]
                        a = m[S.xVergeRightHi + x]
                    g.c = 0
                    a = g.adc(a, 20)
                    if not g.n:
                        g.c = 0
                        a = g.adc(m[S.W], 20)
                        if g.n:             # the verge crosses the left edge
                            while True:     # sver4
                                a = g.nz(m[S.vergeDataRight + 1 + x])
                                if not g.n:
                                    break
                                x = g.inc(x)
                                m[U] = g.inc(m[U])
                                g.cmp(x, m[S.vergeBufferEnd])
                                if g.c:
                                    break
                            a = m[T] = m[backgroundColour + y]
                            a = g.nz(m[backgroundColour + y])
                            write = True
                            if a:
                                a = g.nz(a & 0x1C)
                                g.cmp(a, m[S.GG])
                                if not g.z:
                                    a = g.nz(g.ror(a) ^ m[T])
                                    write = not g.n
                            if write:
                                a = g.nz(g.nz(m[S.vergeDataRight + x]) & 3)
                                a = g.nz(a | m[S.GG])
                                m[backgroundColour + y] = a
            m[U] = g.inc(m[U])              # sver7
    x = m[S.vergeDepthOfField]
    y = g.inc(m[S.yVergeRight + x])
    g.a, g.x, g.y = a, x, y
