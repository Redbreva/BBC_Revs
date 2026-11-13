"""Categories: Car geometry and 3D objects."""

from ..harness import routine, routine_at
from .. import extras, symbols as S
from .drivers import (CompareSegments, GetPositionAhead, GetPositionBehind, ProcessOvertaking, PushCarOffTrack,
                      SetPlayerPositions)
from .main_loop import Delay
from .maths import Absolute16Bit
from .objects import DrawCars
from .driving_model import GetCarInSegment, SquealTyres
from .maths import Multiply8x8
from .screen_buffer import DrawFence
from .sound import FlushSoundBuffers, MakeSound_minus3
from .maths import Absolute8Bit, Divide16x16, GetObjectDistance
from .track_geometry import AddVectors, GetSegmentDetails, GetSegmentVector, GetVergeAndMarkers
from .track_geometry import GetTrackSegment, UpdateCurveVector
from .track_geometry import (AddScaledVector, GetSectionCoord, GetSectionYawAngle, MoveObjectBack,
                             MoveObjectForward, SetSectionPointers, ShuffleSectionList,
                             SpinTrackSection)
from ..symbols import SS, T, U, V, objectNumber, objectStatus


@routine()
def HideObject(g):
    """Hide object objectNumber by setting bit 7 of its status byte."""
    g.y = g.m[objectNumber]
    g.a = g.nz(g.m[objectStatus + g.y] | 0x80)
    SetObjectStatus(g)


@routine()
def SetObjectStatus(g):
    """Set object Y's status byte to A."""
    g.m[objectStatus + g.y] = g.a


@routine()
def HideAllCars(g):
    """Hide all 23 objects (the cars and the track signs)."""
    m = g.m
    for x in range(22, -1, -1):
        g.a = m[objectStatus + x] = m[objectStatus + x] | 0x80
    g.x = g.nz(0xFF)


@routine()
def HalveCoordinate(g):
    """Halve each axis of the signed three-axis coordinate
    [(SS T), (TT U), (UU V)] in place."""
    m = g.m
    for x in (2, 1, 0):
        g.a = m[SS + x]
        g.c = g.a >> 7                      # keep the sign when shifting right
        m[SS + x] = g.ror(m[SS + x])
        m[T + x] = g.ror(m[T + x])
    g.x = g.nz(0xFF)


@routine()
def SetObjectDetails(g):
    """Store object objectNumber's pitch angle (A) and its size (scaleUp
    shifted by scaleDown - 10 places), and make it visible; or hide it if C
    is set or the pitch angle is zero."""
    m = g.m
    y = g.y = m[objectNumber]
    if g.c:
        return HideObject(g)
    g.c = 1
    a = g.sbc(g.a, 1)
    if g.n:
        g.a = a
        return HideObject(g)
    m[S.objectPitchAngle + y] = a
    g.c = 1
    x = g.sbc(m[S.scaleDown], 9)
    a = m[S.scaleUp]
    x = g.dec(x)
    if not g.z:
        if not g.n:
            while True:                     # scale up
                a = g.asl(a)
                x = g.dec(x)
                if x == 0:
                    break
        else:
            while True:                     # scale down
                a = g.lsr(a)
                x = g.inc(x)
                if x == 0:
                    break
    g.x = x
    m[S.objectSize + y] = a
    g.a = g.nz((m[objectStatus + y] & 0x70) | m[S.objectType])
    SetObjectStatus(g)


@routine("CheckForContact", offset=-2)
def CheckForContact_minus2(g):
    """CheckForContact with Y = 37."""
    g.y = g.nz(37)
    CheckForContact(g)


@routine()
def CheckForContact(g):
    """If object objectNumber is within distance Y of the player's car, flag
    contact (processContact, collisionDriver) and record the distance in
    objectDistance(Hi Lo)."""
    m = g.m
    GetObjectDistance(g)
    g.a = m[S.objectDistanceHi] = g.nz(m[S.L])
    if g.a:
        return                              # too far apart
    g.cmp(g.y, m[S.K])
    if not g.c:
        return
    m[S.processContact] = g.dec(m[S.processContact])
    m[S.objectDistanceLo] = g.nz(m[S.K])
    g.a = m[S.collisionDriver] = g.nz(m[objectNumber])


@routine()
def MovePlayer(g):
    """Move the player's car one segment forward (C clear) or back (C set),
    relative to the way it is facing."""
    m = g.m
    g.x = g.nz(m[S.currentPlayer])
    g.a = g.nz(g.ror(g.a) ^ m[S.directionFacing])
    if g.n:
        MoveObjectBack(g)
    else:
        MoveObjectForward(g)


@routine()
def MovePlayerOnTrack(g):
    """Set the player's racing line and progress within the current
    segment, and whether the car is drifting."""
    m = g.m
    g.c = 1
    g.a = g.sbc(m[S.edgeYawAngle], m[S.playerHeading])
    g.jsr_site(S.MovePlayerOnTrack + 5, Absolute8Bit)      # (HookFlipAbsolute)
    a = g.a
    g.cmp(a, 64)
    m[S.playerPastSegment] = g.ror(m[S.playerPastSegment])
    if g.n:
        a = g.nz(a ^ 0x7F)
        g.c = 0
        a = g.adc(a, 1)
    pushed1 = a
    g.a, g.y = a, 186
    GetCarInSegment(g)
    a = g.a
    g.x = g.nz(m[S.edgeSegmentPointer])
    g.cmp(g.x, 40)
    if g.c:
        a = g.nz(a ^ 0xFF)
    g.x = g.nz(m[S.currentPlayer])
    g.bit(a, m[S.directionFacing])
    g.a = a
    Absolute8Bit(g)
    pushed2 = a = g.a
    a = g.sbc(a, m[S.carRacingLine + g.x])  # (no SEC: the carry Absolute8Bit left)
    if not g.c:
        a = g.nz(a ^ 0xFF)
    g.cmp(a, 22)
    if g.c and extras.REVSPLUS_DRIFT:
        # Revs+ (JSR SetPlayerDriftSup): no drift in a section's first three
        # segments
        g.cmp(g.nz(m[S.objSectionSegmt + g.x]), 3)
    m[S.playerDrift] = g.ror(m[S.playerDrift])
    m[S.carRacingLine + g.x] = g.nz(pushed2)
    a = g.nz(g.nz(pushed1) ^ 0xFF)
    g.c = 0
    g.a = g.adc(a, 65)
    g.y = 136
    GetCarInSegment(g)
    a = g.asl(g.asl(g.a))
    g.bit(a, m[S.playerPastSegment])
    if not g.n:
        a = g.nz(a ^ 0xFF)
    g.a = m[S.carProgress + g.x] = a


@routine("GetObjPitchAngle", offset=-2)
def GetObjPitchAngle_minus2(g):
    """GetObjPitchAngle with Y = 0 (yPlayerCoord)."""
    g.y = g.nz(0)
    GetObjPitchAngle(g)


@routine()
def GetObjPitchAngle(g):
    """Set LL and A to the pitch angle of the object whose y-coordinate is
    at ySegmentCoordI + X, relative to yPlayerCoord + Y, with scaleUp and
    scaleDown for its size. C is set if it is off screen."""
    m = g.m
    x, y = g.x, g.y
    g.c = 1
    m[S.QQ] = g.sbc(m[S.ySegmentCoordILo + x], m[S.yPlayerCoordHi + y])
    a = m[S.WW] = g.sbc(m[S.ySegmentCoordIHi + x], m[S.yPlayerCoordTop + y])
    if g.n:                                 # |y-delta|
        g.c = 1
        m[S.QQ] = g.sbc(0, m[S.QQ])
        a = g.sbc(0, m[S.WW])
    for _ in range(3):
        a = g.lsr(a)
        m[S.QQ] = g.ror(m[S.QQ])
    m[S.TT] = a
    g.cmp(a, m[S.L])
    visible = not g.c
    if g.c and g.z:
        a = m[S.QQ]
        g.cmp(a, m[S.K])
        visible = not g.c
    if not visible:
        g.a = a
        g.c = 1
        return
    y = 0
    a = g.nz(m[S.L])
    while True:                             # scale (L K) up until bit 7 of L is set,
        m[S.K] = g.asl(m[S.K])              # and the y-delta with it
        a = g.rol(a)
        if g.c:
            break
        m[S.QQ] = g.asl(m[S.QQ])
        m[S.TT] = g.rol(m[S.TT])
        y = g.inc(y)
    a = m[V] = g.ror(a)
    m[S.scaleDown] = y
    y = g.nz(a)
    m[S.scaleUp] = g.nz(m[S.divideX - 128 + y])
    m[T] = g.nz(m[S.QQ])
    g.a, g.y = g.nz(m[S.TT]), y
    Divide16x16(g)
    a = g.nz(m[T])
    g.cmp(a, 128)
    if g.c:
        g.a = a
        return
    g.bit(a, m[S.WW])
    if g.n:
        g.c = 1
        a = g.sbc(60, m[T])
    else:
        g.c = 0
        a = g.adc(a, 60)
    g.c = 1
    g.a = m[S.LL] = g.sbc(a, m[S.playerPitchAngle])
    g.c = 0


@routine()
def CheckForCrash(g):
    """If the car is well off the track: spin out (squealing the tyres) if
    the track is not behind it, or crash into the fence if it is (show the
    fence, make the crash sound, stop the car and the engine)."""
    m = g.m
    a = g.nz(m[S.edgeDistanceHi])
    g.cmp(a, 2)
    if not g.c:
        g.a = a
        return
    g.a = g.nz(m[S.edgeYawAngle])
    Absolute8Bit(g)
    g.cmp(g.a, 96)
    if not g.c:                             # spin out on the grass
        g.a = g.nz(20)
        g.bit(g.a, m[S.spinYawAngleTop])    # spin the way we are spinning
        Absolute8Bit(g)
        SquealTyres(g)
        return
    m[S.crashedIntoFence] = g.dec(m[S.crashedIntoFence])
    m[S.horizonLine] = g.inc(m[S.horizonLine])
    DrawFence(g)
    FlushSoundBuffers(g)
    g.a = 4
    MakeSound_minus3(g)
    g.a = g.nz(0)
    x = g.nz(30)
    while True:
        m[S.xPlayerSpeedHi + x] = 0
        x = g.dec(x)
        if g.n:
            break
    m[S.engineStatus] = m[S.yGravityDelta] = m[S.soundRevCount] = m[S.soundRevTarget] = 0
    m[S.heightAboveTrack] = g.nz(127)
    g.a = m[S.oddsOfEngineStart] = g.nz(31)
    g.x = x


@routine("GetObjYawAngle", offset=-2)
def GetObjYawAngle_minus2(g):
    """GetObjYawAngle with Y = 0 (xPlayerCoord)."""
    g.y = g.nz(0)
    GetObjYawAngle(g)


@routine()
def GetObjYawAngle(g):
    """Set (JJ II) to the yaw angle of segment coordinate X from the
    player coordinate at offset Y, (J I) and (H G) to the larger and smaller
    axis deltas, and M to the smaller angle (0 to 255 for 0 to 45 degrees)."""
    m = g.m
    x, y = g.x, g.y
    g.c = 1
    m[S.PP] = g.sbc(m[S.xSegmentCoordILo + x], m[S.xPlayerCoordHi + y])
    a = m[S.VV] = g.sbc(m[S.xSegmentCoordIHi + x], m[S.xPlayerCoordTop + y])
    if g.n:
        g.c = 1
        m[S.PP] = g.sbc(0, m[S.PP])
        a = g.sbc(0, m[S.VV])
    m[S.SS] = a
    g.c = 1
    m[S.RR] = g.sbc(m[S.zSegmentCoordILo + x], m[S.zPlayerCoordHi + y])
    a = m[S.GG] = g.sbc(m[S.zSegmentCoordIHi + x], m[S.zPlayerCoordTop + y])
    if g.n:
        g.c = 1
        m[S.RR] = g.sbc(0, m[S.RR])
        a = g.sbc(0, m[S.GG])
    m[S.UU] = a
    g.cmp(a, m[S.SS])
    if not g.c:
        x_larger = True
    elif not g.z:
        x_larger = False
    else:
        g.cmp(g.nz(m[S.RR]), m[S.PP])
        x_larger = not g.c
    if x_larger:                            # rotn3
        m[S.H] = g.nz(m[S.UU])
        m[S.G] = g.nz(m[S.RR])
        m[S.I] = g.nz(m[S.PP])
        a = m[S.J] = g.nz(m[S.SS])
        return _yaw_divide(g, a, S.PP, S.RR, S.UU, part2=True)
    saved = g.php()                         # rotn4
    m[S.H] = g.nz(m[S.SS])
    m[S.G] = g.nz(m[S.PP])
    m[S.I] = g.nz(m[S.RR])
    a = m[S.J] = g.nz(m[S.UU])
    g.plp(saved)
    if g.z:
        return _yaw_diagonal(g)
    _yaw_divide(g, a, S.RR, S.PP, S.SS, part2=False)


def _yaw_divide(g, a, big_lo, small_lo, small_hi, part2):
    """GetObjYawAngle parts 2 and 4: scale the deltas up, divide, and look
    up the arctan. Part 2 is for |x-delta| > |z-delta|, part 4 the other."""
    m = g.m
    while True:
        m[big_lo] = g.asl(m[big_lo])
        a = g.rol(a)
        if g.c:
            break
        m[small_lo] = g.asl(m[small_lo])
        m[small_hi] = g.rol(m[small_hi])
    a = m[S.V] = g.ror(a)
    m[S.T] = g.nz(m[small_lo])
    a = g.nz(m[small_hi])
    g.cmp(a, m[S.V])
    if g.z:
        return _yaw_diagonal(g)
    g.a = a
    Divide16x16(g)
    m[S.II] = g.nz(0)
    g.y = g.nz(m[S.T])
    a = m[S.M] = g.nz(m[S.arctanY + g.y])
    for _ in range(3):
        a = g.lsr(a)
        m[S.II] = g.ror(m[S.II])
    m[S.JJ] = a
    g.nz(m[S.VV] ^ m[S.GG])
    if g.n != part2:                        # (part 2 negates when the signs match)
        g.c = 1
        m[S.II] = g.sbc(0, m[S.II])
        m[S.JJ] = g.sbc(0, m[S.JJ])
    if part2:
        a = g.nz(64)
        g.bit(a, m[S.VV])
        if g.n:
            a = g.nz(0xC0)
    else:
        a = g.nz(0)
        g.bit(a, m[S.GG])
        if g.n:
            a = g.nz(0x80)
    g.c = 0
    g.a = m[S.JJ] = g.adc(a, m[S.JJ])


def _yaw_diagonal(g):
    """GetObjYawAngle part 3: |x-delta| = |z-delta|, a diagonal."""
    m = g.m
    m[S.M] = g.nz(255)
    a = m[S.II] = g.nz(0)
    g.bit(a, m[S.VV])
    if g.n:
        g.bit(a, m[S.GG])
        a = 0xA0 if g.n else 0xE0
    else:
        g.bit(a, m[S.GG])
        a = 0x60 if g.n else 0x20
    g.a = m[S.JJ] = g.nz(a)


@routine()
def GetSegmentYawAngle(g):
    """The yaw angle of segment coordinate X (from xPlayerCoord), stored in
    the verge buffer at segmentListPointer, with its distance in (L K)."""
    GetObjYawAngle_minus2(g)
    g.y = g.nz(g.m[S.segmentListPointer])
    GetSectionYawAngle(g)                   # (the 6502 code falls through)


@routine("GetObjectAngles", offset=-2)
def GetObjectAngles_minus2(g):
    """GetObjectAngles for the coordinates in xCoord2 (X = &FD)."""
    g.x = g.nz(0xFD)
    GetObjectAngles(g)


@routine()
def GetObjectAngles(g):
    """Set object objectNumber's type (A), yaw angle, contact with the
    player, pitch angle and size, from segment coordinate X."""
    m = g.m
    m[S.objectType] = g.a
    GetObjYawAngle_minus2(g)
    g.y = y = g.nz(m[objectNumber])
    m[S.objYawAngleLo + y] = g.nz(m[S.II])
    g.a = m[S.objYawAngleHi + y] = g.nz(m[S.JJ])
    CheckForContact_minus2(g)
    GetObjPitchAngle_minus2(g)
    SetObjectDetails(g)                     # (the 6502 code falls through)


@routine()
def BuildRoadSign(g):
    """Place the road sign for the player's track section (or the next one,
    if that sign has been passed) as object 23."""
    m = g.m
    x = g.nz(m[S.currentPlayer])
    y = g.nz(m[S.objTrackSection + x])
    a = g.lsr(g.lsr(g.lsr(g.lsr(m[S.trackSectionData + y]))))
    m[S.thisSignNumber] = a
    g.cmp(a, m[S.previousSignNumber])
    if g.z:
        a = g.nz(g.adc(a, 0) & 15)          # (C is set: the next sign)
    g.x = g.nz(a)
    g.y = g.nz(2)
    m[S.W] = 2
    # The tables are read through the instructions' operands, as the extra
    # tracks point them at their own (sign1+6, +14, +22, +28 and +38)
    for axis, operand in ((2, 6), (4, 14), (2, 22)):
        g.y = g.nz(axis)
        g.a = g.nz(m[g.code16(S.sign1 + operand) + g.x])
        AddScaledVector(g)
    g.c = 0
    m[S.objectType] = g.adc(g.nz(g.nz(m[g.code16(S.sign1 + 28) + g.x]) & 7), 7)
    g.y = g.nz(g.nz(m[g.code16(S.sign1 + 38) + g.x]) & 0xF8)
    g.x = g.nz(0xFD)
    GetSectionCoord(g)
    g.y = g.nz(6)
    GetObjYawAngle(g)
    m[S.objYawAngleLo + 23] = g.nz(m[S.II])
    a = m[S.objYawAngleHi + 23] = g.nz(m[S.JJ])
    g.c = 1
    g.a = g.sbc(a, m[S.playerYawAngleHi])
    Absolute8Bit(g)
    a = g.a
    g.cmp(a, 64)
    if g.c:                                 # well behind us: on to the next sign
        g.y = g.nz(m[S.thisSignNumber])
        m[S.previousSignNumber] = g.y
    g.y = g.nz(37)
    g.cmp(a, 110)
    if g.c:
        g.y = g.nz(80)
    g.a = g.nz(23)
    m[objectNumber] = 23
    CheckForContact(g)
    g.y = g.nz(6)
    GetObjPitchAngle(g)
    SetObjectDetails(g)


@routine()
def GetSectionAngles(g):
    """Update the yaw and pitch angles of the six entries in the track
    section list (both verges), adding the newly fetched section, and the
    horizon line and its entry."""
    m = g.m
    g.a = g.nz(m[S.newSectionFetched])
    if not g.z:
        ShuffleSectionList(g)
        g.a = g.nz(0)
        m[S.newSectionFetched] = 0
    g.y = g.nz(m[S.sectionListStart])
    g.cmp(g.y, 6)
    if g.z:
        return
    g.y = g.nz(m[S.sectionListValid])
    g.cmp(g.y, 6)
    if not g.z:
        # BEQ gsec3 skips the entry at sectionListPointer; Donington Park and
        # Snetterton make it BEQ +0, so every entry is spun
        skip_pointer = g.code(S.gsec2 + 3) != 0
        while True:                         # spin the valid entries
            g.cmp(g.y, m[S.sectionListPointer])
            if not g.z or not skip_pointer:
                m[T] = g.y
                g.c = 0
                g.y = g.nz(g.adc(g.nz(g.y), 40))
                SpinTrackSection(g)
                g.y = g.nz(m[T])
                SpinTrackSection(g)
            g.y = g.inc(g.y)
            g.cmp(g.y, 6)
            if g.c:
                break
    # Part 2: the number of the track section at sectionListPointer
    g.c = 1
    a = g.sbc(6, m[S.sectionListPointer])
    a = g.asl(g.asl(g.asl(a)))
    g.bit(a, m[S.directionFacing])
    if g.n:
        m[T] = a
        g.c = 0
        a = g.adc(m[S.objTrackSection + 23], 8)
        g.c = 1
        a = g.sbc(a, m[T])
        if not g.c:
            a = g.adc(a, m[S.trackSectionCount])
    else:
        g.c = 0
        a = g.adc(a, m[S.objTrackSection + 23])
        g.cmp(a, m[S.trackSectionCount])
        if g.c:
            a = g.sbc(a, m[S.trackSectionCount])
    # Part 3: its angles, inner (right) verge then outer (left)
    y = g.nz(a)
    m[S.thisSectionNumber] = y
    x = g.nz(m[S.sectionListPointer])
    while True:
        m[S.sectionCounter] = x
        g.x, g.y = g.nz(0xFD), y
        GetSectionCoord(g)
        GetObjYawAngle_minus2(g)
        g.y = g.nz(m[S.sectionCounter])
        g.bit(g.a, m[S.directionFacing])
        if g.n:
            g.y = g.nz(g.nz(g.y) ^ 40)
        GetSectionYawAngle(g)
        x = g.x = g.nz(m[S.sectionCounter])
        g.cmp(x, 40)
        if not g.c:
            g.x = g.nz(0xFD)
            GetObjPitchAngle_minus2(g)
            x = g.x = g.nz(m[S.sectionCounter])
            a = g.nz(m[S.LL])
            m[S.yVergeRight + x] = a
            m[S.yVergeLeft + x] = a
            g.a = a
            g.cmp(a, m[S.horizonLine])
            if g.c:
                higher = not g.z
                if not higher:
                    g.cmp(x, m[S.horizonListIndex])
                    higher = g.c
                if higher:
                    m[S.horizonLine] = a
                    m[S.horizonListIndex] = x
        g.c = 0
        a = g.adc(g.nz(x), 40)
        g.cmp(a, 60)
        if g.c:
            break
        x = g.nz(a)
        g.c = 0
        y = g.nz(g.adc(g.nz(m[S.thisSectionNumber]), 3))
    g.x = g.dec(g.nz(m[S.sectionListPointer]))
    SetSectionPointers(g)
    # LDA #7: the extra tracks' HookSectionFrom changes the 7 per section
    n = g.cv.section_angles_limit
    g.a = g.nz(n)
    g.cmp(n, m[S.prevHorizonIndex])
    if not g.c:
        m[S.horizonLine] = n


@routine()
def GetSegmentAngles(g):
    """Work from segment coordinate X towards the player, storing each
    segment's yaw and pitch angles and verge data in the verge buffer from
    entry A, and noting the nearest segment's distance (edgeDistance) and
    direction (edgeYawAngle)."""
    m = g.m
    m[S.segmentListPointer] = g.a
    g.a = g.nz(0)
    m[S.segmentCounter] = 0
    step = "gseg1"
    while True:
        if step == "gseg1":
            GetSegmentYawAngle(g)
            g.cmp(g.a, m[S.edgeDistanceHi])
            if not g.c:
                nearer = True
            elif not g.z:
                nearer = False
            else:
                g.a = g.nz(m[S.edgeDistanceLo])
                g.cmp(g.a, m[S.K])
                nearer = g.c
            if nearer:                      # gseg2: the nearest segment so far
                m[S.edgeDistanceHi] = g.nz(m[S.L])
                m[S.edgeDistanceLo] = g.nz(m[S.K])
                m[S.edgeSegmentNumber] = g.nz(m[S.segmentCounter])
                g.y = g.nz(m[S.segmentListPointer])
                m[S.edgeSegmentPointer] = g.y
                g.a = m[S.edgeYawAngle] = g.nz(m[S.xVergeRightHi + g.y])
            GetObjPitchAngle_minus2(g)      # gseg3
            if g.c:
                step = "gseg4"
            elif not g.n:
                step = "gseg10"
            else:
                step = "gseg4"
        if step == "gseg4":
            # Part 2: not visible, so try a segment a quarter of the size
            g.a = g.nz(m[S.segmentCounter])
            if g.z:
                return
            g.a = g.nz(0)
            m[U] = 0
            y = g.nz(m[S.prevSegmentOffset])
            x = g.x
            m[S.W] = x
            while True:                     # gseg6: a quarter of the way along
                g.c = 1
                m[T] = g.sbc(m[S.xSegmentCoordILo + x], m[S.xSegmentCoordILo + y])
                a = g.sbc(m[S.xSegmentCoordIHi + x], m[S.xSegmentCoordIHi + y])
                g.c = 1 if g.n else 0
                saved = g.php()
                a = g.ror(a)
                m[T] = g.ror(m[T])
                g.plp(saved)
                a = g.ror(a)
                m[T] = g.ror(m[T])
                m[V] = a
                x = g.nz(m[U])
                g.c = 0
                m[S.xCoord1Lo + x] = g.adc(m[S.xSegmentCoordILo + y], m[T])
                g.a = m[S.xCoord1Hi + x] = g.adc(m[S.xSegmentCoordIHi + y], m[V])
                x = g.inc(x)
                g.cmp(x, 3)
                if g.z:
                    break
                m[U] = x
                x = g.nz(m[S.W])
                y = g.inc(y)
                x = g.inc(x)
                m[S.W] = x
            g.x, g.y = g.nz(0xFA), y        # gseg8
            GetSegmentYawAngle(g)
            GetObjPitchAngle_minus2(g)
            if g.c:
                return
            g.x = g.nz(m[S.prevSegmentOffset])
            m[S.markerNumber] = g.nz(m[S.markersToDraw])
            GetVergeAndMarkers(g)
            g.a = m[S.markersToDraw] = g.nz(m[S.markerNumber])
            m[S.segmentListPointer] = g.inc(m[S.segmentListPointer])
            return
        if step == "gseg10":
            # Part 3: a visible segment
            GetVergeAndMarkers(g)
            g.a = g.nz(m[S.segmentCounter])
            g.cmp(g.a, m[S.edgeSegmentNumber])
            if not (g.z or not g.c):
                g.y = g.nz(m[S.segmentListPointer])
                a = g.nz(m[S.xVergeRightHi + g.y])
                if g.n:
                    a = g.nz(a ^ 0xFF)
                g.cmp(a, 20)
                if g.c:                     # off the side of the screen
                    a = g.nz(m[S.xVergeRightHi - 1 + g.y])
                    if g.n:
                        a = g.nz(a ^ 0xFF)
                    g.a = a
                    g.cmp(a, 20)
                    if g.code(S.gseg13 - 5) == 0x4C:
                        # BCS gseg16 : JMP gseg4 is JMP HookFieldOfView in the
                        # extra tracks, which returns or goes on at gseg13
                        from . import extra_tracks
                        if extra_tracks.jump_to(g, g.code16(S.gseg13 - 4)) != "gseg13":
                            return
                        a = g.a                 # (the hook may have loaded A)
                    else:
                        if g.c:
                            return
                        step = "gseg4"
                        continue
                g.a = a
            x = g.x                         # gseg13: on to the next segment
            m[S.prevSegmentOffset] = x
            m[S.segmentListPointer] = g.inc(m[S.segmentListPointer])
            m[S.segmentCounter] = g.inc(m[S.segmentCounter])
            g.y = g.nz(m[S.segmentCounter])
            g.cmp(g.y, 18)
            if g.c:
                return
            m[T] = g.nz(m[S.segmentStep + g.y])
            g.c = 1
            a = g.sbc(g.nz(x), m[S.segmentOffset])
            g.cmp(a, m[T])
            if g.c:
                a = g.nz(x)
            else:
                g.c = 0
                a = g.adc(g.nz(x), 120)
            g.c = 1
            g.a = g.sbc(a, m[T])
            g.x = g.nz(g.a)
            step = "gseg1"


@routine()
def MoveCars(g):
    """Move the computer drivers' cars: change each car's speed for the
    track section and race conditions, move it along the track, and steer
    it along its racing line."""
    m = g.m
    g.a = g.nz(m[S.raceStarting])
    if g.n:
        return
    x = g.nz(20)
    y = g.y
    step = "mcar20"
    while True:
        if step == "mcar1":
            g.a = g.nz(m[S.carStatus + x])
            step = "mcar8" if g.n else "flag"
        if step == "flag":
            y = g.nz(m[S.objTrackSection + x])
            a = g.nz(m[S.trackSectionFlag + y])
            if g.n:                         # a section with a maximum speed
                g.cmp(g.nz(m[S.carSpeedHi + x]), m[S.carSectionSpeed + x])
                step = "mcar11" if g.c else "mcar3"
            else:
                a = g.lsr(a)
                if g.c:
                    step = "mcar3"
                else:
                    a = m[S.carSectionSpeed + x] = g.nz(m[S.trackDriverSpeed + y])
                    g.c = 0
                    a = g.sbc(a, m[S.carSpeedHi + x])
                    if g.c:
                        step = "mcar3"
                    else:
                        a = m[T] = g.nz(g.lsr(g.lsr(a)) | 0xC0)
                        g.c = 1
                        a = g.sbc(m[S.objSectionSegmt + x], m[S.trackSectionTurn + y])
                        if g.c:
                            step = "mcar11"
                        else:
                            g.cmp(a, m[T])
                            step = "mcar8" if g.c else "mcar3"
            g.a = a
        if step == "mcar3":
            a = g.nz(m[S.carSpeedHi + x])
            g.cmp(a, 60)
            if not g.c:
                a = g.nz(22)
            m[T] = a
            a = g.nz(g.nz(m[S.carStatus + x]) & 0x40)
            if not g.z:
                a = g.nz(5)
            g.c = 0
            a = g.adc(a, m[S.driverSpeed + x])
            g.bit(a, m[S.raceStarted])
            if g.n:
                a = g.sbc(a, m[S.trackRaceSlowdown])
            y = g.nz(0)
            g.c = 1
            a = g.sbc(a, m[T])
            if not g.c:
                y = g.dec(y)
            m[U] = y
            step = "mcar9"
        if step == "mcar8":
            m[U] = g.nz(0xFF)
            a = g.nz(0)
            step = "mcar9"
        if step == "mcar9":
            a = g.asl(a)
            m[U] = g.rol(m[U])
            a = g.asl(a)
            m[U] = g.rol(m[U])
            g.c = 0
            m[S.carSpeedLo + x] = g.adc(a, m[S.carSpeedLo + x])
            a = g.adc(g.nz(m[U]), m[S.carSpeedHi + x])
            g.cmp(a, 190)
            if g.c:
                a = g.nz(0)
                m[S.carSpeedLo + x] = 0
            m[S.carSpeedHi + x] = a
            step = "mcar11"
        if step == "mcar11":
            g.a = g.nz(1)
            m[V] = 1
            while True:                     # mcar12: move it on, twice
                g.c = 0
                g.a = m[S.carProgress + x] = g.adc(g.nz(m[S.carSpeedHi + x]), m[S.carProgress + x])
                if g.c:
                    g.x, g.y = x, y
                    MoveObjectForward(g)
                    x, y = g.x, g.y
                m[V] = g.dec(m[V])
                if g.n:
                    break
            # Part 2: steering
            a = g.asl(g.nz(m[objectStatus + x]))
            if g.c:
                step = "mcar20"
            elif g.n:
                step = "mcar17"
            else:
                step = "mcar17"
                if g.nz(g.nz(m[S.carSteering + x]) & 0x40):
                    g.nz(m[S.carRacingLine + x] ^ m[S.carSteering + x])
                    if g.n:
                        a = g.nz(m[S.carRacingLine + x])
                        if g.n:
                            g.cmp(a, 236)
                            if g.c:
                                m[S.carRacingLine + x] = g.dec(m[S.carRacingLine + x])
                                step = "mcar20"
                            else:
                                g.cmp(a, 226)
                                step = "mcar17" if not g.c else "mcar20"
                        else:
                            g.cmp(a, 20)
                            if not g.c:
                                m[S.carRacingLine + x] = g.inc(m[S.carRacingLine + x])
                                step = "mcar20"
                            else:
                                g.cmp(a, 30)
                                step = "mcar20" if not g.c else "mcar17"
            g.a = a
        if step == "mcar17":
            a = g.nz(g.nz(m[S.carSteering + x]) & 0xBF)
            g.c = 0
            if g.n:
                a = g.adc(g.nz(a ^ 0x7F), m[S.carRacingLine + x])
                if g.c:
                    m[S.carRacingLine + x] = a
            else:
                a = g.adc(a, m[S.carRacingLine + x])
                if not g.c:
                    m[S.carRacingLine + x] = a
            g.a = a
            step = "mcar20"
        if step == "mcar20":
            x = g.dec(x)
            if g.n:
                g.x, g.y = x, y
                return
            g.cmp(x, m[S.currentPlayer])
            if g.z:
                continue
            step = "mcar1"


@routine()
def GetTrackAndMarkers(g):
    """Work out the angles of the track sections and of both verges'
    segments ahead, the corner markers, the horizon line and the width of
    the track at the horizon."""
    m = g.m
    g.a = g.nz(0)
    m[S.horizonLine] = 0
    GetSectionAngles(g)
    g.a = m[S.edgeDistanceHi] = g.nz(255)
    g.a = m[S.edgeSegmentNumber] = g.nz(13)
    g.a = g.nz(0)
    GetSegmentDetails(g)                    # the right verge
    g.a = g.nz(6)
    GetSegmentAngles(g)
    g.a = m[S.segmentListRight] = g.nz(m[S.segmentListPointer])
    g.a = g.nz(0x80)
    GetSegmentDetails(g)                    # the left verge
    g.a = g.nz(46)
    GetSegmentAngles(g)
    a = g.nz(m[S.horizonListIndex])
    g.cmp(a, 40)
    if g.c:
        g.c = 1
        a = m[S.horizonListIndex] = g.sbc(a, 40)
    y = g.nz(a)
    m[S.prevHorizonIndex] = y
    a = g.nz(m[S.horizonLine])
    g.cmp(a, 79)
    if g.c:
        a = m[S.horizonLine] = g.nz(78)
    m[S.yVergeRight + y] = a                # gtrm2
    if g.code(S.gtrm2 + 3) == 0x20:
        # STA yVergeLeft,Y is JSR HookFixHorizon in the extra tracks
        # (revs/game/extra_tracks.py), which also sets up DrawObject
        g.a, g.y = a, y
        g.jsr(routine_at(g.code16(S.gtrm2 + 4)))
    else:
        m[S.yVergeLeft + y] = a
        g.y = y
    gtrm2_plus6(g)


def gtrm2_plus6(g):
    """GetTrackAndMarkers from gtrm2+6 (also called by the extra tracks'
    HookFlattenHills): horizonTrackWidth = |xVergeRightHi - xVergeLeftHi| / 2
    for verge buffer entry Y, or, in the extra tracks, 80% of it."""
    m = g.m
    y = g.y
    g.c = 1
    g.a = g.sbc(m[S.xVergeRightHi + y], m[S.xVergeLeftHi + y])
    g.jsr_site(S.gtrm2 + 13, Absolute8Bit)  # (Hook80Percent)
    if g.code(S.gtrm2 + 16) != 0xEA:        # LSR A (a NOP in the extra tracks)
        g.a = g.lsr(g.a)
    m[S.horizonTrackWidth] = g.a


@routine()
def BuildVisibleCar(g):
    """Build the car of the driver in race position X if it is within 40
    segments ahead, steering it as the track demands; otherwise hide it."""
    m = g.m
    a = m[S.thisDriver] = m[objectNumber] = g.nz(m[S.driversInOrder + g.x])
    g.x = g.nz(a)
    g.y = g.nz(23)
    g.c = 1
    CompareSegments(g)
    hide = True
    if not g.c:
        g.nz(g.a ^ m[S.directionFacing])
        if not g.n:
            g.a = g.nz(m[T])
            Absolute8Bit(g)
            m[T] = g.a
            g.cmp(g.a, 40)
            hide = g.c
    if hide:
        return HideObject(g)
    a = g.asl(g.a)
    g.c = 0
    a = g.nz(g.adc(a, m[T]) ^ 0xFF)
    g.c = 1
    a = g.adc(a, m[S.frontSegmentIndex])
    if g.n:
        g.c = 0
        a = g.adc(a, 120)
    g.y = g.nz(a)
    x = g.x
    g.a = g.nz(g.nz(m[S.carStatus + x]) & 0x10)
    if g.z:
        g.a = g.nz(m[S.carSpeedHi + x])
        g.cmp(g.a, 50)
        if g.c:
            g.a = m[S.carSteering + x] = g.nz(m[S.segmentSteering + g.y])
    BuildCarObjects(g)                      # (branches to, or falls through)


def _car_axis(g, x):
    """BuildCarObjects: (A V) = VV+X * U / 256, signed."""
    m = g.m
    g.a = m[V] = g.nz(0)
    a = g.nz(m[S.VV + x])
    if g.n:
        g.c = 0
        g.a = g.adc(g.nz(a ^ 0xFF), 1)
        Multiply8x8(g)
        g.c = 0
        g.a = g.adc(g.nz(g.a ^ 0xFF), 1)
        if not g.c:
            m[V] = g.dec(m[V])
    else:
        g.a = a
        Multiply8x8(g)


@routine()
def BuildCarObjects(g):
    """Work out the 3D coordinates of driver X's car from its progress
    along segment Y / 3 and its racing line, and its angles; for the car
    just ahead of us, close up, build its four objects."""
    m = g.m
    y = g.y
    a = m[S.vectorNumber] = g.nz(m[S.segmentVector + y])
    m[T] = y
    y = g.nz(a)
    m[S.TT] = g.nz(m[S.carProgress + g.x])
    m[S.UU] = g.nz(m[S.carRacingLine + g.x])
    m[S.VV] = g.nz(m[S.xTrackSegmentI + y])
    m[S.VV + 1] = g.nz(m[S.yTrackSegmentI + y])
    m[S.VV + 2] = g.nz(m[S.zTrackSegmentI + y])
    x = g.nz(0)
    m[U] = g.nz(m[S.TT])
    y = g.nz(m[T])
    while True:                             # along the inside edge of the track
        g.x = x
        _car_axis(g, x)
        g.c = 0
        m[S.xCoord2Lo + x] = g.adc(g.a, m[S.xSegmentCoordILo + y])
        a = g.nz(m[S.xSegmentCoordIHi + y])
        saved = g.php()
        g.cmp(x, 1)
        if g.z:
            # the y-coordinate, mod 8192 (AND #31; AND #&FF on the Nurburgring)
            a = g.nz(a & g.code(S.bcar3 + 16))
        g.plp(saved)
        m[S.xCoord2Hi + x] = g.adc(a, m[V])
        y = g.inc(y)
        x = g.inc(x)
        g.cmp(x, 3)
        if g.z:
            break
    # Part 2: out across the track by the racing line, and up off it
    y = g.nz(m[S.vectorNumber])
    m[S.VV] = g.nz(m[S.xTrackSegmentO + y])
    m[S.VV + 2] = g.nz(m[S.zTrackSegmentO + y])
    x = g.nz(0)
    m[U] = g.nz(m[S.UU])
    while True:
        g.x = x
        _car_axis(g, x)
        a = g.asl(g.a)
        m[V] = g.rol(m[V])
        a = g.asl(a)
        m[V] = g.rol(m[V])
        g.c = 0
        m[S.xCoord2Lo + x] = g.adc(a, m[S.xCoord2Lo + x])
        m[S.xCoord2Hi + x] = g.adc(g.nz(m[S.xCoord2Hi + x]), m[V])
        x = g.inc(g.inc(x))
        g.cmp(x, 4)
        if g.z:
            break
    g.c = 0
    g.a = m[S.yCoord2Lo] = g.adc(g.nz(m[S.yCoord2Lo]), 144)
    if g.c:
        m[S.yCoord2Hi] = g.inc(m[S.yCoord2Hi])
    # Part 3: its angles, and its four objects if it is the car just ahead
    g.x, g.y = x, y
    g.a = g.nz(4)
    GetObjectAngles_minus2(g)
    x = g.x = g.nz(m[S.thisDriver])
    a = g.nz(m[S.objectDistanceHi])
    g.cmp(a, 3)
    if g.c:                                 # bcar11: too far for four objects
        g.cmp(a, 5)
        if g.c:
            a = g.nz(m[objectStatus + x])
            if not g.n:
                m[objectStatus + x] = g.inc(m[objectStatus + x])
                g.a = a
                return
        g.a = a
        g.x = g.nz(m[S.thisDriver])
        return
    g.a = g.nz(m[S.thisPosition])
    g.cmp(g.a, m[S.positionAhead])
    if g.z:
        g.nz(m[objectStatus + x])
        if not g.n:
            m[objectStatus + x] = g.dec(m[objectStatus + x])
        g.y = g.nz(m[S.vectorNumber])
        GetSegmentVector(g)
        HalveCoordinate(g)
        g.y = g.nz(0xFD)
        g.x = g.nz(0xFA)
        AddVectors(g)                       # front tyres
        HalveCoordinate(g)
        g.x = g.nz(0xF4)
        AddVectors(g)                       # body and helmet
        HalveCoordinate(g)
        g.x = g.nz(0xFD)
        AddVectors(g)                       # rear tyres
        for number, kind, coord in ((20, 2, None), (21, 1, 0xF4), (22, 0, 0xFA)):
            g.a = m[objectNumber] = g.nz(number)
            g.a = g.nz(kind)
            if coord is None:
                GetObjectAngles_minus2(g)
            else:
                g.x = g.nz(coord)
                GetObjectAngles(g)
    g.x = g.nz(m[S.thisDriver])


@routine()
def BuildPlayerCar(g):
    """Build the player's car: its 3D coordinates (copied to xPlayerCoord)
    from its own segment, then its yaw angle from the segment ahead."""
    m = g.m
    g.x = g.nz(m[S.currentPlayer])
    m[S.thisDriver] = m[objectNumber] = g.x
    g.y = g.nz(m[S.playerSegmentIndex])
    BuildCarObjects(g)
    x = 2
    while True:
        m[S.xPlayerCoordHi + x] = g.nz(m[S.xCoord2Lo + x])
        m[S.xPlayerCoordTop + x] = g.nz(m[S.xCoord2Hi + x])
        x = g.dec(x)
        if g.n:
            break
    g.c = 0
    a = g.adc(g.nz(m[S.playerSegmentIndex]), 3)
    g.cmp(a, 120)
    if g.c:
        a = g.nz(0)
    g.y = g.nz(a)
    g.x = g.nz(m[S.thisDriver])
    BuildCarObjects(g)
    m[S.playerYawAngleLo] = g.nz(m[S.objYawAngleLo + g.x])
    g.a = m[S.playerYawAngleHi] = g.nz(g.nz(m[S.objYawAngleHi + g.x]) ^ m[S.directionFacing])


@routine()
def ProcessContact(g):
    """If there has been contact with another car (processContact), push
    that car off the track if it was hard enough during a race, speed it up
    if it was behind us, and squeal the tyres with a yaw push in the
    direction of the contact."""
    m = g.m
    g.a = g.nz(m[S.processContact])
    if g.z:
        return                              # (DrawObjectEdge-1 is an RTS)
    g.a = m[S.processContact] = g.nz(0)
    g.c = 1
    m[V] = g.ror(m[V])
    g.c = 1
    g.a = g.sbc(37, m[S.objectDistanceLo])
    if not g.c:
        g.a = g.nz(5)
    g.a = m[U] = g.asl(g.a)                 # cont1
    g.x = g.nz(m[S.collisionDriver])
    g.y = g.nz(m[S.currentPlayer])
    g.cmp(g.a, 40)
    if g.c:
        g.a = g.nz(m[S.raceStarted])
        if g.n:
            g.jsr(PushCarOffTrack)
    g.c = 1                                 # cont2
    g.a = g.sbc(m[S.objYawAngleHi + g.x], m[S.playerYawAngleHi])
    g.a = g.asl(g.asl(g.a))
    saved = g.php()
    g.a = g.nz(m[S.carSpeedHi + g.y])
    g.cmp(g.x, 20)
    if not g.c:
        g.cmp(g.a, m[S.carSpeedHi + g.x])
        speed_up = g.c
        if not speed_up:
            g.a = g.nz(m[S.carSpeedHi + g.x])
            speed_up = g.z
        if speed_up:                        # cont3
            g.a = m[S.carSpeedHi + g.x] = g.adc(g.a, 11)
    g.jsr(Multiply8x8)                      # cont4
    g.cmp(g.a, 16)
    if g.c:
        g.a = g.nz(16)
    g.plp(saved)                            # cont5
    g.jsr(Absolute16Bit)
    SquealTyres(g)                          # (falls through)


@routine()
def MoveAndDrawCars(g):
    """Move the cars round the track, build the visible ones and draw them
    (or, in qualifying with no cars, pause for the same time)."""
    m = g.m
    g.a = g.nz(m[S.qualifyingTime])
    if g.n:
        return Delay(g)                     # (a branch to Delay)
    g.x = g.nz(m[S.positionBehind])
    g.y = g.nz(m[S.driversInOrder + g.x])
    g.a = m[S.objectStatus + g.y] = g.nz(m[S.objectStatus + g.y] & 0b01111111)
    g.jsr(MoveCars)
    g.jsr(ProcessOvertaking)
    g.jsr(HideAllCars)
    g.jsr(SetPlayerPositions)
    g.x = g.nz(m[S.currentPosition])
    g.y = g.nz(5)
    while True:
        g.bit(g.a, m[S.directionFacing])    # dcar1
        if g.n:
            g.jsr(GetPositionBehind)
        else:
            g.jsr(GetPositionAhead)         # dcar2
        m[S.thisDriverNumber] = g.y         # dcar3
        m[S.thisPosition] = g.x
        g.jsr(BuildVisibleCar)
        g.x = g.nz(m[S.thisPosition])
        g.y = g.nz(m[S.thisDriverNumber])
        g.y = g.dec(g.y)
        if g.n:
            break
    g.jsr(DrawCars)
    g.x = g.nz(m[S.positionBehind])
    g.jsr(BuildVisibleCar)


@routine()
def TurnPlayerAround(g):
    """Turn the player round to face the other way, and rebuild X segments
    of the track segment buffer in the new direction."""
    m = g.m
    g.a = m[S.directionFacing] = g.nz(m[S.directionFacing] ^ 0b10000000)
    g.jsr_site(S.TurnPlayerAround + 6, UpdateCurveVector)   # (HookSegmentVector)
    m[S.segmentCounter] = g.x
    while True:
        g.jsr(GetTrackSegment)              # turn1
        m[S.segmentCounter] = g.dec(m[S.segmentCounter])
        if g.z:
            break


@routine()
def ChangeDirection(g):
    """Turn the player round (the car has spun to face the other way)."""
    m = g.m
    g.a = m[S.sectionListValid] = g.nz(6)
    g.x = m[S.debugSpinning] = g.nz(64)
    g.jsr(TurnPlayerAround)
    g.a = m[S.debugSpinning] = g.nz(0)


@routine()
def MovePlayerForward(g):
    """Move the player forward a segment, and add a segment to the front
    of the track segment buffer (falls into GetTrackSegment)."""
    g.c = 0
    g.jsr(MovePlayer)
    GetTrackSegment(g)


@routine()
def MovePlayerBack(g):
    """Move the player back a segment, rebuilding the track segment buffer
    by turning round twice."""
    m = g.m
    g.c = 1
    g.jsr(MovePlayer)
    g.x = m[S.resetSectionList] = g.nz(40)
    g.jsr(TurnPlayerAround)
    g.x = g.nz(39)
    g.jsr(TurnPlayerAround)
    g.a = m[S.resetSectionList] = g.nz(0)


@routine()
def MovePlayerSegment(g):
    """Turn the player round if the car is now facing the other way along
    the track, or else move forward or back a segment if needed."""
    m = g.m
    g.c = 1
    g.a = g.sbc(m[S.playerHeading], m[S.spinYawAngleTop])
    if g.n:
        g.a = g.nz(g.a ^ 0xFF)
    g.a = g.asl(g.a)                        # mpla1
    g.cmp(g.a, 128)
    g.a = g.nz(g.a ^ m[S.directionFacing])
    if g.n:
        if g.c:
            g.a = g.nz(g.a ^ 0b01111111)
        g.cmp(g.a, 252)                     # mpla2
        if not g.c:
            g.jsr(ChangeDirection)
            return
    g.a = g.nz(m[S.edgeSegmentNumber])      # mpla3
    g.cmp(g.a, 12)
    if g.z or not g.c:
        if not g.z:
            g.jsr_site(S.mpla4 - 3, MovePlayerForward)     # (HookForward)
        g.bit(g.a, m[S.playerPastSegment])  # mpla4
        if g.n:
            g.jsr(MovePlayerForward)
        return
    g.cmp(g.a, g.code(S.mpla5 + 1))         # mpla5: CMP #14 (13 in the extra tracks)
    if not g.c:
        return
    if not g.z:
        g.jsr(MovePlayerBack)
    g.jsr_site(S.mpla6, MovePlayerBack)     # mpla6 (HookMoveBack)


@routine()
def PlaceCarsOnTrack(g):
    """Place the cars on the starting grid, in the order of driversInOrder
    with gaps of A segments, and build the track segment buffer for the
    player's position."""
    m = g.m
    m[V] = g.a
    g.c = 1
    m[S.updateLapTimes] = g.ror(m[S.updateLapTimes])
    while True:                             # rcar1: to the start line
        g.x = g.nz(19)
        while True:
            g.jsr(MoveObjectForward)        # rcar2
            g.x = g.dec(g.x)
            if g.n:
                break
        g.a = g.nz(m[S.objectSegmentLo] | m[S.objectSegmentHi])
        if g.z:
            break
    g.a = m[S.G] = g.nz(0xFF)
    while True:                             # rcar5
        m[S.G] = g.inc(m[S.G])
        g.x = g.nz(m[S.G])
        g.cmp(g.x, 20)
        if not g.c:
            while True:                     # rcar3: move cars X to 19 back
                g.a = m[S.W] = g.nz(m[V])
                while True:                 # rcar4
                    g.a = g.nz(g.x)
                    saved_x = g.a           # (TXA : PHA)
                    g.a = g.nz(m[S.driversInOrder + g.x])
                    g.x = g.nz(g.a)
                    g.jsr(MoveObjectBack)
                    g.a = g.nz(saved_x)     # (PLA : TAX)
                    g.x = g.nz(g.a)
                    m[S.W] = g.dec(m[S.W])
                    if g.n:
                        break
                g.x = g.inc(g.x)
                g.cmp(g.x, 20)
                if g.c:
                    break
            continue
        break
    while True:                             # rcar6: object 23 to the player
        g.x = g.nz(23)
        g.jsr(MoveObjectForward)
        g.y = g.nz(23)
        g.x = g.nz(m[S.currentPlayer])
        g.c = 1
        g.jsr(CompareSegments)
        if g.c:
            continue
        g.cmp(g.a, 32)
        if g.z:
            break
    g.x = g.nz(23)
    g.a = m[V] = m[S.segmentCounter] = g.nz(49)
    while True:                             # rcar7
        g.jsr(MoveObjectBack)
        m[V] = g.dec(m[V])
        if g.z:
            break
    while True:                             # rcar8: back to a section start
        m[S.segmentCounter] = g.inc(m[S.segmentCounter])
        g.jsr(MoveObjectBack)
        if g.c:
            break
    g.a = g.nz(80)
    g.y = g.nz(19)
    while True:                             # rcar9: alternate racing lines
        g.x = g.nz(m[S.driversInOrder + g.y])
        g.a = m[S.carRacingLine + g.x] = g.nz(g.a ^ 0xFF)
        g.y = g.dec(g.y)
        if g.n:
            break
    g.a = m[S.frontSegmentIndex] = g.nz(0)
    while True:                             # rcar10
        g.jsr(GetTrackSegment)
        m[S.segmentCounter] = g.dec(m[S.segmentCounter])
        if g.z:
            break
    m[S.updateLapTimes] = g.lsr(m[S.updateLapTimes])
