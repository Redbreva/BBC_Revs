"""Category: Drivers."""

from ..harness import routine
from .. import symbols as S
from ..symbols import (T, bestLapMinutes, bestLapSeconds, bestLapTenths, clockMinutes,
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
