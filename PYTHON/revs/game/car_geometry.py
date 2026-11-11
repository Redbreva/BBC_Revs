"""Categories: Car geometry and 3D objects."""

from ..harness import routine
from .. import symbols as S
from .driving_model import GetCarInSegment, SquealTyres
from .screen_buffer import DrawFence
from .sound import FlushSoundBuffers, MakeSound_minus3
from .maths import Absolute8Bit, Divide16x16, GetObjectDistance
from .track_geometry import MoveObjectBack, MoveObjectForward
from ..symbols import SS, T, V, objectNumber, objectStatus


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
    Absolute8Bit(g)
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
