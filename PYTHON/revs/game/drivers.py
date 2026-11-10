"""Category: Drivers."""

from ..harness import routine
from ..symbols import (bestLapMinutes, bestLapSeconds, bestLapTenths, clockMinutes,
                       clockSeconds, clockTenths, driverLapNumber, numberOfLaps,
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
