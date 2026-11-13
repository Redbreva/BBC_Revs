"""Category: Driving model."""

from ..harness import routine, routine_at
from .. import symbols as S
from .keyboard import ScanKeyboard
from .maths import (Absolute8Bit, Absolute16Bit, GetRotationMatrix, Multiply8x16, Multiply8x16Signed, Multiply16x16,
                    MultiplyBy1Point5, Negate16Bit, Negate16Bit_plus2, Scale16Bit)
from .sound import FlushSoundBuffer, MakeSound, MakeSound_minus3
from .track_geometry import MultiplyHeight
from ..symbols import playerSegmentIndex
from ..symbols import (T, U, engineTorque, frontWingSetting, rearWingSetting, revCount,
                       revsOnGearChange, soundRevTarget, wingBalance, wingScaleFactor,
                       wingSetting, xPlayerSpeedHi, xPlayerSpeedTop)
from .maths import Multiply8x8


@routine()
def ScaleWingSettings(g):
    """Scale the wing settings (0 to 40) to the range 90 to 218, and set
    wingBalance = 60 + (rearWingSetting * 3 + frontWingSetting) / 2."""
    m = g.m
    for x in (1, 0):                        # 1 = rear wing, 0 = front wing
        g.x = x
        a = g.asl(g.asl(m[frontWingSetting + x]))
        m[U] = a
        g.a = m[wingScaleFactor + x]
        Multiply8x8(g)                      # A = setting * 4 * 205 / 256
        g.c = 0
        g.a = m[wingSetting + x] = g.adc(g.a, 90)
    g.x = 0xFF
    a = g.asl(m[rearWingSetting])
    a = g.adc(a, m[rearWingSetting])
    a = g.adc(a, m[frontWingSetting])
    a = g.lsr(a)
    g.a = m[wingBalance] = g.adc(a, 60)


@routine()
def ThrobRevsNoTorque(g):
    """Set the rev counter to A plus a random 0 to 7 (the needle throbs), and
    zero the engine torque."""
    m = g.m
    m[T] = g.a
    g.c = 0
    g.a = g.adc(g.sheila(0x68) & 7, m[T])   # User VIA timer 2 as a random number
    SetRevsNoTorque(g)


@routine()
def SetRevsNoTorque(g):
    """Set revCount and revsOnGearChange to A, and zero the engine torque."""
    m = g.m
    m[revCount] = g.a
    m[revsOnGearChange] = g.a
    ZeroEngineTorque(g)


@routine()
def ZeroEngineTorque(g):
    """Zero the engine torque."""
    g.a = 0
    SetEngineTorque(g)


@routine()
def SetEngineTorque(g):
    """Set engineTorque = A and soundRevTarget = revCount + 25."""
    m = g.m
    m[engineTorque] = g.a
    g.c = 0
    g.a = m[soundRevTarget] = g.adc(m[revCount], 25)


@routine()
def AddCoords(g):
    """Add (U T) to the 16-bit variable (xPlayerSpeedTop xPlayerSpeedHi),Y."""
    m = g.m
    g.c = 0
    m[xPlayerSpeedHi + g.y] = g.adc(m[xPlayerSpeedHi + g.y], m[T])
    g.a = m[xPlayerSpeedTop + g.y] = g.adc(m[xPlayerSpeedTop + g.y], m[U])


@routine()
def SubtractCoords(g):
    """Subtract (U T) from the 16-bit variable at offset Y if the N flag is
    clear on entry, or add it if N is set."""
    if not g.n:
        Negate16Bit_plus2(g)                # (A T) = -(U T)
        g.m[U] = g.a
    AddCoords(g)


@routine()
def MultiplyCoords(g):
    """Multiply the signed 16-bit variable at offset N by the sign-magnitude
    variable at offset X, and store the result in the variable at offset K.
    Bit 7 of A negates the result; bit 6 adds it to variable K instead of
    overwriting it."""
    g.y = g.m[S.N]
    g.m[S.H] = g.a
    _mcoo1(g)


@routine("MultiplyCoords", offset=7)
def MultiplyCoords_plus7(g):
    """As MultiplyCoords, with the first variable's offset in Y, the
    operation in H and the result variable's offset in A."""
    g.m[S.K] = g.a
    _mcoo1(g)


def _mcoo1(g):
    m = g.m
    m[S.PP] = m[xPlayerSpeedHi + g.y]
    m[S.QQ] = m[xPlayerSpeedTop + g.y]
    m[S.RR] = m[S.sinYawAngleLo + g.x]
    m[S.SS] = m[S.sinYawAngleHi + g.x]
    Multiply16x16(g)                        # (A T) = (QQ PP) * (SS RR) / 256^2
    m[U] = g.a
    g.y = m[S.K]
    g.bit(g.a, m[S.H])
    if g.v:
        AddCoords(g)                        # add (U T) to variable K
    else:
        m[xPlayerSpeedHi + g.y] = m[T]
        g.a = m[xPlayerSpeedTop + g.y] = g.nz(m[U])


@routine()
def AddSteeringForce(g):
    """Add the steering force to the speed variable at offset X (8 or 10)."""
    m = g.m
    g.c = 0
    m[xPlayerSpeedHi + g.x] = g.adc(m[xPlayerSpeedHi + g.x], m[S.xSteeringForceLo])
    g.a = m[xPlayerSpeedTop + g.x] = g.adc(m[xPlayerSpeedTop + g.x], m[S.xSteeringForceHi])


@routine()
def ApplyLimitThrottle(g):
    """Set variable G to (A T) * abs(H) if the throttle is being applied,
    otherwise to max((A T), (NN MM)) * abs(H)."""
    g.y = g.dec(g.m[S.throttleBrakeState])
    if g.z:
        lims1(g)
    else:
        ApplyLimitAndSign(g)


@routine()
def ApplyLimitAndSign(g):
    """Set the tyre force variable at offset G to max((A T), (NN MM)), with
    the sign in bit 7 of H applied."""
    m = g.m
    g.cmp(g.a, m[S.NN])
    if g.c:
        m[T] = m[S.MM]
        g.a = m[S.NN]
    lims1(g)


@routine()
def lims1(g):
    """Set the tyre force variable at offset G to (A T), with the sign in
    bit 7 of H applied."""
    m = g.m
    g.bit(g.a, m[S.H])
    Absolute16Bit(g)
    g.y = m[S.G]
    m[S.xTyreForceNoseHi + g.y] = g.a
    g.a = m[S.xTyreForceNoseLo + g.y] = g.nz(m[T])


@routine("CalcRevsNoTorque", offset=-2)
def CalcRevsNoTorque_minus2(g):
    """Set clutchEngaged to A, then work out the rev counter."""
    g.m[S.clutchEngaged] = g.a
    CalcRevsNoTorque(g)


@routine()
def CalcRevsNoTorque(g):
    """Work out the rev counter from the throttle when the engine is not
    driving the wheels, and zero the engine torque."""
    m = g.m
    a = m[revCount]
    g.x = g.dec(m[S.throttleBrakeState])
    if g.x == 0:                            # the throttle is being applied
        a = g.adc(a, 7)                     # (the carry here is whatever came in)
        g.cmp(a, m[S.throttleBrake])
        if not g.c:
            g.cmp(a, 140)
            if not g.c:
                g.a = a
                SetRevsNoTorque(g)          # revs rise towards the throttle
                return
    g.cmp(a, 42)
    if g.c:
        g.a = g.sbc(a, 12)                  # revs fall away
    else:
        g.a = g.nz(40)                      # idling
    ThrobRevsNoTorque(g)


@routine()
def ProcessEngineStart(g):
    """Process the T key for starting the engine."""
    m = g.m
    g.x = 0xDC                              # "T"
    ScanKeyboard(g)
    if g.z:
        # T is pressed: the engine catches with a chance of 1 in
        # (oddsOfEngineStart + 1) each time round
        g.a = g.nz(g.sheila(0x68) & m[S.oddsOfEngineStart])
        if g.a:
            ThrobRevsNoTorque(g)
            return
    else:
        g.y = g.dec(m[S.gearNumber])
        if g.z or g.nz(m[S.playerSpeedHi]) == 0:
            g.a = g.nz(0)                   # in neutral, or stopped: no revs
            SetRevsNoTorque(g)
            return
        g.a = m[S.playerSpeedHi]            # rolling in gear: a bump start
    m[S.oddsOfEngineStart] = 7
    m[S.engineStatus] = 0xFF                # the engine is running
    g.x = g.nz(0xFF)
    ThrobRevsNoTorque(g)


@routine()
def ApplyVergeJump(g):
    """Bounce the car off the verge, by an amount that depends on speed."""
    g.a = g.m[S.playerSpeedHi]
    ApplyBounce(g)


@routine()
def ApplyBounce(g):
    """Set yGravityDelta = A / 2 and yJumpHeight = A / 4, lift the car off
    the track, kick the spin, and make the crash/contact sound."""
    m = g.m
    a = m[S.yGravityDelta] = g.lsr(g.a)
    m[S.yJumpHeight] = g.lsr(a)
    m[S.heightAboveTrack] = g.inc(m[S.heightAboveTrack])
    g.c = 1
    m[S.spinYawAngleHi] = g.ror(m[S.spinYawAngleHi])
    g.a = 4
    MakeSound_minus3(g)


@routine()
def SquealTyres(g):
    """Set spinYawAngleTop to A and make the tyres squeal."""
    m = g.m
    m[S.spinYawAngleTop] = g.a
    m[S.tyreSqueal] = m[S.tyreSqueal + 1] = 0x80
    g.a = 4
    MakeSound_minus3(g)


@routine()
def UpdateVelocity(g):
    """xPlayerSpeed += xAcceleration << 5, zPlayerSpeed += zAcceleration << 3
    and spinYawAngle += spinYawDelta << 3 (24-bit sums)."""
    m = g.m
    for x in (2, 1, 0):
        m[S.V] = 0xFF if m[S.xAccelerationHi + x] & 0x80 else 0     # sign-extend
        m[T] = m[S.xAccelerationLo + x]
        a = m[S.xAccelerationHi + x]
        for _ in range(5 if x == 2 else 3):
            m[T] = g.asl(m[T])
            a = g.rol(a)
            m[S.V] = g.rol(m[S.V])
        m[U] = a
        g.c = 0
        m[S.xPlayerSpeedLo + x] = g.adc(m[S.xPlayerSpeedLo + x], m[T])
        m[xPlayerSpeedHi + x] = g.adc(m[xPlayerSpeedHi + x], m[U])
        g.a = m[xPlayerSpeedTop + x] = g.adc(m[xPlayerSpeedTop + x], m[S.V])
    g.y = 0
    g.x = g.nz(0xFF)


@routine()
def ApplyDeltas(g):
    """xPlayerCoord += xPlayerSpeed * 2, zPlayerCoord += zPlayerSpeed * 2 and
    playerYawAngle += spinYawAngle."""
    m = g.m
    for x, y in ((1, 2), (0, 0)):           # z-axis, then x-axis
        m[S.V] = 0xFF if m[xPlayerSpeedTop + x] & 0x80 else 0
        m[T] = g.asl(m[xPlayerSpeedHi + x])
        a = g.rol(m[xPlayerSpeedTop + x])
        m[S.V] = g.rol(m[S.V])
        m[U] = a
        # (no CLC in the original: the carry out of the shift is added in)
        m[S.xPlayerCoordLo + y] = g.adc(m[S.xPlayerCoordLo + y], m[T])
        m[S.xPlayerCoordHi + y] = g.adc(m[S.xPlayerCoordHi + y], m[U])
        m[S.xPlayerCoordTop + y] = g.adc(m[S.xPlayerCoordTop + y], m[S.V])
    g.x, g.y = 0xFF, 0xFE
    g.c = 0
    m[S.playerYawAngleLo] = g.adc(m[S.playerYawAngleLo], m[S.spinYawAngleHi])
    g.a = m[S.playerYawAngleHi] = g.adc(m[S.playerYawAngleHi], m[S.spinYawAngleTop])


@routine()
def ApplySteeringSpeed(g):
    """Rotate the car's velocity by the steering angle:
    zVelocity += xVelocity * steering, xVelocity -= zVelocity * steering."""
    m = g.m
    g.x, g.y, m[S.H], g.a = 2, 9, 0x80, 14
    MultiplyCoords_plus7(g)
    g.x, g.y, m[S.H], g.a = 2, 8, 0x40, 9
    MultiplyCoords_plus7(g)
    g.x = 8
    AddSteeringForce(g)


@routine()
def ApplySteeringForce(g):
    """Rotate the front tyre forces by the steering angle:
    xTyreForceNose += zTyreForceNose * steering,
    zTyreForceNose -= xTyreForceNose * steering."""
    m = g.m
    g.x, g.y, m[S.H], g.a = 2, 12, 0x00, 14
    MultiplyCoords_plus7(g)
    g.x, g.y, m[S.H], g.a = 2, 10, 0xC0, 12
    MultiplyCoords_plus7(g)
    g.x = 10
    AddSteeringForce(g)


@routine()
def ApplySpinYaw(g):
    """xVelocity -= spinYawAngle * 0.34, xSpinVelocity = spinYawAngle * 0.52."""
    m = g.m
    m[T] = m[S.spinYawAngleHi]
    g.y = 88
    g.a = g.nz(m[S.spinYawAngleTop])
    Multiply8x16Signed(g)                   # (A T) = spinYawAngle * 88 / 256
    m[U] = g.a
    g.c = 1
    m[S.xVelocityLo] = g.sbc(m[S.xVelocityLo], m[T])
    m[S.xVelocityHi] = g.sbc(m[S.xVelocityHi], m[U])
    MultiplyBy1Point5(g)
    m[S.xSpinVelocityHi] = g.a
    g.a = m[S.xSpinVelocityLo] = g.nz(m[T])


@routine()
def RotateCoordToCar(g):
    """Rotate the player's speed from world coordinates into the car's
    frame: xVelocity, zVelocity = rotation of xPlayerSpeed, zPlayerSpeed."""
    g.y, g.a, g.x = 0, 8, 0xC0
    RotateVector(g)


@routine()
def RotateCarToCoord(g):
    """Rotate the player's acceleration from the car's frame into world
    coordinates: xAcceleration, zAcceleration from xPlayerAccel, zPlayerAccel."""
    g.y, g.a, g.x = 6, 3, 0x40
    RotateVector(g)


@routine()
def RotateVector(g):
    """Rotate the two-axis variable at offset Y by the player's yaw angle
    and store it at offset A; bit 7 of X gives the direction of rotation."""
    m = g.m
    m[S.N], m[S.K], m[S.GG] = g.y, g.a, g.x
    g.x, g.a = 1, 0x00
    MultiplyCoords(g)                       # variableA = variableY * cos
    g.x = 0
    m[S.N] = (m[S.N] + 1) & 0xFF
    g.a = m[S.GG]
    MultiplyCoords(g)                       #           +/- variableY+1 * sin
    g.x = 1
    m[S.K] = (m[S.K] + 1) & 0xFF
    g.a = 0x00
    MultiplyCoords(g)                       # variableA+1 = variableY+1 * cos
    g.x = 0
    m[S.N] = (m[S.N] - 1) & 0xFF
    g.a = m[S.GG] ^ 0x80
    MultiplyCoords(g)                       #             -/+ variableY * sin


@routine()
def ApplyWingBalance(g):
    """Apply the aerodynamic drag of the wings:
    xPlayerAccel -= scaledSpeed * xPrevVelocityHi,
    zPlayerAccel -= scaledSpeed * (wingBalance * playerSpeedHi + 2048),
    where scaledSpeed is the speed, doubled on bumpy grass."""
    m = g.m
    g.a = g.nz(m[S.xPrevVelocityHi])
    Absolute8Bit(g)
    m[U] = g.a
    g.cmp(g.a, m[S.playerSpeedHi])
    if not g.c:
        g.a = m[S.playerSpeedHi]
    g.y = m[S.bumpyGrassHeight]
    if g.y:
        g.a = g.asl(g.a)
    m[S.W] = g.a
    Multiply8x8(g)
    m[U] = g.a
    g.y = 6
    g.a = g.nz(m[S.xPrevVelocityHi])
    SubtractCoords(g)                       # xPlayerAccel -= (U T) * sign

    m[U] = m[S.playerSpeedHi]
    g.a = m[wingBalance]
    Multiply8x8(g)
    g.c = 0
    m[S.V] = g.adc(g.a, 8)
    m[U] = m[S.W]
    Multiply8x16(g)
    g.y = 7
    g.a = g.nz(m[S.zVelocityHi])
    SubtractCoords(g)                       # zPlayerAccel -= (U T) * sign


@routine()
def GetTyreForces(g):
    """Work out the driving or braking force for the front (X = 0) or rear
    (X = 1) tyres, in (A T), with its sign in H and a limit in (NN MM).
    Returns C set if there is no force (throttle on, front tyres)."""
    m = g.m
    x = g.x
    g.c = 0
    g.a = m[S.G] = g.adc(x, 2)
    g.y = g.dec(m[S.throttleBrakeState])
    if not g.z:                             # braking, or coasting
        g.y = 9
        Scale16Bit(g)                       # (NN MM) = |zVelocity| * 2^5
        m[S.H] = m[S.zVelocityHi] ^ 0x80    # the force opposes the motion
        a = m[S.wingForce + x]
        g.cmp(x, 1)
        if not g.z:                         # front tyres: wingForce * 3 / 4
            a = g.lsr(a)
            g.c = 0
            a = g.lsr(g.adc(a, m[S.wingForce + x]))
    else:                                   # throttle
        g.cmp(x, 1)
        if not g.z:
            g.c = 1                         # the front tyres are not driven
            return
        m[S.H] = g.sbc(m[S.gearNumber], 1)  # negative in reverse gear
        a = m[engineTorque]
    m[U] = a
    g.a = m[S.throttleBrake]
    Multiply8x8(g)                          # (A T) = throttleBrake * U
    g.y = g.dec(m[S.throttleBrakeState])
    if g.z:
        g.a = g.lsr(g.a)                    # halve the driving force
        m[T] = g.ror(m[T])
    g.c = 0


@routine()
def ScaleTyreForces(g):
    """Turn the four tyre forces into the car's acceleration and spin:
    spinYawDelta = (xTyreForceNose - xTyreForceRear) * 0.3, all four forces
    are divided by 4, and xPlayerAccel, zPlayerAccel =
    (rear force * 1.5 + nose force) * 1.6."""
    m = g.m
    g.y = 78
    g.c = 1
    m[T] = g.sbc(m[S.xTyreForceNoseLo], m[S.xTyreForceRearLo])
    g.a = g.sbc(m[S.xTyreForceNoseHi], m[S.xTyreForceRearHi])
    Multiply8x16Signed(g)
    m[S.spinYawDeltaHi] = g.a
    m[S.spinYawDeltaLo] = m[T]

    for _ in range(2):                      # all four forces >> 2, keeping the sign
        for x in (3, 2, 1, 0):
            g.c = m[S.xTyreForceNoseHi + x] >> 7
            m[S.xTyreForceNoseHi + x] = g.ror(m[S.xTyreForceNoseHi + x])
            m[S.xTyreForceNoseLo + x] = g.ror(m[S.xTyreForceNoseLo + x])

    m[S.G] = 1
    for x in (2, 0):                        # z-axis, then x-axis
        g.x = x
        m[T] = m[S.xTyreForceRearLo + x]
        m[U] = m[S.xTyreForceRearHi + x]
        MultiplyBy1Point5(g)
        m[U] = g.a
        g.c = 0
        m[T] = g.adc(m[T], m[S.xTyreForceNoseLo + x])
        g.y = 205
        g.a = g.adc(m[U], m[S.xTyreForceNoseHi + x])
        Multiply8x16Signed(g)               # * 205 / 256 ...
        m[T] = g.asl(m[T])                  # ... * 2 = * 1.6
        g.a = g.rol(g.a)
        g.y = m[S.G]
        m[S.xPlayerAccelHi + g.y] = g.a
        m[S.xPlayerAccelLo + g.y] = m[T]
        m[S.G] = (m[S.G] - 1) & 0xFF
    g.x = 0xFE
    g.a = m[S.zTyreForceBoth] = g.nz(m[S.zPlayerAccelHi])


@routine()
def ApplyEngine(g):
    """Model the engine: work out the rev count from the road speed and gear
    (or from the throttle when the clutch is not engaged), handle the clutch
    after a gear change and at the race start, and look up the engine torque
    from the power curve."""
    m = g.m
    g.a = g.nz(m[S.engineStatus])
    if g.z:
        return ProcessEngineStart(g)        # the engine is off
    g.a = g.nz(m[S.heightAboveTrack])
    if not g.z:
        return CalcRevsNoTorque(g)          # wheels off the ground
    g.a = g.nz(m[S.gearChangeKey])
    if g.n:
        return CalcRevsNoTorque_minus2(g)   # a gear change key is held: clutch out
    g.y = g.dec(m[S.gearNumber])
    if g.z:
        return CalcRevsNoTorque(g)          # neutral

    # revs = speed * gear ratio, keeping as much precision as will fit
    m[T] = m[S.playerSpeedLo]
    m[T] = g.asl(m[T])
    a = g.rol(m[S.playerSpeedHi])
    saved = g.php()
    if not g.n:
        m[T] = g.asl(m[T])
        a = g.rol(a)
    m[U] = a
    g.x = m[S.gearNumber]
    g.a = m[S.trackGearRatio + g.x]
    Multiply8x8(g)
    m[T] = g.asl(m[T])
    a = g.rol(g.a)
    g.plp(saved)
    if g.n:
        m[T] = g.asl(m[T])
        a = g.rol(a)

    g.bit(a, m[S.clutchEngaged])
    if g.n:
        # The clutch is not yet engaged. It stays out while pulling away
        # (throttle on, speed < 22) until the road revs reach the engine revs,
        # and on the grid until just before the green light.
        slipping = False
        g.y = g.dec(m[S.throttleBrakeState])
        if g.z:
            g.y = m[S.playerSpeedHi]
            g.cmp(g.y, 22)
            if not g.c:
                g.y = g.nz(m[S.raceStarting])
                if not g.n:
                    compare = True
                else:
                    g.cmp(g.y, 160)
                    compare = False
                    if g.z:
                        g.cmp(m[S.mainLoopCounterLo] & 63, 53)
                        g.nz(a)                             # (PLA)
                        compare = bool(g.c)
                if compare:
                    g.cmp(a, m[S.revsOnGearChange])
                    slipping = not g.c
        if slipping:
            a = m[S.revsOnGearChange]       # engine revs, falling by 2 a time
            g.cmp(a, 108)
            if g.c:
                a = g.sbc(a, 2)
                m[S.revsOnGearChange] = a
        else:
            g.y = g.nz(0)
            m[S.clutchEngaged] = 0          # engage the clutch

    m[revCount] = a
    g.cmp(a, 170)
    if g.c:
        a = 170
    g.cmp(a, 3)
    if not g.c:                             # the engine has stalled
        m[S.engineStatus] = g.inc(m[S.engineStatus])
        g.a = a
        return ZeroEngineTorque(g)

    # The power curve, in four straight-line pieces over the rev range
    g.c = 1
    a = g.sbc(a, 66)
    if not g.n:
        g.cmp(a, 17)
    if g.n or not g.c:
        a = g.asl(a)                        # below peak: rising
        g.c = 0
        a = g.adc(a, 152)
    else:
        done = False
        g.c = 1
        a = g.sbc(a, 17)
        g.cmp(a, 4)
        if not g.c:
            g.c = 0
            a = g.adc(a ^ 0xFF, 187)        # the peak
            done = bool(g.c)
        if not done:
            g.c = 1
            a = g.sbc(a, 4)
            g.cmp(a, 5)
            if not g.c:
                a = g.asl(g.asl(a)) ^ 0xFF
                g.c = 0
                a = g.adc(a, 183)           # falling quickly
                done = bool(g.c)
        if not done:
            g.c = 1
            a = g.sbc(a, 5)
            a = g.asl(a) ^ 0xFF
            g.c = 0
            a = g.adc(a, 163)               # falling away to the red line
    m[U] = a
    g.a = m[S.trackGearPower + g.x]
    Multiply8x8(g)
    SetEngineTorque(g)                      # (the 6502 code falls through)


@routine()
def ApplyGrassOrTrack(g):
    """Work out the downforce and braking grip of each end of the car for the
    surface it is on, and make the car bump when it is on grass:
    wingForce = wingSetting * min(53, speed) * sign(zVelocity)
                + wingForceTrack + brakeForce   (on the track)
    wingForce = wingForceGrass + brakeForce     (on grass)
    wingForce95 = wingForce * 243 / 256."""
    m = g.m
    a = g.nz(0)
    g.y = m[S.throttleBrakeState]
    if g.y == 0:                            # braking: weight moves forwards
        a = g.nz(m[S.zTyreForceBoth])
        saved = g.php()
        a = g.lsr(g.lsr(g.lsr(a)))
        g.plp(saved)
        if g.n:
            a = g.nz(a | 0xE0)              # keep the sign
    m[S.H] = a                              # brake force on the front ...
    g.c = 0
    m[S.G] = g.adc(a ^ 0xFF, 1)             # ... and its negative on the rear
    m[U] = m[S.playerSpeedHi]
    x = 0
    # leftSurface and rightSurface are picture bytes: the screen under each
    # side of the car
    left, right = g.scr[S.leftSurface], g.scr[S.rightSurface]
    m[S.W] = left & right
    if left == 0xFF or right == 0xFF:
        # At least one side is on grass: a random bump height of 1 to 7,
        # scaled by speed
        g.a = g.sheila(0x68)
        Multiply8x8(g)
        x = g.a & 7
        if x == 0:
            x = 1
        if m[S.bumpyGrassHeight] == 0 and m[S.heightAboveTrack] == 0:
            g.bit(0, m[S.playerDrift])
            if g.n:                         # just hit the verge while drifting
                g.x = x
                ApplyVergeJump(g)
    m[S.bumpyGrassHeight] = x

    for x in (1, 0):                        # rear wing, then front wing
        g.x = x
        a = m[S.playerSpeedHi]
        g.cmp(a, 53)
        if g.c:
            a = 53
        m[U] = a
        g.a = m[wingSetting + x]
        Multiply8x8(g)
        g.bit(g.a, m[S.zVelocityHi])
        Absolute8Bit(g)
        g.c = 0
        a = g.adc(g.a, m[S.wingForceTrack + x])
        m[U] = 243
        g.y = m[S.W]
        if g.y == 0xFF:                     # both sides on grass
            a = m[S.wingForceGrass + x]
        g.c = 0
        g.a = m[S.wingForce + x] = g.adc(a, m[S.G + x])
        Multiply8x8(g)
        m[S.wingForce95 + x] = g.a
    g.x = g.nz(0xFF)


@routine()
def ApplySkidForces(g):
    """The tyres X (0 = front, 1 = rear) are skidding: the sideways force is
    capped at the grip available (wingForce95), opposing the sideways
    velocity, and the driving or braking force is capped the same way."""
    m = g.m
    x = g.x
    m[S.zTyreForceNoseHi + x] = 0
    m[S.zTyreForceNoseLo + x] = 0
    g.y = 8
    Scale16Bit(g)                           # (NN MM) = |xVelocity| * 2^5
    m[S.H] = m[S.xVelocityHi] ^ 0x80        # the force opposes the slide
    m[T] = 0
    g.a = g.nz(m[S.wingForce95 + x])
    m[S.G] = x
    ApplyLimitAndSign(g)                    # xTyreForce = max(grip, slide) * sign
    GetTyreForces(g)
    if g.c:
        return
    g.cmp(g.a, m[S.wingForce95 + x])
    if g.c:                                 # more force than grip: cap it
        m[T] = 0
        g.a = m[S.wingForce95 + x]
        ApplyLimitThrottle(g)
        g.y = g.dec(m[S.throttleBrakeState])
        if g.z:
            g.cmp(x, 0)
            if not g.z:                     # wheelspin: no sideways grip at the rear
                g.a = g.nz(0)
                m[S.xTyreForceNoseHi + x] = 0
                m[S.xTyreForceNoseLo + x] = 0
    else:
        ApplyLimitThrottle(g)


@routine()
def ApplyTyreForces(g):
    """The tyres X (0 = front, 1 = rear) are gripping: the sideways force is
    -xVelocity << 5, plus the driving or braking force. If the combined force
    reaches the grip available (wingForce), the tyres start to skid, which is
    recorded by rotating a 1 into tyreSqueal."""
    m = g.m
    x = g.x
    m[T] = m[S.xVelocityLo]
    g.nz(m[T] | m[S.xVelocityHi])
    saved = g.php()                         # Z = no sideways velocity
    g.a = m[S.xVelocityHi]
    Negate16Bit(g)
    for _ in range(5):
        m[T] = g.asl(m[T])
        g.a = g.rol(g.a)
    g.y = 0
    m[S.xTyreForceNoseHi + x] = g.a
    g.plp(saved)
    overflowed = False
    if not g.z:
        g.a = g.nz(g.a ^ m[S.xVelocityHi])
        g.c = 1
        overflowed = not g.n                # the shift overflowed: we are skidding
    if not overflowed:
        m[S.xTyreForceNoseLo + x] = m[T]
        GetTyreForces(g)
        if g.c:                             # front tyres under power: no z force
            m[S.zTyreForceNoseLo] = 0
            m[S.zTyreForceNoseHi] = 0
            g.a = g.nz(m[S.xTyreForceNoseHi])
            Absolute8Bit(g)
        else:
            ApplyLimitThrottle(g)
            g.a = g.nz(m[S.zTyreForceNoseHi + x])
            Absolute8Bit(g)
            m[T] = g.a
            g.a = g.nz(m[S.xTyreForceNoseHi + x])
            Absolute8Bit(g)
            g.cmp(g.a, m[T])                # total = max + min / 2
            if g.c:
                m[T] = g.lsr(m[T])
            else:
                g.a = g.lsr(g.a)
            g.c = 0
            g.a = g.adc(g.a, m[T])
        g.cmp(g.a, m[S.wingForce + x])
        if g.z:
            g.c = 0
    m[S.tyreSqueal + x] = g.ror(m[S.tyreSqueal + x])


@routine()
def ScaleCarInSegment(g):
    """Scale a car's heading within its segment (A = 0 to 63):
    A < 26 gives 3 * A (doubled), 26 to 45 gives 4 * A + 52, otherwise A + 190."""
    a = g.a
    g.cmp(a, 26)
    if not g.c:
        g.m[T] = a
        a = g.asl(a)
        g.c = 0
        g.a = g.asl(g.adc(a, g.m[T]))
        return
    g.cmp(a, 46)
    if not g.c:
        a = g.asl(g.asl(a))
        g.c = 0
        g.a = g.adc(a, 52)
    else:
        g.c = 0
        g.a = g.adc(a, 190)


@routine()
def ApplyTyresAndSkids(g):
    """Work out the forces from the tyres X (0 = front, 1 = rear), with the
    skid forces and squeal if they have lost grip."""
    m = g.m
    g.a = m[S.heightAboveTrack]
    g.cmp(g.a, 2)
    if not g.c:                             # the wheels are on the ground
        ApplyTyreForces(g)
        g.a = g.nz(m[S.tyreSqueal + g.x] & 0xC0)
        if g.a:                             # skidding for two iterations running
            ApplySkidForces(g)
            g.a = g.nz(m[S.soundBuffer + 3])
            if g.a == 0:
                g.y, g.a = 1, 3
                MakeSound(g)                # sound #3: tyre squeal
            return
        g.a = g.nz(m[S.mainLoopCounterLo] & 2)
        if g.a:
            return
    g.x = 3
    FlushSoundBuffer(g)                     # stop the squeal


@routine()
def ApplyElevation(g):
    """Set the car's height and pitch: the nose lifts under power and dips
    under braking, the car follows the slope of the track across and along
    its segment, bumps on grass, and falls back to the track after a jump."""
    m = g.m

    # Part 1: nose lift from engine torque (-5 to +3)
    g.nz(m[S.heightAboveTrack])
    if not g.z:
        m[S.yJumpHeight] = g.dec(g.dec(m[S.yJumpHeight]))
    else:
        m[S.yJumpHeight] = 0
        m[S.yGravityDelta] = 0
        y = m[S.liftFromTorque]
        if g.nz(m[S.gearNumber]) == 0:
            go = "settle"
        else:
            g.nz(m[S.throttleBrakeState])
            if g.n:
                go = "settle"
            elif g.z:
                go = "dip" if g.nz(m[S.playerSpeedHi]) else "settle"
            else:
                go = "lift" if g.nz(m[engineTorque]) else "settle"
        if go == "settle":                  # move back towards level
            g.nz(y)
            if g.z:
                go = None
            elif not g.n:
                go = "dip"
            else:
                y = g.inc(y)
                go = "lift"
        if go == "lift":
            y = g.inc(y)
            if not g.n:
                g.cmp(y, 4)
                if g.c:
                    y = g.nz(3)
        elif go == "dip":
            y = g.dec(y)
            if g.n:
                g.cmp(y, 0xFB)
                if not g.c:
                    y = g.nz(0xFB)
        if go:
            m[S.liftFromTorque] = y

    # Part 2: the car's heading relative to the track segment
    x = g.x = m[playerSegmentIndex]         # X stays live: ApplyBounce's sound call saves it
    y = g.y = m[S.segmentVector + x]
    m[S.V] = m[S.playerPitchAngle]
    g.nz(m[S.xTrackSegmentI + y] ^ m[S.zTrackSegmentI + y])
    p1 = g.php()
    g.a = g.nz(m[S.zTrackSegmentI + y])
    p2 = g.php()
    Absolute8Bit(g)
    g.cmp(g.a, 60)
    p3 = g.php()
    if g.c:
        g.a = g.nz(m[S.xTrackSegmentI + y])
        Absolute8Bit(g)
    m[T] = g.a
    a = g.lsr(g.a)
    g.c = 0
    a = g.lsr(g.lsr(g.adc(a, m[T])))
    g.plp(p3)
    if not g.c:
        a = g.nz(a ^ 0x3F)
    g.plp(p2)
    if g.n:
        a = g.nz(a ^ 0x80)
    g.plp(p1)
    g.a = a
    Absolute8Bit(g)
    g.c = 1
    a = m[S.playerHeading] = g.sbc(g.a, m[S.playerYawAngleHi])
    if g.n:
        a = g.nz(a ^ 0xFF)
    g.cmp(a, 64)
    if g.c:
        a = g.nz(a ^ 0x7F)
    m[S.playerSideways] = a

    # Part 3: pitch = average of the old pitch and the slope under the car
    a = g.nz(a ^ 0x3F)
    m[T] = a
    a = g.lsr(a)
    g.c = 0
    g.a = g.adc(a, m[T])
    MultiplyHeight(g)
    for extra in (S.bumpyGrassHeight, S.liftFromTorque, S.yJumpHeight, S.playerPitchAngle):
        g.c = 0
        g.a = g.adc(g.a, m[extra])
    g.c = g.n                               # halve, keeping the sign
    a = m[S.playerPitchAngle] = g.ror(g.a)
    g.c = 1
    m[S.spinPitchAngle] = g.sbc(a, m[S.V])

    # Part 4: gravity
    m[S.W] = 0
    g.c = 1
    a = g.sbc(m[S.yGravityDelta], 4)
    if g.v:
        a = g.nz(0xC8)
    m[S.yGravityDelta] = a
    g.c = 0
    a = g.adc(a, m[S.heightAboveTrack])
    if not g.z and g.v:
        a = g.nz(127)
    elif g.z or g.n:                        # back down on the track
        g.a = g.nz(m[S.yGravityDelta])
        Absolute8Bit(g)
        g.cmp(g.a, 5)
        if g.c:
            ApplyBounce(g)                  # landed hard
            a = g.nz(1)
        else:
            a = g.nz(0)
    m[S.heightAboveTrack] = a

    # Part 5: the player's y-coordinate, and speed as the other cars see it
    if g.code(S.elev18 + 2) == 0x20:
        # The first ASL A : ROL W is JSR HookSlopeJump in the extra tracks
        # (revs/game/extra_tracks.py), which does it, after a jump
        g.a = a
        g.jsr(routine_at(g.code16(S.elev18 + 3)))
        a = g.a
        shifts = 1
    else:
        shifts = 2
    for _ in range(shifts):
        a = g.asl(a)
        m[S.W] = g.rol(m[S.W])
    m[S.V] = a
    x = g.x = m[S.currentPlayer]
    g.a = g.nz(m[S.carProgress + x])
    MultiplyHeight(g)
    if g.n:
        m[S.W] = g.dec(m[S.W])
    y = g.y = m[playerSegmentIndex]
    g.c = 0
    a = g.adc(g.a, m[S.ySegmentCoordILo + y])
    p1 = g.php()
    g.c = 0
    a = g.adc(a, 172)
    p2 = g.php()
    g.c = 0
    m[S.yPlayerCoordHi] = g.adc(a, m[S.V])
    a = g.adc(m[S.ySegmentCoordIHi + y], m[S.W])
    g.plp(p2)
    a = g.adc(a, 0)
    g.plp(p1)
    m[S.yPlayerCoordTop] = g.adc(a, 0)
    m[U] = m[S.playerSpeedHi]
    g.a = 33
    Multiply8x8(g)
    m[U] = g.asl(m[U])
    g.c = 0
    g.a = m[S.carSpeedHi + x] = g.adc(g.a, m[U])


@routine()
def ApplyDrivingModel(g):
    """The core driving model, run once per main loop iteration: rotate the
    car's motion into its own frame, apply spin, surface, engine, tyres,
    steering and wings, rotate the result back, and move the car."""
    m = g.m
    g.a, g.x = m[S.playerYawAngleHi], m[S.playerYawAngleLo]
    GetRotationMatrix(g)
    RotateCoordToCar(g)
    m[S.xPrevVelocityLo] = m[S.xVelocityLo]
    m[S.xPrevVelocityHi] = m[S.xVelocityHi]
    m[T] = m[S.zVelocityLo]
    g.a = g.nz(m[S.zVelocityHi])
    Absolute16Bit(g)
    m[S.playerSpeedHi] = g.a                # speed = |zVelocity|
    m[S.playerSpeedLo] = m[T]
    m[S.playerMoving] = m[S.playerSpeedHi] or (m[T] & 0xF0)
    ApplySpinYaw(g)
    ApplyGrassOrTrack(g)
    ApplyEngine(g)
    g.x = 1
    ApplyTyresAndSkids(g)                   # rear tyres
    g.c = 0
    m[S.xVelocityLo] = g.adc(m[S.xPrevVelocityLo], m[S.xSpinVelocityLo])
    m[S.xVelocityHi] = g.adc(m[S.xPrevVelocityHi], m[S.xSpinVelocityHi])
    ApplySteeringSpeed(g)
    g.x = 0
    ApplyTyresAndSkids(g)                   # front tyres
    ApplySteeringForce(g)
    ScaleTyreForces(g)
    if m[S.heightAboveTrack] >= 2:          # in the air: nothing can turn the car
        for x in (2, 1, 0):
            m[S.spinYawDeltaLo + x] = 0
            m[S.spinYawDeltaHi + x] = 0
    ApplyWingBalance(g)
    RotateCarToCoord(g)
    UpdateVelocity(g)
    ApplyDeltas(g)
    ApplyElevation(g)


@routine()
def GetCarInSegment(g):
    """Return A = edgeDistanceLo * (A' / 256) * (Y / 256), where A' is A
    scaled by ScaleCarInSegment."""
    m = g.m
    ScaleCarInSegment(g)
    m[U] = g.a
    g.a = g.nz(g.y)
    Multiply8x8(g)                          # (A T) = Y * A'
    m[U] = g.a
    g.a = g.nz(m[S.edgeDistanceLo])
    Multiply8x8(g)
