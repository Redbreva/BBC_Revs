import Foundation



/// Pause for roughly 256 inner loops.
func Delay(_ g: GameState) throws {
    g.m[S.T] = 0;
    g.x = g.nz(0);
}

/// Reset the variables for a new session on the track.
func ResetVariables(_ g: GameState) throws {
    g.a = g.nz(0);
    g.x = g.nz(0x68);
    while true {
        g.m[S.playerMoving &+ as_usize(g.x)] = g.a;
        g.x = g.dec(g.x);
        if g.n {
            break;
        }
    }
    g.x = g.nz(0x7F);
    while true {
        g.m[S.xPlayerCoordHi &+ as_usize(g.x)] = g.a;
        g.x = g.dec(g.x);
        if g.n {
            break;
        }
    }
    try g.jsr(DefineEnvelope);
    g.x = g.nz(23);
    g.m[S.previousSignNumber] = g.x;
    while true {
        let xi = as_usize(g.x);
        g.a = g.nz(g.m[S.trackStartLine &+ 1]);
        g.m[S.objectSegmentHi &+ xi] = g.a;
        g.a = g.nz(g.m[S.trackStartLine]);
        g.m[S.objectSegmentLo &+ xi] = g.a;
        g.a = g.nz(0);
        g.m[S.objTrackSection &+ xi] = 0;
        g.m[S.objSectionSegmt &+ xi] = 0;
        g.x = g.dec(g.x);
        if g.n {
            break;
        }
    }
    try g.jsr(SetPlayerPositions);
    g.a = g.nz(1);
    g.bit(g.a, g.m[S.raceStarted]);
    if !g.n {
        g.x = g.nz(g.m[S.trackStartPosition]);
        g.y = g.nz(g.m[S.currentPosition]);
        try g.jsr(SwapDriverPosition);
        try g.jsr(SetPlayerPositions);
        g.a = g.nz(g.m[S.trackCarSpacing]);
    }
    try g.jsr(PlaceCarsOnTrack);
    g.x = g.nz(19);
    while true {
        let xi = as_usize(g.x);
        g.a = g.nz(0b1000_0000);
        g.m[S.objectStatus &+ xi] = g.a;
        g.m[S.totalRaceMinutes &+ xi] = g.a;
        g.a = g.nz(0);
        for table in [
            S.driverLapNumber,
            S.carSteering,
            S.carProgress,
            S.carSpeedHi,
            S.carStatus,
            S.carSpeedLo,
        ] {
            g.m[table &+ xi] = 0;
        }
        g.a = g.nz(255);
        g.m[S.carSectionSpeed &+ xi] = g.a;
        g.x = g.dec(g.x);
        if g.n {
            break;
        }
    }
    g.a = g.nz(1);
    g.m[S.gearNumber] = 1;
    g.m[S.pastHalfway] = 1;
    g.x = g.nz(7);
    g.m[S.oddsOfEngineStart] = g.x;
    g.x = g.dec(g.x);
    g.m[S.sectionListValid] = g.x;
    g.m[S.sectionListPointer] = g.x;
    g.x = g.dec(g.x);
    while true {
        g.m[S.mirrorContents &+ as_usize(g.x)] = g.a;
        g.x = g.dec(g.x);
        if g.n {
            break;
        }
    }
    try g.jsr(PrintGearNumber);
    g.a = g.nz(g.m[S.raceStarted]);
    if !g.n {
        g.x = g.nz(40);
        try g.jsr(PrintSecondLineGap);
        g.x = g.nz(1);
        try g.jsr(ZeroTimer);
        try g.jsr(PrintBestLapTime);
        g.a = g.nz(0xDF);
        g.m[S.firstLapStarted] = g.a;
        return;
    }
    g.m[S.updateDrivingInfo] = g.a;
    g.m[S.updateDriverInfo] = g.a;
    g.x = g.nz(43);
    try g.jsr(PrintFirstLine);
    g.x = g.nz(44);
    try g.jsr(PrintSecondLine);
    g.a = g.nz(g.m[S.currentPosition]);
    try g.jsr(ConvertNumberToBCD);
    g.m[S.positionChangeBCD] = g.a;
}

/// Once per main loop: count down the timer adjustment, add time to the
/// clock (unless the race is starting), count the main loop, and update the
/// drivers' speeds once a second or so.
func ProcessTime(_ g: GameState) throws {
    g.x = g.nz(g.m[S.timerAdjust]);
    var store = true;
    if g.z {
        g.x = g.nz(g.m[S.trackTimerAdjust]);
        g.x = g.inc(g.x);
        store = !g.z;
    }
    if store {
        g.x = g.dec(g.x);
        g.m[S.timerAdjust] = g.x;
    }
    g.a = g.nz(g.m[S.raceStarting]);
    if !g.n {
        g.x = g.nz(0);
        try g.jsr(AddTimeToTimer);
    }
    g.m[S.mainLoopCounterLo] = g.inc(g.m[S.mainLoopCounterLo]);
    if g.z {
        g.m[S.mainLoopCounterHi] = g.inc(g.m[S.mainLoopCounterHi]);
    }
    g.a = g.nz(g.m[S.clockSeconds]);
    if !g.z {
        g.a = g.nz(g.m[S.mainLoopCounterLo] & 31);
        if !g.z {
            return;
        }
    }
    try g.jsr(SetDriverSpeed);
}

/// After the player stops: keep the other cars going until the race is
/// over, or in practice and qualifying for a while, unless a key stops it.
func FinishRace(_ g: GameState) throws {
    g.finishing = true
    defer { g.finishing = false }
    g.a = g.nz(0);
    g.m[S.playerMoving] = 0;
    g.m[S.raceStarting] = 0;
    try g.jsr(HideAllCars);
    g.x = g.nz(g.m[S.currentPlayer]);
    try g.jsr(ClearTotalRaceTime);
    while true {
        try g.wait(S.fini1);
        try g.jsr(ProcessTime);
        g.y = g.nz(0);
        try g.jsr(ProcessShiftedKeys);
        g.a = g.nz(g.m[S.configStop]);
        if g.n {
            return;
        }
        try g.jsr(MoveCars);
        try g.jsr(ProcessOvertaking);
        try g.jsr(SetPlayerPositions);
        g.x = g.nz(19);
        g.a = g.nz(g.m[S.raceStarted]);
        if !g.n {
            g.cmp(g.x, g.m[S.currentPlayer]);
            if !g.z {
                return;
            }
            g.a = g.nz(g.m[S.mainLoopCounterHi]);
            g.cmp(g.a, 14);
            if g.c {
                return;
            }
            continue;
        }
        var racing = false;
        while true {
            let xi = as_usize(g.x);
            g.a = g.nz(g.m[S.objectStatus &+ xi] & 0b0100_0000);
            if g.z {
                g.a = g.nz(g.m[S.numberOfLaps]);
                g.cmp(g.a, g.m[S.driverLapNumber &+ xi]);
                if g.c {
                    racing = true;
                    break;
                }
            }
            g.x = g.dec(g.x);
            if g.n {
                break;
            }
        }
        if !racing {
            return;
        }
    }
}

/// The main driving loop: switch to the custom screen, then drive (one
/// pass of main5 per frame of the game) until the player leaves the track,
/// and switch back to mode 7.
func MainDrivingLoop(_ g: GameState) throws {
    try g.jsr(SetCustomScreen);
    g.a = g.nz(0);
    g.m[S.printMode] = g.a;
    try g.jsr(CopyDashData);
    try g.jsr(DrawTrackView);
    g.bit(g.a, g.m[S.configStop]);
    var label = (g.v ? "main4" : "main1");
    while true {
        if label == "main1" {
            g.x = g.nz(0);
            try g.jsr(ZeroTimer);
            label = "main2";
        } else if label == "main2" {
            try g.jsr(ResetVariables);
            label = "main3";
        } else if label == "main3" {
            try g.jsr(BuildPlayerCar);
            label = "main4";
        } else if label == "main4" {
            g.a = g.nz(0);
            g.m[S.configStop] = g.a;
            try g.jsr(ScaleWingSettings);
            label = "main5";
        } else if label == "main5" {
            try g.wait(S.main5);
            try g.jsr(ProcessTime);
            try g.jsr(ShowStartingLights);
            try g.jsr(ProcessDrivingKeys);
            try g.jsr(ApplyDrivingModel);
            try g.jsr(GetTrackAndMarkers);
            try g.jsr(MovePlayerOnTrack);
            try g.jsr(MovePlayerSegment);
            try g.jsr(UpdateLapTimers);
            try g.jsr(MakeDrivingSounds);
            try g.jsr(ResetTrackLines);
            try g.jsr(DrawTrack);
            try g.jsr(MakeDrivingSounds);
            try g.jsr(SetBackground);
            try g.jsr(BuildRoadSign);
            g.x = g.nz(23);
            try g.jsr(DrawCarOrSign);
            try g.jsr(DrawCornerMarkers);
            try g.jsr(MoveAndDrawCars);
            try g.jsr(CopyTyreDashEdges);
            try g.jsr(UpdateMirrors);
            try g.jsr(MakeDrivingSounds);
            try g.jsr(MoveHorizon);
            try g.jsr(ProcessContact);
            try g.jsr(CheckForCrash);
            try g.jsr(DrawTrackView);
            g.a = g.nz(g.m[S.screenSection]);
            if g.n {
                g.m[S.screenSection] = g.inc(g.m[S.screenSection]);
            }
            g.a = g.nz(g.m[S.crashedIntoFence]);
            if g.z {
                label = "main10";
            } else {
                g.m[S.crashedIntoFence] = g.inc(g.m[S.crashedIntoFence]);
                g.a = g.nz(156);
                g.m[S.irqCounter] = g.a;
                label = "main7";
            }
        } else if label == "main7" {
            try g.wait(S.main7);
            g.a = g.nz(g.m[S.irqCounter]);
            if !g.n {
                label = "main8";
            }
        } else if label == "main8" {
            g.a = g.nz(g.m[S.qualifyingTime]);
            if g.n {
                label = "main1";
                continue;
            }
            g.a = g.nz(g.m[S.raceStarted]);
            if !g.n {
                label = "main2";
                continue;
            }
            g.a = g.nz(g.m[S.raceClass]);
            label = (g.z ? "main3" : "main9");
        } else if label == "main9" {
            try g.jsr(FlushSoundBuffers);
            g.a = g.nz(g.m[S.qualifyingTime]);
            if g.n {
                label = "main8";
                continue;
            }
            g.x = g.nz(48);
            try g.jsr(PrintSecondLineGap);
            try g.jsr(FinishRace);
            g.a = g.nz(g.m[S.configStop]);
            if !g.n {
                g.a = g.nz(0b0010_0000);
                g.m[S.configStop] = g.a;
            }
            label = "main13";
        } else if label == "main10" {
            // (Revs+ adds SHIFT-f3 and f6)
            g.y = g.nz((cas() ? 11 : 9));
            try g.jsr(ProcessShiftedKeys);
            g.a = g.nz(g.m[S.configStop]);
            if g.z {
                label = "main11";
            } else if !g.n {
                label = "main9";
            } else {
                g.a = g.nz(g.a & 0b0100_0000);
                if g.z {
                    label = "main13";
                } else {
                    g.a = g.nz(g.m[S.playerMoving]);
                    if g.z {
                        label = "main13";
                    } else {
                        g.a = g.nz(0);
                        g.m[S.configStop] = g.a;
                        label = "main11";
                    }
                }
            }
        } else if label == "main11" {
            g.x = g.nz(g.m[S.leaveTrackTimer]);
            if g.z {
                label = "main12";
            } else {
                g.x = g.dec(g.x);
                if g.z {
                    label = "main9";
                } else {
                    g.m[S.leaveTrackTimer] = g.x;
                    label = "main12";
                }
            }
        } else if label == "main12" {
            try g.jsr(MakeDrivingSounds);
            try g.jsr(UpdateDashboard);
            label = "main5";
        } else {
            g.a = g.nz(0b1000_0000);
            try g.jsr(CopyDashData);
            try g.jsr(KillCustomScreen);
            return;
        }
    }
}

/// Head to the track for practice or a qualifying lap (falls into
/// HeadToTrack+2 with A = %00101000).
func HeadToTrack(_ g: GameState) throws {
    g.a = g.nz(0b0010_1000);
    try HeadToTrack_plus2(g);
}

/// Head to the track, a race if bit 7 of A is set.
func HeadToTrack_plus2(_ g: GameState) throws {
    g.m[S.raceStarted] = g.a;
    g.m[S.raceStarting] = g.a;
    while true {
        try g.jsr(GetWingSettings);
        try g.jsr(MainDrivingLoop);
        g.bit(g.a, g.m[S.configStop]);
        if g.v {
            continue;
        }
        if g.n {
            try RestartGame(g);
        }
        return;
    }
}

/// The main game loop: the menus, practice, the qualifying laps and the
/// races of the competition. It never returns (RestartGame jumps back to
/// its start).
func MainLoop(_ g: GameState) throws -> Never {
    while true {
        do {
            try main_loop_inner(g)
        } catch let jt as JumpTarget where jt.addr == S.MainLoop {
            g.s = jt.s
            continue
        }
    }
}

func main_loop_inner(_ g: GameState) throws {
    g.x = g.nz(0);
    g.m[S.configStop] = g.x;
    try g.jsr(InitialiseDrivers);
    g.menu = .options(.main);
    g.x = g.nz(4);
    try g.jsr(PrintHeader);
    try g.jsr(PrintHeaderChecks);
    g.x = g.nz(39);
    try g.jsr(PrintToken);
    g.x = g.nz(2);
    try g.jsr(GetMenuOption);
    g.cmp(g.x, 1);
    if !g.c {
        g.m[S.currentPlayer] = g.x;
        g.x = g.dec(g.x);
        g.m[S.qualifyingTime] = g.x;
        try g.jsr(ResetBestLapTimes);
        try g.jsr(HeadToTrack);
    }
    g.a = g.nz(0);
    g.m[S.competitionStarted] = g.a;
    g.menu = .options(.raceClass);
    g.x = g.nz(21);
    try g.jsr(PrintToken);
    g.x = g.nz(3);
    try g.jsr(GetMenuOption);
    g.m[S.raceClass] = g.x;
    try g.jsr(GetSectionSteering);
    var label = "game2";
    while true {
        if label == "game2" {
            g.menu = .options(.qualifying);
            g.x = g.nz(22);
            try g.jsr(PrintToken);
            g.x = g.nz(3);
            try g.jsr(GetMenuOption);
            g.a = g.nz(g.m[S.timeFromOption &+ as_usize(g.x)]);
            g.m[S.qualifyingTime] = g.a;
            try g.jsr(ResetBestLapTimes);
            g.a = g.nz(20);
            g.m[S.currentPlayer] = g.a;
            label = "game3";
        } else if label == "game3" {
            g.m[S.currentPlayer] = g.dec(g.m[S.currentPlayer]);
            g.x = g.nz(g.m[S.currentPlayer]);
            try g.jsr(ResetBestLapTime);
            g.a = g.nz(g.m[S.competitionStarted]);
            if g.z {
                label = "game4";
                continue;
            }
            try g.jsr(PrintDriverPrompt);
            try g.jsr(HeadToTrack);
            g.a = g.nz(g.m[S.currentPlayer]);
            g.cmp(g.a, g.m[S.lowestPlayerNumber]);
            if !g.z {
                continue;
            }
            g.a = g.nz(0);
            try g.jsr(SortDrivers);
            label = "game9";
        } else if label == "game4" {
            g.menu = .name;
            g.x = g.nz(23);
            try g.jsr(PrintToken);
            try g.jsr(GetDriverName);
            try g.jsr(HeadToTrack);
            g.x = g.nz(g.m[S.currentPlayer]);
            if g.z {
                label = "game5";
                continue;
            }
            g.menu = .options(.anotherDriver);
            g.x = g.nz(27);
            try g.jsr(PrintToken);
            g.x = g.nz(2);
            try g.jsr(GetMenuOption);
            g.cmp(g.x, 0);
            label = (g.z ? "game3" : "game5");
        } else if label == "game5" {
            g.a = g.nz(g.m[S.currentPlayer]);
            g.m[S.lowestPlayerNumber] = g.a;
            g.a = g.nz(0);
            try g.jsr(SortDrivers);
            g.x = g.nz(0);
            while true {
                g.y = g.nz(g.m[S.driversInOrder &+ 19]);
                g.cmp(g.y, g.m[S.lowestPlayerNumber]);
                if !g.c {
                    break;
                }
                g.a = g.nz(g.m[S.bestLapSeconds &+ as_usize(g.y)]);
                g.c = true;
                g.a = g.sbc(g.a, g.m[S.trackLapTimeSec &+ as_usize(g.x)]);
                g.a = g.nz(g.m[S.bestLapMinutes &+ as_usize(g.y)]);
                g.a = g.sbc(g.a, g.m[S.trackLapTimeMin &+ as_usize(g.x)]);
                if g.c {
                    g.cmp(g.x, g.m[S.raceClass]);
                    if !g.c {
                        g.m[S.raceClass] = g.x;
                    }
                    break;
                }
                g.x = g.inc(g.x);
            }
            g.x = g.nz(g.m[S.raceClass]);
            try g.jsr(GetSectionSteering);
            g.menu = .raceStandard;
            g.x = g.nz(26);
            try g.jsr(PrintToken);
            try g.jsr(PrintRaceClass);
            try g.jsr(WaitForSpace);
            label = "game9";
        } else if label == "game9" {
            g.x = g.nz(2);
            g.a = g.nz(0);
            try g.jsr(PrintDriverTable);
            g.y = g.nz(19);
            while true {
                g.a = g.nz(g.m[S.driversInOrder &+ as_usize(g.y)]);
                g.m[S.driversInOrder2 &+ as_usize(g.y)] = g.a;
                g.cmp(g.a, g.m[S.lowestPlayerNumber]);
                if g.c {
                    g.x = g.nz(g.a);
                    g.a = g.nz(g.m[S.positionNumber &+ as_usize(g.y)]);
                    g.a = g.lsr(g.a);
                    g.m[S.driverGridRow &+ as_usize(g.x)] = g.a;
                }
                g.y = g.dec(g.y);
                if g.n {
                    break;
                }
            }
            g.a = g.nz(g.m[S.competitionStarted]);
            if g.z {
                g.menu = .options(.laps);
                g.x = g.nz(28);
                try g.jsr(PrintToken);
                g.a = g.nz(20);
                g.c = true;
                g.a = g.sbc(g.a, g.m[S.lowestPlayerNumber]);
                g.m[S.numberOfPlayers] = g.a;
                g.x = g.nz(3);
                try g.jsr(GetMenuOption);
                g.a = g.nz(g.m[S.lapsFromOption &+ as_usize(g.x)]);
                g.m[S.numberOfLaps] = g.a;
                g.m[S.lapsMenuOption] = g.x;
            }
            g.a = g.nz(20);
            g.m[S.currentPlayer] = g.a;
            label = "game13";
        } else {
            g.m[S.currentPlayer] = g.dec(g.m[S.currentPlayer]);
            try g.jsr(PrintDriverPrompt);
            g.x = g.nz(19);
            while true {
                g.a = g.nz(g.m[S.driversInOrder2 &+ as_usize(g.x)]);
                g.m[S.driversInOrder &+ as_usize(g.x)] = g.a;
                g.x = g.dec(g.x);
                if g.n {
                    break;
                }
            }
            try g.jsr(ResetBestLapTimes);
            g.a = g.nz(0b1000_0000);
            try g.jsr(HeadToTrack_plus2);
            g.a = g.nz(0b1000_0000);
            try g.jsr(SortDrivers);
            g.x = g.nz(5);
            while true {
                try g.jsr(AwardRacePoints);
                g.x = g.dec(g.x);
                if g.n {
                    break;
                }
            }
            g.a = g.nz(0);
            try g.jsr(SortDrivers);
            g.x = g.nz(6);
            try g.jsr(AwardRacePoints);
            while true {
                g.a = g.nz(0b1000_0000);
                try g.jsr(SortDrivers);
                g.x = g.nz(1);
                g.a = g.nz(4);
                try g.jsr(PrintDriverTable);
                g.a = g.nz(0);
                try g.jsr(SortDrivers);
                g.x = g.nz(6);
                g.a = g.nz(0);
                try g.jsr(PrintDriverTable);
                g.a = g.nz(0b0100_0000);
                try g.jsr(SortDrivers);
                g.x = g.nz(3);
                g.m[S.competitionStarted] = g.x;
                g.a = g.nz(0x88);
                try g.jsr(PrintDriverTable);
                g.bit(g.a, g.m[S.G]);
                if g.n {
                    break;
                }
            }
            g.a = g.nz(g.m[S.currentPlayer]);
            g.cmp(g.a, g.m[S.lowestPlayerNumber]);
            label = (!g.z ? "game13" : "game2");
        }
    }
}

