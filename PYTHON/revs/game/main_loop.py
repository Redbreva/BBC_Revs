"""Category: Main loop."""

from ..harness import routine
from .. import extras, symbols as S
from ..symbols import T
from . import car_geometry  # (PlaceCarsOnTrack; car_geometry imports this module)
from .drivers import (AddTimeToTimer, ClearTotalRaceTime, ProcessOvertaking, SetDriverSpeed, SetPlayerPositions,
                      SwapDriverPosition, ZeroTimer)
from . import keyboard
from . import drawing, drivers, driving_model, objects, screen_buffer, screen_mode, sound, text, track_geometry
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


@routine(waits=(S.main5, S.main7))
def MainDrivingLoop(g):
    """The main driving loop: switch to the custom screen, then drive (one
    pass of main5 per frame of the game) until the player leaves the track,
    and switch back to mode 7. The top of each pass is a wait point, and so
    is the pause after crashing into the fence (main7)."""
    m = g.m
    yield from g.jsr_wait(screen_mode.SetCustomScreen)
    g.a = g.nz(0)
    m[S.printMode] = g.a
    g.jsr(screen_buffer.CopyDashData)
    g.jsr(drawing.DrawTrackView)
    g.bit(g.a, m[S.configStop])
    label = "main4" if g.v else "main1"     # back from the pits: main4
    while True:
        if label == "main1":
            g.x = g.nz(0)
            g.jsr(ZeroTimer)
            label = "main2"
        elif label == "main2":
            g.jsr(ResetVariables)
            label = "main3"
        elif label == "main3":
            g.jsr(car_geometry.BuildPlayerCar)
            label = "main4"
        elif label == "main4":
            g.a = g.nz(0)
            m[S.configStop] = g.a
            g.jsr(driving_model.ScaleWingSettings)
            label = "main5"
        elif label == "main5":
            yield S.main5
            g.jsr(ProcessTime)
            g.jsr(drawing.ShowStartingLights)
            g.jsr(keyboard.ProcessDrivingKeys)
            g.jsr(driving_model.ApplyDrivingModel)
            g.jsr(car_geometry.GetTrackAndMarkers)
            g.jsr(car_geometry.MovePlayerOnTrack)
            g.jsr(car_geometry.MovePlayerSegment)
            g.jsr(text.UpdateLapTimers)
            g.jsr(sound.MakeDrivingSounds)
            g.jsr(screen_buffer.ResetTrackLines)
            g.jsr(drawing.DrawTrack)
            g.jsr(sound.MakeDrivingSounds)
            g.jsr(screen_buffer.SetBackground)
            g.jsr(car_geometry.BuildRoadSign)
            g.x = g.nz(23)
            g.jsr(objects.DrawCarOrSign)
            g.jsr(objects.DrawCornerMarkers)
            g.jsr(car_geometry.MoveAndDrawCars)
            g.jsr(drawing.CopyTyreDashEdges)
            g.jsr(drawing.UpdateMirrors)
            g.jsr(sound.MakeDrivingSounds)
            g.jsr(screen_mode.MoveHorizon)
            g.jsr(car_geometry.ProcessContact)
            g.jsr(car_geometry.CheckForCrash)
            g.jsr(drawing.DrawTrackView)
            g.a = g.nz(m[S.screenSection])
            if g.n:
                m[S.screenSection] = g.inc(m[S.screenSection])
            g.a = g.nz(m[S.crashedIntoFence])   # main6
            if g.z:
                label = "main10"
            else:
                m[S.crashedIntoFence] = g.inc(m[S.crashedIntoFence])
                g.a = g.nz(156)
                m[S.irqCounter] = g.a
                label = "main7"
        elif label == "main7":
            yield S.main7                   # wait for irqCounter to go positive
            g.a = g.nz(m[S.irqCounter])
            if not g.n:
                label = "main8"
        elif label == "main8":
            g.a = g.nz(m[S.qualifyingTime])
            if g.n:
                label = "main1"
                continue
            g.a = g.nz(m[S.raceStarted])
            if not g.n:
                label = "main2"
                continue
            g.a = g.nz(m[S.raceClass])
            label = "main3" if g.z else "main9"
        elif label == "main9":
            g.jsr(sound.FlushSoundBuffers)
            g.a = g.nz(m[S.qualifyingTime])
            if g.n:
                label = "main8"
                continue
            g.x = g.nz(48)
            g.jsr(text.PrintSecondLineGap)
            yield from g.jsr_wait(FinishRace)
            g.a = g.nz(m[S.configStop])
            if not g.n:
                g.a = g.nz(0b00100000)
                m[S.configStop] = g.a
            label = "main13"
        elif label == "main10":
            g.y = g.nz(11 if extras.CAS else 9)     # (Revs+ adds SHIFT-f3 and f6)
            yield from g.jsr_wait(keyboard.ProcessShiftedKeys)
            g.a = g.nz(m[S.configStop])
            if g.z:
                label = "main11"
            elif not g.n:
                label = "main9"
            else:
                g.a = g.nz(g.a & 0b01000000)
                if g.z:
                    label = "main13"
                else:
                    g.a = g.nz(m[S.playerMoving])
                    if g.z:
                        label = "main13"
                    else:
                        g.a = g.nz(0)
                        m[S.configStop] = g.a
                        label = "main11"
        elif label == "main11":
            g.x = g.nz(m[S.leaveTrackTimer])
            if g.z:
                label = "main12"
            else:
                g.x = g.dec(g.x)
                if g.z:
                    label = "main9"
                else:
                    m[S.leaveTrackTimer] = g.x
                    label = "main12"
        elif label == "main12":
            g.jsr(sound.MakeDrivingSounds)
            g.jsr(drawing.UpdateDashboard)
            label = "main5"
        else:                               # main13: leave the track
            g.a = g.nz(0b10000000)
            g.jsr(screen_buffer.CopyDashData)
            g.jsr(screen_mode.KillCustomScreen)
            return


@routine()
def HeadToTrack(g):
    """Head to the track for practice or a qualifying lap (falls into
    HeadToTrack+2 with A = %00101000)."""
    g.a = g.nz(0b00101000)
    yield from HeadToTrack_plus2(g)


@routine("HeadToTrack", offset=2)
def HeadToTrack_plus2(g):
    """Head to the track, a race if bit 7 of A is set: get the wing
    settings and drive, again after each visit to the pits, restarting the
    game if the player chose to."""
    m = g.m
    m[S.raceStarted] = g.a
    m[S.raceStarting] = g.a
    while True:
        yield from g.jsr_wait(keyboard.GetWingSettings)    # race1
        yield from g.jsr_wait(MainDrivingLoop)
        g.bit(g.a, m[S.configStop])
        if g.v:
            continue                        # back from the pits
        if g.n:
            g.jsr(keyboard.RestartGame)     # (never returns)
        return                              # race2


@routine()
def MainLoop(g):
    """The main game loop: the menus, practice, the qualifying laps and the
    races of the competition. It never returns (RestartGame jumps back to
    its start)."""
    m = g.m
    g.x = g.nz(0)
    m[S.configStop] = g.x
    g.jsr(drivers.InitialiseDrivers)
    g.x = g.nz(4)
    g.jsr(text.PrintHeader)
    g.jsr(text.PrintHeaderChecks)
    g.x = g.nz(39)
    g.jsr(text.PrintToken)
    g.x = g.nz(2)
    yield from g.jsr_wait(keyboard.GetMenuOption)
    g.cmp(g.x, 1)
    if not g.c:                             # practice
        m[S.currentPlayer] = g.x
        g.x = g.dec(g.x)
        m[S.qualifyingTime] = g.x
        g.jsr(drivers.ResetBestLapTimes)
        yield from g.jsr_wait(HeadToTrack)
    g.a = g.nz(0)                           # game1
    m[S.competitionStarted] = g.a
    g.x = g.nz(21)
    g.jsr(text.PrintToken)
    g.x = g.nz(3)
    yield from g.jsr_wait(keyboard.GetMenuOption)
    m[S.raceClass] = g.x
    g.jsr(track_geometry.GetSectionSteering)
    label = "game2"
    while True:
        if label == "game2":
            g.x = g.nz(22)
            g.jsr(text.PrintToken)
            g.x = g.nz(3)
            yield from g.jsr_wait(keyboard.GetMenuOption)
            g.a = g.nz(m[S.timeFromOption + g.x])
            m[S.qualifyingTime] = g.a
            g.jsr(drivers.ResetBestLapTimes)
            g.a = g.nz(20)
            m[S.currentPlayer] = g.a
            label = "game3"
        elif label == "game3":
            m[S.currentPlayer] = g.dec(m[S.currentPlayer])
            g.x = g.nz(m[S.currentPlayer])
            g.jsr(drivers.ResetBestLapTime)
            g.a = g.nz(m[S.competitionStarted])
            if g.z:
                label = "game4"
                continue
            yield from g.jsr_wait(text.PrintDriverPrompt)
            yield from g.jsr_wait(HeadToTrack)
            g.a = g.nz(m[S.currentPlayer])
            g.cmp(g.a, m[S.lowestPlayerNumber])
            if not g.z:
                continue                    # game3
            g.a = g.nz(0)
            g.jsr(drivers.SortDrivers)
            label = "game9"
        elif label == "game4":
            g.x = g.nz(23)
            g.jsr(text.PrintToken)
            yield from g.jsr_wait(keyboard.GetDriverName)
            yield from g.jsr_wait(HeadToTrack)
            g.x = g.nz(m[S.currentPlayer])
            if g.z:
                label = "game5"
                continue
            g.x = g.nz(27)
            g.jsr(text.PrintToken)
            g.x = g.nz(2)
            yield from g.jsr_wait(keyboard.GetMenuOption)
            g.cmp(g.x, 0)
            label = "game3" if g.z else "game5"
        elif label == "game5":
            g.a = g.nz(m[S.currentPlayer])
            m[S.lowestPlayerNumber] = g.a
            g.a = g.nz(0)
            g.jsr(drivers.SortDrivers)
            g.x = g.nz(0)
            while True:                     # game6
                g.y = g.nz(m[S.driversInOrder + 19])
                g.cmp(g.y, m[S.lowestPlayerNumber])
                if not g.c:
                    break                   # game8
                g.a = g.nz(m[S.bestLapSeconds + g.y])
                g.c = 1
                g.a = g.sbc(g.a, m[S.trackLapTimeSec + g.x])
                g.a = g.nz(m[S.bestLapMinutes + g.y])
                g.a = g.sbc(g.a, m[S.trackLapTimeMin + g.x])
                if g.c:                     # game7
                    g.cmp(g.x, m[S.raceClass])
                    if not g.c:
                        m[S.raceClass] = g.x
                    break
                g.x = g.inc(g.x)
            g.x = g.nz(m[S.raceClass])      # game8
            g.jsr(track_geometry.GetSectionSteering)
            g.x = g.nz(26)
            g.jsr(text.PrintToken)
            g.jsr(text.PrintRaceClass)
            yield from g.jsr_wait(keyboard.WaitForSpace)
            label = "game9"
        elif label == "game9":
            g.x = g.nz(2)
            g.a = g.nz(0)
            yield from g.jsr_wait(text.PrintDriverTable)
            g.y = g.nz(19)
            while True:                     # game10
                g.a = g.nz(m[S.driversInOrder + g.y])
                m[S.driversInOrder2 + g.y] = g.a
                g.cmp(g.a, m[S.lowestPlayerNumber])
                if g.c:
                    g.x = g.nz(g.a)
                    g.a = g.nz(m[S.positionNumber + g.y])
                    g.a = g.lsr(g.a)
                    m[S.driverGridRow + g.x] = g.a
                g.y = g.dec(g.y)            # game11
                if g.n:
                    break
            g.a = g.nz(m[S.competitionStarted])
            if g.z:
                g.x = g.nz(28)
                g.jsr(text.PrintToken)
                g.a = g.nz(20)
                g.c = 1
                g.a = g.sbc(g.a, m[S.lowestPlayerNumber])
                m[S.numberOfPlayers] = g.a
                g.x = g.nz(3)
                yield from g.jsr_wait(keyboard.GetMenuOption)
                g.a = g.nz(m[S.lapsFromOption + g.x])
                m[S.numberOfLaps] = g.a
                m[S.lapsMenuOption] = g.x
            g.a = g.nz(20)                  # game12
            m[S.currentPlayer] = g.a
            label = "game13"
        else:                               # game13: each player races in turn
            m[S.currentPlayer] = g.dec(m[S.currentPlayer])
            yield from g.jsr_wait(text.PrintDriverPrompt)
            g.x = g.nz(19)
            while True:                     # game14
                g.a = g.nz(m[S.driversInOrder2 + g.x])
                m[S.driversInOrder + g.x] = g.a
                g.x = g.dec(g.x)
                if g.n:
                    break
            g.jsr(drivers.ResetBestLapTimes)
            g.a = g.nz(0b10000000)
            yield from g.jsr_wait(HeadToTrack_plus2)
            g.a = g.nz(0b10000000)
            g.jsr(drivers.SortDrivers)
            g.x = g.nz(5)
            while True:                     # game15
                g.jsr(drivers.AwardRacePoints)
                g.x = g.dec(g.x)
                if g.n:
                    break
            g.a = g.nz(0)
            g.jsr(drivers.SortDrivers)
            g.x = g.nz(6)
            g.jsr(drivers.AwardRacePoints)
            while True:                     # game16
                g.a = g.nz(0b10000000)
                g.jsr(drivers.SortDrivers)
                g.x = g.nz(1)
                g.a = g.nz(4)
                yield from g.jsr_wait(text.PrintDriverTable)
                g.a = g.nz(0)
                g.jsr(drivers.SortDrivers)
                g.x = g.nz(6)
                g.a = g.nz(0)
                yield from g.jsr_wait(text.PrintDriverTable)
                g.a = g.nz(0b01000000)
                g.jsr(drivers.SortDrivers)
                g.x = g.nz(3)
                m[S.competitionStarted] = g.x
                g.a = g.nz(0x88)
                yield from g.jsr_wait(text.PrintDriverTable)
                g.bit(g.a, m[S.G])
                if g.n:
                    break                   # (RETURN shows the tables again)
            g.a = g.nz(m[S.currentPlayer])
            g.cmp(g.a, m[S.lowestPlayerNumber])
            label = "game13" if not g.z else "game2"
