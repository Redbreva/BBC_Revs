//! Category: Drivers.
//! Transliterated from `PYTHON/revs/game/drivers.py`.

#![allow(non_snake_case)]

use crate::game::maths::{Absolute16Bit, Absolute8Bit, Multiply8x8};
use crate::game::track_geometry::GetSectionSteering;
use crate::state::GameState;
use crate::symbols::{
    self as S, bestLapMinutes, bestLapSeconds, bestLapTenths, clockMinutes, clockSeconds,
    clockTenths, driverLapNumber, driverNames1, driversInOrder, numberOfLaps, objectStatus,
    totalRaceMinutes, G, H, T, U, V, W,
};

/// Zero timer `X` (`0` = clock timer, `1` = lap timer). Returns `A = 0` with `Z` set.
pub fn ZeroTimer(g: &mut GameState) {
    let x = g.x as usize;
    g.a = g.nz(0);
    g.m[clockTenths + x] = 0;
    g.m[clockSeconds + x] = 0;
    g.m[clockMinutes + x] = 0;
}

/// Clear driver `X`'s total race time after an incomplete race.
pub fn ClearTotalRaceTime(g: &mut GameState) {
    let x = g.x as usize;
    let laps = g.m[numberOfLaps];
    let dlaps = g.m[driverLapNumber + x];
    g.cmp(laps, dlaps);
    g.a = g.nz(0xC0);
    g.m[objectStatus + x] = 0xC0; // hide the driver's car
    if g.c {
        g.m[totalRaceMinutes + x] = 0xC0;
    }
}

/// Reset driver `X`'s best lap time to 10:00.0.
pub fn ResetBestLapTime(g: &mut GameState) {
    let x = g.x as usize;
    g.m[bestLapTenths + x] = 0;
    g.m[bestLapSeconds + x] = 0;
    g.a = g.nz(0x10);
    g.m[bestLapMinutes + x] = 0x10;
}

/// Set `X` to the position ahead of position `X` (`0` wraps round to `19`).
pub fn GetPositionAhead(g: &mut GameState) {
    g.x = g.dec(g.x);
    if g.n {
        g.x = g.nz(19);
    }
}

/// Set `X` to the position behind position `X` (`19` wraps round to `0`).
pub fn GetPositionBehind(g: &mut GameState) {
    g.x = g.inc(g.x);
    g.cmp(g.x, 20);
    if g.c {
        g.x = g.nz(0);
    }
}

/// Swap the drivers at positions `X` and `Y`. Returns the driver numbers now
/// at those positions in `X` and `Y`.
pub fn SwapDriverPosition(g: &mut GameState) {
    let x = g.x as usize;
    let y = g.y as usize;
    g.m[T] = g.m[driversInOrder + x];
    let first = g.m[driversInOrder + y];
    g.m[driversInOrder + x] = first;
    g.m[driversInOrder + y] = g.m[T];
    g.x = first;
    let t = g.nz(g.m[T]);
    g.a = t;
    g.y = t;
}

/// Set `(Y A)` to the address of driver `X`'s 12-character name.
pub fn GetDriverAddress(g: &mut GameState) {
    g.c = false;
    g.y = g.adc(g.x >> 2, (driverNames1 >> 8) as u8);
    g.c = false;
    let a = (g.x & 3) << 2; // (X mod 4) * 12, as * 4 + * 8
    g.m[T] = a;
    let a = g.adc(a << 1, a);
    g.a = g.adc(a, (driverNames1 & 0xFF) as u8);
}

/// Reset the best lap times to 10:00.0 for all 20 drivers.
pub fn ResetBestLapTimes(g: &mut GameState) {
    for x in (0..20u8).rev() {
        g.x = x;
        ResetBestLapTime(g);
    }
    g.x = g.nz(0xFF);
}

/// Add one main-loop iteration's worth of time to timer `X` (`0` = clock, `1` = lap).
/// Returns `C` set if the seconds changed.
pub fn AddTimeToTimer(g: &mut GameState) {
    let x = g.x as usize;
    let y = g.m[S::timerAdjust];
    g.y = y;
    let target = g.m[S::trackTimerAdjust];
    g.cmp(y, target);
    let step = if g.z { 0x18 } else { 0x09 };
    g.c = false;
    let ct = g.m[S::clockTenths + x];
    g.m[S::clockTenths + x] = g.adc_decimal(step, ct);
    let saved = g.php();
    let cs = g.m[S::clockSeconds + x];
    let mut a = g.adc_decimal(cs, 0);
    g.cmp(a, 0x60);
    if g.c {
        a = 0;
    }
    g.m[S::clockSeconds + x] = a;
    let cm = g.m[S::clockMinutes + x];
    let cm_new = g.adc_decimal(cm, 0);
    g.m[S::clockMinutes + x] = cm_new;
    g.a = cm_new;
    if g.n {
        ZeroTimer(g);
        let p = g.m[S::currentPlayer] as usize;
        g.y = p as u8;
        g.a = 0x80;
        g.m[S::totalRaceMinutes + p] = 0x80;
    }
    g.plp(saved);
}

/// As `CompareSegments`, but rounding by the two cars' progress within their segments.
pub fn CompareCarSegments(g: &mut GameState) {
    g.c = true;
    let py = g.m[S::carProgress + g.y as usize];
    let px = g.m[S::carProgress + g.x as usize];
    g.sbc(py, px); // only the borrow matters
    CompareSegments(g);
}

/// Work out how far apart objects `X` and `Y` are, in segments.
///
/// Returns `A, T` = distance (negative if `X` ahead, positive if `Y` ahead),
/// `C` set if >= 128 segments apart, `H` bit 7 set if close on opposite sides of start line.
pub fn CompareSegments(g: &mut GameState) {
    let x = g.x as usize;
    let y = g.y as usize;
    let sy_lo = g.m[S::objectSegmentLo + y];
    let sx_lo = g.m[S::objectSegmentLo + x];
    g.m[T] = g.sbc(sy_lo, sx_lo);
    let sy_hi = g.m[S::objectSegmentHi + y];
    let sx_hi = g.m[S::objectSegmentHi + x];
    g.a = g.sbc(sy_hi, sx_hi);
    let mut saved = g.php();
    if g.n {
        Absolute16Bit(g);
    }
    g.m[S::U] = g.a;
    g.c = true;
    if !g.z {
        // Measure the other way round the track, flipping saved N
        saved = (true, false, !saved.2, g.v);
        let tl_lo = g.m[S::trackLength];
        let t = g.m[T];
        g.m[T] = g.sbc(tl_lo, t);
        let tl_hi = g.m[S::trackLength + 1];
        let u = g.m[S::U];
        g.a = g.sbc(tl_hi, u);
        if !g.z {
            g.plp(saved);
            g.c = true;
            return;
        }
        g.c = false;
    }
    let h = g.m[S::H];
    g.m[S::H] = g.ror(h);
    g.a = g.nz(g.m[T]);
    g.cmp(g.a, 128);
    if g.c {
        g.plp(saved);
        g.c = true;
        return;
    }
    g.plp(saved);
    Absolute8Bit(g);
    g.m[T] = g.a;
    g.nz(g.a);
    g.c = false;
}

/// Driver `X` has crossed the start line: count the lap, work out the lap time
/// (BCD), and keep it if it is the driver's best.
pub fn UpdateLaps(g: &mut GameState) {
    let x = g.x as usize;
    let ult = g.m[S::updateLapTimes];
    g.bit(g.a, ult);
    if g.n {
        return;
    }
    g.cmp(x as u8, 20);
    if g.c {
        return;
    }
    let st = g.m[S::objectStatus + x];
    g.a = g.asl(st);
    if g.n {
        return;
    }
    let cp = g.m[S::currentPlayer];
    g.cmp(x as u8, cp);
    if g.z {
        let ph = g.m[S::pastHalfway];
        let ph_dec = g.dec(ph);
        g.m[S::pastHalfway] = ph_dec;
        if !g.z {
            let ph_inc = g.inc(ph_dec);
            g.m[S::pastHalfway] = ph_inc;
            return;
        }
        g.a = 0x80;
        g.m[S::updateDrivingInfo] = 0x80;
    }
    g.a = g.nz(g.m[S::driverLapNumber + x]);
    if !g.n {
        let dl = g.m[S::driverLapNumber + x];
        g.m[S::driverLapNumber + x] = g.inc(dl);
    }
    let rs = g.m[S::raceStarted];
    g.bit(g.a, rs);
    if g.n {
        let nl = g.m[S::numberOfLaps];
        g.cmp(g.a, nl);
        if g.c {
            if !g.z {
                return;
            }
            let cp = g.m[S::currentPlayer];
            g.cmp(x as u8, cp);
            if g.z {
                g.a = 80;
                g.m[S::leaveTrackTimer] = 80;
            }
        }
    } else {
        let cp = g.m[S::currentPlayer];
        g.cmp(x as u8, cp);
        if g.c && !g.z {
            return;
        }
    }

    g.c = true;
    let ct = g.m[S::clockTenths];
    let trt = g.m[S::totalRaceTenths + x];
    g.m[T] = g.sbc_decimal(ct, trt);
    let cs = g.m[S::clockSeconds];
    let trs = g.m[S::totalRaceSeconds + x];
    let mut a = g.sbc_decimal(cs, trs);
    if !g.c {
        a = g.adc_decimal(a, 0x60);
        g.c = false;
    }
    g.m[S::U] = a;
    let cm = g.m[S::clockMinutes];
    let trm = g.m[S::totalRaceMinutes + x];
    let h = g.sbc_decimal(cm, trm);
    g.m[S::H] = h;
    g.a = h;
    if g.c {
        g.c = true;
        let tv = g.m[T];
        let blt = g.m[S::bestLapTenths + x];
        g.sbc_decimal(tv, blt);
        let uv = g.m[S::U];
        let bls = g.m[S::bestLapSeconds + x];
        g.sbc_decimal(uv, bls);
        let hv = g.m[S::H];
        let blm = g.m[S::bestLapMinutes + x];
        g.sbc_decimal(hv, blm);
        if !g.c {
            g.m[S::bestLapTenths + x] = g.m[T] & 0xF0;
            g.m[S::bestLapSeconds + x] = g.m[S::U];
            g.m[S::bestLapMinutes + x] = g.m[S::H];
        }
    }
    g.m[S::totalRaceTenths + x] = g.m[S::clockTenths];
    g.m[S::totalRaceSeconds + x] = g.m[S::clockSeconds];
    let cm = g.nz(g.m[S::clockMinutes]);
    g.m[S::totalRaceMinutes + x] = cm;
    g.a = cm;
}

/// Find the player's position in the race order, and the positions behind and ahead.
pub fn SetPlayerPositions(g: &mut GameState) {
    g.a = g.m[S::currentPlayer];
    let mut x: u8 = 19;
    loop {
        let dio = g.m[S::driversInOrder + x as usize];
        g.cmp(g.a, dio);
        if g.z {
            break;
        }
        x = g.dec(x);
        if g.n {
            break;
        }
    }
    g.m[S::currentPosition] = x;
    g.x = x;
    GetPositionBehind(g);
    g.m[S::positionBehind] = g.x;
    g.x = g.m[S::currentPosition];
    GetPositionAhead(g);
    g.m[S::positionAhead] = g.x;
}

/// Add the points for race position `X` to driver `Y`'s total (BCD).
pub fn AddRacePoints(g: &mut GameState) {
    let x = g.x as usize;
    let y = g.y as usize;
    g.c = false;
    let tpl = g.m[S::totalPointsLo + y];
    let rpl = g.m[S::racePointsLo + x];
    g.m[S::totalPointsLo + y] = g.adc_decimal(tpl, rpl);
    let tph = g.m[S::totalPointsHi + y];
    let rph = g.m[S::racePointsHi + x];
    g.m[S::totalPointsHi + y] = g.adc_decimal(tph, rph);
    let tpt = g.m[S::totalPointsTop + y];
    let res = g.adc_decimal(tpt, 0);
    g.m[S::totalPointsTop + y] = res;
    g.a = res;
}

/// Give driver `setSpeedForDriver` a new speed, then move on to the driver ahead.
pub fn SetDriverSpeed(g: &mut GameState) {
    let x = g.m[S::setSpeedForDriver];
    let r = g.sheila(0x68);
    let mut a = g.nz(r);
    let saved = g.php();
    a = g.nz(a & 0x7F);
    let mut y = 16;
    let mut reduced = false;
    loop {
        g.cmp(a, 4);
        if !g.c {
            reduced = true;
            break;
        }
        a = g.sbc(a, 4);
        y = g.dec(y);
        if y == 0 {
            break;
        }
    }
    if !reduced {
        y = 9;
        loop {
            g.cmp(a, 7);
            if !g.c {
                break;
            }
            a = g.sbc(a, 7);
            y = g.dec(y);
            if y == 0 {
                break;
            }
        }
    }
    g.plp(saved);
    g.a = a;
    Absolute8Bit(g);
    a = g.asl(g.a);
    g.c = true;
    let row = g.m[S::driverGridRow + x as usize];
    a = g.sbc(a, row);
    g.m[T] = a;
    let rc = g.m[S::raceClass];
    g.y = g.dec(rc);
    if !g.z {
        if !g.n {
            let t = g.m[T];
            g.m[T] = g.rol(t);
            a = g.ror(a);
        } else {
            a = g.asl(a);
        }
    }
    g.c = false;
    let bs = g.m[S::baseSpeed];
    let res = g.adc(a, bs);
    g.m[S::driverSpeed + x as usize] = res;
    g.a = res;
    g.x = x;
    GetPositionAhead(g);
    g.m[S::setSpeedForDriver] = g.x;
}

/// Award the points for race position `X` (`6` = fastest lap) to the driver
/// in that position, in BCD, scaled for multi-player races.
pub fn AwardRacePoints(g: &mut GameState) {
    let x = g.x;
    let xu = x as usize;
    g.a = g.nz(0);
    g.m[S::racePointsLo + xu] = 0;
    g.m[S::racePointsHi + xu] = 0;
    g.m[U] = 0;
    let mut y = g.nz(g.m[S::driversInOrder + xu]);
    g.cmp(x, 6);
    if g.z {
        y = g.nz(g.m[S::driversInOrder]);
    }
    g.c = true;
    let np = g.m[S::numberOfPlayers];
    let mut a = g.sbc(np, 1);
    let mut multiply = false;
    if !g.z {
        let cp = g.m[S::currentPlayer];
        g.cmp(y, cp);
        if g.z {
            multiply = true;
        } else {
            let lp = g.m[S::lowestPlayerNumber];
            g.cmp(y, lp);
            if !g.c {
                a = g.asl(a);
                if g.z {
                    multiply = true;
                }
            } else {
                a = g.nz(g.m[S::numberOfPlayers]);
            }
        }
    } else {
        a = g.nz(g.m[S::numberOfPlayers]);
    }
    if multiply {
        g.m[U] = a;
        g.a = g.m[S::numberOfPlayers];
        g.x = x;
        g.y = y;
        Multiply8x8(g);
        g.m[U] = g.a;
    } else {
        g.m[T] = a;
    }
    loop {
        g.c = false;
        let pfp = g.m[S::pointsForPlace + xu];
        let rpl = g.m[S::racePointsLo + xu];
        g.m[S::racePointsLo + xu] = g.adc_decimal(pfp, rpl);
        let rph = g.m[S::racePointsHi + xu];
        let res = g.adc_decimal(rph, 0);
        g.m[S::racePointsHi + xu] = res;
        g.a = res;
        let t = g.m[T];
        g.m[T] = g.dec(t);
        if !g.z {
            continue;
        }
        let u = g.m[U];
        g.m[U] = g.dec(u);
        if g.n {
            break;
        }
    }
    g.x = x;
    g.y = y;
    AddRacePoints(g);
}

/// Bubble-sort `driversInOrder` by best lap time (`A = 0`), accumulated points
/// (bit 6) or total race time (bit 7), and fill `positionNumber`.
pub fn SortDrivers(g: &mut GameState) {
    g.m[G] = g.a;
    let dio = S::driversInOrder;
    let pos = S::positionNumber;
    let mut a: u8;
    let mut x: u8;
    let mut y: u8;
    loop {
        g.m[V] = 0;
        g.m[pos] = 0;
        x = 1;
        loop {
            g.m[W] = x;
            let xu = x as usize;
            y = g.m[dio + xu];
            g.m[pos + xu] = x;
            x = g.m[dio - 1 + xu];
            let xi = x as usize;
            let yi = y as usize;
            g.c = true;
            let gv = g.m[G];
            g.bit(x, gv);
            let swap;
            let tie_check;
            if g.v {
                let xlo = g.m[S::totalPointsLo + xi];
                let ylo = g.m[S::totalPointsLo + yi];
                g.m[U] = g.sbc_decimal(xlo, ylo);
                let xhi = g.m[S::totalPointsHi + xi];
                let yhi = g.m[S::totalPointsHi + yi];
                g.m[H] = g.sbc_decimal(xhi, yhi);
                let xtop = g.m[S::totalPointsTop + xi];
                let ytop = g.m[S::totalPointsTop + yi];
                a = g.sbc_decimal(xtop, ytop);
                swap = !g.c;
                tie_check = g.c;
            } else if g.n {
                let yt = g.m[S::totalRaceTenths + yi];
                let xt = g.m[S::totalRaceTenths + xi];
                g.m[U] = g.sbc_decimal(yt, xt);
                let ys = g.m[S::totalRaceSeconds + yi];
                let xs = g.m[S::totalRaceSeconds + xi];
                g.m[H] = g.sbc_decimal(ys, xs);
                let ym = g.m[S::totalRaceMinutes + yi];
                let xm = g.m[S::totalRaceMinutes + xi];
                a = g.sbc_decimal(ym, xm);
                swap = !g.c;
                tie_check = false;
            } else {
                let yt = g.m[S::bestLapTenths + yi];
                let xt = g.m[S::bestLapTenths + xi];
                g.m[U] = g.sbc_decimal(yt, xt);
                let ys = g.m[S::bestLapSeconds + yi];
                let xs = g.m[S::bestLapSeconds + xi];
                g.m[H] = g.sbc_decimal(ys, xs);
                let ym = g.m[S::bestLapMinutes + yi];
                let xm = g.m[S::bestLapMinutes + xi];
                a = g.sbc_decimal(ym, xm);
                swap = !g.c;
                tie_check = g.c;
            }
            if swap {
                g.m[T] = x;
                let w = g.m[W] as usize;
                g.m[dio - 1 + w] = y;
                g.m[dio + w] = g.m[T];
                let vv = g.m[V];
                g.m[V] = g.dec(vv);
            } else if tie_check {
                a = g.nz(a | g.m[U] | g.m[H]);
                if a == 0 {
                    let w = g.m[W];
                    let w_dec = g.dec(w) as usize;
                    g.m[pos + 1 + w_dec] = g.m[pos + w_dec];
                }
            }
            let w = g.m[W];
            x = g.inc(w);
            g.cmp(x, 20);
            if !g.c {
                continue;
            }
            break;
        }
        a = g.nz(g.m[V]);
        if a == 0 {
            break;
        }
    }
    g.a = a;
    g.x = x;
    g.y = y;
    SetPlayerPositions(g);
}

/// Put all 20 drivers on the starting grid in number order, two to a row,
/// give each a speed and zero their points. Called with `X = 0`.
pub fn InitialiseDrivers(g: &mut GameState) {
    g.m[S::setSpeedForDriver] = g.x;
    g.m[S::raceClass] = g.x;
    GetSectionSteering(g);
    loop {
        let x = g.x as usize;
        let a = g.nz(g.x);
        g.m[S::driversInOrder + x] = a;
        let row = g.lsr(a);
        g.m[S::driverGridRow + x] = row;
        g.a = row;
        SetDriverSpeed(g);
        let x = g.x as usize;
        g.m[S::totalPointsLo + x] = 0;
        g.m[S::totalPointsHi + x] = 0;
        g.m[S::totalPointsTop + x] = 0;
        g.a = g.nz(g.x);
        if g.a == 0 {
            break;
        }
    }
}

/// For each car from the player's position backwards round the order:
/// swap it with the car ahead if it has passed it, otherwise set its
/// steering and status for following or overtaking it.
pub fn ProcessOvertaking(g: &mut GameState) {
    let mut x = g.nz(g.m[S::currentPosition]);
    loop {
        g.m[W] = x;
        let mut a = g.nz(g.m[S::driversInOrder + x as usize]);
        g.m[T] = a;
        g.x = x;
        GetPositionAhead(g);
        g.a = g.nz(g.m[S::driversInOrder + g.x as usize]);
        g.m[G] = g.x;
        let mut y = g.nz(g.a);
        x = g.nz(g.m[T]);
        g.a = g.nz(0);
        g.m[S::N] = 0;
        g.m[S::carSteering + x as usize] = 0;
        g.x = x;
        g.y = y;
        CompareCarSegments(g);
        x = g.x;
        y = g.y;
        a = g.a;
        let mut do_tact5 = false;
        if !g.c {
            if !g.n {
                do_tact5 = true;
            } else {
                g.cmp(a, 0xF6);
                if g.c {
                    g.x = g.nz(g.m[W]);
                    g.y = g.nz(g.m[G]);
                    SwapDriverPosition(g);
                    x = g.x;
                    y = g.y;
                    g.c = true;
                    let udi = g.m[S::updateDriverInfo];
                    g.m[S::updateDriverInfo] = g.ror(udi);
                    let cp = g.m[S::currentPlayer];
                    g.cmp(y, cp);
                    let t = if g.z {
                        Some(0x99u8)
                    } else {
                        let cp = g.m[S::currentPlayer];
                        g.cmp(x, cp);
                        if g.z {
                            Some(0x01u8)
                        } else {
                            None
                        }
                    };
                    if let Some(tv) = t {
                        let tv_nz = g.nz(tv);
                        g.m[T] = tv_nz;
                        g.a = tv_nz;
                        a = g.nz(g.m[S::driverLapNumber + y as usize]);
                        let h = g.m[S::H];
                        g.m[S::H] = g.rol(h);
                        let dlx = g.m[S::driverLapNumber + x as usize];
                        a = g.sbc(a, dlx);
                        if g.z {
                            g.c = false;
                            let mt = g.nz(g.m[T]);
                            let pcd = g.m[S::positionChangeBCD];
                            a = g.adc_decimal(mt, pcd);
                            g.m[S::positionChangeBCD] = a;
                        }
                    }
                    g.a = a;
                }
            }
        }
        if do_tact5 {
            g.cmp(a, 5);
            if !g.c {
                g.c = false;
                let xi = x as usize;
                let yi = y as usize;
                let csl_x = g.nz(g.m[S::carSpeedLo + xi]);
                let csl_y = g.m[S::carSpeedLo + yi];
                g.sbc(csl_x, csl_y);
                let csh_x = g.m[S::carSpeedHi + xi];
                let csh_y = g.m[S::carSpeedHi + yi];
                a = g.sbc(csh_x, csh_y);
                let vv = g.m[V];
                g.m[V] = g.ror(vv);
                if g.n {
                    a = g.lsr(a);
                    g.cmp(a, 30);
                    if g.c {
                        a = g.nz(30);
                    }
                    g.cmp(a, 4);
                    if !g.c {
                        a = g.nz(4);
                    }
                    g.m[S::SS] = a;
                    let mt = g.nz(g.m[T]);
                    g.cmp(mt, 4);
                    let csy = g.nz(g.m[S::carStatus + yi]);
                    a = g.nz(csy & 0x40);
                    #[derive(Clone, Copy, PartialEq)]
                    enum Sub {
                        None,
                        Tact11,
                        Tact12,
                        Tact15,
                        Tact16,
                    }
                    let mut sub;
                    if !g.z {
                        if !g.c {
                            a = g.nz(a | 0x80);
                        }
                        g.m[S::N] = a;
                        let rlx = g.nz(g.m[S::carRacingLine + xi]);
                        let rly = g.m[S::carRacingLine + yi];
                        g.cmp(rlx, rly);
                        let tv = g.m[T];
                        g.m[T] = g.ror(tv);
                        sub = Sub::Tact15;
                    } else if g.c {
                        let vv = g.m[V];
                        g.m[V] = g.lsr(vv);
                        sub = Sub::Tact11;
                    } else {
                        g.m[S::N] = g.nz(0x40);
                        a = g.nz(g.m[S::carRacingLine + yi]);
                        let rlx = g.m[S::carRacingLine + xi];
                        g.cmp(a, rlx);
                        let tv = g.m[T];
                        g.m[T] = g.ror(tv);
                        g.a = g.nz(a);
                        Absolute8Bit(g);
                        g.cmp(g.a, 60);
                        sub = if !g.c { Sub::Tact11 } else { Sub::Tact12 };
                    }
                    if sub == Sub::Tact11 {
                        a = g.nz(g.m[S::carRacingLine + yi]);
                        g.m[T] = a;
                        sub = Sub::Tact12;
                    }
                    if sub == Sub::Tact12 {
                        let osx = g.m[objectStatus + xi];
                        g.nz(osx);
                        if g.n {
                            let r = g.sheila(0x68);
                            let r_nz = g.nz(r);
                            a = g.nz(r_nz & 31);
                            if g.z {
                                let v_hi = g.nz(g.m[V] & 0x80);
                                a = g.nz(v_hi | g.m[S::N]);
                                g.m[S::N] = a;
                            }
                            sub = Sub::None;
                        } else {
                            g.c = true;
                            let rly = g.m[S::carRacingLine + yi];
                            let rlx = g.m[S::carRacingLine + xi];
                            a = g.sbc(rly, rlx);
                            if !g.c {
                                a = g.nz(a ^ 0xFF);
                            }
                            g.cmp(a, 100);
                            if g.c {
                                sub = Sub::None;
                            } else {
                                g.cmp(a, 80);
                                if g.c {
                                    sub = Sub::Tact16;
                                } else {
                                    let limit = g.code(S::tact14 + 9);
                                    g.cmp(a, limit);
                                    if !g.c {
                                        let v_hi = g.nz(g.m[V] & 0x80);
                                        a = g.nz(v_hi | g.m[S::N]);
                                        g.m[S::N] = a;
                                    }
                                    sub = Sub::Tact15;
                                }
                            }
                        }
                    }
                    if sub == Sub::Tact15 {
                        let t_hi = g.nz(g.m[T] & 0x80);
                        a = g.nz(t_hi | g.m[S::SS]);
                        g.m[S::carSteering + xi] = a;
                        sub = Sub::Tact16;
                    }
                    if sub == Sub::Tact16 {
                        a = g.nz(g.m[S::N] | 0x10);
                        g.m[S::N] = a;
                    }
                }
            }
            g.a = a;
        }
        let csx = g.nz(g.m[S::carStatus + x as usize]);
        g.lsr(csx);
        g.a = g.nz(g.m[S::N]);
        if !g.c {
            g.m[S::carStatus + x as usize] = g.a;
        }
        g.x = g.nz(g.m[W]);
        g.y = y;
        GetPositionBehind(g);
        x = g.x;
        let cp = g.m[S::currentPosition];
        g.cmp(x, cp);
        if g.z {
            return;
        }
    }
}

/// Push car `X` off the track and out of the race (does nothing for `X >= 20`),
/// then clear its total race time.
pub fn PushCarOffTrack(g: &mut GameState) {
    let x = g.x as usize;
    g.cmp(x as u8, 20);
    if g.c {
        return;
    }
    let rl = g.nz(g.m[S::carRacingLine + x]);
    let rl7 = g.nz(rl & 0x7F);
    g.a = g.nz(rl7 | 0x45);
    g.m[S::carSteering + x] = g.a;
    let st = g.nz(0x91);
    g.m[S::carStatus + x] = st;
    g.a = st;
    ClearTotalRaceTime(g);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_position_wrap() {
        let mut g = GameState::new();
        g.x = 0;
        GetPositionAhead(&mut g);
        assert_eq!(g.x, 19);
        GetPositionBehind(&mut g);
        assert_eq!(g.x, 0);
    }

    #[test]
    fn test_swap_driver_position() {
        let mut g = GameState::new();
        g.m[driversInOrder + 2] = 5;
        g.m[driversInOrder + 7] = 12;
        g.x = 2;
        g.y = 7;
        SwapDriverPosition(&mut g);
        assert_eq!(g.m[driversInOrder + 2], 12);
        assert_eq!(g.m[driversInOrder + 7], 5);
        assert_eq!(g.x, 12);
        assert_eq!(g.y, 5);
    }
}
