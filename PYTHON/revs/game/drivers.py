"""Category: Drivers."""

from ..harness import routine
from .. import symbols as S
from .maths import Absolute8Bit, Absolute16Bit, Multiply8x8
from ..symbols import (G, H, T, U, V, W, bestLapMinutes, bestLapSeconds, bestLapTenths, clockMinutes,
                       clockSeconds, clockTenths, driverLapNumber, driverNames1, driversInOrder, numberOfLaps,
                       objectStatus, totalRaceMinutes)


@routine()
def ZeroTimer(g):
    """Zero timer X (0 = the clock timer, 1 = the lap timer). Returns A = 0
    with the Z flag set."""
    m = g.m
    g.a = g.nz(0)
    m[clockTenths + g.x] = 0
    m[clockSeconds + g.x] = 0
    m[clockMinutes + g.x] = 0


@routine()
def ClearTotalRaceTime(g):
    """Clear driver X's total race time after an incomplete race."""
    m = g.m
    g.cmp(m[numberOfLaps], m[driverLapNumber + g.x])
    g.a = g.nz(0xC0)
    m[objectStatus + g.x] = 0xC0            # hide the driver's car
    if g.c:                                 # the driver did not finish the race
        m[totalRaceMinutes + g.x] = 0xC0


@routine()
def ResetBestLapTime(g):
    """Reset driver X's best lap time to 10:00.0."""
    m = g.m
    m[bestLapTenths + g.x] = 0
    m[bestLapSeconds + g.x] = 0
    g.a = g.nz(0x10)
    m[bestLapMinutes + g.x] = 0x10


@routine()
def GetPositionAhead(g):
    """Set X to the position ahead of position X (0 wraps round to 19)."""
    g.x = g.dec(g.x)
    if g.n:
        g.x = g.nz(19)


@routine()
def GetPositionBehind(g):
    """Set X to the position behind position X (19 wraps round to 0)."""
    g.x = g.inc(g.x)
    g.cmp(g.x, 20)
    if g.c:
        g.x = g.nz(0)


@routine()
def SwapDriverPosition(g):
    """Swap the drivers at positions X and Y. Returns the driver numbers now
    at those positions in X and Y."""
    m = g.m
    m[T] = m[driversInOrder + g.x]
    first = m[driversInOrder + g.x] = m[driversInOrder + g.y]
    m[driversInOrder + g.y] = m[T]
    g.x = first
    g.a = g.y = g.nz(m[T])


@routine()
def GetDriverAddress(g):
    """Set (Y A) to the address of driver X's 12-character name. The names
    are in five blocks of four, one block per page, starting at driverNames1."""
    g.c = 0
    g.y = g.adc(g.x >> 2, driverNames1 >> 8)
    g.c = 0
    a = (g.x & 3) << 2                      # (X mod 4) * 12, as * 4 + * 8
    g.m[T] = a
    a = g.adc(a << 1, a)
    g.a = g.adc(a, driverNames1 & 0xFF)


@routine()
def ResetBestLapTimes(g):
    """Reset the best lap times to 10:00.0 for all 20 drivers."""
    for x in range(19, -1, -1):
        g.x = x
        ResetBestLapTime(g)
    g.x = g.nz(0xFF)


@routine()
def AddTimeToTimer(g):
    """Add one main-loop iteration's worth of time to timer X (0 = clock,
    1 = lap). The timers are in BCD: minutes, seconds, tenths (where the
    tenths byte holds hundredths). Returns C set if the seconds changed."""
    m = g.m
    x = g.x
    # Normally 9/100 of a second per iteration, but 18/100 every so often to
    # match the speed of the track (timerAdjust counts up to trackTimerAdjust)
    g.y = m[S.timerAdjust]
    g.cmp(g.y, m[S.trackTimerAdjust])
    step = 0x18 if g.z else 0x09
    g.c = 0
    m[S.clockTenths + x] = g.adc_decimal(step, m[S.clockTenths + x])
    saved = g.php()                         # C = the seconds are about to change
    a = g.adc_decimal(m[S.clockSeconds + x], 0)
    g.cmp(a, 0x60)
    if g.c:
        a = 0
    m[S.clockSeconds + x] = a
    g.a = m[S.clockMinutes + x] = g.adc_decimal(m[S.clockMinutes + x], 0)
    if g.n:                                 # the timer has passed 79 minutes
        ZeroTimer(g)
        g.y = m[S.currentPlayer]
        g.a = 0x80
        m[S.totalRaceMinutes + g.y] = 0x80
    g.plp(saved)


@routine()
def CompareCarSegments(g):
    """As CompareSegments, but rounding by the two cars' progress within
    their segments."""
    g.c = 1
    g.sbc(g.m[S.carProgress + g.y], g.m[S.carProgress + g.x])     # only the borrow matters
    CompareSegments(g)


@routine()
def CompareSegments(g):
    """Work out how far apart objects X and Y are, in segments.

    Returns:    A, T    the distance: negative if X is ahead, positive if Y is
                C       set if they are 128 or more segments apart
                H       bit 7 set if they are close but on opposite sides of
                        the starting line
    """
    m = g.m
    x, y = g.x, g.y
    m[T] = g.sbc(m[S.objectSegmentLo + y], m[S.objectSegmentLo + x])
    g.a = g.sbc(m[S.objectSegmentHi + y], m[S.objectSegmentHi + x])
    saved = g.php()                         # N = which object is ahead
    if g.n:
        Absolute16Bit(g)                    # (A T) = |A T|
    m[S.U] = g.a
    g.c = 1
    if not g.z:
        # The distance is 256 or more, so measure it the other way round the
        # track instead, which swaps which object is "ahead"
        saved = (1, 0, 1 - saved[2], g.v)   # (PLA : EOR #&80 : PHP)
        m[T] = g.sbc(m[S.trackLength], m[T])
        g.a = g.sbc(m[S.trackLength + 1], m[S.U])
        if not g.z:
            g.plp(saved)
            g.c = 1
            return
        g.c = 0
    m[S.H] = g.ror(m[S.H])                  # bit 7 of H = same side of the line
    g.a = g.nz(m[T])
    g.cmp(g.a, 128)
    if g.c:
        g.plp(saved)
        g.c = 1
        return
    g.plp(saved)
    Absolute8Bit(g)                         # give the distance its sign
    m[T] = g.a
    g.nz(g.a)
    g.c = 0


@routine()
def UpdateLaps(g):
    """Driver X has crossed the start line: count the lap, work out the lap
    time (clock time minus the time at the last crossing, in BCD) and keep
    it if it is the driver's best. Does nothing for the player unless they
    have been past the halfway point."""
    m = g.m
    x = g.x
    g.bit(g.a, m[S.updateLapTimes])
    if g.n:
        return
    g.cmp(x, 20)
    if g.c:
        return
    g.a = g.asl(m[S.objectStatus + x])
    if g.n:
        return                              # the driver is no longer racing
    g.cmp(x, m[S.currentPlayer])
    if g.z:
        m[S.pastHalfway] = g.dec(m[S.pastHalfway])
        if not g.z:
            m[S.pastHalfway] = g.inc(m[S.pastHalfway])
            return
        g.a = 0x80
        m[S.updateDrivingInfo] = 0x80
    g.a = g.nz(m[S.driverLapNumber + x])
    if not g.n:
        m[S.driverLapNumber + x] = g.inc(m[S.driverLapNumber + x])
    g.bit(g.a, m[S.raceStarted])
    if g.n:                                 # in a race
        g.cmp(g.a, m[S.numberOfLaps])
        if g.c:
            if not g.z:
                return                      # already finished
            g.cmp(x, m[S.currentPlayer])
            if g.z:
                g.a = 80                    # the player has finished the race
                m[S.leaveTrackTimer] = 80
    else:                                   # practice or qualifying
        g.cmp(x, m[S.currentPlayer])
        if g.c and not g.z:
            return

    g.c = 1                                 # lap time = clock - time at last crossing
    m[T] = g.sbc_decimal(m[S.clockTenths], m[S.totalRaceTenths + x])
    a = g.sbc_decimal(m[S.clockSeconds], m[S.totalRaceSeconds + x])
    if not g.c:
        a = g.adc_decimal(a, 0x60)
        g.c = 0
    m[S.U] = a
    g.a = m[S.H] = g.sbc_decimal(m[S.clockMinutes], m[S.totalRaceMinutes + x])
    if g.c:
        g.c = 1                             # is it quicker than the best lap?
        g.sbc_decimal(m[T], m[S.bestLapTenths + x])
        g.sbc_decimal(m[S.U], m[S.bestLapSeconds + x])
        g.sbc_decimal(m[S.H], m[S.bestLapMinutes + x])
        if not g.c:
            m[S.bestLapTenths + x] = m[T] & 0xF0
            m[S.bestLapSeconds + x] = m[S.U]
            m[S.bestLapMinutes + x] = m[S.H]
    m[S.totalRaceTenths + x] = m[S.clockTenths]
    m[S.totalRaceSeconds + x] = m[S.clockSeconds]
    g.a = m[S.totalRaceMinutes + x] = g.nz(m[S.clockMinutes])


@routine()
def SetPlayerPositions(g):
    """Find the player's position in the race order, and the positions
    behind and ahead."""
    m = g.m
    g.a = m[S.currentPlayer]
    x = 19
    while True:
        g.cmp(g.a, m[S.driversInOrder + x])
        if g.z:
            break
        x = g.dec(x)
        if g.n:
            break
    g.x = m[S.currentPosition] = x
    GetPositionBehind(g)
    m[S.positionBehind] = g.x
    g.x = m[S.currentPosition]
    GetPositionAhead(g)
    m[S.positionAhead] = g.x


@routine()
def AddRacePoints(g):
    """Add the points for race position X to driver Y's total (BCD)."""
    m = g.m
    x, y = g.x, g.y
    g.c = 0
    m[S.totalPointsLo + y] = g.adc_decimal(m[S.totalPointsLo + y], m[S.racePointsLo + x])
    m[S.totalPointsHi + y] = g.adc_decimal(m[S.totalPointsHi + y], m[S.racePointsHi + x])
    g.a = m[S.totalPointsTop + y] = g.adc_decimal(m[S.totalPointsTop + y], 0)


@routine()
def SetDriverSpeed(g):
    """Give driver setSpeedForDriver a new speed: the track's base speed,
    plus a random amount (bunched around zero), less a penalty for their
    grid row, scaled by the race class. Then move on to the driver ahead."""
    m = g.m
    x = m[S.setSpeedForDriver]
    a = g.nz(g.sheila(0x68))
    saved = g.php()                         # N = a random sign
    a = g.nz(a & 0x7F)
    y = 16
    reduced = False
    while True:                             # squash the random number down
        g.cmp(a, 4)
        if not g.c:
            reduced = True
            break
        a = g.sbc(a, 4)
        y = g.dec(y)
        if y == 0:
            break
    if not reduced:
        y = 9
        while True:
            g.cmp(a, 7)
            if not g.c:
                break
            a = g.sbc(a, 7)
            y = g.dec(y)
            if y == 0:
                break
    g.plp(saved)
    g.a = a
    Absolute8Bit(g)
    a = g.asl(g.a)
    g.c = 1
    a = m[T] = g.sbc(a, m[S.driverGridRow + x])
    g.y = g.dec(m[S.raceClass])
    if not g.z:
        if not g.n:                         # Professional: halve the variation
            m[T] = g.rol(m[T])
            a = g.ror(a)
        else:                               # Novice: double it
            a = g.asl(a)
    g.c = 0
    g.a = m[S.driverSpeed + x] = g.adc(a, m[S.baseSpeed])
    g.x = x
    GetPositionAhead(g)
    m[S.setSpeedForDriver] = g.x


@routine()
def AwardRacePoints(g):
    """Award the points for race position X (6 = fastest lap) to the driver
    in that position, in BCD, scaled for multi-player races as the original
    does, then add them to the driver's total."""
    m = g.m
    x = g.x
    g.a = g.nz(0)
    m[S.racePointsLo + x] = m[S.racePointsHi + x] = m[U] = 0
    y = g.nz(m[S.driversInOrder + x])
    g.cmp(x, 6)
    if g.z:
        y = g.nz(m[S.driversInOrder])       # fastest lap: points go to the leader
    g.c = 1
    a = g.sbc(m[S.numberOfPlayers], 1)
    multiply = False
    if not g.z:
        g.cmp(y, m[S.currentPlayer])
        if g.z:
            multiply = True
        else:
            g.cmp(y, m[S.lowestPlayerNumber])
            if not g.c:
                a = g.asl(a)
                if g.z:
                    multiply = True
            else:
                a = g.nz(m[S.numberOfPlayers])
    else:
        a = g.nz(m[S.numberOfPlayers])
    if multiply:
        m[U] = a
        g.a, g.x, g.y = m[S.numberOfPlayers], x, y
        Multiply8x8(g)                      # (U T) = numberOfPlayers * A
        m[U] = g.a
    else:
        m[T] = a
    while True:                             # add the points (U T) times, in BCD
        g.c = 0
        m[S.racePointsLo + x] = g.adc_decimal(m[S.pointsForPlace + x], m[S.racePointsLo + x])
        g.a = m[S.racePointsHi + x] = g.adc_decimal(m[S.racePointsHi + x], 0)
        m[T] = g.dec(m[T])
        if not g.z:
            continue
        m[U] = g.dec(m[U])
        if g.n:
            break
    g.x, g.y = x, y
    AddRacePoints(g)


@routine()
def SortDrivers(g):
    """Bubble-sort driversInOrder by best lap time (A = 0), accumulated
    points (bit 6) or total race time (bit 7), and fill positionNumber,
    with tied drivers sharing a number (not for race times)."""
    m = g.m
    m[G] = g.a
    dio, pos = S.driversInOrder, S.positionNumber
    while True:
        m[V] = 0
        m[pos] = 0
        x = 1
        while True:
            m[W] = x
            y = m[dio + x]
            m[pos + x] = x
            x = m[dio - 1 + x]
            g.c = 1
            g.bit(x, m[G])
            swap = False
            if g.v:                         # points: the higher total first
                m[U] = g.sbc_decimal(m[S.totalPointsLo + x], m[S.totalPointsLo + y])
                m[H] = g.sbc_decimal(m[S.totalPointsHi + x], m[S.totalPointsHi + y])
                a = g.sbc_decimal(m[S.totalPointsTop + x], m[S.totalPointsTop + y])
                swap = not g.c
                tie_check = g.c
            elif g.n:                       # race time: the lower total first
                m[U] = g.sbc_decimal(m[S.totalRaceTenths + y], m[S.totalRaceTenths + x])
                m[H] = g.sbc_decimal(m[S.totalRaceSeconds + y], m[S.totalRaceSeconds + x])
                a = g.sbc_decimal(m[S.totalRaceMinutes + y], m[S.totalRaceMinutes + x])
                swap = not g.c
                tie_check = False           # (ties are not shared here)
            else:                           # best lap: the lower time first
                m[U] = g.sbc_decimal(m[S.bestLapTenths + y], m[S.bestLapTenths + x])
                m[H] = g.sbc_decimal(m[S.bestLapSeconds + y], m[S.bestLapSeconds + x])
                a = g.sbc_decimal(m[S.bestLapMinutes + y], m[S.bestLapMinutes + x])
                swap = not g.c
                tie_check = g.c
            if swap:
                m[T] = x
                x = m[W]
                m[dio - 1 + x] = y
                m[dio + x] = m[T]
                m[V] = g.dec(m[V])
            elif tie_check:
                a = g.nz(a | m[U] | m[H])
                if a == 0:                  # a tie: share the position number
                    x = g.dec(m[W])
                    m[pos + 1 + x] = m[pos + x]
            x = g.inc(m[W])
            g.cmp(x, 20)
            if not g.c:
                continue
            break
        a = g.nz(m[V])
        if a == 0:
            break
    g.a, g.x, g.y = a, x, y
    SetPlayerPositions(g)


@routine()
def InitialiseDrivers(g):
    """Put all 20 drivers on the starting grid in number order, two to a
    row, give each a speed and zero their points. Called with X = 0."""
    from .track_geometry import GetSectionSteering     # (imports drivers itself)
    m = g.m
    m[S.setSpeedForDriver] = g.x
    m[S.raceClass] = g.x
    GetSectionSteering(g)
    while True:
        x = g.x
        g.a = m[S.driversInOrder + x] = g.nz(x)
        g.a = g.lsr(g.a)
        m[S.driverGridRow + x] = g.a
        SetDriverSpeed(g)
        x = g.x
        m[S.totalPointsLo + x] = m[S.totalPointsHi + x] = m[S.totalPointsTop + x] = 0
        g.a = g.nz(x)
        if not g.a:
            break


@routine()
def ProcessOvertaking(g):
    """For each car from the player's position backwards round the order:
    swap it with the car ahead if it has passed it, otherwise set its
    steering and status for following or overtaking it."""
    m = g.m
    x = g.nz(m[S.currentPosition])
    while True:
        m[W] = x                            # tact1
        a = m[T] = g.nz(m[S.driversInOrder + x])
        g.x = x
        GetPositionAhead(g)
        g.a = g.nz(m[S.driversInOrder + g.x])
        m[G] = g.x
        y = g.nz(g.a)
        x = g.nz(m[T])
        g.a = g.nz(0)
        m[S.N] = 0
        m[S.carSteering + x] = 0
        g.x, g.y = x, y
        CompareCarSegments(g)
        x, y, a = g.x, g.y, g.a
        step = "tact18"
        if not g.c:
            if not g.n:
                step = "tact5"
            else:
                g.cmp(a, 0xF6)
                if g.c:                     # it has passed the car ahead
                    g.x, g.y = g.nz(m[W]), g.nz(m[G])
                    SwapDriverPosition(g)
                    x, y = g.x, g.y
                    g.c = 1
                    m[S.updateDriverInfo] = g.ror(m[S.updateDriverInfo])
                    g.cmp(y, m[S.currentPlayer])
                    t = None
                    if g.z:
                        t = 0x99            # the player has been passed
                    else:
                        g.cmp(x, m[S.currentPlayer])
                        if g.z:
                            t = 0x01        # the player has passed someone
                    if t is not None:
                        g.a = m[T] = g.nz(t)
                        a = g.nz(m[S.driverLapNumber + y])
                        m[S.H] = g.rol(m[S.H])
                        a = g.sbc(a, m[S.driverLapNumber + x])
                        if g.z:             # on the same lap
                            g.c = 0
                            a = m[S.positionChangeBCD] = g.adc_decimal(g.nz(m[T]), m[S.positionChangeBCD])
                    g.a = a
        if step == "tact5":
            # Part 2: manoeuvre into position behind the car ahead
            g.cmp(a, 5)
            if not g.c:
                g.c = 0
                g.nz(m[S.carSpeedLo + x])
                g.sbc(m[S.carSpeedLo + x], m[S.carSpeedLo + y])
                a = g.sbc(m[S.carSpeedHi + x], m[S.carSpeedHi + y])
                m[V] = g.ror(m[V])
                if g.n:                     # this car is the faster
                    a = g.lsr(a)
                    g.cmp(a, 30)
                    if g.c:
                        a = g.nz(30)
                    g.cmp(a, 4)
                    if not g.c:
                        a = g.nz(4)
                    m[S.SS] = a
                    g.cmp(g.nz(m[T]), 4)
                    a = g.nz(g.nz(m[S.carStatus + y]) & 0x40)
                    sub = None
                    if not g.z:
                        if not g.c:
                            a = g.nz(a | 0x80)
                        m[S.N] = a          # tact8
                        g.cmp(g.nz(m[S.carRacingLine + x]), m[S.carRacingLine + y])
                        m[T] = g.ror(m[T])
                        sub = "tact15"
                    elif g.c:
                        m[V] = g.lsr(m[V])  # tact10
                        sub = "tact11"
                    else:
                        m[S.N] = g.nz(0x40)
                        a = g.nz(m[S.carRacingLine + y])
                        g.cmp(a, m[S.carRacingLine + x])
                        m[T] = g.ror(m[T])
                        g.a = g.nz(a & 0xFF)
                        Absolute8Bit(g)
                        g.cmp(g.a, 60)
                        sub = "tact11" if not g.c else "tact12"
                    if sub == "tact11":
                        a = m[T] = g.nz(m[S.carRacingLine + y])
                        sub = "tact12"
                    if sub == "tact12":
                        g.nz(m[objectStatus + x])
                        if g.n:             # hidden: steer at random
                            a = g.nz(g.nz(g.sheila(0x68)) & 31)
                            if not g.z:
                                sub = None
                            else:
                                a = g.nz(g.nz(m[V] & 0x80) | m[S.N])
                                m[S.N] = a  # tact17
                                sub = None
                        else:
                            g.c = 1
                            a = g.sbc(m[S.carRacingLine + y], m[S.carRacingLine + x])
                            if not g.c:
                                a = g.nz(a ^ 0xFF)
                            g.cmp(a, 100)
                            if g.c:
                                sub = None
                            else:
                                g.cmp(a, 80)
                                if g.c:
                                    sub = "tact16"
                                else:
                                    # CMP #60 (75 in the extra tracks)
                                    g.cmp(a, g.code(S.tact14 + 9))
                                    if g.c:
                                        sub = "tact15"
                                    else:
                                        a = m[S.N] = g.nz(g.nz(m[V] & 0x80) | m[S.N])
                                        sub = "tact15"
                    if sub == "tact15":
                        a = m[S.carSteering + x] = g.nz(g.nz(m[T] & 0x80) | m[S.SS])
                        sub = "tact16"
                    if sub == "tact16":
                        a = m[S.N] = g.nz(m[S.N] | 0x10)
            g.a = a
        # Part 3 (tact18): store the status unless the car's status is fixed
        g.lsr(g.nz(m[S.carStatus + x]))
        g.a = g.nz(m[S.N])
        if not g.c:
            m[S.carStatus + x] = g.a
        g.x, g.y = g.nz(m[W]), y
        GetPositionBehind(g)
        x = g.x
        g.cmp(x, m[S.currentPosition])
        if g.z:
            return


@routine()
def PushCarOffTrack(g):
    """Push car X off the track and out of the race (does nothing for X >=
    20), then clear its total race time."""
    m = g.m
    x = g.x
    g.cmp(x, 20)
    if g.c:
        return
    g.a = g.nz(g.nz(g.nz(m[S.carRacingLine + x]) & 0x7F) | 0x45)
    m[S.carSteering + x] = g.a
    g.a = m[S.carStatus + x] = g.nz(0x91)
    ClearTotalRaceTime(g)                   # (the 6502 code falls through)
