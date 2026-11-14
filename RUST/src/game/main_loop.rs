#![allow(non_snake_case)]

use crate::game::car_geometry;
use crate::game::drawing;
use crate::game::drivers::{
    self, AddTimeToTimer, ClearTotalRaceTime, ProcessOvertaking, SetDriverSpeed,
    SetPlayerPositions, SwapDriverPosition, ZeroTimer,
};
use crate::game::driving_model;
use crate::game::keyboard;
use crate::game::maths::ConvertNumberToBCD;
use crate::game::objects;
use crate::game::screen_buffer;
use crate::game::screen_mode;
use crate::game::sound::{self, DefineEnvelope};
use crate::game::text::{
    self, PrintBestLapTime, PrintFirstLine, PrintGearNumber, PrintSecondLine, PrintSecondLineGap,
};
use crate::game::track_geometry;
use crate::state::{GameState, JumpTarget};
use crate::symbols as S;

/// Pause for roughly 256 inner loops.
pub fn Delay(g: &mut GameState) {
    g.m[S::T] = 0;
    g.x = g.nz(0);
}

/// Reset the variables for a new session on the track.
pub fn ResetVariables(g: &mut GameState) {
    g.a = g.nz(0);
    g.x = g.nz(0x68);
    loop {
        g.m[S::playerMoving + g.x as usize] = g.a;
        g.x = g.dec(g.x);
        if g.n {
            break;
        }
    }
    g.x = g.nz(0x7F);
    loop {
        g.m[S::xPlayerCoordHi + g.x as usize] = g.a;
        g.x = g.dec(g.x);
        if g.n {
            break;
        }
    }
    g.jsr(DefineEnvelope);
    g.x = g.nz(23);
    g.m[S::previousSignNumber] = g.x;
    loop {
        let xi = g.x as usize;
        g.a = g.nz(g.m[S::trackStartLine + 1]);
        g.m[S::objectSegmentHi + xi] = g.a;
        g.a = g.nz(g.m[S::trackStartLine]);
        g.m[S::objectSegmentLo + xi] = g.a;
        g.a = g.nz(0);
        g.m[S::objTrackSection + xi] = 0;
        g.m[S::objSectionSegmt + xi] = 0;
        g.x = g.dec(g.x);
        if g.n {
            break;
        }
    }
    g.jsr(SetPlayerPositions);
    g.a = g.nz(1);
    g.bit(g.a, g.m[S::raceStarted]);
    if !g.n {
        g.x = g.nz(g.m[S::trackStartPosition]);
        g.y = g.nz(g.m[S::currentPosition]);
        g.jsr(SwapDriverPosition);
        g.jsr(SetPlayerPositions);
        g.a = g.nz(g.m[S::trackCarSpacing]);
    }
    g.jsr(car_geometry::PlaceCarsOnTrack);
    g.x = g.nz(19);
    loop {
        let xi = g.x as usize;
        g.a = g.nz(0b1000_0000);
        g.m[S::objectStatus + xi] = g.a;
        g.m[S::totalRaceMinutes + xi] = g.a;
        g.a = g.nz(0);
        for table in [
            S::driverLapNumber,
            S::carSteering,
            S::carProgress,
            S::carSpeedHi,
            S::carStatus,
            S::carSpeedLo,
        ] {
            g.m[table + xi] = 0;
        }
        g.a = g.nz(255);
        g.m[S::carSectionSpeed + xi] = g.a;
        g.x = g.dec(g.x);
        if g.n {
            break;
        }
    }
    g.a = g.nz(1);
    g.m[S::gearNumber] = 1;
    g.m[S::pastHalfway] = 1;
    g.x = g.nz(7);
    g.m[S::oddsOfEngineStart] = g.x;
    g.x = g.dec(g.x);
    g.m[S::sectionListValid] = g.x;
    g.m[S::sectionListPointer] = g.x;
    g.x = g.dec(g.x);
    loop {
        g.m[S::mirrorContents + g.x as usize] = g.a;
        g.x = g.dec(g.x);
        if g.n {
            break;
        }
    }
    g.jsr(PrintGearNumber);
    g.a = g.nz(g.m[S::raceStarted]);
    if !g.n {
        g.x = g.nz(40);
        g.jsr(PrintSecondLineGap);
        g.x = g.nz(1);
        g.jsr(ZeroTimer);
        g.jsr(PrintBestLapTime);
        g.a = g.nz(0xDF);
        g.m[S::firstLapStarted] = g.a;
        return;
    }
    g.m[S::updateDrivingInfo] = g.a;
    g.m[S::updateDriverInfo] = g.a;
    g.x = g.nz(43);
    g.jsr(PrintFirstLine);
    g.x = g.nz(44);
    g.jsr(PrintSecondLine);
    g.a = g.nz(g.m[S::currentPosition]);
    g.jsr(ConvertNumberToBCD);
    g.m[S::positionChangeBCD] = g.a;
}

/// Once per main loop: count down the timer adjustment, add time to the
/// clock (unless the race is starting), count the main loop, and update the
/// drivers' speeds once a second or so.
pub fn ProcessTime(g: &mut GameState) {
    g.x = g.nz(g.m[S::timerAdjust]);
    let mut store = true;
    if g.z {
        g.x = g.nz(g.m[S::trackTimerAdjust]);
        g.x = g.inc(g.x);
        store = !g.z;
    }
    if store {
        g.x = g.dec(g.x);
        g.m[S::timerAdjust] = g.x;
    }
    g.a = g.nz(g.m[S::raceStarting]);
    if !g.n {
        g.x = g.nz(0);
        g.jsr(AddTimeToTimer);
    }
    g.m[S::mainLoopCounterLo] = g.inc(g.m[S::mainLoopCounterLo]);
    if g.z {
        g.m[S::mainLoopCounterHi] = g.inc(g.m[S::mainLoopCounterHi]);
    }
    g.a = g.nz(g.m[S::clockSeconds]);
    if !g.z {
        g.a = g.nz(g.m[S::mainLoopCounterLo] & 31);
        if !g.z {
            return;
        }
    }
    g.jsr(SetDriverSpeed);
}

/// After the player stops: keep the other cars going until the race is
/// over, or in practice and qualifying for a while, unless a key stops it.
pub fn FinishRace(g: &mut GameState) {
    g.a = g.nz(0);
    g.m[S::playerMoving] = 0;
    g.m[S::raceStarting] = 0;
    g.jsr(car_geometry::HideAllCars);
    g.x = g.nz(g.m[S::currentPlayer]);
    g.jsr(ClearTotalRaceTime);
    loop {
        g.wait(S::fini1);
        g.jsr(ProcessTime);
        g.y = g.nz(0);
        g.jsr(keyboard::ProcessShiftedKeys);
        g.a = g.nz(g.m[S::configStop]);
        if g.n {
            return;
        }
        g.jsr(car_geometry::MoveCars);
        g.jsr(ProcessOvertaking);
        g.jsr(SetPlayerPositions);
        g.x = g.nz(19);
        g.a = g.nz(g.m[S::raceStarted]);
        if !g.n {
            g.cmp(g.x, g.m[S::currentPlayer]);
            if !g.z {
                return;
            }
            g.a = g.nz(g.m[S::mainLoopCounterHi]);
            g.cmp(g.a, 14);
            if g.c {
                return;
            }
            continue;
        }
        let mut racing = false;
        loop {
            let xi = g.x as usize;
            g.a = g.nz(g.m[S::objectStatus + xi] & 0b0100_0000);
            if g.z {
                g.a = g.nz(g.m[S::numberOfLaps]);
                g.cmp(g.a, g.m[S::driverLapNumber + xi]);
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
pub fn MainDrivingLoop(g: &mut GameState) {
    g.jsr(screen_mode::SetCustomScreen);
    g.a = g.nz(0);
    g.m[S::printMode] = g.a;
    g.jsr(screen_buffer::CopyDashData);
    g.jsr(drawing::DrawTrackView);
    g.bit(g.a, g.m[S::configStop]);
    let mut label = if g.v { "main4" } else { "main1" };
    loop {
        if label == "main1" {
            g.x = g.nz(0);
            g.jsr(ZeroTimer);
            label = "main2";
        } else if label == "main2" {
            g.jsr(ResetVariables);
            label = "main3";
        } else if label == "main3" {
            g.jsr(car_geometry::BuildPlayerCar);
            label = "main4";
        } else if label == "main4" {
            g.a = g.nz(0);
            g.m[S::configStop] = g.a;
            g.jsr(driving_model::ScaleWingSettings);
            label = "main5";
        } else if label == "main5" {
            g.wait(S::main5);
            g.jsr(ProcessTime);
            g.jsr(drawing::ShowStartingLights);
            g.jsr(keyboard::ProcessDrivingKeys);
            g.jsr(driving_model::ApplyDrivingModel);
            g.jsr(car_geometry::GetTrackAndMarkers);
            g.jsr(car_geometry::MovePlayerOnTrack);
            g.jsr(car_geometry::MovePlayerSegment);
            g.jsr(text::UpdateLapTimers);
            g.jsr(sound::MakeDrivingSounds);
            g.jsr(screen_buffer::ResetTrackLines);
            g.jsr(drawing::DrawTrack);
            g.jsr(sound::MakeDrivingSounds);
            g.jsr(screen_buffer::SetBackground);
            g.jsr(car_geometry::BuildRoadSign);
            g.x = g.nz(23);
            g.jsr(objects::DrawCarOrSign);
            g.jsr(objects::DrawCornerMarkers);
            g.jsr(car_geometry::MoveAndDrawCars);
            g.jsr(drawing::CopyTyreDashEdges);
            g.jsr(drawing::UpdateMirrors);
            g.jsr(sound::MakeDrivingSounds);
            g.jsr(screen_mode::MoveHorizon);
            g.jsr(car_geometry::ProcessContact);
            g.jsr(car_geometry::CheckForCrash);
            g.jsr(drawing::DrawTrackView);
            g.a = g.nz(g.m[S::screenSection]);
            if g.n {
                g.m[S::screenSection] = g.inc(g.m[S::screenSection]);
            }
            g.a = g.nz(g.m[S::crashedIntoFence]);
            if g.z {
                label = "main10";
            } else {
                g.m[S::crashedIntoFence] = g.inc(g.m[S::crashedIntoFence]);
                g.a = g.nz(156);
                g.m[S::irqCounter] = g.a;
                label = "main7";
            }
        } else if label == "main7" {
            g.wait(S::main7);
            g.a = g.nz(g.m[S::irqCounter]);
            if !g.n {
                label = "main8";
            }
        } else if label == "main8" {
            g.a = g.nz(g.m[S::qualifyingTime]);
            if g.n {
                label = "main1";
                continue;
            }
            g.a = g.nz(g.m[S::raceStarted]);
            if !g.n {
                label = "main2";
                continue;
            }
            g.a = g.nz(g.m[S::raceClass]);
            label = if g.z { "main3" } else { "main9" };
        } else if label == "main9" {
            g.jsr(sound::FlushSoundBuffers);
            g.a = g.nz(g.m[S::qualifyingTime]);
            if g.n {
                label = "main8";
                continue;
            }
            g.x = g.nz(48);
            g.jsr(text::PrintSecondLineGap);
            g.jsr(FinishRace);
            g.a = g.nz(g.m[S::configStop]);
            if !g.n {
                g.a = g.nz(0b0010_0000);
                g.m[S::configStop] = g.a;
            }
            label = "main13";
        } else if label == "main10" {
            // (Revs+ adds SHIFT-f3 and f6)
            g.y = g.nz(if crate::extras::cas() { 11 } else { 9 });
            g.jsr(keyboard::ProcessShiftedKeys);
            g.a = g.nz(g.m[S::configStop]);
            if g.z {
                label = "main11";
            } else if !g.n {
                label = "main9";
            } else {
                g.a = g.nz(g.a & 0b0100_0000);
                if g.z {
                    label = "main13";
                } else {
                    g.a = g.nz(g.m[S::playerMoving]);
                    if g.z {
                        label = "main13";
                    } else {
                        g.a = g.nz(0);
                        g.m[S::configStop] = g.a;
                        label = "main11";
                    }
                }
            }
        } else if label == "main11" {
            g.x = g.nz(g.m[S::leaveTrackTimer]);
            if g.z {
                label = "main12";
            } else {
                g.x = g.dec(g.x);
                if g.z {
                    label = "main9";
                } else {
                    g.m[S::leaveTrackTimer] = g.x;
                    label = "main12";
                }
            }
        } else if label == "main12" {
            g.jsr(sound::MakeDrivingSounds);
            g.jsr(drawing::UpdateDashboard);
            label = "main5";
        } else {
            g.a = g.nz(0b1000_0000);
            g.jsr(screen_buffer::CopyDashData);
            g.jsr(screen_mode::KillCustomScreen);
            return;
        }
    }
}

/// Head to the track for practice or a qualifying lap (falls into
/// HeadToTrack+2 with A = %00101000).
pub fn HeadToTrack(g: &mut GameState) {
    g.a = g.nz(0b0010_1000);
    HeadToTrack_plus2(g);
}

/// Head to the track, a race if bit 7 of A is set.
pub fn HeadToTrack_plus2(g: &mut GameState) {
    g.m[S::raceStarted] = g.a;
    g.m[S::raceStarting] = g.a;
    loop {
        g.jsr(keyboard::GetWingSettings);
        g.jsr(MainDrivingLoop);
        g.bit(g.a, g.m[S::configStop]);
        if g.v {
            continue;
        }
        if g.n {
            keyboard::RestartGame(g);
        }
        return;
    }
}

/// The main game loop: the menus, practice, the qualifying laps and the
/// races of the competition. It never returns (RestartGame jumps back to
/// its start).
pub fn MainLoop(g: &mut GameState) -> ! {
    loop {
        let res = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            main_loop_inner(g);
        }));
        match res {
            Ok(_) => {}
            Err(payload) => {
                if let Some(jt) = payload.downcast_ref::<JumpTarget>() {
                    if jt.addr == S::MainLoop {
                        g.s = jt.s;
                        continue;
                    }
                }
                std::panic::resume_unwind(payload);
            }
        }
    }
}

fn main_loop_inner(g: &mut GameState) {
    g.x = g.nz(0);
    g.m[S::configStop] = g.x;
    g.jsr(drivers::InitialiseDrivers);
    g.x = g.nz(4);
    g.jsr(text::PrintHeader);
    g.jsr(text::PrintHeaderChecks);
    g.x = g.nz(39);
    g.jsr(text::PrintToken);
    g.x = g.nz(2);
    g.jsr(keyboard::GetMenuOption);
    g.cmp(g.x, 1);
    if !g.c {
        g.m[S::currentPlayer] = g.x;
        g.x = g.dec(g.x);
        g.m[S::qualifyingTime] = g.x;
        g.jsr(drivers::ResetBestLapTimes);
        g.jsr(HeadToTrack);
    }
    g.a = g.nz(0);
    g.m[S::competitionStarted] = g.a;
    g.x = g.nz(21);
    g.jsr(text::PrintToken);
    g.x = g.nz(3);
    g.jsr(keyboard::GetMenuOption);
    g.m[S::raceClass] = g.x;
    g.jsr(track_geometry::GetSectionSteering);
    let mut label = "game2";
    loop {
        if label == "game2" {
            g.x = g.nz(22);
            g.jsr(text::PrintToken);
            g.x = g.nz(3);
            g.jsr(keyboard::GetMenuOption);
            g.a = g.nz(g.m[S::timeFromOption + g.x as usize]);
            g.m[S::qualifyingTime] = g.a;
            g.jsr(drivers::ResetBestLapTimes);
            g.a = g.nz(20);
            g.m[S::currentPlayer] = g.a;
            label = "game3";
        } else if label == "game3" {
            g.m[S::currentPlayer] = g.dec(g.m[S::currentPlayer]);
            g.x = g.nz(g.m[S::currentPlayer]);
            g.jsr(drivers::ResetBestLapTime);
            g.a = g.nz(g.m[S::competitionStarted]);
            if g.z {
                label = "game4";
                continue;
            }
            g.jsr(text::PrintDriverPrompt);
            g.jsr(HeadToTrack);
            g.a = g.nz(g.m[S::currentPlayer]);
            g.cmp(g.a, g.m[S::lowestPlayerNumber]);
            if !g.z {
                continue;
            }
            g.a = g.nz(0);
            g.jsr(drivers::SortDrivers);
            label = "game9";
        } else if label == "game4" {
            g.x = g.nz(23);
            g.jsr(text::PrintToken);
            g.jsr(keyboard::GetDriverName);
            g.jsr(HeadToTrack);
            g.x = g.nz(g.m[S::currentPlayer]);
            if g.z {
                label = "game5";
                continue;
            }
            g.x = g.nz(27);
            g.jsr(text::PrintToken);
            g.x = g.nz(2);
            g.jsr(keyboard::GetMenuOption);
            g.cmp(g.x, 0);
            label = if g.z { "game3" } else { "game5" };
        } else if label == "game5" {
            g.a = g.nz(g.m[S::currentPlayer]);
            g.m[S::lowestPlayerNumber] = g.a;
            g.a = g.nz(0);
            g.jsr(drivers::SortDrivers);
            g.x = g.nz(0);
            loop {
                g.y = g.nz(g.m[S::driversInOrder + 19]);
                g.cmp(g.y, g.m[S::lowestPlayerNumber]);
                if !g.c {
                    break;
                }
                g.a = g.nz(g.m[S::bestLapSeconds + g.y as usize]);
                g.c = true;
                g.a = g.sbc(g.a, g.m[S::trackLapTimeSec + g.x as usize]);
                g.a = g.nz(g.m[S::bestLapMinutes + g.y as usize]);
                g.a = g.sbc(g.a, g.m[S::trackLapTimeMin + g.x as usize]);
                if g.c {
                    g.cmp(g.x, g.m[S::raceClass]);
                    if !g.c {
                        g.m[S::raceClass] = g.x;
                    }
                    break;
                }
                g.x = g.inc(g.x);
            }
            g.x = g.nz(g.m[S::raceClass]);
            g.jsr(track_geometry::GetSectionSteering);
            g.x = g.nz(26);
            g.jsr(text::PrintToken);
            g.jsr(text::PrintRaceClass);
            g.jsr(keyboard::WaitForSpace);
            label = "game9";
        } else if label == "game9" {
            g.x = g.nz(2);
            g.a = g.nz(0);
            g.jsr(text::PrintDriverTable);
            g.y = g.nz(19);
            loop {
                g.a = g.nz(g.m[S::driversInOrder + g.y as usize]);
                g.m[S::driversInOrder2 + g.y as usize] = g.a;
                g.cmp(g.a, g.m[S::lowestPlayerNumber]);
                if g.c {
                    g.x = g.nz(g.a);
                    g.a = g.nz(g.m[S::positionNumber + g.y as usize]);
                    g.a = g.lsr(g.a);
                    g.m[S::driverGridRow + g.x as usize] = g.a;
                }
                g.y = g.dec(g.y);
                if g.n {
                    break;
                }
            }
            g.a = g.nz(g.m[S::competitionStarted]);
            if g.z {
                g.x = g.nz(28);
                g.jsr(text::PrintToken);
                g.a = g.nz(20);
                g.c = true;
                g.a = g.sbc(g.a, g.m[S::lowestPlayerNumber]);
                g.m[S::numberOfPlayers] = g.a;
                g.x = g.nz(3);
                g.jsr(keyboard::GetMenuOption);
                g.a = g.nz(g.m[S::lapsFromOption + g.x as usize]);
                g.m[S::numberOfLaps] = g.a;
                g.m[S::lapsMenuOption] = g.x;
            }
            g.a = g.nz(20);
            g.m[S::currentPlayer] = g.a;
            label = "game13";
        } else {
            g.m[S::currentPlayer] = g.dec(g.m[S::currentPlayer]);
            g.jsr(text::PrintDriverPrompt);
            g.x = g.nz(19);
            loop {
                g.a = g.nz(g.m[S::driversInOrder2 + g.x as usize]);
                g.m[S::driversInOrder + g.x as usize] = g.a;
                g.x = g.dec(g.x);
                if g.n {
                    break;
                }
            }
            g.jsr(drivers::ResetBestLapTimes);
            g.a = g.nz(0b1000_0000);
            g.jsr(HeadToTrack_plus2);
            g.a = g.nz(0b1000_0000);
            g.jsr(drivers::SortDrivers);
            g.x = g.nz(5);
            loop {
                g.jsr(drivers::AwardRacePoints);
                g.x = g.dec(g.x);
                if g.n {
                    break;
                }
            }
            g.a = g.nz(0);
            g.jsr(drivers::SortDrivers);
            g.x = g.nz(6);
            g.jsr(drivers::AwardRacePoints);
            loop {
                g.a = g.nz(0b1000_0000);
                g.jsr(drivers::SortDrivers);
                g.x = g.nz(1);
                g.a = g.nz(4);
                g.jsr(text::PrintDriverTable);
                g.a = g.nz(0);
                g.jsr(drivers::SortDrivers);
                g.x = g.nz(6);
                g.a = g.nz(0);
                g.jsr(text::PrintDriverTable);
                g.a = g.nz(0b0100_0000);
                g.jsr(drivers::SortDrivers);
                g.x = g.nz(3);
                g.m[S::competitionStarted] = g.x;
                g.a = g.nz(0x88);
                g.jsr(text::PrintDriverTable);
                g.bit(g.a, g.m[S::G]);
                if g.n {
                    break;
                }
            }
            g.a = g.nz(g.m[S::currentPlayer]);
            g.cmp(g.a, g.m[S::lowestPlayerNumber]);
            label = if !g.z { "game13" } else { "game2" };
        }
    }
}
