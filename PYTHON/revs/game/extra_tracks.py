"""Category: Extra tracks.

The code in the five extra track files: Brands Hatch, Donington Park, Oulton
Park and Snetterton (from Revs 4 Tracks, and the same files in the Superior
release and Revs+), and the Nurburgring (Revs+). Each file holds the track's
data and, assembled with it at trackData (&5300), code of its own:

  * ModifyGameCode, run once by CallTrackHook at the end of the boot, which
    re-points about twenty places in the main game's code at the hooks
    below and changes a few constants (the main routines read those places
    from the code, so they follow whatever the track has written there);
  * the hooks, which the main game then calls;
  * the dynamic track generation (CalcSegmentVector and the rest), which
    builds the segment vectors of curved sections as the car reaches them.

The same routine sits at a different address in each track
(revs/track_symbols.py), and a few differ between tracks. Routines called
with JSR are registered per track with @track_routine (the loaded track's
are installed like any other converted routine); those the main game jumps
to (HookFieldOfView, HookUpdateHorizon, ModifyGameCode), which leave by RTS
from the main routine or jump back into it, are parts of their callers and
are reached through jump_to.
"""

from ..harness import track_routine
from .. import symbols as S
from ..symbols import T, U, V, W
from ..track_symbols import TRACKS
from .maths import Absolute16Bit, Absolute8Bit, Multiply8x8

ALL = ("BrandsHatch", "DoningtonPark", "OultonPark", "Snetterton", "Nurburgring")
Y_STORE, X_STORE = 0x1B, 0x45               # yStore and xStore in the track files
TRACK_WIDTH = {"BrandsHatch": 136, "DoningtonPark": 134, "OultonPark": 128,
               "Snetterton": 132, "Nurburgring": 154}


def _t(g) -> dict:
    """The loaded track's label addresses."""
    return TRACKS[g.mc.track]


# -- Parts reached by JMP -------------------------------------------------------

PARTS: dict[str, dict[str, object]] = {}     # name -> track -> function


def part(name, *tracks):
    def deco(fn):
        for t in tracks:
            PARTS.setdefault(name, {})[t] = fn
        return fn
    return deco


def jump_to(g, addr: int):
    """Run the loaded track's code that the main game jumps to at addr, and
    return what it returns."""
    track = g.mc.track
    for name, fns in PARTS.items():
        if TRACKS[track].get(name) == addr and track in fns:
            return fns[track](g)
    raise RuntimeError(f"no converted code at &{addr:04X} in {track}")


# -- Dynamic track generation ----------------------------------------------------

@track_routine("Multiply8x8Signed", *ALL)
def Multiply8x8Signed(g):
    """A = A * U / 256, keeping the sign of A (PHP : JMP MultiplyHeight+11)."""
    saved = g.php()
    g.jsr(Absolute8Bit)
    g.jsr(Multiply8x8)
    g.plp(saved)
    g.jsr(Absolute8Bit)


@track_routine("CalcSegmentVector", *ALL)
def CalcSegmentVector(g):
    """Store the segment vector for the current segment, from the track's
    direction in yawAngle(Hi Lo) and its slope in segmentSlope: the inner
    vector along the track and the outer vector across it."""
    m, t = g.m, _t(g)
    g.asl(g.nz(m[t["yawAngleLo"]]))
    a = g.rol(g.nz(m[t["yawAngleHi"]]))
    pushed = a                              # PHA: yawAngle << 1, high byte
    a = g.rol(g.rol(g.rol(a)))
    a = m[U] = g.nz(a & 7)                  # U = the eighth of a circle
    g.lsr(a)
    a = g.nz(g.nz(pushed) & 0x3F)
    if g.c:
        a = g.adc(g.nz(a ^ 0x3F), 0)
    x = g.nz(a)                             # vect1
    g.y = g.nz(m[t["xTrackCurve"] + x])
    g.x = g.nz(m[t["zTrackCurve"] + x])
    g.c = 0
    a = g.nz(g.adc(g.nz(m[U]), 1) & 2)
    if not g.z:
        m[V], m[W] = g.x, g.y               # vect2
    else:
        m[V], m[W] = g.y, g.x
    a = g.nz(m[U])                          # vect3
    g.cmp(a, 4)
    if g.c:
        g.nz(0)
        m[V] = g.sbc(0, m[V])
    a = g.nz(m[U])                          # vect4
    g.cmp(a, 6)
    if not g.c:
        g.cmp(a, 2)
        if g.c:
            g.nz(0)
            m[W] = g.sbc(0, m[W])
    y = g.y = g.nz(m[S.thisVectorNumber])   # vect5
    g.a = m[U] = g.nz(TRACK_WIDTH[g.mc.track])
    g.a = m[S.xTrackSegmentI + y] = g.nz(m[V])
    g.jsr(Multiply8x8Signed)
    m[S.zTrackSegmentO + y] = g.a
    g.a = m[S.zTrackSegmentI + y] = g.nz(m[W])
    g.jsr(Multiply8x8Signed)
    g.c = 0
    m[S.xTrackSegmentO + y] = g.adc(g.nz(g.a ^ 0xFF), 1)
    g.a = m[S.yTrackSegmentI + y] = g.nz(m[t["segmentSlope"]])


@track_routine("UpdateDataPointers", *ALL)
def UpdateDataPointers(g):
    """Move subSection and subSectionSegment on to the next segment along
    the track in the direction we face."""
    m, t = g.m, _t(g)
    y = g.nz(m[t["subSection"]])
    a = g.nz(m[t["subSectionSegment"]])
    g.c = 1
    g.bit(a, m[S.directionFacing])
    if not g.n:
        a = g.adc(a, 0)
        g.cmp(a, m[(t["trackSubSize"] + y) & 0xFFFF])
        if g.c:
            a = g.nz(0)
            y = g.inc(y)
            g.cmp(y, m[t["trackSubCount"]])
            if g.c:
                y = g.nz(0)
    else:                                   # upda1
        a = g.sbc(a, 1)
        if not g.c:
            y = g.nz(g.nz(y) & 0x7F)
            g.cmp(y, 1)
            if not g.c:
                y = g.nz(m[t["trackSubCount"]])
            y = g.dec(y)                    # upda2
            a = g.nz(m[t["trackSubSize"] + y])
            g.c = 1
            a = g.sbc(a, 1)
    m[t["subSectionSegment"]] = a           # upda3
    m[t["subSection"]] = y
    g.a, g.y = a, y


@track_routine("MoveToNextVector", *ALL)
def MoveToNextVector(g):
    """Move on to the next segment vector, and the data pointers with it
    (falls into UpdateDataPointers)."""
    from .track_geometry import UpdateVectorNumber
    g.jsr(UpdateVectorNumber)
    UpdateDataPointers(g)


@track_routine("SetSegmentVector", *ALL)
def SetSegmentVector(g):
    """Turn and tilt the track by this sub-section's deltas (unless it is
    straight), and store the segment vector. X is preserved."""
    m, t = g.m, _t(g)
    m[X_STORE] = g.x
    y = g.y = g.nz(m[t["subSection"]])
    if not g.n:
        m[T] = g.nz(m[t["trackYawDeltaLo"] + y])
        g.a = g.nz(m[t["trackYawDeltaHi"] + y])
        g.bit(g.a, m[S.directionFacing])
        g.jsr(Absolute16Bit)
        m[U] = g.a
        g.c = 0
        g.a = m[t["yawAngleLo"]] = g.adc(g.nz(m[T]), m[t["yawAngleLo"]])
        g.a = m[t["yawAngleHi"]] = g.adc(g.nz(m[U]), m[t["yawAngleHi"]])
        g.a = g.nz(m[t["trackSlopeDelta"] + y])
        g.bit(g.a, m[S.directionFacing])
        g.jsr(Absolute8Bit)
        g.c = 0
        g.a = m[t["segmentSlope"]] = g.adc(g.a, m[t["segmentSlope"]])
    g.jsr(CalcSegmentVector)                # sets1
    g.x = g.nz(m[X_STORE])


# -- Hooks -------------------------------------------------------------------------

@track_routine("HookSectionFrom", *ALL)
def HookSectionFrom(g):
    """In GetSectionCoords: thisVectorNumber = trackSectionFrom for section
    Y / 8, as the original, and set up the section's sub-sections, direction
    and slope (and the horizon test in GetSectionAngles)."""
    m, t = g.m, _t(g)
    m[Y_STORE] = g.y
    g.a = m[S.thisVectorNumber] = g.nz(m[S.trackSectionFrom + g.y])
    y = g.y = g.nz(g.lsr(g.lsr(g.lsr(g.nz(g.y)))))      # TYA : LSR A (x3) : TAY
    g.a = m[t["yawAngleLo"]] = g.nz(m[t["trackYawAngleLo"] + y])
    g.a = m[t["yawAngleHi"]] = g.nz(m[t["trackYawAngleHi"] + y])
    g.a = m[t["segmentSlope"]] = g.nz(m[t["trackSlope"] + y])
    a = g.lsr(g.nz(m[t["trackSubConfig"] + y]))
    m[t["subSection"]] = g.ror(a)
    g.a = g.ror(g.nz(14))                   # 7, or 135 if bit 1 of the config is set
    g.cv.section_angles_limit = g.a
    g.a = m[t["subSectionSegment"]] = g.nz(0)
    g.bit(g.a, m[S.directionFacing])
    if not g.n:
        g.jsr(SetSegmentVector)
    g.y = g.nz(m[Y_STORE])                  # from1
    g.a = g.nz(m[S.thisVectorNumber])


@track_routine("HookFirstSegment", *ALL)
def HookFirstSegment(g):
    """In GetFirstSegment, facing backwards: move to the next segment vector
    and calculate it."""
    g.jsr(MoveToNextVector)
    CalcSegmentVector(g)


@track_routine("HookDataPointers", *ALL)
def HookDataPointers(g):
    """In GetTrackSegment: move the data pointers on in a generated section,
    then A = frontSegmentIndex + 3, as the original."""
    m = g.m
    g.a = g.nz(m[S.thisSectionFlags] & 0x40)
    if not g.z:
        g.jsr(UpdateDataPointers)
    g.a = g.nz(m[S.frontSegmentIndex])      # flab1
    g.c = 0
    g.a = g.adc(g.a, 3)


@track_routine("HookSegmentVector", *ALL)
def HookSegmentVector(g):
    """In GetTrackSegment and TurnPlayerAround: in a generated section, move
    to the next segment vector and calculate it."""
    from .track_geometry import UpdateVectorNumber
    g.a = g.nz(g.m[S.thisSectionFlags] & 0x40)
    if not g.z:
        g.jsr(UpdateVectorNumber)
        g.jsr(SetSegmentVector)


@track_routine("HookMoveBack", *ALL)
def HookMoveBack(g):
    """In MovePlayerSegment: move the player back a segment, unless bit 7 of
    playerPastSegment is set."""
    from .car_geometry import MovePlayerBack
    g.bit(g.a, g.m[S.playerPastSegment])
    if g.n:
        return
    MovePlayerBack(g)


@track_routine("HookForward", "DoningtonPark")
def HookForward(g):
    """In MovePlayerSegment (Donington Park): move the player forward a
    segment, or two if edgeSegmentNumber < 11."""
    from .car_geometry import MovePlayerForward
    g.cmp(g.a, 11)
    if not g.c:
        g.jsr(MovePlayerForward)
    MovePlayerForward(g)                    # move1


@track_routine("HookFlipAbsolute", *ALL)
def HookFlipAbsolute(g):
    """In MovePlayerOnTrack: A = |A|, or -|A| facing backwards."""
    g.a = g.nz(g.a ^ g.m[S.directionFacing])
    g.jsr(Absolute8Bit)


@track_routine("Hook80Percent", "BrandsHatch", "OultonPark", "Snetterton", "Nurburgring")
def Hook80Percent(g):
    """In GetTrackAndMarkers (for JSR Absolute8Bit): A = A * 205 / 256."""
    g.m[U] = g.a
    g.a = g.nz(205)
    Multiply8x8(g)


@track_routine("Hook80Percent", "DoningtonPark")
def Hook80Percent_donington(g):
    """In GetTrackAndMarkers (for JSR Absolute8Bit): A = |A| * 205 / 256
    (Multiply80Percent)."""
    g.jsr(Absolute8Bit)
    g.m[U] = g.a                            # Multiply80Percent
    g.a = g.nz(205)
    Multiply8x8(g)


@track_routine("HookSlopeJump", *ALL)
def HookSlopeJump(g):
    """In ApplyElevation (for ASL A : ROL W): on the ground, add the speed
    times the slope to the car's height, then ASL A : ROL W."""
    from .track_geometry import MultiplyHeight
    m = g.m
    if g.z:
        g.a = g.nz(m[S.playerSpeedHi])
        g.jsr(MultiplyHeight)
        if g.n:
            m[W] = g.dec(m[W])
    g.a = g.asl(g.a)                        # slop1
    m[W] = g.rol(m[W])


@track_routine("HookBackground", "DoningtonPark", "Snetterton")
def HookBackground(g):
    """In UpdateBackground (for LDA backgroundColour,Y): the colour of line
    Y, or %01000101 if line Y + 1 is %10001011."""
    m, y = g.m, g.y
    g.a = g.nz(m[S.backgroundColour + 1 + y])
    g.cmp(g.a, 0b10001011)
    if g.z:
        g.a = g.lsr(g.a)                    # back1
        return
    g.a = g.nz(m[S.backgroundColour + y])


# -- The horizon -----------------------------------------------------------------

def _fix_horizon_loop(g, zero_verge_data: bool):
    """coll1 to the end of HookFixHorizon: from entry Y to 8, no verge may
    cross the other, and the left verge's pitch angle is the right's."""
    m = g.m
    y = g.y
    while True:
        g.c = 1                             # coll1
        g.sbc(m[S.xVergeRightLo + y], m[S.xVergeLeftLo + y])
        g.sbc(m[S.xVergeRightHi + y], m[S.xVergeLeftHi + y])
        if g.n:
            m[S.xVergeLeftLo + y] = g.nz(m[S.xVergeRightLo + y])
            m[S.xVergeLeftHi + y] = g.nz(m[S.xVergeRightHi + y])
        g.a = m[S.yVergeLeft + y] = g.nz(m[S.yVergeRight + y])     # coll2
        if zero_verge_data:
            g.cmp(y, 6)
            if not g.c:
                g.a = m[S.vergeDataRight + y] = m[S.vergeDataLeft + y] = g.nz(0)
        y = g.inc(y)                        # coll3
        g.cmp(y, 9)
        if g.c:
            break
    g.y = g.nz(m[S.horizonListIndex])


@track_routine("HookFixHorizon", "BrandsHatch", "OultonPark", "Snetterton")
def HookFixHorizon(g):
    """In GetTrackAndMarkers (for STA yVergeLeft,Y): cut objects off at the
    horizon line A, set the horizon's left pitch angle, and stop the verges
    crossing beyond it."""
    g.cv.object_horizon_line = g.a
    g.m[S.yVergeLeft + g.y] = g.a
    _fix_horizon_loop(g, False)


@track_routine("HookFixHorizon", "Nurburgring")
def HookFixHorizon_nurburgring(g):
    """HookFixHorizon, also zeroing the verge data of the horizon's
    sections."""
    g.cv.object_horizon_line = g.a
    g.m[S.yVergeLeft + g.y] = g.a
    _fix_horizon_loop(g, True)


@track_routine("HookFixHorizon", "DoningtonPark")
def HookFixHorizon_donington(g):
    """HookFixHorizon for Donington Park: just the cut-off and the pitch
    angle."""
    g.cv.object_horizon_line = g.a
    g.m[S.yVergeLeft + g.y] = g.a


@part("HookUpdateHorizon", *ALL)
def HookUpdateHorizon(g):
    """GetVergeAndMarkers' horizon update (it jumps here for STA horizonLine
    and returns from it): only for the first 12 segments."""
    m = g.m
    pushed = g.a
    g.cmp(g.nz(m[S.segmentCounter]), 12)
    g.a = g.nz(pushed)
    if not g.c:
        m[S.horizonLine] = g.a
        m[S.horizonListIndex] = g.y


@part("HookFieldOfView", *ALL)
def HookFieldOfView(g):
    """GetSegmentAngles jumps here (for BCS gseg16 : JMP gseg4) with C from
    CMP #20: go on at gseg13 if the segment is within 20 degrees or among
    the first ten, else return from GetSegmentAngles."""
    if not g.c:
        return "gseg13"
    g.a = g.nz(g.m[S.segmentCounter])
    g.cmp(g.a, 10)
    return "gseg13" if not g.c else None


def _flatten_hills(g):
    """HookFlattenHills part 1, in MapSegmentsToLines (for JSR
    CheckVergeOnScreen): flatten any verge entries that dip below the ones
    nearer, so hills hide what is behind them, setting the object cut-off
    and the track width at the horizon. Ends at hill3 with Y and U as the
    original code had them."""
    from .car_geometry import gtrm2_plus6
    m = g.m
    g.a = m[S.blockOffset] = g.nz(g.nz(g.y) & 0x20)
    a = g.nz(0)
    y = g.y
    m[S.topTrackLine] = a                   # hill1
    while True:
        y = g.dec(y)                        # hill2
        a = g.nz(m[S.yVergeRight + y])
        g.cmp(a, m[S.horizonLine])
        if g.c:
            break                           # hill3
        g.cmp(a, m[S.topTrackLine])
        if g.c:
            m[S.topTrackLine] = a           # hill1
            continue
        a = g.adc(g.nz(m[S.topTrackLine]), 0)
        m[S.yVergeRight + y] = a
        a = g.nz(m[S.blockOffset])
        if not g.z:
            continue
        a = g.nz(m[S.topTrackLine])
        g.cv.object_horizon_line = a
        g.y, g.a = g.inc(y), a
        g.jsr(gtrm2_plus6)
        y = g.dec(g.y)
        g.c = 1
        m[S.blockOffset] = g.ror(m[S.blockOffset])      # (BMI hill2: always)
    y = g.nz(m[S.vergeBufferEnd])           # hill3
    y = m[U] = g.dec(y)
    g.a, g.y = a, y


@track_routine("HookFlattenHills", "BrandsHatch", "DoningtonPark", "OultonPark")
def HookFlattenHills(g):
    """In MapSegmentsToLines: flatten the hills, then CheckVergeOnScreen."""
    from .drawing import CheckVergeOnScreen
    _flatten_hills(g)
    CheckVergeOnScreen(g)


def _hill4(g) -> bool:
    """HookFlattenHills part 2 (Snetterton, Nurburgring): False (go on to
    CheckVergeOnScreen, hill5) unless the car points within 25 degrees of
    dead ahead with its nose down."""
    m = g.m
    g.a = g.nz(m[S.playerHeading])
    g.jsr(Absolute8Bit)
    g.cmp(g.a, 25)
    if g.c:
        return False
    g.a = g.nz(m[S.playerPitchAngle])
    return g.n


@track_routine("HookFlattenHills", "Snetterton")
def HookFlattenHills_snetterton(g):
    """HookFlattenHills, then CheckVergeOnScreen unless the car is pointing
    ahead nose down, when bit 7 of V is cleared instead."""
    from .drawing import CheckVergeOnScreen
    _flatten_hills(g)
    if _hill4(g):
        g.m[V] = g.lsr(g.m[V])
        return
    CheckVergeOnScreen(g)                   # hill5


@track_routine("HookFlattenHills", "Nurburgring")
def HookFlattenHills_nurburgring(g):
    """HookFlattenHills, then as Snetterton's, but only before section 6."""
    from .drawing import CheckVergeOnScreen
    m = g.m
    _flatten_hills(g)
    if _hill4(g):
        g.a = g.nz(m[S.objTrackSection + 23])   # hill6
        g.cmp(g.a, 48)
        if not g.c:
            m[V] = g.lsr(m[V])
            return
    CheckVergeOnScreen(g)                   # hill5, hill7


# -- The joystick ------------------------------------------------------------------
# In ProcessDrivingKeys, for JSR Multiply8x8 with A = U = the joystick's
# x-axis: the steering is scaled for the track section (by Y / 181), and on
# some sections drift is not recorded.

def _scaled_steering(g):
    """(A T) = 2 * (Y * U / 256) * U, the x-axis U squared and scaled by
    Y / 181 (TYA : JSR Multiply8x8 : STA U : JSR Multiply8x8 : ASL T :
    ROL A)."""
    m = g.m
    g.a = g.nz(g.y)
    g.jsr(Multiply8x8)
    m[U] = g.a
    g.jsr(Multiply8x8)
    m[T] = g.asl(m[T])
    g.a = g.rol(g.a)


def _section(g) -> int:
    """LDY currentPlayer : LDA objTrackSection,Y."""
    g.y = g.nz(g.m[S.currentPlayer])
    g.a = g.nz(g.m[S.objTrackSection + g.y])
    return g.a


@track_routine("HookJoystick", "BrandsHatch")
def HookJoystick_brands(g):
    a = _section(g)
    g.y = g.nz(181)
    g.cmp(a, 32)
    if g.z:
        g.y = g.nz(240)
    _scaled_steering(g)


@track_routine("HookJoystick", "OultonPark")
def HookJoystick_oulton(g):
    a = _section(g)
    g.y = g.nz(181)
    g.cmp(a, 72)
    if g.z:
        g.y = g.nz(248)
    g.cmp(a, 184)                           # joys1
    if not g.z:
        g.cmp(a, 176)
    if g.z:
        g.y = g.nz(190)                     # joys2
    _scaled_steering(g)                     # joys3, joys4


def _no_drift_from_segment_2(g):
    """LDA objSectionSegmt,Y : CMP #2 : BCC : LSR playerDrift."""
    m = g.m
    g.a = g.nz(m[S.objSectionSegmt + g.y])
    g.cmp(g.a, 2)
    if g.c:
        m[S.playerDrift] = g.lsr(m[S.playerDrift])


@track_routine("HookJoystick", "DoningtonPark")
def HookJoystick_donington(g):
    m = g.m
    a = _section(g)
    g.cmp(a, 16)
    if g.z:
        _no_drift_from_segment_2(g)
        g.y = g.nz(215)                     # joys1
        return _scaled_steering(g)
    pushed = a                              # joys2
    cancel = None
    g.cmp(a, 88)
    if g.z:
        limit = g.nz(39)
    else:
        g.cmp(a, 168)                       # joys3
        limit = g.nz(33) if g.z else None
    if limit is not None:
        g.cmp(limit, m[S.objSectionSegmt + g.y])    # joys4
        cancel = not g.c
    else:
        g.cmp(a, 96)                        # joys5
        if g.z:
            cancel = True
        else:
            g.cmp(a, 176)
            cancel = g.z
    if cancel:
        m[S.playerDrift] = g.lsr(m[S.playerDrift])  # joys6
    a = g.a = g.nz(pushed)                  # joys7
    g.y = g.nz(181)                         # joys8
    g.cmp(a, 24)
    if g.z:
        g.y = g.nz(205)
    g.cmp(a, 48)                            # joys9
    if not g.z:
        g.cmp(a, 40)
    if g.z:
        g.y = g.nz(188)                     # joys10
    _scaled_steering(g)                     # joys11, joys12


@track_routine("HookJoystick", "Snetterton")
def HookJoystick_snetterton(g):
    m = g.m
    a = _section(g)
    g.cmp(a, 40)
    if g.z:
        _no_drift_from_segment_2(g)
        g.y = g.nz(220)                     # joys1
        return _scaled_steering(g)
    g.y = g.nz(181)                         # joys2, joys3
    g.cmp(a, 160)
    if not g.z:
        g.cmp(a, 168)
        if not g.z:
            return _scaled_steering(g)      # joys5
        m[S.playerDrift] = g.lsr(m[S.playerDrift])
    g.y = g.nz(195)                         # joys4
    _scaled_steering(g)


@track_routine("HookJoystick", "Nurburgring")
def HookJoystick_nurburgring(g):
    m = g.m
    flags, axis = g.php(), g.a              # PHP : PHA
    a = _section(g)
    g.y = g.nz(181)
    for section, scale in ((88, 212), (64, 205), (208, 202)):
        g.cmp(a, section)
        if g.z:
            g.y = g.nz(scale)
    g.a = g.nz(g.y)                         # joys3: TYA
    m[U] = g.a                              # joys4
    g.a = g.nz(axis)                        # PLA
    g.jsr(Multiply8x8)
    g.plp(flags)
    if g.z:
        return Multiply8x8(g)               # joys5 (a zero x-axis)
    m[U] = g.a
    g.jsr(Multiply8x8)
    m[T] = g.asl(m[T])
    g.a = g.rol(g.a)


# -- Modifying the game code -------------------------------------------------------
# What each track's ModifyGameCode writes after its table loop, in order:
# (value, addresses); a label name stands for its address in the track file,
# with "<" or ">" for its low or high byte.

_COMMON = [(0x4C, (0x261A, 0x248B)), (0x20, (0x1248, 0x12FB, 0x2538, 0x45CB))]
_POKES = {
    "BrandsHatch": _COMMON + [
        (0xEA, (0x2545,)), (22, (0x4F55, 0x4F59)), (13, (0x24EA,)), (0xA2, (0x1FE9,)),
        (4, (0x3574,)), (11, (0x35F4,)), ("<HookSlopeJump", (0x45CC,)),
        (">HookSlopeJump", (0x45CD,)), (75, (0x2772,))],
    "DoningtonPark": [
        (0x4C, (0x261A, 0x248B)), (0x20, (0x1248, 0x12FB, 0x2538, 0x45CB, 0x2F23)),
        (0xEA, (0x2545,)), (13, (0x24EA,)), (0xA2, (0x1FE9,)), (0, (0x231B,)),
        ("<HookForward", (0x24DF,)), (">HookForward", (0x24E0,)),
        ("<HookSlopeJump", (0x45CC,)), (">HookSlopeJump", (0x45CD,)), (75, (0x2772,)),
        (0xA9, (0x1310,)), (0x88, (0x1311,)), (22, (0x4F55, 0x4F59))],
    "Snetterton": _COMMON + [
        (0xEA, (0x2545,)), (22, (0x4F55, 0x4F59)), (13, (0x24EA,)), (0xA2, (0x1FE9,)),
        (0x20, (0x2F23,)), (0, (0x231B,)), ("<HookSlopeJump", (0x45CC,)),
        (">HookSlopeJump", (0x45CD,)), (75, (0x2772,)), (0xA9, (0x1310,)), (0x10, (0x1311,))],
}
_POKES["OultonPark"] = _POKES["BrandsHatch"]
_POKES["Nurburgring"] = _POKES["BrandsHatch"] + [(0xFF, (0x298E,))]
# The pokes into data tables rather than code (objectTop and objectBottom
# entry 36): ordinary memory, read as such
_DATA_POKES = {S.objectTop + 36, S.objectBottom + 36}
_TABLE_ENTRIES = {"BrandsHatch": 19, "OultonPark": 19, "Nurburgring": 19,
                  "DoningtonPark": 20, "Snetterton": 20}


@part("ModifyGameCode", *ALL)
def ModifyGameCode(g):
    """Run once at the end of the boot (CallTrackHook jumps here): point the
    main game's code at this track's hooks and tables, from the
    modifyAddress and newContent tables, and make the track's other
    changes to it."""
    m, t = g.m, _t(g)
    x = _TABLE_ENTRIES[g.mc.track] - 1
    while True:                             # mods1
        m[U] = g.nz(m[t["modifyAddressHi"] + x])
        m[T] = g.nz(m[t["modifyAddressLo"] + x])
        addr = m[T] | (m[U] << 8)
        g.y = g.nz(0)
        g.a = g.nz(m[t["newContentLo"] + x])
        g.patch(addr, g.a)
        g.y = g.inc(g.y)
        g.a = g.nz(m[t["newContentHi"] + x])
        g.patch(addr + 1, g.a)
        x = g.dec(x)
        if g.n:
            break
    g.x = x
    for value, addresses in _POKES[g.mc.track]:
        if isinstance(value, str):
            label = t[value[1:]]
            value = label & 0xFF if value[0] == "<" else label >> 8
        g.a = g.nz(value)
        for addr in addresses:
            if addr in _DATA_POKES:
                m[addr] = value             # (a data table, not code)
            else:
                g.patch(addr, value)
