import Foundation

// Category: Drivers.
// Transliterated from `PYTHON/revs/game/drivers.py`.



/// Zero timer `X` (`0` = clock timer, `1` = lap timer). Returns `A = 0` with `Z` set.
func ZeroTimer(_ g: GameState) throws {
    let x = as_usize(g.x);
    g.a = g.nz(0);
    g.m[S.clockTenths &+ x] = 0;
    g.m[S.clockSeconds &+ x] = 0;
    g.m[S.clockMinutes &+ x] = 0;
}

/// Clear driver `X`'s total race time after an incomplete race.
func ClearTotalRaceTime(_ g: GameState) throws {
    let x = as_usize(g.x);
    let laps = g.m[S.numberOfLaps];
    let dlaps = g.m[S.driverLapNumber &+ x];
    g.cmp(laps, dlaps);
    g.a = g.nz(0xC0);
    g.m[S.objectStatus &+ x] = 0xC0; // hide the driver's car
    if g.c {
        g.m[S.totalRaceMinutes &+ x] = 0xC0;
    }
}

/// Reset driver `X`'s best lap time to 10:00.0.
func ResetBestLapTime(_ g: GameState) throws {
    let x = as_usize(g.x);
    g.m[S.bestLapTenths &+ x] = 0;
    g.m[S.bestLapSeconds &+ x] = 0;
    g.a = g.nz(0x10);
    g.m[S.bestLapMinutes &+ x] = 0x10;
}

/// Set `X` to the position ahead of position `X` (`0` wraps round to `19`).
func GetPositionAhead(_ g: GameState) throws {
    g.x = g.dec(g.x);
    if g.n {
        g.x = g.nz(19);
    }
}

/// Set `X` to the position behind position `X` (`19` wraps round to `0`).
func GetPositionBehind(_ g: GameState) throws {
    g.x = g.inc(g.x);
    g.cmp(g.x, 20);
    if g.c {
        g.x = g.nz(0);
    }
}

/// Swap the drivers at positions `X` and `Y`. Returns the driver numbers now
/// at those positions in `X` and `Y`.
func SwapDriverPosition(_ g: GameState) throws {
    let x = as_usize(g.x);
    let y = as_usize(g.y);
    g.m[S.T] = g.m[S.driversInOrder &+ x];
    let first = g.m[S.driversInOrder &+ y];
    g.m[S.driversInOrder &+ x] = first;
    g.m[S.driversInOrder &+ y] = g.m[S.T];
    g.x = first;
    let t = g.nz(g.m[S.T]);
    g.a = t;
    g.y = t;
}

/// Set `(Y A)` to the address of driver `X`'s 12-character name.
func GetDriverAddress(_ g: GameState) throws {
    g.c = false;
    g.y = g.adc(g.x >> 2, as_u8((S.driverNames1 >> 8)));
    g.c = false;
    let a = (g.x & 3) << 2; // (X mod 4) * 12, as * 4 + * 8
    g.m[S.T] = a;
    let a_2 = g.adc(a << 1, a);
    g.a = g.adc(a_2, as_u8((S.driverNames1 & 0xFF)));
}

/// Reset the best lap times to 10:00.0 for all 20 drivers.
func ResetBestLapTimes(_ g: GameState) throws {
    for x in (0..<UInt8(20)).reversed() {
        g.x = x;
        try ResetBestLapTime(g);
    }
    g.x = g.nz(0xFF);
}

/// Add one main-loop iteration's worth of time to timer `X` (`0` = clock, `1` = lap).
/// Returns `C` set if the seconds changed.
func AddTimeToTimer(_ g: GameState) throws {
    let x = as_usize(g.x);
    let y = g.m[S.timerAdjust];
    g.y = y;
    let target = g.m[S.trackTimerAdjust];
    g.cmp(y, target);
    let step: UInt8 = (g.z ? 0x18 : 0x09);
    g.c = false;
    let ct = g.m[S.clockTenths &+ x];
    g.m[S.clockTenths &+ x] = g.adc_decimal(step, ct);
    let saved = g.php();
    let cs = g.m[S.clockSeconds &+ x];
    var a = g.adc_decimal(cs, 0);
    g.cmp(a, 0x60);
    if g.c {
        a = 0;
    }
    g.m[S.clockSeconds &+ x] = a;
    let cm = g.m[S.clockMinutes &+ x];
    let cm_new = g.adc_decimal(cm, 0);
    g.m[S.clockMinutes &+ x] = cm_new;
    g.a = cm_new;
    if g.n {
        try ZeroTimer(g);
        let p = as_usize(g.m[S.currentPlayer]);
        g.y = as_u8(p);
        g.a = 0x80;
        g.m[S.totalRaceMinutes &+ p] = 0x80;
    }
    g.plp(saved);
}

/// As `CompareSegments`, but rounding by the two cars' progress within their segments.
func CompareCarSegments(_ g: GameState) throws {
    g.c = true;
    let py = g.m[S.carProgress &+ as_usize(g.y)];
    let px = g.m[S.carProgress &+ as_usize(g.x)];
    g.sbc(py, px); // only the borrow matters
    try CompareSegments(g);
}

/// Work out how far apart objects `X` and `Y` are, in segments.
///
/// Returns `A, T` = distance (negative if `X` ahead, positive if `Y` ahead),
/// `C` set if >= 128 segments apart, `H` bit 7 set if close on opposite sides of start line.
func CompareSegments(_ g: GameState) throws {
    let x = as_usize(g.x);
    let y = as_usize(g.y);
    let sy_lo = g.m[S.objectSegmentLo &+ y];
    let sx_lo = g.m[S.objectSegmentLo &+ x];
    g.m[S.T] = g.sbc(sy_lo, sx_lo);
    let sy_hi = g.m[S.objectSegmentHi &+ y];
    let sx_hi = g.m[S.objectSegmentHi &+ x];
    g.a = g.sbc(sy_hi, sx_hi);
    var saved = g.php();
    if g.n {
        try Absolute16Bit(g);
    }
    g.m[S.U] = g.a;
    g.c = true;
    if !g.z {
        // Measure the other way round the track, flipping saved N
        saved = (true, false, !saved.2, g.v);
        let tl_lo = g.m[S.trackLength];
        let t = g.m[S.T];
        g.m[S.T] = g.sbc(tl_lo, t);
        let tl_hi = g.m[S.trackLength &+ 1];
        let u = g.m[S.U];
        g.a = g.sbc(tl_hi, u);
        if !g.z {
            g.plp(saved);
            g.c = true;
            return;
        }
        g.c = false;
    }
    let h = g.m[S.H];
    g.m[S.H] = g.ror(h);
    g.a = g.nz(g.m[S.T]);
    g.cmp(g.a, 128);
    if g.c {
        g.plp(saved);
        g.c = true;
        return;
    }
    g.plp(saved);
    try Absolute8Bit(g);
    g.m[S.T] = g.a;
    g.nz(g.a);
    g.c = false;
}

/// Driver `X` has crossed the start line: count the lap, work out the lap time
/// (BCD), and keep it if it is the driver's best.
func UpdateLaps(_ g: GameState) throws {
    let x = as_usize(g.x);
    let ult = g.m[S.updateLapTimes];
    g.bit(g.a, ult);
    if g.n {
        return;
    }
    g.cmp(as_u8(x), 20);
    if g.c {
        return;
    }
    let st = g.m[S.objectStatus &+ x];
    g.a = g.asl(st);
    if g.n {
        return;
    }
    let cp = g.m[S.currentPlayer];
    g.cmp(as_u8(x), cp);
    if g.z {
        let ph = g.m[S.pastHalfway];
        let ph_dec = g.dec(ph);
        g.m[S.pastHalfway] = ph_dec;
        if !g.z {
            let ph_inc = g.inc(ph_dec);
            g.m[S.pastHalfway] = ph_inc;
            return;
        }
        g.a = 0x80;
        g.m[S.updateDrivingInfo] = 0x80;
    }
    g.a = g.nz(g.m[S.driverLapNumber &+ x]);
    if !g.n {
        let dl = g.m[S.driverLapNumber &+ x];
        g.m[S.driverLapNumber &+ x] = g.inc(dl);
    }
    let rs = g.m[S.raceStarted];
    g.bit(g.a, rs);
    if g.n {
        let nl = g.m[S.numberOfLaps];
        g.cmp(g.a, nl);
        if g.c {
            if !g.z {
                return;
            }
            let cp = g.m[S.currentPlayer];
            g.cmp(as_u8(x), cp);
            if g.z {
                g.a = 80;
                g.m[S.leaveTrackTimer] = 80;
            }
        }
    } else {
        let cp = g.m[S.currentPlayer];
        g.cmp(as_u8(x), cp);
        if g.c && !g.z {
            return;
        }
    }

    g.c = true;
    let ct = g.m[S.clockTenths];
    let trt = g.m[S.totalRaceTenths &+ x];
    g.m[S.T] = g.sbc_decimal(ct, trt);
    let cs = g.m[S.clockSeconds];
    let trs = g.m[S.totalRaceSeconds &+ x];
    var a = g.sbc_decimal(cs, trs);
    if !g.c {
        a = g.adc_decimal(a, 0x60);
        g.c = false;
    }
    g.m[S.U] = a;
    let cm = g.m[S.clockMinutes];
    let trm = g.m[S.totalRaceMinutes &+ x];
    let h = g.sbc_decimal(cm, trm);
    g.m[S.H] = h;
    g.a = h;
    if g.c {
        g.c = true;
        let tv = g.m[S.T];
        let blt = g.m[S.bestLapTenths &+ x];
        g.sbc_decimal(tv, blt);
        let uv = g.m[S.U];
        let bls = g.m[S.bestLapSeconds &+ x];
        g.sbc_decimal(uv, bls);
        let hv = g.m[S.H];
        let blm = g.m[S.bestLapMinutes &+ x];
        g.sbc_decimal(hv, blm);
        if !g.c {
            g.m[S.bestLapTenths &+ x] = g.m[S.T] & 0xF0;
            g.m[S.bestLapSeconds &+ x] = g.m[S.U];
            g.m[S.bestLapMinutes &+ x] = g.m[S.H];
        }
    }
    g.m[S.totalRaceTenths &+ x] = g.m[S.clockTenths];
    g.m[S.totalRaceSeconds &+ x] = g.m[S.clockSeconds];
    let cm_2 = g.nz(g.m[S.clockMinutes]);
    g.m[S.totalRaceMinutes &+ x] = cm_2;
    g.a = cm_2;
}

/// Find the player's position in the race order, and the positions behind and ahead.
func SetPlayerPositions(_ g: GameState) throws {
    g.a = g.m[S.currentPlayer];
    var x: u8 = 19;
    while true {
        let dio = g.m[S.driversInOrder &+ as_usize(x)];
        g.cmp(g.a, dio);
        if g.z {
            break;
        }
        x = g.dec(x);
        if g.n {
            break;
        }
    }
    g.m[S.currentPosition] = x;
    g.x = x;
    try GetPositionBehind(g);
    g.m[S.positionBehind] = g.x;
    g.x = g.m[S.currentPosition];
    try GetPositionAhead(g);
    g.m[S.positionAhead] = g.x;
}

/// Add the points for race position `X` to driver `Y`'s total (BCD).
func AddRacePoints(_ g: GameState) throws {
    let x = as_usize(g.x);
    let y = as_usize(g.y);
    g.c = false;
    let tpl = g.m[S.totalPointsLo &+ y];
    let rpl = g.m[S.racePointsLo &+ x];
    g.m[S.totalPointsLo &+ y] = g.adc_decimal(tpl, rpl);
    let tph = g.m[S.totalPointsHi &+ y];
    let rph = g.m[S.racePointsHi &+ x];
    g.m[S.totalPointsHi &+ y] = g.adc_decimal(tph, rph);
    let tpt = g.m[S.totalPointsTop &+ y];
    let res = g.adc_decimal(tpt, 0);
    g.m[S.totalPointsTop &+ y] = res;
    g.a = res;
}

/// Give driver `setSpeedForDriver` a new speed, then move on to the driver ahead.
func SetDriverSpeed(_ g: GameState) throws {
    let x = g.m[S.setSpeedForDriver];
    let r = g.sheila(0x68);
    var a = g.nz(r);
    let saved = g.php();
    a = g.nz(a & 0x7F);
    var y: UInt8 = 16;
    var reduced = false;
    while true {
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
        while true {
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
    try Absolute8Bit(g);
    a = g.asl(g.a);
    g.c = true;
    let row = g.m[S.driverGridRow &+ as_usize(x)];
    a = g.sbc(a, row);
    g.m[S.T] = a;
    let rc = g.m[S.raceClass];
    g.y = g.dec(rc);
    if !g.z {
        if !g.n {
            let t = g.m[S.T];
            g.m[S.T] = g.rol(t);
            a = g.ror(a);
        } else {
            a = g.asl(a);
        }
    }
    g.c = false;
    let bs = g.m[S.baseSpeed];
    let res = g.adc(a, bs);
    g.m[S.driverSpeed &+ as_usize(x)] = res;
    g.a = res;
    g.x = x;
    try GetPositionAhead(g);
    g.m[S.setSpeedForDriver] = g.x;
}

/// Award the points for race position `X` (`6` = fastest lap) to the driver
/// in that position, in BCD, scaled for multi-player races.
func AwardRacePoints(_ g: GameState) throws {
    let x = g.x;
    let xu = as_usize(x);
    g.a = g.nz(0);
    g.m[S.racePointsLo &+ xu] = 0;
    g.m[S.racePointsHi &+ xu] = 0;
    g.m[S.U] = 0;
    var y = g.nz(g.m[S.driversInOrder &+ xu]);
    g.cmp(x, 6);
    if g.z {
        y = g.nz(g.m[S.driversInOrder]);
    }
    g.c = true;
    let np = g.m[S.numberOfPlayers];
    var a = g.sbc(np, 1);
    var multiply = false;
    if !g.z {
        let cp = g.m[S.currentPlayer];
        g.cmp(y, cp);
        if g.z {
            multiply = true;
        } else {
            let lp = g.m[S.lowestPlayerNumber];
            g.cmp(y, lp);
            if !g.c {
                a = g.asl(a);
                if g.z {
                    multiply = true;
                }
            } else {
                a = g.nz(g.m[S.numberOfPlayers]);
            }
        }
    } else {
        a = g.nz(g.m[S.numberOfPlayers]);
    }
    if multiply {
        g.m[S.U] = a;
        g.a = g.m[S.numberOfPlayers];
        g.x = x;
        g.y = y;
        try Multiply8x8(g);
        g.m[S.U] = g.a;
    } else {
        g.m[S.T] = a;
    }
    while true {
        g.c = false;
        let pfp = g.m[S.pointsForPlace &+ xu];
        let rpl = g.m[S.racePointsLo &+ xu];
        g.m[S.racePointsLo &+ xu] = g.adc_decimal(pfp, rpl);
        let rph = g.m[S.racePointsHi &+ xu];
        let res = g.adc_decimal(rph, 0);
        g.m[S.racePointsHi &+ xu] = res;
        g.a = res;
        let t = g.m[S.T];
        g.m[S.T] = g.dec(t);
        if !g.z {
            continue;
        }
        let u = g.m[S.U];
        g.m[S.U] = g.dec(u);
        if g.n {
            break;
        }
    }
    g.x = x;
    g.y = y;
    try AddRacePoints(g);
}

/// Bubble-sort `driversInOrder` by best lap time (`A = 0`), accumulated points
/// (bit 6) or total race time (bit 7), and fill `positionNumber`.
func SortDrivers(_ g: GameState) throws {
    g.m[S.G] = g.a;
    let dio = S.driversInOrder;
    let pos = S.positionNumber;
    var a: u8;
    var x: u8;
    var y: u8;
    while true {
        g.m[S.V] = 0;
        g.m[pos] = 0;
        x = 1;
        while true {
            g.m[S.W] = x;
            let xu = as_usize(x);
            y = g.m[dio &+ xu];
            g.m[pos &+ xu] = x;
            x = g.m[dio &- 1 &+ xu];
            let xi = as_usize(x);
            let yi = as_usize(y);
            g.c = true;
            let gv = g.m[S.G];
            g.bit(x, gv);
            let swap: Bool
            let tie_check: Bool
            if g.v {
                let xlo = g.m[S.totalPointsLo &+ xi];
                let ylo = g.m[S.totalPointsLo &+ yi];
                g.m[S.U] = g.sbc_decimal(xlo, ylo);
                let xhi = g.m[S.totalPointsHi &+ xi];
                let yhi = g.m[S.totalPointsHi &+ yi];
                g.m[S.H] = g.sbc_decimal(xhi, yhi);
                let xtop = g.m[S.totalPointsTop &+ xi];
                let ytop = g.m[S.totalPointsTop &+ yi];
                a = g.sbc_decimal(xtop, ytop);
                swap = !g.c;
                tie_check = g.c;
            } else if g.n {
                let yt = g.m[S.totalRaceTenths &+ yi];
                let xt = g.m[S.totalRaceTenths &+ xi];
                g.m[S.U] = g.sbc_decimal(yt, xt);
                let ys = g.m[S.totalRaceSeconds &+ yi];
                let xs = g.m[S.totalRaceSeconds &+ xi];
                g.m[S.H] = g.sbc_decimal(ys, xs);
                let ym = g.m[S.totalRaceMinutes &+ yi];
                let xm = g.m[S.totalRaceMinutes &+ xi];
                a = g.sbc_decimal(ym, xm);
                swap = !g.c;
                tie_check = false;
            } else {
                let yt = g.m[S.bestLapTenths &+ yi];
                let xt = g.m[S.bestLapTenths &+ xi];
                g.m[S.U] = g.sbc_decimal(yt, xt);
                let ys = g.m[S.bestLapSeconds &+ yi];
                let xs = g.m[S.bestLapSeconds &+ xi];
                g.m[S.H] = g.sbc_decimal(ys, xs);
                let ym = g.m[S.bestLapMinutes &+ yi];
                let xm = g.m[S.bestLapMinutes &+ xi];
                a = g.sbc_decimal(ym, xm);
                swap = !g.c;
                tie_check = g.c;
            }
            if swap {
                g.m[S.T] = x;
                let w = as_usize(g.m[S.W]);
                g.m[dio &- 1 &+ w] = y;
                g.m[dio &+ w] = g.m[S.T];
                let vv = g.m[S.V];
                g.m[S.V] = g.dec(vv);
            } else if tie_check {
                a = g.nz(a | g.m[S.U] | g.m[S.H]);
                if a == 0 {
                    let w = g.m[S.W];
                    let w_dec = as_usize(g.dec(w));
                    g.m[pos &+ 1 &+ w_dec] = g.m[pos &+ w_dec];
                }
            }
            let w = g.m[S.W];
            x = g.inc(w);
            g.cmp(x, 20);
            if !g.c {
                continue;
            }
            break;
        }
        a = g.nz(g.m[S.V]);
        if a == 0 {
            break;
        }
    }
    g.a = a;
    g.x = x;
    g.y = y;
    try SetPlayerPositions(g);
}

/// Put all 20 drivers on the starting grid in number order, two to a row,
/// give each a speed and zero their points. Called with `X = 0`.
func InitialiseDrivers(_ g: GameState) throws {
    g.m[S.setSpeedForDriver] = g.x;
    g.m[S.raceClass] = g.x;
    try GetSectionSteering(g);
    while true {
        let x = as_usize(g.x);
        let a = g.nz(g.x);
        g.m[S.driversInOrder &+ x] = a;
        let row = g.lsr(a);
        g.m[S.driverGridRow &+ x] = row;
        g.a = row;
        try SetDriverSpeed(g);
        let x_2 = as_usize(g.x);
        g.m[S.totalPointsLo &+ x_2] = 0;
        g.m[S.totalPointsHi &+ x_2] = 0;
        g.m[S.totalPointsTop &+ x_2] = 0;
        g.a = g.nz(g.x);
        if g.a == 0 {
            break;
        }
    }
}

/// For each car from the player's position backwards round the order:
/// swap it with the car ahead if it has passed it, otherwise set its
/// steering and status for following or overtaking it.
func ProcessOvertaking(_ g: GameState) throws {
    var x = g.nz(g.m[S.currentPosition]);
    while true {
        g.m[S.W] = x;
        var a = g.nz(g.m[S.driversInOrder &+ as_usize(x)]);
        g.m[S.T] = a;
        g.x = x;
        try GetPositionAhead(g);
        g.a = g.nz(g.m[S.driversInOrder &+ as_usize(g.x)]);
        g.m[S.G] = g.x;
        var y = g.nz(g.a);
        x = g.nz(g.m[S.T]);
        g.a = g.nz(0);
        g.m[S.N] = 0;
        g.m[S.carSteering &+ as_usize(x)] = 0;
        g.x = x;
        g.y = y;
        try CompareCarSegments(g);
        x = g.x;
        y = g.y;
        a = g.a;
        var do_tact5 = false;
        if !g.c {
            if !g.n {
                do_tact5 = true;
            } else {
                g.cmp(a, 0xF6);
                if g.c {
                    g.x = g.nz(g.m[S.W]);
                    g.y = g.nz(g.m[S.G]);
                    try SwapDriverPosition(g);
                    x = g.x;
                    y = g.y;
                    g.c = true;
                    let udi = g.m[S.updateDriverInfo];
                    g.m[S.updateDriverInfo] = g.ror(udi);
                    let cp = g.m[S.currentPlayer];
                    g.cmp(y, cp);
                    let t: UInt8?
                    if g.z {
                        t = UInt8(0x99)
                    } else {
                        let cp = g.m[S.currentPlayer];
                        g.cmp(x, cp);
                        if g.z {
                            t = UInt8(0x01)
                        } else {
                            t = nil
                        }
                    }
                    if let tv = t {
                        let tv_nz = g.nz(tv);
                        g.m[S.T] = tv_nz;
                        g.a = tv_nz;
                        a = g.nz(g.m[S.driverLapNumber &+ as_usize(y)]);
                        let h = g.m[S.H];
                        g.m[S.H] = g.rol(h);
                        let dlx = g.m[S.driverLapNumber &+ as_usize(x)];
                        a = g.sbc(a, dlx);
                        if g.z {
                            g.c = false;
                            let mt = g.nz(g.m[S.T]);
                            let pcd = g.m[S.positionChangeBCD];
                            a = g.adc_decimal(mt, pcd);
                            g.m[S.positionChangeBCD] = a;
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
                let xi = as_usize(x);
                let yi = as_usize(y);
                let csl_x = g.nz(g.m[S.carSpeedLo &+ xi]);
                let csl_y = g.m[S.carSpeedLo &+ yi];
                g.sbc(csl_x, csl_y);
                let csh_x = g.m[S.carSpeedHi &+ xi];
                let csh_y = g.m[S.carSpeedHi &+ yi];
                a = g.sbc(csh_x, csh_y);
                let vv = g.m[S.V];
                g.m[S.V] = g.ror(vv);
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
                    g.m[S.SS] = a;
                    let mt = g.nz(g.m[S.T]);
                    g.cmp(mt, 4);
                    let csy = g.nz(g.m[S.carStatus &+ yi]);
                    a = g.nz(csy & 0x40);
                    enum Sub {
                        case none
                        case Tact11
                        case Tact12
                        case Tact15
                        case Tact16
                    }
                    var sub: Sub;
                    if !g.z {
                        if !g.c {
                            a = g.nz(a | 0x80);
                        }
                        g.m[S.N] = a;
                        let rlx = g.nz(g.m[S.carRacingLine &+ xi]);
                        let rly = g.m[S.carRacingLine &+ yi];
                        g.cmp(rlx, rly);
                        let tv = g.m[S.T];
                        g.m[S.T] = g.ror(tv);
                        sub = Sub.Tact15;
                    } else if g.c {
                        let vv = g.m[S.V];
                        g.m[S.V] = g.lsr(vv);
                        sub = Sub.Tact11;
                    } else {
                        g.m[S.N] = g.nz(0x40);
                        a = g.nz(g.m[S.carRacingLine &+ yi]);
                        let rlx = g.m[S.carRacingLine &+ xi];
                        g.cmp(a, rlx);
                        let tv = g.m[S.T];
                        g.m[S.T] = g.ror(tv);
                        g.a = g.nz(a);
                        try Absolute8Bit(g);
                        g.cmp(g.a, 60);
                        sub = (!g.c ? Sub.Tact11 : Sub.Tact12);
                    }
                    if sub == Sub.Tact11 {
                        a = g.nz(g.m[S.carRacingLine &+ yi]);
                        g.m[S.T] = a;
                        sub = Sub.Tact12;
                    }
                    if sub == Sub.Tact12 {
                        let osx = g.m[S.objectStatus &+ xi];
                        g.nz(osx);
                        if g.n {
                            let r = g.sheila(0x68);
                            let r_nz = g.nz(r);
                            a = g.nz(r_nz & 31);
                            if g.z {
                                let v_hi = g.nz(g.m[S.V] & 0x80);
                                a = g.nz(v_hi | g.m[S.N]);
                                g.m[S.N] = a;
                            }
                            sub = Sub.none;
                        } else {
                            g.c = true;
                            let rly = g.m[S.carRacingLine &+ yi];
                            let rlx = g.m[S.carRacingLine &+ xi];
                            a = g.sbc(rly, rlx);
                            if !g.c {
                                a = g.nz(a ^ 0xFF);
                            }
                            g.cmp(a, 100);
                            if g.c {
                                sub = Sub.none;
                            } else {
                                g.cmp(a, 80);
                                if g.c {
                                    sub = Sub.Tact16;
                                } else {
                                    let limit = g.code(S.tact14 &+ 9);
                                    g.cmp(a, limit);
                                    if !g.c {
                                        let v_hi = g.nz(g.m[S.V] & 0x80);
                                        a = g.nz(v_hi | g.m[S.N]);
                                        g.m[S.N] = a;
                                    }
                                    sub = Sub.Tact15;
                                }
                            }
                        }
                    }
                    if sub == Sub.Tact15 {
                        let t_hi = g.nz(g.m[S.T] & 0x80);
                        a = g.nz(t_hi | g.m[S.SS]);
                        g.m[S.carSteering &+ xi] = a;
                        sub = Sub.Tact16;
                    }
                    if sub == Sub.Tact16 {
                        a = g.nz(g.m[S.N] | 0x10);
                        g.m[S.N] = a;
                    }
                }
            }
            g.a = a;
        }
        let csx = g.nz(g.m[S.carStatus &+ as_usize(x)]);
        g.lsr(csx);
        g.a = g.nz(g.m[S.N]);
        if !g.c {
            g.m[S.carStatus &+ as_usize(x)] = g.a;
        }
        g.x = g.nz(g.m[S.W]);
        g.y = y;
        try GetPositionBehind(g);
        x = g.x;
        let cp = g.m[S.currentPosition];
        g.cmp(x, cp);
        if g.z {
            return;
        }
    }
}

/// Push car `X` off the track and out of the race (does nothing for `X >= 20`),
/// then clear its total race time.
func PushCarOffTrack(_ g: GameState) throws {
    let x = as_usize(g.x);
    g.cmp(as_u8(x), 20);
    if g.c {
        return;
    }
    let rl = g.nz(g.m[S.carRacingLine &+ x]);
    let rl7 = g.nz(rl & 0x7F);
    g.a = g.nz(rl7 | 0x45);
    g.m[S.carSteering &+ x] = g.a;
    let st = g.nz(0x91);
    g.m[S.carStatus &+ x] = st;
    g.a = st;
    try ClearTotalRaceTime(g);
}


