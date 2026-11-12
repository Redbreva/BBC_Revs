"""Category: Track geometry."""

from ..harness import routine, routine_at
from .. import symbols as S
from .drivers import UpdateLaps
from .maths import Absolute8Bit, GetObjectDistance, Multiply8x8
from ..symbols import (T, U, V, directionFacing, frontSegmentIndex, playerSegmentIndex,
                       sectionListPointer, sectionListStart, sectionListValid,
                       thisVectorNumber, trackVectorCount, xSegmentCoordIHi, xSegmentCoordILo,
                       xTrackSectionIHi, xTrackSectionILo, ySegmentCoordIHi, ySegmentCoordILo,
                       ySegmentCoordOHi, ySegmentCoordOLo, yTrackSectionIHi, yTrackSectionILo,
                       zSegmentCoordIHi, zSegmentCoordILo, zTrackSectionIHi, zTrackSectionILo)


@routine()
def GetSectionCoord(g):
    """Copy the inner-verge coordinates of track section Y / 8 into track
    segment X / 3 (or into xCoord2, yCoord2, zCoord2 when X = &FD)."""
    m = g.m
    x, y = g.x, g.y
    for src, dst in ((xTrackSectionILo, xSegmentCoordILo), (yTrackSectionILo, ySegmentCoordILo),
                     (zTrackSectionILo, zSegmentCoordILo), (xTrackSectionIHi, xSegmentCoordIHi),
                     (yTrackSectionIHi, ySegmentCoordIHi), (zTrackSectionIHi, zSegmentCoordIHi)):
        g.a = m[dst + x] = m[src + y]
    g.nz(g.a)


@routine()
def CopySectionData(g):
    """Copy the X-th ySegmentCoordI to ySegmentCoordO."""
    m = g.m
    m[ySegmentCoordOLo + g.x] = m[ySegmentCoordILo + g.x]
    g.a = m[ySegmentCoordOHi + g.x] = g.nz(m[ySegmentCoordIHi + g.x])


@routine()
def GetPlayerIndex(g):
    """Set playerSegmentIndex to 32 segments (96 bytes) behind the front
    segment in the track segment buffer, which is 120 bytes round."""
    g.c = 1
    a = g.sbc(g.m[frontSegmentIndex], 96)
    if g.n:
        g.c = 0
        a = g.adc(a, 120)
    g.a = g.m[playerSegmentIndex] = a


@routine()
def IncSectionPointers(g):
    """Move sectionListValid and sectionListPointer along with a newly
    shuffled track section list."""
    m = g.m
    x = (m[sectionListValid] + 1) & 0xFF
    if x >= 6:
        x = 6
    if x < m[sectionListStart]:
        x = m[sectionListStart]
    m[sectionListValid] = x
    g.x = (m[sectionListPointer] + 1) & 0xFF
    SetSectionPointers(g)


@routine()
def SetSectionPointers(g):
    """Set sectionListPointer to X (kept within the list), and bring
    sectionListValid down to X + 1 if it is higher."""
    m = g.m
    x = (g.x + 1) & 0xFF
    if x < m[sectionListValid]:
        m[sectionListValid] = x
    x = (x - 1) & 0xFF
    g.cmp(x, m[sectionListStart])
    if not g.c:
        x = 5
    g.cmp(x, 6)
    if g.c:
        x = 5
        g.nz(x)
    g.x = m[sectionListPointer] = x


@routine()
def UpdateVectorNumber(g):
    """Move thisVectorNumber to the next segment vector in the direction we
    are facing, wrapping round at either end of the track."""
    m = g.m
    g.a = g.nz(m[directionFacing])
    if not g.n:                             # facing forwards
        y = g.inc(m[thisVectorNumber])
        g.cmp(y, m[trackVectorCount])
        if g.z:
            y = g.nz(0)
    else:                                   # facing backwards
        y = m[thisVectorNumber]
        if y == 0:
            y = m[trackVectorCount]
        y = g.dec(y)
    g.y = m[thisVectorNumber] = y


@routine()
def GetSectionCoords(g):
    """Copy the inner and outer verge coordinates of track section Y / 8
    into track segment X / 3, and set thisVectorNumber to the section's
    first segment vector."""
    m = g.m
    x, y = g.x, g.y
    GetSectionCoord(g)
    m[S.xSegmentCoordOLo + x] = m[S.xTrackSectionOLo + y]
    m[S.zSegmentCoordOLo + x] = m[S.zTrackSectionOLo + y]
    m[S.xSegmentCoordOHi + x] = m[S.xTrackSectionOHi + y]
    m[S.zSegmentCoordOHi + x] = m[S.zTrackSectionOHi + y]
    if g.code(S.GetSectionCoords + 27) == 0x20:
        # LDA trackSectionFrom,Y here is JSR HookSectionFrom in the extra
        # tracks (revs/game/extra_tracks.py), which returns it in A
        g.jsr(routine_at(g.code16(S.GetSectionCoords + 28)))
        m[thisVectorNumber] = g.a
    else:
        m[thisVectorNumber] = m[S.trackSectionFrom + y]
    CopySectionData(g)                      # (the 6502 code falls through)


@routine()
def AddVectors(g):
    """Set segment coordinate X = segment coordinate Y + the vector
    [(SS T), (TT U), (UU V)]."""
    m = g.m
    x, y = g.x, g.y
    for lo, hi, add_lo, add_hi in ((xSegmentCoordILo, xSegmentCoordIHi, S.T, S.SS),
                                   (ySegmentCoordILo, ySegmentCoordIHi, S.U, S.TT),
                                   (zSegmentCoordILo, zSegmentCoordIHi, S.V, S.UU)):
        g.c = 0
        m[lo + x] = g.adc(m[lo + y], m[add_lo])
        g.a = m[hi + x] = g.adc(m[hi + y], m[add_hi])


@routine()
def AddScaledVector(g):
    """For one axis (the one in W, which is then decremented), set the road
    sign coordinate to the player's coordinate minus A * 2 ^ (8 - Y), where A
    is that axis of the sign's vector."""
    m = g.m
    a = g.a
    m[S.T] = 0
    m[S.V] = 0xFF if a & 0x80 else 0        # sign-extend A
    y = g.y
    while True:                             # (V A T) = (V A T) >> Y
        m[S.V] = g.lsr(m[S.V])
        a = g.ror(a)
        m[S.T] = g.ror(m[S.T])
        y = g.dec(y)
        if y == 0:
            break
    m[S.U] = a
    y = g.y = m[S.W]
    m[S.W] = g.dec(m[S.W])
    g.c = 1
    m[S.xRoadSignCoordLo + y] = g.sbc(m[S.xPlayerCoordHi + y], m[S.T])
    g.a = m[S.xRoadSignCoordHi + y] = g.sbc(m[S.xPlayerCoordTop + y], m[S.U])


@routine()
def GetSegmentVector(g):
    """Fetch segment vector Y as three signed 16-bit numbers in (SS T),
    (TT U), (UU V), negated if we are facing backwards."""
    m = g.m
    for i, table in enumerate((S.xTrackSegmentI, S.yTrackSegmentI, S.zTrackSegmentI)):
        a = m[table + g.y]
        m[S.T + i] = a
        m[S.SS + i] = 0xFF if a & 0x80 else 0
    g.a = g.nz(m[directionFacing])
    if g.a:
        for x in (2, 1, 0):
            g.c = 1
            m[S.T + x] = g.sbc(0, m[S.T + x])
            g.a = m[S.SS + x] = g.sbc(0, m[S.SS + x])
        g.x = g.nz(0xFF)


@routine()
def MultiplyHeight(g):
    """Set A = A * yTrackSegmentI for segment vector Y, with the sign
    flipped if we are facing backwards."""
    m = g.m
    m[S.U] = g.a
    height = m[S.yTrackSegmentI + g.y]
    g.nz(height ^ m[directionFacing])
    saved = g.php()                         # N = the sign of the result
    g.a = g.nz(height)
    Absolute8Bit(g)
    Multiply8x8(g)
    g.plp(saved)
    Absolute8Bit(g)


@routine()
def ShuffleSectionList(g):
    """Move the six-entry track section list (and its left-verge twin at
    offset 40) along by one, to make room for a new section at the start."""
    m = g.m
    x = 44
    while x >= 0:
        m[S.xVergeRightLo + 1 + x] = m[S.xVergeRightLo + x]
        m[S.xVergeRightHi + 1 + x] = m[S.xVergeRightHi + x]
        m[S.yVergeRight + 1 + x] = m[S.yVergeRight + x]
        if x == 40:
            x = 5
        x -= 1
    g.c = 1
    g.a = m[sectionListStart] = g.sbc(6, m[S.sectionListSize])
    IncSectionPointers(g)


@routine()
def GetFirstSegment(g):
    """We have moved into a new track section: fill the new front track
    segment from the start of that section."""
    m = g.m
    x = g.x = m[frontSegmentIndex]
    m[S.newSectionFetched] = 6
    if m[S.resetSectionList]:
        m[sectionListValid] = 6
    g.nz(m[directionFacing])
    if not g.n:
        g.y = m[S.objTrackSection + 23]
        GetSectionCoords(g)
        a = m[S.trackSectionData + g.y]
    else:
        g.y = m[S.sectionBehind]
        GetSectionCoords(g)
        g.x = x
        g.jsr_site(S.GetFirstSegment + 34, UpdateVectorNumber)   # (HookFirstSegment)
        # The extra tracks' HookFirstSegment leaves X changed (CalcSegmentVector
        # uses it), and the original then clears segmentFlags at that X
        x = g.x
        a = 2
    m[S.sectionListSize] = a & 7
    g.y = m[S.objTrackSection + 23]
    m[S.thisSectionFlags] = m[S.trackSectionFlag + g.y]
    g.a = g.nz(0)
    m[S.segmentFlags + x] = 0


@routine()
def SpinTrackSection(g):
    """Turn entry Y of the track section list by the amount the car has
    spun and pitched, and note it if it is the highest point so far (the
    horizon)."""
    m = g.m
    y = g.y
    m[S.vergeDataRight + y] = 0
    g.c = 1
    m[S.xVergeRightLo + y] = g.sbc(m[S.xVergeRightLo + y], m[S.spinYawAngleHi])
    m[S.xVergeRightHi + y] = g.sbc(m[S.xVergeRightHi + y], m[S.spinYawAngleTop])
    g.c = 1
    g.a = m[S.yVergeRight + y] = g.sbc(m[S.yVergeRight + y], m[S.spinPitchAngle])
    g.cmp(g.a, m[S.horizonLine])
    if g.c:
        m[S.horizonLine] = g.a
        m[S.horizonListIndex] = y


@routine()
def GetSegmentDetails(g):
    """For verge A (bit 7: 0 = right, 1 = left), work out which side of the
    track segment data to use given the way we are facing. Returns X = the
    front segment index (+120 for the outer verge), with segmentOffset 0 or
    120 and segmentDirection 0 or 1."""
    m = g.m
    x = m[frontSegmentIndex]
    g.nz(g.a ^ m[directionFacing])
    if g.n:
        g.c = 0
        x = g.adc(x, 120)
        a = 120
        g.c = 1
    else:
        a = 0
        g.c = 0
    m[S.segmentOffset] = a
    g.a = m[S.segmentDirection] = g.rol(0)
    g.x = x


@routine()
def MoveObjectBack(g):
    """Move object X back one segment, into the previous track section if
    need be (C is returned set if so), and back a lap if it is the player
    crossing the start line backwards."""
    m = g.m
    x = g.x
    y = m[S.objTrackSection + x]
    a = g.nz(m[S.objSectionSegmt + x])
    g.c = 0
    if a == 0:                              # at the start of its section
        a = g.nz(y)
        if a == 0:
            a = m[S.trackSectionCount]
        g.c = 1
        y = m[S.objTrackSection + x] = g.sbc(a, 8)
        a = g.nz(m[S.trackSectionSize + y])
        g.c = 1
    saved = g.php()
    g.c = 1
    m[S.objSectionSegmt + x] = g.sbc(a, 1)
    while True:
        a = m[S.objectSegmentLo + x]
        if a:
            break
        m[S.objectSegmentHi + x] = g.dec(m[S.objectSegmentHi + x])
        if not g.n:
            break
        # Gone back past segment 0: wrap round to the end of the track
        m[S.objectSegmentLo + x] = m[S.trackLength]
        m[S.objectSegmentHi + x] = m[S.trackLength + 1]
        if x == m[S.currentPlayer] and m[S.driverLapNumber + x]:
            m[S.driverLapNumber + x] -= 1
    m[S.objectSegmentLo + x] = (m[S.objectSegmentLo + x] - 1) & 0xFF
    g.plp(saved)
    g.a, g.y = a, y


@routine()
def GetSegmentSteering(g):
    """Set the steering the computer drivers should apply in the new front
    track segment: the section's optimum line normally, and through a turn
    the previous steering, eased off (and finally reversed) as the turn
    counter runs down."""
    m = g.m
    y = m[S.objTrackSection + 23]
    x = g.lsr(g.lsr(g.lsr(y)))
    go = None
    a = g.nz(m[S.turnCounter])
    if a:
        m[S.turnCounter] = g.dec(m[S.turnCounter])
        m[S.T] = g.lsr(g.lsr(g.lsr(m[S.turnCounter])))
        g.c = 1
        a = g.sbc(m[S.turnCounter], m[S.prevDriverSpeed06])
        if not g.c:
            g.adc(a, m[S.T])
            a = g.nz(0)
            if not g.c:
                a = g.nz(m[S.previousSteering] ^ 0x80)
        else:
            a = g.nz(m[S.previousSteering])
    else:
        a = g.lsr(m[S.thisSectionFlags])
        if g.c:
            a = g.nz(m[S.prevDriverSpeed7])
            go = "this" if g.n else "next"
        else:
            a = m[S.objSectionSegmt + 23]
            g.cmp(a, m[S.trackSectionTurn + y])
            go = "next" if g.c else "line"
        if go == "next":                    # look at the next track section
            g.c = 0
            y = g.adc(y, 8)
            x = g.inc(x)
        if go != "line":
            a = g.nz(m[S.trackSectionFlag + y] & 1)
            if g.z:
                go = "line"
            else:
                a = m[S.turnCounter] = g.nz(m[S.trackSectionTurn + y])
                if g.z:
                    go = "line"
        if go == "line":
            a = g.nz(m[S.sectionSteering + x] | 0x40)
        else:                               # entering a turn
            m[S.prevDriverSpeed7] = m[S.trackDriverSpeed + y]
            m[S.prevDriverSpeed06] = m[S.trackDriverSpeed + y] & 0x7F
            a = m[S.previousSteering] = g.nz(m[S.sectionSteering + x])
    g.x = x
    g.y = g.nz(m[frontSegmentIndex])
    g.a = m[S.segmentSteering + g.y] = a


@routine()
def MoveObjectForward(g):
    """Move object X forward one segment, into the next track section if
    need be (C is returned set if so), counting a lap at the start line."""
    m = g.m
    x = g.x
    y = m[S.objTrackSection + x]
    g.c = 0
    a = g.adc(m[S.objSectionSegmt + x], 1)
    g.cmp(a, m[S.trackSectionSize + y])
    saved = g.php()                         # all four flags, restored on exit
    if g.c:                                 # reached the end of the section
        g.c = 0
        a = g.adc(g.nz(y), 8)
        g.cmp(a, m[S.trackSectionCount])
        if g.c:
            a = 0
        m[S.objTrackSection + x] = a
        a = 0
    m[S.objSectionSegmt + x] = a
    m[S.objectSegmentLo + x] = g.inc(m[S.objectSegmentLo + x])
    if g.z:
        m[S.objectSegmentHi + x] = g.inc(m[S.objectSegmentHi + x])
    g.a, g.y = m[S.objectSegmentLo + x], y
    if g.a == m[S.trackLength]:
        g.a = m[S.objectSegmentHi + x]
        if g.a == m[S.trackLength + 1]:
            g.a = 0                         # end of the track: wrap round
            m[S.objectSegmentLo + x] = 0
            m[S.objectSegmentHi + x] = 0
            UpdateLaps(g)
    g.plp(saved)


@routine()
def GetSectionYawAngle(g):
    """Store (JJ II) - playerYawAngle at xVergeRight + Y (lo and hi), then
    set (L K) to the object's distance (GetObjectDistance)."""
    m = g.m
    y = g.y
    g.c = 1
    m[S.xVergeRightLo + y] = g.sbc(m[S.II], m[S.playerYawAngleLo])
    g.a = m[S.xVergeRightHi + y] = g.sbc(m[S.JJ], m[S.playerYawAngleHi])
    GetObjectDistance(g)                    # (a tail call in the original)


@routine()
def GetSectionSteering(g):
    """Set baseSpeed for race class X and build sectionSteering from
    trackSteering: bit 7 = input bit 0, bits 0-5 = input >> 2, scaled by
    baseSpeed / 256 unless input bit 1 is set. X is preserved."""
    m = g.m
    a = m[S.baseSpeed] = m[U] = m[S.trackBaseSpeed + g.x]
    a = g.lsr(g.lsr(g.lsr(m[S.trackSectionCount])))
    y = g.nz(a)
    # LDA trackSteering,Y: the extra tracks point it at their own table
    steering = g.code16(S.GetSectionSteering + 16)
    while True:
        a = g.lsr(g.nz(m[steering + y]))
        saved = g.php()                     # C = bit 0 of the input
        a = g.lsr(a)
        if not g.c:
            g.a, g.y = a, y
            Multiply8x8(g)                  # A = A * U / 256
            a = g.a
        a = g.asl(a)
        g.plp(saved)
        a = m[S.sectionSteering + y] = g.ror(a)
        y = g.dec(y)
        if g.n:
            break
    g.a, g.y = a, y


@routine()
def GetVergeAndMarkers(g):
    """For the segment at coordinate offset X (+120 for the outer verge):
    its verge colour and data, the outside edge of the verge, any corner
    marker, and its pitch angle LL in the verge buffer (raising horizonLine
    if it is higher)."""
    m = g.m
    x = g.x
    y = m[S.segmentDirection]
    g.cmp(x, 120)
    a = m[S.segmentFlags + x] if not g.c else m[S.segmentFlags - 120 + x]
    a = m[S.W] = g.nz(a & m[S.segmentFlagMask + y])
    y = g.nz(a & 7)
    m[V] = g.nz(m[S.vergeColour + y])
    g.cmp(m[S.segmentCounter], 3)
    if g.c:
        # Part 2: the verge width, scaled, and the outside verge coordinates
        g.c = 1
        y = g.sbc(m[S.scaleDown], m[S.vergeScale + y])
        m[U] = 0
        a = m[S.scaleUp]
        y = g.dec(y)
        if not g.z:
            if not g.n:
                while True:
                    a = g.asl(a)
                    m[U] = g.rol(m[U])
                    y = g.dec(y)
                    if g.z:
                        break
            else:
                while True:
                    m[U] = g.lsr(m[U])
                    a = g.ror(a)
                    y = g.inc(y)
                    if g.z:
                        break
        m[T] = a
        a = g.lsr(m[S.segmentDirection])
        a = g.nz(g.ror(a) ^ m[directionFacing])
        if g.n:
            g.c = 1
            m[T] = g.sbc(0, m[T])
            m[U] = g.sbc(0, m[U])
        y = m[S.segmentListPointer]
        g.c = 0
        m[S.xVergeRightLo + 16 + y] = g.adc(m[S.xVergeRightLo + y], m[T])
        a = m[S.xVergeRightHi + 16 + y] = g.adc(m[S.xVergeRightHi + y], m[U])
        # Part 3: corner markers
        if g.nz(m[S.W] & 0x18):
            y = m[S.markersToDraw]
            g.cmp(y, 3)
            if not g.c:
                m[S.markerListIndex + y] = m[S.segmentListPointer]
                a = m[S.markerData + y] = m[S.W]
                if g.nz(a & 1):
                    m[U] = g.lsr(m[U])
                    m[T] = g.ror(m[T])
                m[S.xMarkerLo + y] = m[T]
                m[S.xMarkerHi + y] = m[U]
                m[S.markersToDraw] = g.inc(m[S.markersToDraw])
    # Part 4: the verge marks
    a = g.nz(g.nz(x) & 1)
    a = g.nz(2) if a else g.nz(m[V])
    y = m[S.segmentListPointer]
    m[S.vergeDataRight + y] = a
    a = m[S.yVergeRight + y] = g.nz(m[S.LL])
    g.cmp(a, 80)
    if not g.c:
        g.cmp(a, m[S.horizonLine])
        if g.c:
            if g.code(S.gmar11 + 18) == 0x4C:
                # STA horizonLine is JMP HookUpdateHorizon in the extra tracks
                from . import extra_tracks
                g.a, g.y = a, y
                extra_tracks.jump_to(g, g.code16(S.gmar11 + 19))
                return
            m[S.horizonLine] = a
            m[S.horizonListIndex] = y
    g.a, g.y = a, y



@routine()
def UpdateCurveVector(g):
    """On a curved section, move thisVectorNumber on to the next segment
    vector in the direction we are facing (falls into UpdateVectorNumber);
    on a straight, do nothing."""
    g.a = g.nz(g.m[S.thisSectionFlags] & 1)
    if g.z:
        return                              # (ChangeDirection-1 is an RTS)
    UpdateVectorNumber(g)


@routine()
def GetTrackSegment(g):
    """Add a new segment to the front of the track segment buffer: move the
    front segment on (or back, facing backwards), and work out its flags,
    vectors, inner and outer coordinates and steering."""
    m = g.m
    g.a = m[S.prevSegmentIndex] = g.nz(m[S.frontSegmentIndex])
    if g.code(S.GetTrackSegment + 4) == 0x20:
        # CLC : ADC #3 here is JSR HookDataPointers in the extra tracks
        g.jsr(routine_at(g.code16(S.GetTrackSegment + 5)))
    else:
        g.c = 0
        g.a = g.adc(g.a, 3)
    g.cmp(g.a, 120)
    if g.c:
        g.a = g.nz(0)
    m[S.frontSegmentIndex] = g.a            # gets1
    g.x = g.nz(23)
    g.a = g.nz(m[S.directionFacing])
    first_segment_done = False
    if not g.n:
        g.a = g.lsr(m[S.trackSectionCount])
        # AND #%11111000: Donington Park and Snetterton make it LDA #n, the
        # section that counts as halfway round
        op, n = g.code(S.gets2 - 11), g.code(S.gets2 - 10)
        g.a = g.nz(g.a & n if op == 0x29 else n)
        g.cmp(g.a, m[S.objTrackSection + g.x])
        if g.z:
            g.a = m[S.pastHalfway] = g.nz(1)
        g.jsr(MoveObjectForward)            # gets2
        if g.c:
            g.jsr(GetFirstSegment)
            first_segment_done = True
    else:                                   # gets3
        g.a = m[S.sectionBehind] = g.nz(m[S.objTrackSection + 23])
        g.jsr(MoveObjectBack)
        if g.c:
            g.jsr(GetFirstSegment)
    if not first_segment_done:
        g.y = g.nz(m[S.thisVectorNumber])   # gets4
        g.jsr(GetSegmentVector)
        # Part 2: the segment's flags
        g.x = g.nz(m[S.frontSegmentIndex])
        g.a = g.lsr(g.nz(m[S.thisSectionFlags]))
        saved = g.php()
        g.a = g.nz(m[S.thisSectionFlags])
        if not g.c:
            g.y = g.nz(m[S.objSectionSegmt + 23])
            g.cmp(g.y, 1)
            clear = not g.c
            if not clear:
                g.cmp(g.y, 10)
                clear = g.c
            if clear:
                g.a = g.nz(g.a & 0b11111001)    # gets5
        m[S.W] = g.a                          # gets6
        g.y = g.nz(m[S.objTrackSection + 23])
        g.a = g.nz(m[S.trackSectionSize + g.y])
        g.plp(saved)
        if g.c:
            g.a = g.lsr(g.a)
            g.y = g.nz(g.a)
            g.a = g.nz(m[S.W])
            g.cmp(g.y, m[S.objSectionSegmt + 23])
            step = "gets10" if g.z else "gets8"
        else:                               # gets7
            g.c = 1
            g.a = g.sbc(g.a, m[S.objSectionSegmt + 23])
            g.y = g.nz(g.a)
            g.a = g.nz(m[S.W])
            g.cmp(g.y, 7)
            if g.z:
                step = "gets10"
            else:
                g.cmp(g.y, 14)
                if g.z:
                    step = "gets9"
                else:
                    g.cmp(g.y, 21)
                    step = "gets9" if g.z else "gets8"
        if step == "gets8":
            g.a = g.nz(g.a & 0b11100111)
            step = "gets9"
        if step == "gets9":
            g.a = g.nz(g.a & 0b11011111)
        g.a = g.nz(g.a & m[S.thisSectionFlags])     # gets10
        m[S.segmentFlags + g.x] = g.a
        # Part 3: the vectors and the outer coordinates
        g.y = g.nz(m[S.prevSegmentIndex])
        g.jsr(AddVectors)
        g.jsr(CopySectionData)
        g.y = g.nz(m[S.thisVectorNumber])
        g.a = g.nz(0)
        m[S.SS] = m[S.UU] = 0
        g.a = g.nz(m[S.xTrackSegmentO + g.y])
        if g.n:
            m[S.SS] = g.dec(m[S.SS])
        g.a = g.asl(g.a)                    # gets11
        m[S.SS] = g.rol(m[S.SS])
        g.a = g.asl(g.a)
        m[S.SS] = g.rol(m[S.SS])
        g.c = 0
        g.a = m[S.xSegmentCoordOLo + g.x] = g.adc(g.a, m[S.xSegmentCoordILo + g.x])
        g.a = g.nz(m[S.SS])
        g.a = m[S.xSegmentCoordOHi + g.x] = g.adc(g.a, m[S.xSegmentCoordIHi + g.x])
        g.a = g.nz(m[S.zTrackSegmentO + g.y])
        if g.n:
            m[S.UU] = g.dec(m[S.UU])
        g.a = g.asl(g.a)                    # gets12
        m[S.UU] = g.rol(m[S.UU])
        g.a = g.asl(g.a)
        m[S.UU] = g.rol(m[S.UU])
        g.c = 0
        g.a = m[S.zSegmentCoordOLo + g.x] = g.adc(g.a, m[S.zSegmentCoordILo + g.x])
        g.a = g.nz(m[S.UU])
        g.a = m[S.zSegmentCoordOHi + g.x] = g.adc(g.a, m[S.zSegmentCoordIHi + g.x])
        g.jsr_site(S.gets13 - 3, UpdateCurveVector)     # (HookSegmentVector)
    g.x = g.nz(m[S.frontSegmentIndex])      # gets13
    g.a = m[S.segmentVector + g.x] = g.nz(m[S.thisVectorNumber])
    g.jsr(GetPlayerIndex)
    g.jsr(GetSegmentSteering)
