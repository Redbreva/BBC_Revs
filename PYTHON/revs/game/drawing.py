"""Categories: Drawing the track, Drawing pixels, Dashboard."""

from ..harness import routine
from .. import symbols as S
from .screen_buffer import GetColour
from ..symbols import P, Q, R, T, U, V, backgroundColour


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


@routine()
def AnimateTyres(g):
    """Count an interrupt, and turn the tyres on the dashboard by flipping
    their tread pattern when enough distance has been covered."""
    m = g.m
    m[S.irqCounter] = g.inc(m[S.irqCounter])
    g.c = 0
    a = g.adc(m[S.playerSpeedHi], 48)
    g.a = m[S.tyreTravel] = g.adc(a, m[S.tyreTravel])
    if not g.c:
        return
    g.a = g.nz(m[S.playerMoving])
    if g.z:
        return
    x = 4
    while True:
        m[S.tyreLeft3 + x] = g.nz(m[S.tyreLeft3 + x] ^ m[S.tyreTreadLeft + x])
        a = m[S.tyreRight3 + x] = g.nz(m[S.tyreRight3 + x] ^ m[S.tyreTreadRight + x])
        g.cmp(x, 3)
        both = g.c
        if not g.c:
            m[S.tyreLeft1 + x] = g.nz(m[S.tyreLeft1 + x] ^ 0xF0)
            a = m[S.tyreRight1 + x] = g.nz(m[S.tyreRight1 + x] ^ 0xF0)
            both = g.z                      # (BNE tyre3: a zero result falls through)
        if both:
            m[S.tyreLeft2 + x] = g.nz(m[S.tyreLeft2 + x] ^ 0xC0)
            a = m[S.tyreRight2 + x] = g.nz(m[S.tyreRight2 + x] ^ 0x30)
        x = g.dec(x)
        if g.n:
            break
    g.a, g.x = a, x


@routine()
def DrawCarInMirror(g):
    """Draw the lines N to A - 1 of mirror segment Y as a car (randomly
    speckled, and blank with the engine off), and the rest as mirror; or
    clear the segment if A = 0. Y is preserved."""
    m = g.m
    m[S.RR] = g.a
    m[S.G] = g.y
    y = g.y
    m[Q] = m[S.mirrorAddressHi + y]
    m[P] = m[S.mirrorAddressLo + y]
    m[S.W] = m[S.startMirror + y]
    y = g.nz(m[S.endMirror + y])
    while True:
        a = g.nz(0xF0)
        g.cmp(y, m[S.RR])
        if not g.c:
            g.cmp(y, m[S.N])
            if g.c:
                g.x = g.nz(g.sheila(0x68))
                a = g.nz(a & m[0x2000 + g.x])
                a = g.nz(a & m[S.engineStatus])
        m[((m[P] | (m[Q] << 8)) + y) & 0xFFFF] = a
        y = g.dec(y)
        if g.n:
            a = g.nz(g.nz(y) & 7)
            g.cmp(a, 7)
            if g.c:                         # into the character row above
                g.c = 1
                m[P] = a = g.sbc(m[P], 0x38)
                m[Q] = a = g.sbc(m[Q], 1)
        g.cmp(y, m[S.W])
        if not g.c:
            break
    g.a = a
    g.y = g.nz(m[S.G])


@routine()
def ShowStartingLights(g):
    """Count the starting lights down once the engine is running, and show
    them on the dashboard: off, blue, then green, then gone."""
    m = g.m
    g.a = g.nz(m[S.raceStarted])
    if not g.n:
        return
    x = g.nz(m[S.raceStarting])
    if g.z:
        g.x = x
        return
    step = "star2"
    if g.n:
        g.cmp(x, 128)
        if g.z:
            g.bit(g.a, m[S.engineStatus])
            if g.n:                         # the engine has started
                x = g.nz(240)
            step = "star1"
    if step == "star2":
        g.cmp(x, 160)
        if g.z:
            a = g.nz(g.nz(m[S.mainLoopCounterLo]) & 63)
            if g.z:
                x = g.nz(40)
                step = "star5"
            else:
                step = "star3"
        else:
            x = g.dec(x)
            if not g.n:
                step = "star5"
            else:
                g.cmp(x, 192)
                step = "star1" if g.c else "star3"
    if step == "star1":                     # black lights
        y = g.nz(0)
        a = g.nz(0x80)
    elif step == "star3":                   # blue lights
        a = g.nz(0xA5)
        y = g.nz(0x77)
    else:                                   # green lights
        a = g.nz(0xF2)
        y = g.nz(0x05)
    m[S.raceStarting] = x
    pushed = a
    m[T] = y
    a = g.nz(0xF0)
    x = 9
    while True:
        m[S.dashData37 + 36 + x] = a
        x = g.dec(x)
        if g.n:
            break
    a = g.nz(pushed)
    x = 5
    while True:
        m[S.dashData37 + 38 + x] = a
        a = g.nz(a ^ m[T])
        x = g.dec(x)
        if g.n:
            break
    g.a, g.x, g.y = a, x, y


@routine()
def ScaleObject(g):
    """Scale the object scaffold entries QQ to II - 1 by scaleUp and
    scaleDown into scaledScaffold (and negated at scaledScaffold + 8).
    Returns C set if a measurement overflows."""
    m = g.m
    a = m[S.scaleRange] = m[S.scaleUp]
    for i in range(1, 6):
        a = m[S.scaleRange + i] = g.lsr(a)
    y = m[S.QQ]
    x = g.nz(0)
    m[S.W] = 0
    while True:
        a = g.nz(m[S.objectScaffold + y])
        if g.n:                             # the sum of two (or three) ranges
            x = g.nz(a & 7)
            m[T] = a = g.nz(m[S.scaleRange - 2 + x])
            m[U] = a = g.nz(m[S.objectScaffold + y])
            a = g.lsr(g.lsr(g.lsr(a)))
            x = g.nz(a & 7)
            a = g.nz(m[S.scaleRange - 2 + x])
            g.c = 0
            a = g.adc(a, m[T])
            g.bit(a, m[U])
            if g.v:
                g.c = 0
                a = g.adc(a, m[S.scaleRange + 1])
        else:
            x = g.nz(a)
            a = g.nz(m[S.scaleRange - 2 + x])
        x = g.nz(m[S.scaleDown])
        if not g.z:
            while True:
                a = g.lsr(a)
                x = g.dec(x)
                if g.z:
                    break
            a = g.adc(a, 0)                 # round up with the bit shifted out
        x = g.nz(m[S.W])
        m[S.scaledScaffold + x] = a
        a = g.nz(a ^ 0xFF)
        if not g.n:                         # too big: do not draw the object
            g.c = 1
            break
        g.c = 0
        a = m[S.scaledScaffold + 8 + x] = g.adc(a, 1)
        m[S.W] = g.inc(m[S.W])
        y = g.inc(y)
        g.cmp(y, m[S.II])
        if g.z:
            g.c = 0
            break
    g.a, g.x, g.y = a, x, y


@routine()
def GetTyreDashEdge(g):
    """Patch FillAfterObject (the pointer it stores through, X; the branch
    that chooses fill or copy, Y; the byte used for black, A) and run it."""
    m = g.m
    m[S.edge7 + 1] = g.x
    m[S.edge11 + 1] = g.y
    m[S.edge6 + 1] = g.a
    FillAfterObject(g)                      # (the 6502 code falls through)


@routine()
def FillAfterObject(g):
    """Fill dash data block blockNumber, from topTrackLine down to
    blockOffset, with the colours of the screen buffer to the right of an
    object (or, as patched by GetTyreDashEdge, copy them out)."""
    m = g.m
    a = g.nz(m[S.blockNumber])
    g.cmp(a, 40)
    if g.c:
        g.a = a
        return
    g.c = 0
    a = g.adc(a, ((S.dashData >> 8) << 1) & 0xFF)
    m[Q] = m[S.edge9 + 2] = a = g.lsr(a)    # (Q P) and edge9's address: the block
    a = g.ror(g.nz(0))
    m[P] = m[S.edge9 + 1] = a
    block = m[P] | (m[Q] << 8)
    y = m[S.blockOffset]
    m[S.W] = g.nz(m[(block + y) & 0xFFFF])
    g.nz(0xAA)
    m[(block + y) & 0xFFFF] = 0xAA          # a marker at the bottom
    g.y = m[S.topTrackLine]
    step = "edge4"
    while True:
        if step == "edge1":
            g.cmp(g.a, 0x55)
            if g.z:
                g.a = g.nz(0)
            m[((m[R] | (m[S.S] << 8)) + g.y) & 0xFFFF] = g.a
            step = "edge3"
        if step == "edge3":
            g.y = g.dec(g.y)
            step = "edge4"
        if step == "edge4":
            g.a = g.nz(m[(block + g.y) & 0xFFFF])
            step = "edge10" if g.a else "edge5"
        if step == "edge5":
            GetColour(g)
            step = "edge7" if not g.z else "edge6"
        if step == "edge6":
            g.a = g.nz(m[S.edge6 + 1])      # (patched)
            step = "edge7"
        if step == "edge7":
            zp = m[S.edge7 + 1]             # (patched: which pointer)
            m[((m[zp] | (m[(zp + 1) & 0xFF] << 8)) + g.y) & 0xFFFF] = g.a
            g.y = g.dec(g.y)
            g.x = g.nz(m[(m[S.edge9 + 1] | (m[S.edge9 + 2] << 8)) + g.y])
            if g.z:
                step = "edge7"
                continue
            g.a = g.nz(g.x)
            step = "edge10"
        if step == "edge10":
            g.cmp(g.a, 0xAA)
            if not g.z:
                # (patched) BNE edge1 or BNE edge3
                target = (S.edge11 + 2 + m[S.edge11 + 1] - (256 if m[S.edge11 + 1] & 0x80 else 0)) & 0xFFFF
                if target == S.edge1:
                    step = "edge1"
                elif target == S.edge3:
                    step = "edge3"
                else:
                    raise RuntimeError(f"FillAfterObject: edge11 branches to &{target:04X}")
                continue
            g.a = g.nz(0)
            m[(block + g.y) & 0xFFFF] = 0
            g.cmp(g.y, m[S.blockOffset])
            if not g.z:
                step = "edge5"
                continue
            g.a = g.nz(m[S.W])
            m[(block + g.y) & 0xFFFF] = g.a
            return
