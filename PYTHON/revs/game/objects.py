"""Category: Drawing objects (cars, signs and corner markers)."""

from ..harness import routine
from .. import scene, symbols as S
from .drawing import FillAfterObject, FillInsideObject, ScaleObject
from .drivers import GetPositionBehind
from .screen_buffer import GetColour
from ..symbols import I, J, L, P, Q, T, W


def _half_edge(g, value):
    """A = value / 2 rounded towards zero for a signed scaffold measurement
    (SEC : ROR A : ADC #0 if negative, LSR A if not), plus xPixelCoord."""
    m = g.m
    g.a = g.nz(value)
    if g.n:
        g.c = 1
        g.a = g.ror(g.a)
        g.a = g.adc(g.a, 0)
    else:
        g.a = g.lsr(g.a)
    g.c = 0
    return g.adc(g.a, m[S.xPixelCoord])


def _draw29(g):
    """draw29: fill the inside of the object part from the previous edge's
    block to this one."""
    m = g.m
    g.a = g.nz(m[S.prevBlockNumber])
    g.cmp(g.a, 40)
    if g.c:
        g.a = m[S.prevBlockNumber] = g.nz(0xFF)
    _draw30(g)


def _draw30(g):
    m = g.m
    g.a = g.nz(m[S.blockNumber])
    g.c = 0
    g.a = g.sbc(g.a, m[S.prevBlockNumber])
    if g.z or g.n:
        return                              # draw31
    g.x = g.nz(g.a)
    g.jsr(FillInsideObject)


def _ptr(g):
    return g.m[P] | (g.m[Q] << 8)


@routine()
def DrawObjectEdge(g):
    """Draw one edge of an object part into the screen buffer (Y: 0 an extra
    edge, 1 the left edge, 2 the right edge), with the fill colour from A,
    and fill the object between this edge and the last one."""
    m = g.m
    m[J] = g.y
    g.x = g.nz(m[S.rightOfEdge])
    m[S.leftOfEdge] = g.x
    g.x = g.nz(g.a & 3)
    g.a = m[S.rightOfEdge] = g.nz(m[S.objectPalette + g.x])
    g.a = m[S.prevBlockNumber] = g.nz(m[S.blockNumber])
    g.a = g.lsr(g.lsr(g.nz(m[S.colourData] & 0b00001100)))
    g.x = g.nz(g.a)
    g.a = m[S.edgePixel] = g.nz(m[S.objectPalette + g.x])
    g.a = g.nz(0)
    m[P] = 0
    g.cmp(g.y, 1)
    work_out_next = True
    if g.z:                                 # left edge: its own coordinate
        g.a = m[S.thisEdge] = _half_edge(g, m[S.thisEdge])
        g.a = m[S.blockNumber] = g.lsr(g.lsr(g.a))
    else:                                   # draw3: from the last call
        g.a = m[S.blockNumber] = g.nz(m[S.nextBlockNumber])
        g.a = m[S.thisEdge] = g.nz(m[S.nextEdgeCoord])
        g.cmp(g.y, 0)
        work_out_next = g.z
    if work_out_next:                       # draw4
        g.a = m[S.nextEdgeCoord] = _half_edge(g, m[S.nextEdge])
        g.a = m[S.nextBlockNumber] = g.lsr(g.lsr(g.a))
    # Part 2 (draw7): the dash data block's address
    g.a = g.nz(m[S.blockNumber])
    g.cmp(g.a, 20)
    m[T] = g.rol(m[T])
    g.a = g.lsr(g.a)
    m[P] = g.ror(m[P])
    g.c = 0
    g.a = m[Q] = g.adc(g.a, S.dashData >> 8)
    g.a = g.nz(m[P])
    g.cv.object_fill_block = g.a | (m[Q] << 8)  # the block the draw27 loop reads
    g.x = g.nz(m[S.blockNumber])
    g.cmp(g.x, 40)
    if g.c:
        return _draw32(g)
    g.a = g.nz(m[S.bottomTrackLine])        # draw8
    g.cmp(g.a, m[S.dashDataOffset + g.x])
    if not g.c:
        g.a = g.nz(m[S.dashDataOffset + g.x])
    m[S.blockOffset] = g.a                  # draw9
    g.cmp(g.a, m[S.topTrackLine])
    if g.c:                                 # the edge is hidden
        g.cmp(g.y, 1)
        if g.z:
            return
        return _draw29(g)
    # Part 3 (draw11): the pixel byte for the edge
    g.a = g.nz(m[S.colourData] & 0b00010000)
    if not g.z:
        g.a = g.nz(g.y)
        if not g.z:
            g.a = g.nz(g.nz(g.a ^ m[T]) & 1)
            if not g.z:                     # an outside edge: hide it
                g.a = g.nz(m[S.colourData] & 0b00000011)
                g.x = g.nz(g.a)
                g.a = m[S.edgePixel] = g.nz(m[S.objectPalette + g.x])
    g.a = g.nz(m[S.thisEdge] & 3)           # draw12
    g.x = g.nz(g.a)
    g.a = g.nz(m[S.yLookupLo + 8 + g.x] ^ 0xFF)
    g.a = m[S.edgePixel] = g.nz(g.a & m[S.edgePixel])
    g.cmp(g.y, 1)
    if not g.c:                             # an extra edge
        g.a = g.nz(m[S.pixelsToLeft + g.x] & m[S.leftOfEdge])
        m[T] = g.a
        g.a = g.nz(m[S.rightOfEdge] & m[S.pixelsEdgeRight + g.x])
        g.a = g.nz(g.a | m[T])
        g.a = g.nz(g.a & m[S.yLookupLo + 8 + g.x])
        g.a = m[I] = g.nz(g.a | m[S.edgePixel])
        g.a = g.nz(m[S.prevEdgeInByte])
        if not g.z:
            g.a = m[S.prevEdgeInByte] = g.nz(0)
            g.a = m[L] = g.nz(m[S.edgePixelMask])
            g.a = g.nz(g.nz(g.a ^ 0xFF) & m[I])
            return _draw17(g)
        g.x = g.nz(m[S.blockNumber])        # draw13
        g.cmp(g.x, m[S.nextBlockNumber])
        if g.z:
            g.a = m[S.rightOfEdge] = g.nz(m[I])
            return _draw29(g)
        g.a = g.nz(m[I])                    # draw14
        if g.z:
            g.a = g.nz(0x55)
        g.y = g.nz(m[S.topTrackLine])       # draw15
        return DrawEdge(g)
    if g.z:                                 # draw16: the left edge
        g.a = m[L] = g.nz(m[S.pixelsToLeft + g.x])
        g.a = g.nz(g.a ^ 0xFF)
        g.a = g.nz(g.a & m[S.rightOfEdge])
        g.a = g.nz(g.a & m[S.yLookupLo + 8 + g.x])
        g.a = g.nz(g.a | m[S.edgePixel])
        return _draw17(g)
    g.a = g.nz(m[S.edgePixelMask] | m[S.pixelsToRight + g.x])   # draw18: right
    m[L] = g.a
    g.a = g.nz(g.a ^ 0xFF)
    g.a = g.nz(g.a & m[S.leftOfEdge])
    g.a = g.nz(g.a & m[S.yLookupLo + 8 + g.x])
    g.a = g.nz(g.a | m[S.edgePixel])
    _draw19(g)


def _draw17(g):
    m = g.m
    g.x = g.nz(m[S.blockNumber])
    g.cmp(g.x, m[S.nextBlockNumber])
    if not g.z:
        return _draw19(g)
    # the next edge shares this pixel byte: keep it for the next call
    m[S.rightOfEdge] = g.a
    g.a = m[S.edgePixelMask] = g.nz(m[L])
    m[S.prevEdgeInByte] = g.ror(m[S.prevEdgeInByte])


def _draw19(g):
    """Part 4: draw the edge down the dash data block, merging with what is
    already there, then fill after it and inside the object."""
    m = g.m
    m[I] = g.a
    if g.z:
        g.a = g.nz(0x55)
    m[S.WW] = g.a                           # draw20
    g.a = m[S.edgePixelMask] = g.nz(0)
    g.y = g.nz(m[S.blockOffset])
    base = _ptr(g)
    g.a = m[W] = g.nz(m[(base + g.y) & 0xFFFF])
    g.a = g.nz(0xAA)                        # a marker at the bottom
    m[(base + g.y) & 0xFFFF] = g.a
    g.y = g.nz(m[S.topTrackLine])
    step = "draw24"
    while True:
        if step == "draw21":
            g.cmp(g.a, 0x55)
            if g.z:
                g.a = g.nz(0)
            g.a = g.nz(g.a & m[L])          # draw22
            g.a = g.nz(g.a | m[I])
            if g.z:
                g.a = g.nz(0x55)
            m[(base + g.y) & 0xFFFF] = g.a  # draw23
            g.y = g.dec(g.y)
            step = "draw24"
        if step == "draw24":
            g.a = g.nz(m[(base + g.y) & 0xFFFF])
            step = "draw28" if not g.z else "draw25"
        if step == "draw25":
            g.jsr(GetColour)
            g.a = g.nz(g.a & m[L])
            g.a = g.nz(g.a | m[I])
            if g.z:
                g.a = g.nz(0x55)
            while True:                     # draw26 / draw27
                m[(base + g.y) & 0xFFFF] = g.a
                g.y = g.dec(g.y)
                ldx = g.cv.object_fill_block
                g.x = g.nz(m[(ldx + g.y) & 0xFFFF])
                if not g.z:
                    break
            g.a = g.nz(g.x)
            step = "draw28"
        if step == "draw28":
            g.cmp(g.a, 0xAA)
            if not g.z:
                step = "draw21"
                continue
            g.a = g.nz(0)
            m[(base + g.y) & 0xFFFF] = g.a
            g.cmp(g.y, m[S.blockOffset])
            if not g.z:
                step = "draw25"
                continue
            break
    g.a = g.nz(m[W])                        # put back the byte under the marker
    m[(base + g.y) & 0xFFFF] = g.a
    g.x = g.nz(m[J])
    g.cmp(g.x, 1)
    if g.z:
        return                              # draw31
    m[S.blockNumber] = g.inc(m[S.blockNumber])
    g.jsr(FillAfterObject)
    m[S.blockNumber] = g.dec(m[S.blockNumber])
    _draw29(g)


def _draw32(g):
    """The edge is past the right of the screen: fill to the edge of the
    screen buffer unless this is the left edge."""
    m = g.m
    g.y = g.nz(m[J])
    g.cmp(g.y, 1)
    if g.z:
        return
    g.a = g.nz(m[S.prevBlockNumber])
    g.cmp(g.a, 40)
    if g.c:
        return
    g.a = m[S.blockNumber] = g.nz(40)
    _draw30(g)


@routine()
def DrawEdge(g):
    """Draw the edge byte A down the dash data block at (Q P) from track
    line Y to blockOffset, overwriting what is there, then rejoin
    DrawObjectEdge to fill the object."""
    m = g.m
    base = _ptr(g)
    while True:
        g.cmp(g.y, m[S.blockOffset])
        if g.z:
            break
        m[(base + g.y) & 0xFFFF] = g.a      # dred1
        g.y = g.dec(g.y)
    _draw29(g)


@routine()
def DrawObjectEdges(g):
    """Draw the scaled object whose parts start at index MM into the screen
    buffer, part by part, each with its left, right and any extra edges."""
    m = g.m
    g.y = g.nz(m[S.MM])
    step = "drob1"
    while True:
        if step == "drob1":
            g.a = m[S.rightOfEdge] = g.nz(m[S.colourPalette])
            g.a = g.nz(0)
            m[S.prevEdgeInByte] = m[S.edgePixelMask] = 0
            g.x = g.nz(m[S.objectTop + g.y])
            g.c = 0
            g.a = g.adc(g.nz(m[S.scaledScaffold + g.x]), m[S.yPixelCoord])
            if g.n:
                step = "drob9"
                continue
            g.cmp(g.a, 80)
            if g.c:
                g.a = g.nz(79)
            m[S.topTrackLine] = g.a          # drob2
            g.x = g.nz(m[S.objectBottom + g.y])
            g.c = 0
            g.a = g.adc(g.nz(m[S.scaledScaffold + g.x]), m[S.yPixelCoord])
            low = g.n
            if not low:
                g.cmp(g.a, m[S.lowestTrackLine])
                low = not g.c
            if low:                         # drob3
                g.a = g.nz(m[S.lowestTrackLine])
            g.cmp(g.a, m[S.topTrackLine])   # drob4
            if g.c:
                step = "drob9"
                continue
            m[S.bottomTrackLine] = g.a
            g.x = g.nz(m[S.objectLeft + g.y])
            g.a = m[S.thisEdge] = g.nz(m[S.scaledScaffold + g.x])
            g.x = g.nz(m[S.objectRight + g.y])
            g.a = m[S.nextEdge] = g.nz(m[S.scaledScaffold + g.x])
            g.a = m[S.colourData] = g.nz(m[S.objectColour + g.y])
            m[S.thisObjectIndex] = g.y
            scene.object_part(g)
            g.y = g.nz(1)
            g.jsr(DrawObjectEdge)           # the left edge
            step = "drob5"
        if step == "drob5":
            g.bit(g.a, m[S.colourData])
            if g.n:
                step = "drob10"
            else:
                g.a = g.nz(0)
                g.y = g.nz(2)
                g.jsr(DrawObjectEdge)       # the right edge
                g.bit(g.a, m[S.colourData])
                if g.v:
                    return                  # drob7: the last part
                g.y = g.nz(m[S.thisObjectIndex])
                step = "drob6"
        if step == "drob6":
            g.y = g.inc(g.y)
            step = "drob1"
            continue
        if step == "drob9":
            g.a = g.nz(m[S.objectColour + g.y])
            if g.n:                         # drob8: a four-edge part, skip it
                g.a = g.nz(g.a & 0b01000000)
                if not g.z:
                    return
                g.y = g.inc(g.y)
                continue
            g.a = g.nz(g.a & 0b01000000)
            if not g.z:
                return
            step = "drob6"
            continue
        if step == "drob10":                # the two extra edges
            g.y = g.inc(g.nz(m[S.thisObjectIndex]))
            m[S.thisObjectIndex] = g.y
            g.x = g.nz(m[S.objectLeft + g.y])
            g.a = m[S.nextEdge] = g.nz(m[S.scaledScaffold + g.x])
            g.a = m[S.colourData] = g.nz(m[S.objectRight + g.y])
            scene.object_extra_edge(g)
            g.y = g.nz(0)
            g.jsr(DrawObjectEdge)
            g.y = g.nz(m[S.thisObjectIndex])
            g.x = g.nz(m[S.objectTop + g.y])
            g.a = m[S.nextEdge] = g.nz(m[S.scaledScaffold + g.x])
            g.a = m[S.colourData] = g.nz(m[S.objectColour + g.y])
            scene.object_extra_edge(g)
            g.y = g.nz(0)
            g.jsr(DrawObjectEdge)
            step = "drob5"


@routine()
def DrawObject(g):
    """Draw object type objectType (X is the object or driver number, for
    the car's colour) into the screen buffer, scaled by scaleUp, at
    (xPixelCoord, yPixelCoord). Signs that have a back are drawn again from
    the other side."""
    scene.drawn_object(g)
    m = g.m
    m[T] = g.x
    g.x = g.nz(3)
    while True:
        g.a = m[S.objectPalette + g.x] = g.nz(m[S.colourPalette + g.x])
        g.x = g.dec(g.x)
        if g.n:
            break
    g.a = m[S.colourPalette + 2] = g.nz(0b11110000)
    g.a = g.nz(m[T])
    g.cmp(g.a, 23)
    if not g.z:
        g.cmp(g.a, 20)
        if g.c:
            g.x = g.nz(m[S.positionAhead])
            g.a = g.nz(m[S.driversInOrder + g.x])
        g.x = g.nz(g.a & 3)                 # dobj2: the car's colour
        g.a = m[S.objectPalette + 1] = g.nz(m[S.colourPalette + g.x])
    g.x = g.nz(0)                           # dobj3
    m[S.scaleDown] = 0
    g.a = g.nz(m[S.scaleUp])
    g.cmp(g.a, m[S.horizonTrackWidth])
    if not g.c:
        if g.code(S.dobj4 - 2) == 0xA2:
            # LDX horizonLine is LDX #n in the extra tracks, whose hooks set n
            # (HookFixHorizon, HookFlattenHills)
            g.x = g.nz(g.cv.object_horizon_line)
        else:
            g.x = g.nz(m[S.horizonLine])
    m[S.lowestTrackLine] = g.x              # dobj4
    g.cmp(g.a, 64)
    if not g.c:
        g.a = m[S.scaleUp] = g.asl(g.asl(g.a))
        g.a = m[S.scaleDown] = g.nz(2)
    g.x = g.nz(m[S.objectType])             # dobj5
    g.cmp(g.x, 10)
    if g.c:
        g.x = g.nz(9)
    while True:
        m[S.thisObjectType] = g.x           # dobj6
        g.a = m[S.QQ] = g.nz(m[S.scaffoldIndex + g.x])
        g.a = m[S.II] = g.nz(m[S.scaffoldIndex + 1 + g.x])
        g.a = m[S.MM] = g.nz(m[S.objectIndex + g.x])
        g.jsr(ScaleObject)
        if g.c:
            return
        g.jsr(DrawObjectEdges)
        g.x = g.nz(m[S.objectType])
        g.a = g.nz(m[S.thisObjectType])
        g.cmp(g.a, 9)
        if not g.z:
            return
        g.a = g.nz(m[S.directionFacing])
        if g.n:
            return


@routine()
def DrawCarInPosition(g):
    """Draw the car in race position X (falls into DrawCarOrSign)."""
    m = g.m
    m[S.xStoreDraw] = g.x
    g.a = g.nz(m[S.driversInOrder + g.x])
    g.x = g.nz(g.a)
    DrawCarOrSign(g)


@routine()
def DrawCarOrSign(g):
    """Draw object X (a car, or a part of the four-object car in front, or
    the sign) if it is visible and within the field of view. X is restored
    from xStoreDraw."""
    m = g.m
    g.a = g.nz(m[S.objectStatus + g.x])
    if not g.n:
        g.a = m[S.objectType] = g.nz(g.a & 0b00001111)
        g.c = 1
        m[T] = g.sbc(m[S.objYawAngleLo + g.x], m[S.playerYawAngleLo])
        g.a = g.sbc(m[S.objYawAngleHi + g.x], m[S.playerYawAngleHi])
        if g.n:
            g.cmp(g.a, 0xE0)
            visible = g.c
        else:
            g.cmp(g.a, 32)                  # dcas1
            visible = not g.c
        if visible:                         # dcas2
            m[T] = g.asl(m[T])
            g.a = g.rol(g.a)
            m[T] = g.asl(m[T])
            g.a = g.rol(g.a)
            g.c = 0
            g.a = m[S.xPixelCoord] = g.adc(g.a, 80)
            g.a = m[S.yPixelCoord] = g.nz(m[S.objectPitchAngle + g.x])
            g.a = m[S.scaleUp] = g.nz(m[S.objectSize + g.x])
            g.jsr(DrawObject)
    g.x = g.nz(m[S.xStoreDraw])             # dcas3


@routine()
def DrawCornerMarkers(g):
    """Draw the visible corner markers (markersToDraw of them, from the
    marker list), then empty the list."""
    m = g.m
    g.y = g.nz(0)
    while True:
        g.cmp(g.y, m[S.markersToDraw])      # corn1
        if g.z:
            break
        g.x = g.nz(m[S.markerListIndex + g.y])
        m[S.markerNumber] = g.y
        g.a = g.nz(m[S.markerData + g.y] & 0b00100000)
        if not g.z:                         # a red and white marker
            g.a = m[S.colourPalette + 2] = g.nz(0b00001111)
        g.a = m[S.U] = g.nz(m[S.xMarkerHi + g.y])   # corn2
        g.a = g.asl(g.nz(m[S.xMarkerLo + g.y]))
        m[S.U] = g.rol(m[S.U])
        m[T] = g.a
        g.c = 0
        m[S.V] = g.adc(g.a, m[S.xVergeRightLo + g.x])
        g.a = g.adc(g.nz(m[S.xVergeRightHi + g.x]), m[S.U])
        g.cmp(g.a, 24)
        visible = not g.c
        if not visible:
            g.cmp(g.a, 232)
            visible = g.c
        if visible:                         # corn3
            m[S.V] = g.asl(m[S.V])
            g.a = g.rol(g.a)
            m[S.V] = g.asl(m[S.V])
            g.a = g.rol(g.a)
            g.c = 0
            g.a = m[S.xPixelCoord] = g.adc(g.a, 80)
            g.a = m[S.yPixelCoord] = g.nz(m[S.yVergeRight + g.x])
            g.y = g.nz(2)
            while True:                     # corn4
                m[T] = g.asl(m[T])
                m[S.U] = g.rol(m[S.U])
                g.y = g.dec(g.y)
                if g.z:
                    break
            g.a = g.nz(m[S.U])
            if g.n:
                g.a = g.nz(g.a ^ 0xFF)
                g.c = 0
                g.a = g.adc(g.a, 1)
            m[S.scaleUp] = g.a              # corn5
            g.a = m[S.objectType] = g.nz(6)
            g.jsr(DrawObject)
        g.a = m[S.colourPalette + 2] = g.nz(0b11110000)     # corn6
        g.y = g.inc(g.nz(m[S.markerNumber]))
    g.a = m[S.markersToDraw] = g.nz(0)      # corn7


@routine()
def DrawCars(g):
    """Draw the cars from the back of the field to the front, so nearer
    cars are drawn over further ones: those behind us, then the four
    objects of the car directly in front, then that car's rear wing."""
    m = g.m
    g.x = g.nz(m[S.currentPosition])
    first = not g.n
    while True:
        if not first:
            g.jsr(DrawCarInPosition)        # cars1
        first = False
        g.jsr(GetPositionBehind)            # cars2
        g.cmp(g.x, m[S.positionAhead])
        if g.z:
            break
    g.x = g.nz(22)
    while True:                             # cars3
        m[S.xStoreDraw] = g.x
        g.jsr(DrawCarOrSign)
        g.x = g.dec(g.x)
        g.cmp(g.x, 20)
        if not g.c:
            break
    g.x = g.nz(m[S.positionAhead])
    g.jsr(DrawCarInPosition)
