"""Category: Main loop."""

from ..harness import routine
from .. import symbols as S
from ..symbols import T
from . import car_geometry  # (PlaceCarsOnTrack; car_geometry imports this module)
from .drivers import (AddTimeToTimer, ClearTotalRaceTime, ProcessOvertaking, SetDriverSpeed, SetPlayerPositions,
                      SwapDriverPosition, ZeroTimer)
from . import keyboard
from .maths import ConvertNumberToBCD
from .sound import DefineEnvelope
from .text import PrintBestLapTime, PrintFirstLine, PrintGearNumber, PrintSecondLine, PrintSecondLineGap


@routine()
def Delay(g):
    """Wait for T + 5 * 256 turns of an empty loop. On the BBC this is a
    pause; here the harness charges the equivalent 6502 time."""
    g.m[T] = 0
    g.x = g.nz(0)


@routine()
def ResetVariables(g):
    """Reset the variables for a new session on the track: clear the
    driving state, put every object on the start line, place the cars on
    the grid (in the order of the race, or in practice and qualifying with
    the player at the track's start position), reset the cars, and print
    the first and second lines."""
    m = g.m
    g.a = g.nz(0)
    g.x = g.nz(0x68)
    while True:                             # rese1
        m[S.playerMoving + g.x] = g.a
        g.x = g.dec(g.x)
        if g.n:
            break
    g.x = g.nz(0x7F)
    while True:                             # rese2
        m[S.xPlayerCoordHi + g.x] = g.a
        g.x = g.dec(g.x)
        if g.n:
            break
    g.jsr(DefineEnvelope)
    g.x = m[S.previousSignNumber] = g.nz(23)
    while True:                             # rese3
        g.a = m[S.objectSegmentHi + g.x] = g.nz(m[S.trackStartLine + 1])
        g.a = m[S.objectSegmentLo + g.x] = g.nz(m[S.trackStartLine])
        g.a = g.nz(0)
        m[S.objTrackSection + g.x] = m[S.objSectionSegmt + g.x] = 0
        g.x = g.dec(g.x)
        if g.n:
            break
    g.jsr(SetPlayerPositions)
    g.a = g.nz(1)
    g.bit(g.a, m[S.raceStarted])
    if not g.n:
        g.x = g.nz(m[S.trackStartPosition])
        g.y = g.nz(m[S.currentPosition])
        g.jsr(SwapDriverPosition)
        g.jsr(SetPlayerPositions)
        g.a = g.nz(m[S.trackCarSpacing])
    g.jsr(car_geometry.PlaceCarsOnTrack)    # rese4
    g.x = g.nz(19)
    while True:                             # rese5
        g.a = g.nz(0b10000000)
        m[S.objectStatus + g.x] = m[S.totalRaceMinutes + g.x] = g.a
        g.a = g.nz(0)
        for table in (S.driverLapNumber, S.carSteering, S.carProgress, S.carSpeedHi,
                      S.carStatus, S.carSpeedLo):
            m[table + g.x] = 0
        g.a = m[S.carSectionSpeed + g.x] = g.nz(255)
        g.x = g.dec(g.x)
        if g.n:
            break
    g.a = g.nz(1)
    m[S.gearNumber] = m[S.pastHalfway] = 1
    g.x = m[S.oddsOfEngineStart] = g.nz(7)
    g.x = g.dec(g.x)
    m[S.sectionListValid] = m[S.sectionListPointer] = g.x
    g.x = g.dec(g.x)
    while True:                             # rese6
        m[S.mirrorContents + g.x] = g.a
        g.x = g.dec(g.x)
        if g.n:
            break
    g.jsr(PrintGearNumber)
    g.a = g.nz(m[S.raceStarted])
    if not g.n:
        g.x = g.nz(40)
        g.jsr(PrintSecondLineGap)
        g.x = g.nz(1)
        g.jsr(ZeroTimer)
        g.jsr(PrintBestLapTime)
        g.a = m[S.firstLapStarted] = g.nz(0xDF)
        return
    m[S.updateDrivingInfo] = m[S.updateDriverInfo] = g.a    # rese7
    g.x = g.nz(43)
    g.jsr(PrintFirstLine)
    g.x = g.nz(44)
    g.jsr(PrintSecondLine)
    g.a = g.nz(m[S.currentPosition])
    g.jsr(ConvertNumberToBCD)
    m[S.positionChangeBCD] = g.a


@routine()
def ProcessTime(g):
    """Once per main loop: count down the timer adjustment, add time to the
    clock (unless the race is starting), count the main loop, and update the
    drivers' speeds once a second or so (every loop before the clock
    starts)."""
    m = g.m
    g.x = g.nz(m[S.timerAdjust])
    store = True
    if g.z:
        g.x = g.nz(m[S.trackTimerAdjust])
        g.x = g.inc(g.x)
        store = not g.z
    if store:
        g.x = g.dec(g.x)                    # tick1
        m[S.timerAdjust] = g.x
    g.a = g.nz(m[S.raceStarting])           # tick2
    if not g.n:
        g.x = g.nz(0)
        g.jsr(AddTimeToTimer)
    m[S.mainLoopCounterLo] = g.inc(m[S.mainLoopCounterLo])  # tick3
    if g.z:
        m[S.mainLoopCounterHi] = g.inc(m[S.mainLoopCounterHi])
    g.a = g.nz(m[S.clockSeconds])           # tick4
    if not g.z:
        g.a = g.nz(m[S.mainLoopCounterLo] & 31)
        if not g.z:
            return
    g.jsr(SetDriverSpeed)                   # tick5


@routine(waits=(S.fini1,))
def FinishRace(g):
    """After the player stops: keep the other cars going until the race is
    over (every car has finished or retired), or in practice and qualifying
    for a while, unless a key stops it. The top of each pass is a wait
    point, as the original lets interrupts and time pass there."""
    m = g.m
    g.a = g.nz(0)
    m[S.playerMoving] = m[S.raceStarting] = 0
    g.jsr(car_geometry.HideAllCars)
    g.x = g.nz(m[S.currentPlayer])
    g.jsr(ClearTotalRaceTime)
    while True:
        yield S.fini1                       # fini1
        g.jsr(ProcessTime)
        g.y = g.nz(0)
        yield from keyboard.ProcessShiftedKeys(g)
        g.a = g.nz(m[S.configStop])
        if g.n:
            return                          # fini4
        g.jsr(car_geometry.MoveCars)
        g.jsr(ProcessOvertaking)
        g.jsr(SetPlayerPositions)
        g.x = g.nz(19)
        g.a = g.nz(m[S.raceStarted])
        if not g.n:                         # practice or qualifying
            g.cmp(g.x, m[S.currentPlayer])
            if not g.z:
                return
            g.a = g.nz(m[S.mainLoopCounterHi])
            g.cmp(g.a, 14)
            if g.c:
                return
            continue
        racing = False
        while True:                         # fini2: is any car still racing?
            g.a = g.nz(m[S.objectStatus + g.x] & 0b01000000)
            if g.z:
                g.a = g.nz(m[S.numberOfLaps])
                g.cmp(g.a, m[S.driverLapNumber + g.x])
                if g.c:
                    racing = True
                    break
            g.x = g.dec(g.x)                # fini3
            if g.n:
                break
        if not racing:
            return                          # fini4
