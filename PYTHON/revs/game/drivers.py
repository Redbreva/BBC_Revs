"""Category: Drivers."""

from ..harness import routine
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
