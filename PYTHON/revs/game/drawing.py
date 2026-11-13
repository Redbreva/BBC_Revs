"""Categories: Drawing the track, Drawing pixels, Dashboard."""

from ..harness import routine, routine_at
from .. import scene, symbols as S
from ..code_vars import DRAW_BYTE_INDEX, draw_byte_addr
from .maths import Absolute16Bit
from .screen_buffer import CheckDashData, DrawGrassLeft, DrawGrassRight, GetColour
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
        if g.code(S.upba1 + 1) == 0x20:
            # LDA backgroundColour,Y here is JSR HookBackground in some of the
            # extra tracks (revs/game/extra_tracks.py)
            g.y = y
            g.jsr(routine_at(g.code16(S.upba1 + 2)))
            a = g.a
        else:
            a = g.nz(m[backgroundColour + y])
        if not g.z:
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
        g.scr[m[P] | (m[Q] << 8)] = a       # (the picture)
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
    cv = g.cv
    cv.segment_table = (cv.segment_table & 0xFF00) | g.a    # the table's low byte
    m[S.vergeBufferEnd] = g.y
    m[U] = g.y = g.dec(g.y)
    g.jsr_site(S.MapSegmentsToLines + 8, CheckVergeOnScreen)   # (HookFlattenHills)
    table = cv.segment_table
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
    scr = g.scr                             # (the tyres are in the picture)
    while True:
        scr[S.tyreLeft3 + x] = g.nz(scr[S.tyreLeft3 + x] ^ m[S.tyreTreadLeft + x])
        a = scr[S.tyreRight3 + x] = g.nz(scr[S.tyreRight3 + x] ^ m[S.tyreTreadRight + x])
        g.cmp(x, 3)
        both = g.c
        if not g.c:
            scr[S.tyreLeft1 + x] = g.nz(scr[S.tyreLeft1 + x] ^ 0xF0)
            a = scr[S.tyreRight1 + x] = g.nz(scr[S.tyreRight1 + x] ^ 0xF0)
            both = g.z                      # (BNE tyre3: a zero result falls through)
        if both:
            scr[S.tyreLeft2 + x] = g.nz(scr[S.tyreLeft2 + x] ^ 0xC0)
            a = scr[S.tyreRight2 + x] = g.nz(scr[S.tyreRight2 + x] ^ 0x30)
        x = g.dec(x)
        if g.n:
            break
    g.a, g.x = a, x


@routine()
def DrawCarInMirror(g):
    """Draw the lines N to A - 1 of mirror segment Y as a car (randomly
    speckled, and blank with the engine off), and the rest as mirror; or
    clear the segment if A = 0. Y is preserved."""
    scene.mirror(g, g.y, g.m[S.N], g.a)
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
                # random speckle from program code (g.code: past any trap)
                a = g.nz(a & g.code(0x2000 + g.x))
                a = g.nz(a & m[S.engineStatus])
        g.scr[((m[P] | (m[Q] << 8)) + y) & 0xFFFF] = a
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
    cv = g.cv
    cv.tyre_edge_pointer = g.x
    cv.tyre_edge_branch = g.y
    cv.tyre_edge_black = g.a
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
    m[Q] = a = g.lsr(a)                     # (Q P) and the block the loop reads
    a = g.ror(g.nz(0))
    m[P] = a
    cv = g.cv
    cv.tyre_edge_block = a | (m[Q] << 8)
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
            g.a = g.nz(cv.tyre_edge_black)
            step = "edge7"
        if step == "edge7":
            zp = cv.tyre_edge_pointer
            m[((m[zp] | (m[(zp + 1) & 0xFF] << 8)) + g.y) & 0xFFFF] = g.a
            g.y = g.dec(g.y)
            g.x = g.nz(m[cv.tyre_edge_block + g.y])
            if g.z:
                step = "edge7"
                continue
            g.a = g.nz(g.x)
            step = "edge10"
        if step == "edge10":
            g.cmp(g.a, 0xAA)
            if not g.z:
                # BNE edge1 or BNE edge3, as GetTyreDashEdge chose
                off = cv.tyre_edge_branch
                target = (S.edge11 + 2 + off - (256 if off & 0x80 else 0)) & 0xFFFF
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


@routine()
def UpdateMirrors(g):
    """Show the car behind us in whichever wing mirror segment it falls in
    (sized by its distance), and clear the segments it has left."""
    m = g.m
    y = m[S.positionBehind]
    x = g.x = g.nz(m[S.driversInOrder + y])
    a = g.nz(m[S.objectStatus + x])
    if not g.n:                             # the car behind is visible
        a = g.lsr(g.lsr(g.lsr(m[S.objectSize + x])))
        m[T] = a
        g.c = 0
        m[S.TT] = g.adc(a, 0xB6)
        g.c = 1
        m[S.N] = g.sbc(0xB6, m[T])
        g.c = 1
        a = g.sbc(m[S.objYawAngleHi + x], m[S.playerYawAngleHi])
        g.c = 1
        a = g.lsr(g.lsr(g.lsr(g.sbc(a, 4))))
    m[V] = a
    y = 5
    while True:
        a = g.nz(m[V])
        g.cmp(a, m[S.mirrorSegment + y])
        draw = True
        if g.z:
            a = g.nz(m[S.TT])
        else:
            a = g.nz(m[S.mirrorContents + y])
            if g.z:
                draw = False
            else:
                a = g.nz(0)
        if draw:
            m[S.mirrorContents + y] = a
            g.a, g.y = a, y
            DrawCarInMirror(g)
            a, y = g.a, g.y
        y = g.dec(y)
        if g.n:
            break
    g.a, g.y = a, y


_STEP = {0xE8: ("x", 1), 0xCA: ("x", -1), 0xC8: ("y", 1), 0x88: ("y", -1)}


def _step_op(g, op, x, y):
    """Run the step op (INX, DEX, INY or DEY, from the shortAxis and stepAxis
    tables) and return the new (x, y)."""
    if op not in _STEP:
        raise RuntimeError(f"DrawDashboardLine: step &{op:02X}")
    reg, d = _STEP[op]
    if reg == "x":
        return (g.inc(x) if d > 0 else g.dec(x)), y
    return x, (g.inc(y) if d > 0 else g.dec(y))


@routine()
def DrawRevCounter(g):
    """Draw the rev counter hand for revCount, falling through into
    DrawDashboardLine."""
    m = g.m
    g.a = g.nz(0)
    m[S.H] = 0
    a = g.nz(m[S.revCount])
    g.cmp(a, 30)
    if not g.c:
        a = g.nz(30)
    m[T] = a
    a = g.lsr(a)
    g.c = 0
    a = g.ror(g.adc(a, m[T]))
    g.c = 1
    a = g.sbc(a, 76)
    if not g.c:
        a = g.adc(a, 152)
    x = g.nz(0xFF)
    g.c = 1
    while True:                             # X = quadrant, A = angle within it
        x = g.inc(x)
        a = g.sbc(a, 38)
        if not g.c:
            break
    a = g.adc(a, 38)
    g.cmp(a, 19)
    if g.c:
        a = g.sbc(a, 19)
        a = g.nz(a ^ 0xFF)
        g.c = 0
        a = g.adc(a, 20)
        g.c = 1
    y = g.nz(a)
    m[T] = y
    x = g.nz(g.nz(g.nz(x) & 3))
    a = m[V] = g.rol(g.nz(x))
    a = g.nz(a & 0xFC)
    if not g.z:
        a = g.nz(7)
    m[S.W] = a
    m[S.SS] = m[U] = g.nz(m[S.handPixels + y])
    m[P] = g.nz(g.nz(m[S.startDialLo + x]) & 0xF8)
    y = g.nz(g.nz(m[S.startDialLo + x]) & 7)
    g.a = m[Q] = g.nz(m[S.startDialHi + x])
    g.x, g.y = x, y
    DrawDashboardLine(g)                    # (the 6502 code falls through)


@routine()
def DrawDashboardLine(g):
    """Draw a white rev counter hand or a black steering wheel line in mode
    5 screen memory, saving each overwritten byte in the line buffer.
    Writes the step instructions for slope V into itself, as the original
    does."""
    m = g.m
    x = g.nz(m[V])
    cv = g.cv
    cv.dash_line_short_step = g.nz(m[S.shortAxis + x])
    cv.dash_line_step = g.nz(m[S.stepAxis + x])
    x = g.nz(m[S.W])
    y = g.y
    g.c = 1
    a = g.sbc(0, m[S.SS])
    g.c = 0
    while True:
        a = g.adc(a, m[T])                  # dlin1
        if g.c:
            a = g.sbc(a, m[S.SS])
            x, y = _step_op(g, cv.dash_line_short_step, x, y)
        m[S.II] = a                         # dlin3
        a = g.nz(g.nz(g.lsr(g.nz(x)) & 3) | m[S.H])
        m[V] = a
        a = g.nz(x)
        fall_to_dlin4 = not g.n
        if g.n:                             # off the left of the character block
            x = g.nz(7)
            g.c = 1
            a = m[P] = g.sbc(m[P], 8)
            if not g.c:
                m[Q] = g.dec(m[Q])
                fall_to_dlin4 = True        # (the second BCS is not taken)
        if fall_to_dlin4:                   # dlin4
            g.cmp(a, 8)
            if g.c:
                x = g.nz(0)
                g.c = 0
                a = m[P] = g.adc(m[P], 8)
                if g.c:
                    m[Q] = g.inc(m[Q])
        m[S.W] = x                          # dlin5
        x = g.nz(m[S.lineBufferSize])
        a = g.nz(y)
        if g.n:                             # above the character row
            g.c = 1
            m[P] = g.sbc(m[P], 0x40)
            m[Q] = g.sbc(m[Q], 1)
            y = g.nz(7)
            a = g.nz(y)
        else:
            g.cmp(a, 8)
            if g.c:                         # below the character row
                g.c = 0
                m[P] = g.adc(m[P], 0x40)
                m[Q] = g.adc(m[Q], 1)
                y = g.nz(0)
                a = g.nz(y)
        m[S.lineBufferAddrLo + x] = g.nz(a | m[P])      # dlin7
        m[S.lineBufferAddrHi + x] = g.nz(m[Q])
        addr = ((m[P] | (m[Q] << 8)) + y) & 0xFFFF
        a = m[S.lineBufferPixel + x] = g.nz(g.scr[addr])
        m[S.lineBufferSize] = g.inc(m[S.lineBufferSize])
        x = g.nz(m[V])
        a = g.nz(a & m[S.yLookupLo + 8 + x])
        a = g.scr[addr] = g.nz(a | m[S.pixelByte + x])
        x = g.nz(m[S.W])
        a = g.nz(m[S.II])
        g.c = 0
        x, y = _step_op(g, cv.dash_line_step, x, y)
        m[U] = g.dec(m[U])
        if g.n:
            break
    g.a, g.x, g.y = a, x, y


@routine()
def GetTyreDashEdges(g):
    """For dash data blocks X to A - 1, from track line Y down, copy the
    pixels along the tyre or dashboard edge into the table at (S R) and fill
    the block to the right of the edge."""
    m = g.m
    m[S.blockCounter] = g.a
    while True:
        m[S.blockNumber] = g.x
        m[S.topTrackLine] = g.y
        m[S.blockOffset] = g.nz(m[S.dashDataOffset + g.x])
        g.x = g.nz(R)
        g.y = g.nz(0xDF)                    # (BNE edge1: copy)
        g.a = g.nz(0)
        GetTyreDashEdge(g)
        g.x = g.nz(P)
        g.y = g.nz(0xE7)                    # (BNE edge3: fill)
        g.a = g.nz(0x55)
        m[S.blockNumber] = g.inc(m[S.blockNumber])
        GetTyreDashEdge(g)
        g.x = g.nz(m[S.blockNumber])
        g.cmp(g.x, m[S.blockCounter])
        if g.z:
            break


@routine()
def FillInsideObject(g):
    """Fill X dash data blocks to the left of block blockNumber, between
    topTrackLine and bottomTrackLine, with the pixel byte leftOfEdge."""
    m = g.m
    x = g.x
    a = g.nz(m[S.leftOfEdge])
    if g.z:
        a = g.nz(0x55)
    m[V] = a
    g.c = 1
    a = m[T] = g.sbc(0x7F, m[S.topTrackLine])
    m[S.VV] = g.adc(a, m[S.bottomTrackLine])    # (with the carry from the SBC)
    a = m[U] = g.nz(m[S.blockNumber])
    g.c = 0
    a = g.lsr(g.adc(a, (((S.dashData >> 8) << 1) - 1) & 0xFF))
    m[Q] = m[S.S] = a
    a = g.ror(g.nz(0))
    g.c = 1
    a = m[P] = g.sbc(a, m[T])
    a = m[R] = g.nz(a ^ 0x80)
    if g.n:
        m[S.S] = g.dec(m[S.S])
    first = True
    while True:
        if not (first and g.c):             # fill3 (skipped the first time if C)
            m[Q] = g.dec(m[Q])
            m[S.S] = g.dec(m[S.S])
        first = False
        y = m[U]                            # fill4
        a = g.nz(m[S.fillDataOffset - 1 + y])
        y = g.dec(g.dec(y))
        m[U] = y
        g.cmp(a, m[S.bottomTrackLine])
        if g.c:
            a = g.adc(a, m[T])
            y = g.nz(a)
            if g.n:
                g.cmp(x, 2)
                if not g.c:
                    g.a, g.x, g.y = a, x, y
                    return
                x = g.dec(g.dec(x))         # fill8
                if g.z:
                    g.a, g.x, g.y = a, x, y
                    return
                continue
        else:
            y = g.nz(m[S.VV])               # fill5
        a = g.nz(m[V])                      # fill6
        g.cmp(x, 2)
        pq = m[P] | (m[Q] << 8)
        if not g.c:
            while True:                     # fill9
                m[(pq + y) & 0xFFFF] = a
                y = g.inc(y)
                if g.n:
                    break
            g.a, g.x, g.y = a, x, y
            return
        rs = m[R] | (m[S.S] << 8)
        while True:                         # fill7
            m[(pq + y) & 0xFFFF] = a
            m[(rs + y) & 0xFFFF] = a
            y = g.inc(y)
            if g.n:
                break
        x = g.dec(g.dec(x))                 # fill8
        if g.z:
            g.a, g.x, g.y = a, x, y
            return


@routine()
def CopyTyreDashEdges(g):
    """Copy the pixels along the tyre and dashboard edges into their edge
    tables, and fill the blocks to the right of them."""
    m = g.m
    for table, top, first, after in ((S.tyreRightEdge, 27, 3, 6), (S.dashRightEdge, 43, 26, 34)):
        m[S.S] = g.nz(table >> 8)
        m[R] = g.nz(table & 0xFF)
        g.y = g.nz(top)
        g.x = g.nz(first)
        g.a = g.nz(after)
        GetTyreDashEdges(g)


@routine()
def UpdateDashboard(g):
    """Redraw the rev counter hand and the line on the steering wheel."""
    m = g.m
    EraseRevCounter(g)
    DrawRevCounter(g)
    a = m[T] = g.nz(m[S.steeringLo])
    a = g.lsr(a)
    saved = g.php()                         # C = the direction of steering
    a = g.nz(2) if g.c else g.nz(5)
    m[V] = a
    a = g.nz(m[S.steeringHi])
    m[T] = g.asl(m[T])
    a = g.rol(a)
    step = "upda2" if g.c else None
    if step is None:
        g.cmp(a, 38)
        if not g.c:
            step = "upda4"
        else:
            g.cmp(a, 61)
            step = "upda3" if not g.c else "upda2"
    if step == "upda2":
        a = g.nz(60)
        step = "upda3"
    if step == "upda3":
        a = g.adc(g.nz(a ^ 0xFF), 76)
        y = g.nz(a)
        m[T] = y
        x = g.nz(m[S.wheelPixels + y])
        m[S.SS] = x
    else:                                   # upda4
        x = g.nz(a)
        m[T] = x
        m[V] = g.nz(g.nz(m[V]) ^ 1)
        a = m[S.SS] = g.nz(m[S.wheelPixels + x])
    a = g.asl(a)                            # upda5
    g.c = 0
    a = g.nz(g.adc(a, 4) ^ 0xFF)
    y = g.nz(a)
    a = g.nz(x)
    g.plp(saved)
    if g.c:
        a = g.nz(a ^ 0xFF)
    g.c = 0
    a = m[S.W] = g.adc(a, 80)
    g.a, g.x, g.y = g.nz(a & 0xFC), x, y
    GetScreenAddress(g)
    m[S.W] = g.nz(g.nz(g.asl(m[S.W])) & 7)
    g.a = m[S.H] = g.nz(4)
    g.a = m[U] = g.nz(6)
    DrawDashboardLine(g)


@routine()
def StopDrawingEdge(g):
    """Stop drawing the current verge edge: return from the routine that
    called DrawVergeByteLeft or DrawVergeByteRight (they branch here),
    updating the background colour first if updateBackground is set."""
    m = g.m
    # TSX : INX : INX : TXS drops the caller's return address (g.up tells
    # the harness, or a Python caller, to do the same)
    g.x = g.inc(g.inc(g.s))
    g.up = 1
    g.a = g.nz(m[S.updateBackground])
    if not g.z:
        UpdateBackground(g)                 # (a tail jump in the original)


def _y_step(g, op, y):
    """Run the step op (NOP, INY or DEY) that DrawSegmentEdge chose, and
    return the new Y."""
    if op == 0xEA:
        return y
    if op == 0xC8:
        return g.inc(y)
    if op == 0x88:
        return g.dec(y)
    raise RuntimeError(f"verge byte routine: step &{op:02X}")


def _draw_verge_byte(g, first, second, step_in, table, step_out):
    """DrawVergeByteLeft and DrawVergeByteRight: the same code for two pairs
    of dash data blocks, (S R) and (Q P), or (Q P) and (NN MM); the steps
    (NOP, INY or DEY) and the verge table are the side's, as DrawSegmentEdge
    and DrawVergeEdge set them."""
    m = g.m
    m[S.II] = g.a
    y = _y_step(g, step_in, g.y)
    g.cmp(y, m[S.RR])
    if g.z:                                 # reached the segment's pitch angle
        g.y = y
        return StopDrawingEdge(g)           # (a branch: it returns from our caller)
    g.a = g.nz(m[S.UU])
    m[(table + y) & 0xFFFF] = g.a
    pa = ((m[first] | (m[first + 1] << 8)) + y) & 0xFFFF
    pb = ((m[second] | (m[(second + 1) & 0xFF] << 8)) + y) & 0xFFFF
    a = g.nz(m[pa])
    draw = True
    if not g.z:                             # verl6: something is already there
        g.cmp(y, 44)
        if not g.c:
            g.a, g.y = a, y
            CheckDashData(g)
            draw = g.c
        if draw:
            g.cmp(a, 0x55)
            if g.z:
                a = g.nz(0)
            a = g.nz(g.nz(a & m[S.pixelsToLeft + g.x]) | m[S.vergeEdgeRight + g.x])
            if g.z:
                a = g.nz(0x55)
    else:
        a = g.nz(m[S.objectPalette + g.x])
    if draw:                                # verl3
        m[pa] = a
        m[pb] = g.nz(m[S.JJ])
    g.a = g.nz(m[S.II])                     # verl4
    g.y = _y_step(g, step_out, y)
    g.c = 0


@routine()
def DrawVergeByteLeft(g):
    """Draw a verge edge byte (pixel X) on track line Y in the dash data
    block at (S R), and the fill byte JJ to its right at (Q P); note the
    block number UU in this verge's table. Stops drawing the edge (returning
    from our caller) when Y reaches RR. A is preserved, C is cleared."""
    cv = g.cv
    _draw_verge_byte(g, R, P, cv.verge_left_step_in, cv.verge_left_table, cv.verge_left_step_out)


@routine()
def DrawVergeByteRight(g):
    """As DrawVergeByteLeft, for the blocks at (Q P) and (NN MM)."""
    cv = g.cv
    _draw_verge_byte(g, P, S.MM, cv.verge_right_step_in, cv.verge_right_table,
                     cv.verge_right_step_out)


# The edge-drawing routines below are unrolled sequences that the 6502 enters
# part-way through: each one writes a branch offset (from a jump table) into
# its first BCC. Here each sequence is a list of steps named by the original's
# labels; the entry step is found from the branch target actually written.
#   ("ldx", n)              LDX #n
#   ("call", fn)            JSR fn (which may return past us: see g.up)
#   ("adc", add, sub, lbl)  ADC add : BCC lbl : SBC sub
#   ("inc"/"dec", addr)     INC addr / DEC addr
#   ("next", step, limit, clc, lbl)
#                           move (S R), (Q P), (NN MM) and UU on a page (step
#                           +1 or -1), then LDX S : CPX #limit : (CLC) : BNE lbl

def _edge_entry(bcc, off):
    """The label that the BCC at address bcc jumps to, with offset off."""
    return (bcc + 2 + off - (256 if off & 0x80 else 0)) & 0xFFFF


def _run_edge(g, steps, entry):
    """Run an unrolled edge sequence from the step at address entry.
    Returns False if a verge byte routine stopped the edge (so we have
    returned from our caller)."""
    m = g.m
    index = {}
    for i, step in enumerate(steps):
        if isinstance(step, str):
            index[step] = i
    addrs = {getattr(S, name): i for name, i in index.items()}
    if entry not in addrs:
        raise RuntimeError(f"edge drawing entered at &{entry:04X}, not a known label")
    i = addrs[entry]
    while True:
        step = steps[i]
        i += 1
        if isinstance(step, str):
            continue                        # a label
        kind = step[0]
        if kind == "ldx":
            g.x = g.nz(step[1])
        elif kind == "call":
            g.jsr(step[1])
            if g.up:                        # it returned past us
                g.up -= 1
                return False
        elif kind == "adc":
            g.a = g.adc(g.a, m[step[1]])
            if not g.c:
                i = index[step[3]]
                continue
            g.a = g.sbc(g.a, m[step[2]])
        elif kind == "inc":
            m[step[1]] = g.inc(m[step[1]])
        elif kind == "dec":
            m[step[1]] = g.dec(m[step[1]])
        elif kind == "next":
            change = g.inc if step[1] > 0 else g.dec
            for zp in (S.S, Q, S.NN, S.UU):
                m[zp] = change(m[zp])
            g.x = g.nz(m[S.S])
            g.cmp(g.x, step[2])
            if step[3]:
                g.c = 0
            if not g.z:
                i = index[step[4]]
                continue
            return True


def _steep(name, routine_a, routine_b, xs, step_uu, step_page, limit, clc):
    steps = []
    for k, x in enumerate(xs):
        label = f"{name}{k + 2}"
        fn = routine_a if k < 4 else routine_b
        steps += [label, ("ldx", x), ("call", fn), ("adc", S.SS, S.TT, label)]
        if k == 3:
            steps.append((step_uu, S.UU))
    steps.append(("next", step_page, limit, clc, f"{name}2"))
    return steps


def _draw_start(g, table, delta):
    """The start of each edge routine: the entry branch offset from the jump
    table for pixel X (returned), and A = -delta with C clear."""
    m = g.m
    g.a = off = g.nz(m[table + g.x])
    g.c = 0
    g.a = g.adc(g.nz(m[delta] ^ 0xFF), 1)
    g.c = 0
    return off


@routine()
def DrawSteepToRight(g):
    """Draw a steep verge edge from left to right, from pixel X on track
    line Y, across the dash data blocks at (S R), (Q P) and (NN MM)."""
    g.cv.steep_right_entry = off = _draw_start(g, S.jumpSteepRight, S.TT)
    steps = _steep("stlr", DrawVergeByteLeft, DrawVergeByteRight, (0, 1, 2, 3, 0, 1, 2, 3),
                   "inc", +1, ((S.dashData39 >> 8) + 1) & 0xFF, False)
    _run_edge(g, steps, _edge_entry(S.stlr1, off))


@routine()
def DrawSteepToLeft(g):
    """Draw a steep verge edge from right to left, from pixel X on track
    line Y; then finish by updating the background colour (strl10)."""
    g.cv.steep_left_entry = off = _draw_start(g, S.jumpSteepLeft, S.TT)
    steps = _steep("strl", DrawVergeByteRight, DrawVergeByteLeft, (3, 2, 1, 0, 3, 2, 1, 0),
                   "dec", -1, ((S.dashData0 >> 8) - 1) & 0xFF, True)
    if _run_edge(g, steps, _edge_entry(S.strl1, off)):
        _strl10(g)


def _strl10(g):
    """DrawSteepToLeft's strl10: run the instruction that DrawVergeByteLeft
    does on entry (copied into strl11), then fall into UpdateBackground."""
    cv = g.cv
    g.a = cv.steep_left_step = g.nz(cv.verge_left_step_in)
    g.y = _y_step(g, cv.steep_left_step, g.y)
    UpdateBackground(g)


@routine()
def DrawShallowToRight(g):
    """Draw a shallow verge edge from left to right, from pixel X on track
    line Y, filling with green where no edge byte is drawn."""
    m = g.m
    g.a = g.cv.shallow_right_entry = off = g.nz(m[S.jumpShallowRight + g.x])
    g.x = g.nz(128)
    g.c = 0
    g.a = g.adc(g.nz(m[S.SS] ^ 0xFF), 1)
    g.c = 0
    steps = ["shlr2", ("ldx", 128),
             "shlr3", ("adc", S.TT, S.SS, "shlr5"),
             "shlr4", ("ldx", 0), ("call", DrawVergeByteLeft),
             "shlr5", ("adc", S.TT, S.SS, "shlr7"),
             "shlr6", ("ldx", 1), ("call", DrawVergeByteLeft),
             "shlr7", ("adc", S.TT, S.SS, "shlr9"),
             "shlr8", ("ldx", 2), ("call", DrawVergeByteLeft),
             "shlr9", ("adc", S.TT, S.SS, "shlr11"),
             "shlr10", ("ldx", 3), ("call", DrawVergeByteLeft),
             "shlr11", ("call", DrawGrassLeft), ("inc", S.UU),
             "shlr12", ("adc", S.TT, S.SS, "shlr14"),
             "shlr13", ("ldx", 0), ("call", DrawVergeByteRight),
             "shlr14", ("adc", S.TT, S.SS, "shlr16"),
             "shlr15", ("ldx", 1), ("call", DrawVergeByteRight),
             "shlr16", ("adc", S.TT, S.SS, "shlr18"),
             "shlr17", ("ldx", 2), ("call", DrawVergeByteRight),
             "shlr18", ("adc", S.TT, S.SS, "shlr20"),
             "shlr19", ("ldx", 3), ("call", DrawVergeByteRight),
             "shlr20", ("call", DrawGrassRight),
             ("next", +1, ((S.dashData39 >> 8) + 1) & 0xFF, False, "shlr2")]
    _run_edge(g, steps, _edge_entry(S.shlr1, off))


@routine()
def DrawShallowToLeft(g):
    """Draw a shallow verge edge from right to left, from pixel X on track
    line Y, filling with green where no edge byte is drawn; then finish by
    updating the background colour (DrawSteepToLeft's strl10)."""
    m = g.m
    g.a = g.cv.shallow_left_entry = off = g.nz(m[S.jumpShallowLeft + g.x])
    g.x = g.nz(128)
    g.c = 0
    g.a = g.adc(g.nz(m[S.SS] ^ 0xFF), 1)
    g.c = 0
    steps = ["shrl2", ("ldx", 128),
             "shrl3", ("adc", S.TT, S.SS, "shrl5"),
             "shrl4", ("ldx", 3), ("call", DrawVergeByteRight),
             "shrl5", ("adc", S.TT, S.SS, "shrl7"),
             "shrl6", ("ldx", 2), ("call", DrawVergeByteRight),
             "shrl7", ("adc", S.TT, S.SS, "shrl9"),
             "shrl8", ("ldx", 1), ("call", DrawVergeByteRight),
             "shrl9", ("adc", S.TT, S.SS, "shrl11"),
             "shrl10", ("ldx", 0), ("call", DrawVergeByteRight),
             "shrl11", ("call", DrawGrassRight), ("dec", S.UU),
             "shrl12", ("adc", S.TT, S.SS, "shrl14"),
             "shrl13", ("ldx", 3), ("call", DrawVergeByteLeft),
             "shrl14", ("adc", S.TT, S.SS, "shrl16"),
             "shrl15", ("ldx", 2), ("call", DrawVergeByteLeft),
             "shrl16", ("adc", S.TT, S.SS, "shrl18"),
             "shrl17", ("ldx", 1), ("call", DrawVergeByteLeft),
             "shrl18", ("adc", S.TT, S.SS, "shrl20"),
             "shrl19", ("ldx", 0), ("call", DrawVergeByteLeft),
             "shrl20", ("call", DrawGrassLeft),
             ("next", -1, ((S.dashData0 >> 8) - 1) & 0xFF, True, "shrl2")]
    if _run_edge(g, steps, _edge_entry(S.shrl1, off)):
        _strl10(g)                          # (JMP strl10)


@routine()
def DrawSegmentEdge(g):
    """Draw the verge edge from the previous segment's point (M, N) to this
    segment's point (yaw X, pitch Y in the verge buffer) into the screen
    buffer, setting up the edge routines (their entry/exit steps, colours
    and background) first. A is the index into vergePixelMask. Does nothing
    if C is set on entry."""
    scene.verge_point(g, g.x, g.y, g.a, not g.c)
    m = g.m
    entry_flags = g.php()
    m[S.pixelMaskIndex] = g.a
    g.a = g.nz(0)
    m[S.vergeOnScreenEdge] = 0
    x, y = g.x, g.y
    # Part 1: is the edge on screen, and its screen coordinates (W, RR)
    g.c = 1
    a = g.sbc(m[S.yVergeRight + y], 1)
    g.cmp(a, 78)
    if not g.c:
        a = g.nz(m[S.xVergeRightHi + x])
        if g.n:
            a = g.nz(a ^ 0xFF)
        g.cmp(a, 20)
    m[S.GG] = g.ror(m[S.GG])                # bit 7 = off screen; bit 6 = the last one
    m[S.W] = g.nz(m[S.xVergeRightHi + x])
    a = g.asl(g.nz(m[S.xVergeRightLo + x]))
    m[S.W] = g.rol(m[S.W])
    a = g.asl(a)
    m[S.W] = g.rol(m[S.W])
    g.c = 0
    m[S.W] = g.adc(g.nz(m[S.W]), 128)
    a = m[S.RR] = g.nz(m[S.yVergeRight + y])
    m[S.thisYawIndex] = x
    m[S.thisPitchIndex] = y
    g.plp(entry_flags)
    step = "dver28" if g.c else "dver3"
    if step == "dver3":
        g.bit(a, m[S.GG])
        if g.v:                             # the previous edge was off screen
            if g.n:
                step = "dver28"
            else:                           # draw from this point to the last
                x = g.nz(m[S.M])
                y = g.nz(m[S.N])
                m[S.M] = g.nz(m[S.W])
                m[S.N] = g.nz(m[S.RR])
                m[S.W] = x
                m[S.RR] = y
                m[S.vergeOnScreenEdge] = g.dec(m[S.vergeOnScreenEdge])
    if step == "dver3":
        # Part 2: the pitch delta TT and yaw delta SS, and the direction VV
        g.c = 1
        a = m[S.WW] = g.sbc(m[S.RR], m[S.N])
        if g.n:
            g.c = 1
            a = g.sbc(0, m[S.WW])
        m[S.TT] = a
        a = g.nz(m[S.GG] & 0xC0)
        if not g.z:                         # partly off screen: from the yaw angles
            y = g.nz(m[S.thisYawIndex])
            x = g.nz(m[S.prevYawIndex])
            g.c = 1
            m[T] = g.sbc(m[S.xVergeRightLo + y], m[S.xVergeRightLo + x])
            g.a = m[S.VV] = g.sbc(m[S.xVergeRightHi + y], m[S.xVergeRightHi + x])
            Absolute16Bit(g)
            a = g.a
            g.cmp(a, 64)
            sub = "dver5"
            if not g.c:
                m[T] = g.asl(m[T])
                a = g.rol(a)
                g.cmp(a, 64)
                sub = "dver6"
                if not g.c:
                    m[T] = g.asl(m[T])
                    a = g.rol(a)
                    sub = "dver5" if g.n else "dver7"
            if sub == "dver5":
                m[S.TT] = g.lsr(m[S.TT])
                sub = "dver6"
            if sub == "dver6":
                m[S.TT] = g.lsr(m[S.TT])
            m[S.SS] = a
            m[S.VV] = g.nz(m[S.VV] ^ m[S.vergeOnScreenEdge])
            a = g.nz(m[S.SS])
        else:                               # dver9: from the screen coordinates
            g.c = 1
            a = g.sbc(m[S.M], m[S.W])
            m[S.VV] = g.ror(m[S.VV])        # bit 7 = the direction
            if not g.n:
                a = g.nz(a ^ 0xFF)
                g.c = 0
                a = g.adc(a, 1)
        m[S.SS] = a                         # dver10
        if g.z:
            if g.nz(a | m[S.TT]) == 0:
                step = "dver28"
    if step == "dver3":
        # Part 3: background update, and the edge routines' step instructions
        a = g.nz(m[S.GG] & 0xC0)
        if not g.z:
            a = g.nz(m[S.VV] & 0x80)
        m[S.updateBackground] = a
        a = g.nz(m[S.WW])
        if g.z:
            a = m[S.WW] = g.nz(m[S.vergeOnScreenEdge] ^ 0xFF)
        a = g.nz(0x88) if g.n else g.nz(0xC8)  # DEY going down, INY going up
        cv = g.cv
        cv.verge_left_step_out = cv.verge_right_step_out = a
        a = g.nz(0xEA)                      # NOP
        cv.verge_left_step_in = cv.verge_right_step_in = a
        y = g.nz(m[S.pixelMaskIndex])
        x = g.nz(0)
        while True:
            a = m[S.objectPalette + x] = g.nz(m[S.vergePixelMask + y])
            m[S.vergeEdgeRight + x] = g.nz(a & m[S.pixelsEdgeRight + x])
            y = g.inc(y)
            x = g.inc(x)
            g.cmp(x, 4)
            if g.z:
                break
        # Part 4: background colours for each side, the fill byte, and RR
        a = g.asl(g.asl(g.asl(g.nz(m[S.vergeType]))))
        m[T] = a
        a = g.lsr(g.lsr(g.lsr(g.nz(m[S.objectPalette]))))
        a = g.nz(g.nz(g.nz(a & 3) | m[T]) | 0x40)
        m[S.backgroundRight] = a
        a = g.nz(m[S.objectPalette])
        if g.z:
            a = m[S.objectPalette] = g.nz(0x55)
        m[S.JJ] = a
        a = g.nz(g.lsr(g.nz(m[S.objectPalette + 3])) & 1)
        g.bit(a, m[S.objectPalette + 3])
        if g.n:
            a = g.nz(a | 2)
        a = m[S.backgroundLeft] = g.nz(g.nz(a | 0x80) | m[T])
        g.c = 0
        a = g.adc(g.nz(m[S.thisPitchIndex]), 1)
        g.cmp(a, m[S.vergeBufferEnd])
        last = g.z
        if not last:
            a = g.nz(m[S.RR])
            g.cmp(a, 80)
            last = g.c
        if last:                            # dver19: draw to the edge of the view
            a = g.nz(0)
            g.bit(a, m[S.WW])
            if not g.n:
                a = g.nz(79)
        m[S.RR] = a
        # Part 5: the dash data blocks to draw in
        g.c = 1
        a = m[U] = g.sbc(m[S.M], 48)
        a = m[S.UU] = g.lsr(g.lsr(a))
        g.cmp(a, 40)
        if g.c:
            step = "dver28"
    if step == "dver3":
        a = g.lsr(a)
        g.c = 0
        a = m[Q] = m[S.S] = g.adc(a, S.dashData >> 8)
        g.c = 0
        m[S.NN] = g.adc(a, 1)
        x = g.nz(g.nz(m[U]) & 7)
        y = g.nz(m[S.N])
        # Part 6: choose shallow or steep, set up grass filling, and draw
        g.cmp(g.nz(m[S.SS]), m[S.TT])
        g.x, g.y = x, y
        if g.c:                             # shallow
            fill = False
            g.cmp(g.nz(m[S.objectPalette]), 0xFF)
            if g.z:
                fill = True
            else:
                g.cmp(g.nz(g.nz(m[S.backgroundLeft]) & 3), 3)
                fill = g.z
            if not fill:
                g.a = g.nz(0x60)            # RTS: switch the grass routines off
                g.cv.grass_left_op = g.cv.grass_right_op = 0x60
            else:
                g.a = g.nz(0xE0)            # CPX: switch them on
                g.cv.grass_left_op = g.cv.grass_right_op = 0xE0
                a = g.nz(m[S.vergeType])
                g.cmp(a, 2)
                a = g.nz(g.ror(a) ^ m[S.VV])
                if g.n:
                    # step Y on entry instead of on exit
                    cv = g.cv
                    a = g.nz(cv.verge_left_step_out)
                    cv.verge_left_step_in = cv.verge_right_step_in = a
                    a = g.nz(0xEA)
                    cv.verge_left_step_out = cv.verge_right_step_out = a
                    g.a = g.nz(m[S.WW])
                    g.y = g.dec(g.y) if not g.n else g.inc(g.y)
            g.a = g.nz(m[S.VV])
            g.jsr(DrawShallowToLeft if g.n else DrawShallowToRight)
        else:                               # steep
            g.a = g.nz(m[S.VV])
            g.jsr(DrawSteepToLeft if g.n else DrawSteepToRight)
    # Part 7: remember this point as the start of the next edge
    g.a = g.nz(m[S.vergeOnScreenEdge])
    if not g.n:
        m[S.M] = g.nz(m[S.W])
        g.a = m[S.N] = g.nz(m[S.RR])
    g.x = g.nz(m[S.thisYawIndex])
    g.y = g.nz(m[S.thisPitchIndex])


@routine()
def DrawVergeEdge(g):
    """Draw one verge edge (type Y: 0 leftVergeStart, 1 leftTrackStart,
    2 rightVergeStart, 3 rightGrassStart) into the screen buffer, from
    verge buffer entry A to vergeBufferEnd, choosing each segment's colour
    from the verge marks and the depth of field."""
    scene.verge_edge(g, g.y)
    m = g.m
    m[S.vergeType] = g.y
    a = m[S.prevPitchIndex] = g.a
    g.cmp(a, m[S.vergeBufferEnd])
    if g.c:
        return
    g.c = 0
    m[S.prevYawIndex] = g.adc(a, m[S.vergeEdgeInOut + g.y])
    # which verge table the verge byte routines write to
    hi = g.nz(m[S.vergeTableHi + g.y])
    a = g.nz(m[S.vergeTableLo + g.y])
    g.cv.verge_left_table = g.cv.verge_right_table = a | (hi << 8)
    g.a = a
    g.x = g.nz(m[S.prevYawIndex])
    g.y = g.nz(m[S.prevPitchIndex])
    g.c = 1                                 # first point: set up, do not draw
    g.jsr(DrawSegmentEdge)
    while True:                             # vedg1
        g.x = g.inc(g.x)
        g.y = g.inc(g.y)
        g.cmp(g.y, m[S.vergeBufferEnd])
        if g.c:
            return
        g.a = g.nz(m[S.vergeDataRight + g.y])
        if g.n:                             # hidden behind a hill
            continue
        g.a = g.nz(m[S.prevPitchIndex])
        g.cmp(g.a, m[S.vergeDepthOfField])
        if not g.c:
            step = "vedg2"
        elif not g.z:
            step = "vedg3"
        else:                               # right at the depth of field
            g.a = g.nz(m[S.vergeDataRight - 1 + g.y] & 3)
            if not g.z:
                step = "vedg4"
            else:
                m[S.vergeDepthOfField] = g.y
                g.c = 1
                g.a = g.nz(m[S.vergeType])
                step = "vedg5" if g.z else "vedg2"
        if step == "vedg2":
            g.a = g.nz(m[S.pixelMaskNoVerge])
            g.c = 0
            step = "vedg5"
        elif step == "vedg3":
            g.a = g.nz(m[S.vergeDataRight - 1 + g.y] & 3)
            if not g.z:
                step = "vedg4"
            else:
                g.a = g.nz(m[S.vergeType])
                g.cmp(g.a, 1)
                if g.z:
                    step = "vedg5"
                else:
                    g.cmp(g.a, 2)
                    if g.z:
                        step = "vedg5"
                    else:
                        g.a = g.nz(0)
                        step = "vedg4"
        if step == "vedg4":
            g.a = g.asl(g.asl(g.a))
            g.c = 0
            g.a = g.adc(g.a, m[S.pixelMaskVerge])
        g.jsr(DrawSegmentEdge)              # vedg5
        m[S.prevPitchIndex] = g.y
        m[S.prevYawIndex] = g.x


# DrawTrackBytes is 40 copies of the DRAW_BYTE macro, one per pixel byte
# across the track view, in three runs at fixed addresses. Each copy is
#   LDY dashData+&80*I,X : BEQ +10 : LDA #0 : STA dashData+&80*I,X
#   LDA zeroIfYIs55,Y : LDY #LO(8*I) : STA (P),Y   (STA (R),Y from I = 32)
# and DrawTrackView turns one copy's STA into an RTS (opcode &60) to stop
# the line part-way across. After copy 39 comes byte3 (CPX #44 : BEQ RTS :
# DEX, also sometimes turned into an RTS), then DrawTrackLine, which moves
# to the next pixel row and comes back round to copy 0.

_draw_byte_addr = draw_byte_addr


def _draw_track_bytes(g, i, at=0):
    """Run the DRAW_BYTE copies from copy i (entering at offset at: 0 for
    its LDY, 5 for its LDA #0 with the pixel byte's index already in Y),
    then byte3 and DrawTrackLine round again, until an RTS. A is the pixel
    byte carried along."""
    m, cv = g.m, g.cv
    while True:
        while i < 40:
            addr = _draw_byte_addr(i)
            dash = (S.dashData + 0x80 * i + g.x) & 0xFFFF
            if at == 0:
                g.y = g.nz(m[dash])
            if at == 5 or g.y:              # (BEQ skips these when Y = 0)
                g.nz(0)
                m[dash] = 0
                g.a = g.nz(m[S.zeroIfYIs55 + g.y])
            at = 0
            g.y = g.nz((8 * i) & 0xFF)
            op = cv.draw_byte_op[i]
            if op == 0x60:                  # turned into RTS
                return
            if op != 0x91:
                raise RuntimeError(f"DRAW_BYTE {i}: &{op:02X} at &{addr + 15:04X}")
            zp = R if i >= 32 else P
            base = m[zp] | (m[zp + 1] << 8)
            g.scr[(base + g.y) & 0xFFFF] = g.a
            i += 1
        op = cv.track_bytes_end_op          # byte3
        if op == 0x60:
            return
        if op != 0xE0:
            raise RuntimeError(f"byte3: &{op:02X}")
        g.cmp(g.x, 44)
        if g.z:
            return                          # byte4: RTS
        g.x = g.dec(g.x)
        _draw_track_line_start(g)
        i = 0


def _jsr_draw_bytes(g, jsr, low):
    """Run the JSR at address jsr, whose target DrawTrackView has pointed
    (low byte `low`) into one of the DRAW_BYTE copies."""
    if g.code(jsr) != 0x20:
        raise RuntimeError(f"expected JSR at &{jsr:04X}, found &{g.code(jsr):02X}")
    target = low | (g.code(jsr + 2) << 8)
    for i in range(40):
        at = target - _draw_byte_addr(i)
        if at in (0, 5):
            return _draw_track_bytes(g, i, at)
    raise RuntimeError(f"JSR at &{jsr:04X} to &{target:04X}, not a DRAW_BYTE entry")


def _sta_at(g, sta, low, value):
    """DrawTrackView's STA abs at address sta, pointed (low byte `low`) at a
    DRAW_BYTE copy's STA (P),Y: set that copy's opcode to value."""
    target = low | (g.code(sta + 2) << 8)
    i = DRAW_BYTE_INDEX.get(target)
    if i is None:
        raise RuntimeError(f"STA at &{sta:04X} to &{target:04X}, not a DRAW_BYTE opcode")
    g.cv.draw_byte_op[i] = value


def _draw_track_line_start(g):
    """DrawTrackLine and prow2: move (Q P) and (S R) down a pixel row and
    set A to the background colour byte for dash data entry X."""
    m = g.m
    y = g.inc(m[P])
    g.a = g.nz(y)
    g.a = g.nz(g.a & 7)
    if not g.z:
        m[P] = m[R] = y
    else:                                   # prow1: next character row
        g.a = g.nz(y)
        g.c = 0
        g.a = m[P] = m[R] = g.adc(g.a, 0x38)
        g.a = m[Q] = g.adc(g.nz(m[Q]), 1)
        g.a = m[S.S] = g.adc(g.a, 1)
    g.a = g.nz(m[backgroundColour + g.x])   # prow2
    g.y = g.nz(g.a & 3)
    g.a = g.nz(m[S.colourPalette + g.y])


@routine()
def DrawTrackLine(g):
    """Draw the next pixel row of the track view: move (Q P) down a row and
    draw the bytes from dash data entry X across, carrying on down the rows
    until X reaches 44 or a byte has been turned into an RTS."""
    _draw_track_line_start(g)
    DrawTrackBytes(g)                       # (prow2 falls into it)


@routine()
def DrawTrackBytes(g):
    """Draw pixel bytes 0 to 39 of a track line from dash data entry X,
    starting with pixel byte A, carrying on down the rows as DrawTrackLine
    does."""
    _draw_track_bytes(g, 0)


@routine()
def DrawTrack(g):
    """Draw the track into the screen buffer: map the left and right verges
    to track lines, draw their four edges, and fill in the background to
    each side."""
    scene.new_pass(g)
    m = g.m
    m[P] = g.nz(0x80)
    g.c = 0
    g.a = g.adc(g.nz(m[S.horizonListIndex]), 40)
    g.x = g.nz(g.a)
    g.cmp(g.a, 49)
    if not g.c:
        g.a = g.nz(49)
    m[S.vergeDepthOfField] = g.a            # dtra1
    g.a = g.nz(S.leftSegment & 0xFF)
    m[R] = m[S.MM] = g.a
    g.y = g.nz(m[S.segmentListPointer])
    g.jsr(MapSegmentsToLines)
    g.y = g.nz(0)
    m[S.pixelMaskVerge] = g.y
    g.a = g.nz(m[S.vergeDepthOfField])
    g.jsr(DrawVergeEdge)                    # left edge of the left verge
    m[S.pixelMaskVerge] = g.a = g.nz(8)
    g.y = g.nz(0)
    m[S.pixelMaskNoVerge] = g.y
    g.y = g.inc(g.y)
    g.c = 0
    g.a = g.adc(g.nz(m[S.horizonListIndex]), 40)
    g.jsr(DrawVergeEdge)                    # right edge of the left verge
    g.a = g.nz(m[S.vergeDepthOfField])
    g.x = g.nz(0b00000100)
    g.jsr(SetVergeBackground)
    m[S.vergeTopLeft] = g.y
    g.a = g.nz(m[S.horizonListIndex])
    g.x = g.nz(g.a)
    g.cmp(g.a, 9)
    if not g.c:
        g.a = g.nz(9)
    m[S.vergeDepthOfField] = g.a            # dtra2
    g.x = g.nz(m[S.horizonListIndex])
    g.a = g.nz(S.rightSegment & 0xFF)
    g.y = g.nz(m[S.segmentListRight])
    g.jsr(MapSegmentsToLines)
    m[S.pixelMaskNoVerge] = g.a = g.nz(28)
    m[S.pixelMaskVerge] = g.a = g.nz(16)
    g.y = g.nz(2)
    g.a = g.nz(m[S.horizonListIndex])
    g.jsr(DrawVergeEdge)                    # left edge of the right verge
    m[S.pixelMaskVerge] = g.a = g.nz(28)
    g.y = g.nz(3)
    g.a = g.nz(m[S.vergeDepthOfField])
    g.jsr(DrawVergeEdge)                    # right edge of the right verge
    g.a = g.nz(m[S.vergeDepthOfField])
    g.x = g.nz(0b00010100)
    g.jsr(SetVergeBackground)
    m[S.vergeTopRight] = g.y


@routine()
def DrawTrackView(g):
    """Copy the track view from the dash data blocks to the screen: the top
    lines across the whole width, then the lines that fit around the
    dashboard, then those that fit around the dashboard and the tyres. It
    stops each line early by turning one DRAW_BYTE copy's STA into an RTS,
    and puts the code back as it was at the end."""
    scene.show(g)
    m, cv = g.m, g.cv
    g.a = g.nz(0)
    m[P] = m[R] = g.a
    g.x = g.nz(0x67)
    m[Q] = g.x
    g.x = g.inc(g.x)
    m[S.S] = g.x
    g.x = g.nz(79)
    g.jsr(DrawTrackLine)                    # lines 79 to 44, full width
    g.a = g.nz(0x60)                        # view1: byte3 becomes an RTS
    cv.track_bytes_end_op = g.a
    while True:                             # view2: around the dashboard
        g.x = g.dec(g.x)
        g.y = g.nz(m[S.staDrawByte + g.x])
        g.cmp(g.y, cv.view3)
        if not g.z:
            g.a = g.nz(0x91)                # put back the last STA (P),Y
            _sta_at(g, S.view3, cv.view3, g.a)
            cv.view4 = g.y
            cv.view3 = g.y
            g.a = g.nz(0x60)                # and stop this line with an RTS
            _sta_at(g, S.view4, cv.view4, g.a)
            g.y = g.nz(m[S.ldaDrawByte + g.x])
            cv.view6 = g.y
        g.jsr(DrawTrackLine)                # view5: the left part
        g.a = g.nz(g.a & m[S.leftDashMask + g.x])
        g.a = g.nz(g.a | m[S.leftDashPixels + g.x])
        g.scr[((m[P] | (m[Q] << 8)) + g.y) & 0xFFFF] = g.a
        g.a = g.nz(m[S.dashRightEdge + g.x])
        g.a = g.nz(g.a & m[S.rightDashMask + g.x])
        g.a = g.nz(g.a | m[S.rightDashPixels + g.x])
        g.y = g.nz(g.a)
        _jsr_draw_bytes(g, S.view6, cv.view6)         # the right part
        g.cmp(g.x, 28)
        if g.z:
            break
    while True:                             # view7: around the tyres too
        g.x = g.dec(g.x)
        g.y = g.nz(m[S.staDrawByte + g.x])
        g.cmp(g.y, cv.view8)
        if not g.z:
            g.a = g.nz(0x91)
            _sta_at(g, S.view8, cv.view8, g.a)
            cv.view9 = g.y
            cv.view8 = g.y
            g.a = g.nz(0x60)
            _sta_at(g, S.view9, cv.view9, g.a)
        g.y = g.inc(m[P])                   # view10: next pixel row down
        g.a = g.nz(g.y)
        g.a = g.nz(g.a & 7)
        row_above = g.z
        if row_above:                       # into the next character row
            g.a = g.nz(g.y)
            g.c = 0
            g.a = m[P] = m[R] = g.adc(g.a, 0x38)
            g.a = m[Q] = g.adc(g.nz(m[Q]), 1)
            g.a = m[S.S] = g.adc(g.a, 1)
        if not row_above or g.c:            # view11 (BCC view12 skips it)
            m[P] = m[R] = g.y
        g.c = 1                             # view12: the left tyre's edge
        g.a = g.sbc(g.nz((S.byte3 + 3) & 0xFF), m[S.staDrawByteTyre + g.x])
        cv.view13 = g.a
        g.y = g.nz(m[S.tyreEdgeIndex + g.x])
        g.a = g.nz(m[S.tyreRightEdge + g.x])
        g.a = g.nz(g.a & m[S.leftTyreMask + g.y])
        g.a = g.nz(g.a | m[S.leftTyrePixels + g.y])
        g.y = g.nz(g.a)
        _jsr_draw_bytes(g, S.view13, cv.view13)        # the middle part
        g.a = g.nz(g.a & m[S.leftDashMask + g.x])
        g.a = g.nz(g.a | m[S.leftDashPixels + g.x])
        g.scr[((m[P] | (m[Q] << 8)) + g.y) & 0xFFFF] = g.a
        g.y = g.nz(m[S.staDrawByteTyre + g.x])
        g.cmp(g.y, cv.view14)
        if not g.z:
            g.a = g.nz(0x91)
            _sta_at(g, S.view14, cv.view14, g.a)
            cv.view15 = g.y
            cv.view14 = g.y
            g.a = g.nz(0x60)
            _sta_at(g, S.view15, cv.view15, g.a)
        g.y = g.nz(m[S.ldaDrawByte + g.x])  # view16
        cv.view17 = g.y
        g.a = g.nz(m[S.dashRightEdge + g.x])
        g.a = g.nz(g.a & m[S.rightDashMask + g.x])
        g.a = g.nz(g.a | m[S.rightDashPixels + g.x])
        g.y = g.nz(g.a)
        _jsr_draw_bytes(g, S.view17, cv.view17)        # the right part
        m[U] = g.y
        g.y = g.nz(m[S.tyreEdgeIndex + g.x])
        g.a = g.nz(g.a & m[S.rightTyreMask + g.y])
        g.a = g.nz(g.a | m[S.rightTyrePixels + g.y])
        g.y = g.nz(m[U])
        g.scr[((m[R] | (m[S.S] << 8)) + g.y) & 0xFFFF] = g.a
        g.cmp(g.x, 3)
        if g.z:
            break
    # view19: put back the three STAs and byte3
    g.a = g.nz(cv.view3)
    cv.view20 = g.a
    g.a = g.nz(cv.view8)
    cv.view21 = g.a
    g.a = g.nz(cv.view14)
    cv.view22 = g.a
    g.a = g.nz(0x91)
    _sta_at(g, S.view20, cv.view20, g.a)
    _sta_at(g, S.view21, cv.view21, g.a)
    _sta_at(g, S.view22, cv.view22, g.a)
    g.a = g.nz(0xE0)
    cv.track_bytes_end_op = g.a
