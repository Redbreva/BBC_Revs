import Foundation

// Category: Track geometry.
// Transliterated from `PYTHON/revs/game/track_geometry.py`.



/// Copy the inner-verge coordinates of track section `Y / 8` into track
/// segment `X / 3` (or into `xCoord2, yCoord2, zCoord2` when `X = &FD`).
func GetSectionCoord(_ g: GameState) throws {
    let x = as_usize(g.x);
    let y = as_usize(g.y);
    for (src, dst) in [
        (S.xTrackSectionILo, S.xSegmentCoordILo),
        (S.yTrackSectionILo, S.ySegmentCoordILo),
        (S.zTrackSectionILo, S.zSegmentCoordILo),
        (S.xTrackSectionIHi, S.xSegmentCoordIHi),
        (S.yTrackSectionIHi, S.ySegmentCoordIHi),
        (S.zTrackSectionIHi, S.zSegmentCoordIHi),
    ] {
        let v = g.m[src &+ y];
        g.m[dst &+ x] = v;
        g.a = v;
    }
    g.nz(g.a);
}

/// Copy the `X`-th `ySegmentCoordI` to `ySegmentCoordO`.
func CopySectionData(_ g: GameState) throws {
    let x = as_usize(g.x);
    g.m[S.ySegmentCoordOLo &+ x] = g.m[S.ySegmentCoordILo &+ x];
    let hi = g.nz(g.m[S.ySegmentCoordIHi &+ x]);
    g.m[S.ySegmentCoordOHi &+ x] = hi;
    g.a = hi;
}

/// Set `playerSegmentIndex` to 32 segments (96 bytes) behind the front
/// segment in the track segment buffer (120 bytes round).
func GetPlayerIndex(_ g: GameState) throws {
    g.c = true;
    let fsi = g.m[S.frontSegmentIndex];
    var a = g.sbc(fsi, 96);
    if g.n {
        g.c = false;
        a = g.adc(a, 120);
    }
    g.m[S.playerSegmentIndex] = a;
    g.a = a;
}

/// Move `sectionListValid` and `sectionListPointer` along with a newly
/// shuffled track section list.
func IncSectionPointers(_ g: GameState) throws {
    var x = g.m[S.sectionListValid].wrapping_add(1);
    if x >= 6 {
        x = 6;
    }
    if x < g.m[S.sectionListStart] {
        x = g.m[S.sectionListStart];
    }
    g.m[S.sectionListValid] = x;
    g.x = g.m[S.sectionListPointer].wrapping_add(1);
    try SetSectionPointers(g);
}

/// Set `sectionListPointer` to `X` (kept within the list), and bring
/// `sectionListValid` down to `X + 1` if it is higher.
func SetSectionPointers(_ g: GameState) throws {
    var x = g.x.wrapping_add(1);
    if x < g.m[S.sectionListValid] {
        g.m[S.sectionListValid] = x;
    }
    x = x.wrapping_sub(1);
    let start = g.m[S.sectionListStart];
    g.cmp(x, start);
    if !g.c {
        x = 5;
    }
    g.cmp(x, 6);
    if g.c {
        x = 5;
        g.nz(x);
    }
    g.m[S.sectionListPointer] = x;
    g.x = x;
}

/// Move `thisVectorNumber` to the next segment vector in the direction we
/// are facing, wrapping round at either end of the track.
func UpdateVectorNumber(_ g: GameState) throws {
    g.a = g.nz(g.m[S.directionFacing]);
    var y = g.m[S.thisVectorNumber];
    if !g.n {
        y = g.inc(y);
        let tvc = g.m[S.trackVectorCount];
        g.cmp(y, tvc);
        if g.z {
            y = g.nz(0);
        }
    } else {
        if y == 0 {
            y = g.m[S.trackVectorCount];
        }
        y = g.dec(y);
    }
    g.m[S.thisVectorNumber] = y;
    g.y = y;
}

/// Copy the inner and outer verge coordinates of track section `Y / 8`
/// into track segment `X / 3`, and set `thisVectorNumber` to the section's
/// first segment vector.
func GetSectionCoords(_ g: GameState) throws {
    let x = as_usize(g.x);
    let y = as_usize(g.y);
    try GetSectionCoord(g);
    g.m[S.xSegmentCoordOLo &+ x] = g.m[S.xTrackSectionOLo &+ y];
    g.m[S.zSegmentCoordOLo &+ x] = g.m[S.zTrackSectionOLo &+ y];
    g.m[S.xSegmentCoordOHi &+ x] = g.m[S.xTrackSectionOHi &+ y];
    g.m[S.zSegmentCoordOHi &+ x] = g.m[S.zTrackSectionOHi &+ y];
    if g.code(S.GetSectionCoords &+ 27) == 0x20 {
        let target = as_usize(g.code16(S.GetSectionCoords &+ 28));
        try call_at(g, target);
    } else {
        g.m[S.thisVectorNumber] = g.m[S.trackSectionFrom &+ y];
    }
    try CopySectionData(g);
}

/// Set segment coordinate `X` = segment coordinate `Y` + `[(SS T), (TT U), (UU V)]`.
func AddVectors(_ g: GameState) throws {
    let x = as_usize(g.x);
    let y = as_usize(g.y);
    for (lo, hi, add_lo, add_hi) in [
        (S.xSegmentCoordILo, S.xSegmentCoordIHi, S.T, S.SS),
        (S.ySegmentCoordILo, S.ySegmentCoordIHi, S.U, S.TT),
        (S.zSegmentCoordILo, S.zSegmentCoordIHi, S.V, S.UU),
    ] {
        g.c = false;
        let ly = g.m[lo &+ y];
        let al = g.m[add_lo];
        g.m[lo &+ x] = g.adc(ly, al);
        let hy = g.m[hi &+ y];
        let ah = g.m[add_hi];
        let res = g.adc(hy, ah);
        g.m[hi &+ x] = res;
        g.a = res;
    }
}

/// Set the road sign coordinate for axis `W` (decremented) to the player's
/// coordinate minus `A * 2^(8 - Y)`.
func AddScaledVector(_ g: GameState) throws {
    var a = g.a;
    g.m[S.T] = 0;
    g.m[S.V] = ((a & 0x80) != 0 ? 0xFF : 0);
    var y = g.y;
    while true {
        let v = g.m[S.V];
        g.m[S.V] = g.lsr(v);
        a = g.ror(a);
        let t = g.m[S.T];
        g.m[S.T] = g.ror(t);
        y = g.dec(y);
        if y == 0 {
            break;
        }
    }
    g.m[S.U] = a;
    let w = g.m[S.W];
    g.y = w;
    let wi = as_usize(w);
    g.m[S.W] = g.dec(w);
    g.c = true;
    let pch = g.m[S.xPlayerCoordHi &+ wi];
    let t = g.m[S.T];
    g.m[S.xRoadSignCoordLo &+ wi] = g.sbc(pch, t);
    let pct = g.m[S.xPlayerCoordTop &+ wi];
    let u = g.m[S.U];
    let res = g.sbc(pct, u);
    g.m[S.xRoadSignCoordHi &+ wi] = res;
    g.a = res;
}

/// Fetch segment vector `Y` as three signed 16-bit numbers in `(SS T)`,
/// `(TT U)`, `(UU V)`, negated if we are facing backwards.
func GetSegmentVector(_ g: GameState) throws {
    let y = as_usize(g.y);
    for (i, table) in [S.xTrackSegmentI, S.yTrackSegmentI, S.zTrackSegmentI].enumerated() {
        let a = g.m[table &+ y];
        g.m[S.T &+ i] = a;
        g.m[S.SS &+ i] = ((a & 0x80) != 0 ? 0xFF : 0);
    }
    g.a = g.nz(g.m[S.directionFacing]);
    if g.a != 0 {
        for x in [Int(2), 1, 0] {
            g.c = true;
            let t = g.m[S.T &+ x];
            g.m[S.T &+ x] = g.sbc(0, t);
            let ss = g.m[S.SS &+ x];
            let res = g.sbc(0, ss);
            g.m[S.SS &+ x] = res;
            g.a = res;
        }
        g.x = g.nz(0xFF);
    }
}

/// Set `A = A * yTrackSegmentI[Y]`, with the sign flipped if facing backwards.
func MultiplyHeight(_ g: GameState) throws {
    g.m[S.U] = g.a;
    let height = g.m[S.yTrackSegmentI &+ as_usize(g.y)];
    let df = g.m[S.directionFacing];
    g.nz(height ^ df);
    let saved = g.php();
    g.a = g.nz(height);
    try Absolute8Bit(g);
    try Multiply8x8(g);
    g.plp(saved);
    try Absolute8Bit(g);
}

/// Move the six-entry track section list (and its left-verge twin at
/// offset 40) along by one, to make room for a new section at the start.
func ShuffleSectionList(_ g: GameState) throws {
    var x: i32 = 44;
    while x >= 0 {
        let xu = as_usize(x);
        g.m[S.xVergeRightLo &+ 1 &+ xu] = g.m[S.xVergeRightLo &+ xu];
        g.m[S.xVergeRightHi &+ 1 &+ xu] = g.m[S.xVergeRightHi &+ xu];
        g.m[S.yVergeRight &+ 1 &+ xu] = g.m[S.yVergeRight &+ xu];
        if x == 40 {
            x = 5;
        }
        x &-= 1;
    }
    g.c = true;
    let sls = g.m[S.sectionListSize];
    let res = g.sbc(6, sls);
    g.m[S.sectionListStart] = res;
    g.a = res;
    try IncSectionPointers(g);
}

/// We have moved into a new track section: fill the new front track
/// segment from the start of that section.
func GetFirstSegment(_ g: GameState) throws {
    var x = g.m[S.frontSegmentIndex];
    g.x = x;
    g.m[S.newSectionFetched] = 6;
    if g.m[S.resetSectionList] != 0 {
        g.m[S.sectionListValid] = 6;
    }
    let df = g.m[S.directionFacing];
    g.nz(df);
    let a: UInt8
    if !g.n {
        let y = g.m[S.objTrackSection &+ 23];
        g.y = y;
        try GetSectionCoords(g);
        a = g.m[S.trackSectionData &+ as_usize(g.y)]
    } else {
        g.y = g.m[S.sectionBehind];
        try GetSectionCoords(g);
        g.x = x;
        try g.jsr_site(S.GetFirstSegment &+ 34, UpdateVectorNumber);
        x = g.x;
        a = 2
    }
    g.m[S.sectionListSize] = a & 7;
    let y = as_usize(g.m[S.objTrackSection &+ 23]);
    g.y = as_u8(y);
    g.m[S.thisSectionFlags] = g.m[S.trackSectionFlag &+ y];
    g.a = g.nz(0);
    g.m[S.segmentFlags &+ as_usize(x)] = 0;
}

/// Turn entry `Y` of the track section list by the amount the car has
/// spun and pitched, and note it if it is the horizon.
func SpinTrackSection(_ g: GameState) throws {
    let y = as_usize(g.y);
    g.m[S.vergeDataRight &+ y] = 0;
    g.c = true;
    let xr_lo = g.m[S.xVergeRightLo &+ y];
    let sy_hi = g.m[S.spinYawAngleHi];
    g.m[S.xVergeRightLo &+ y] = g.sbc(xr_lo, sy_hi);
    let xr_hi = g.m[S.xVergeRightHi &+ y];
    let sy_top = g.m[S.spinYawAngleTop];
    g.m[S.xVergeRightHi &+ y] = g.sbc(xr_hi, sy_top);
    g.c = true;
    let yr = g.m[S.yVergeRight &+ y];
    let sp = g.m[S.spinPitchAngle];
    let res = g.sbc(yr, sp);
    g.m[S.yVergeRight &+ y] = res;
    g.a = res;
    let hl = g.m[S.horizonLine];
    g.cmp(res, hl);
    if g.c {
        g.m[S.horizonLine] = res;
        g.m[S.horizonListIndex] = as_u8(y);
    }
}

/// For verge `A` (bit 7: `0` = right, `1` = left), work out which side of the
/// track segment data to use given the way we are facing.
func GetSegmentDetails(_ g: GameState) throws {
    var x = g.m[S.frontSegmentIndex];
    let df = g.m[S.directionFacing];
    g.nz(g.a ^ df);
    let a: UInt8
    if g.n {
        g.c = false;
        x = g.adc(x, 120);
        g.c = true;
        a = 120
    } else {
        g.c = false;
        a = 0
    }
    g.m[S.segmentOffset] = a;
    let dir = g.rol(0);
    g.m[S.segmentDirection] = dir;
    g.a = dir;
    g.x = x;
}

/// Move object `X` back one segment, into the previous track section if
/// need be (`C` returned set if so), and back a lap if it is the player
/// crossing the start line backwards.
func MoveObjectBack(_ g: GameState) throws {
    let x = as_usize(g.x);
    var y = g.m[S.objTrackSection &+ x];
    var a = g.nz(g.m[S.objSectionSegmt &+ x]);
    g.c = false;
    if a == 0 {
        a = g.nz(y);
        if a == 0 {
            a = g.m[S.trackSectionCount];
        }
        g.c = true;
        y = g.sbc(a, 8);
        g.m[S.objTrackSection &+ x] = y;
        a = g.nz(g.m[S.trackSectionSize &+ as_usize(y)]);
        g.c = true;
    }
    let saved = g.php();
    g.c = true;
    g.m[S.objSectionSegmt &+ x] = g.sbc(a, 1);
    while true {
        a = g.m[S.objectSegmentLo &+ x];
        if a != 0 {
            break;
        }
        let osh = g.m[S.objectSegmentHi &+ x];
        g.m[S.objectSegmentHi &+ x] = g.dec(osh);
        if !g.n {
            break;
        }
        g.m[S.objectSegmentLo &+ x] = g.m[S.trackLength];
        g.m[S.objectSegmentHi &+ x] = g.m[S.trackLength &+ 1];
        if x == as_usize(g.m[S.currentPlayer]) && g.m[S.driverLapNumber &+ x] != 0 {
            g.m[S.driverLapNumber &+ x] &-= 1;
        }
    }
    g.m[S.objectSegmentLo &+ x] = g.m[S.objectSegmentLo &+ x].wrapping_sub(1);
    g.plp(saved);
    g.a = a;
    g.y = y;
}

/// Set the steering the computer drivers should apply in the new front track segment.
func GetSegmentSteering(_ g: GameState) throws {
    var y = g.m[S.objTrackSection &+ 23];
    let t1 = g.lsr(y);
    let t2 = g.lsr(t1);
    var x = g.lsr(t2);
    var a = g.nz(g.m[S.turnCounter]);
    if a != 0 {
        let tc = g.dec(a);
        g.m[S.turnCounter] = tc;
        let s1 = g.lsr(tc);
        let s2 = g.lsr(s1);
        g.m[S.T] = g.lsr(s2);
        g.c = true;
        let pds = g.m[S.prevDriverSpeed06];
        a = g.sbc(tc, pds);
        if !g.c {
            let tv = g.m[S.T];
            g.adc(a, tv);
            a = g.nz(0);
            if !g.c {
                a = g.nz(g.m[S.previousSteering] ^ 0x80);
            }
        } else {
            a = g.nz(g.m[S.previousSteering]);
        }
    } else {
        enum Go {
            case This
            case Next
            case Line
        }
        g.lsr(g.m[S.thisSectionFlags]);
        var go: Go
        if g.c {
            g.nz(g.m[S.prevDriverSpeed7]);
            if g.n {
                go = Go.This
            } else {
                go = Go.Next
            }
        } else {
            let oss = g.m[S.objSectionSegmt &+ 23];
            let tst = g.m[S.trackSectionTurn &+ as_usize(y)];
            g.cmp(oss, tst);
            if g.c {
                go = Go.Next
            } else {
                go = Go.Line
            }
        }
        if go == Go.Next {
            g.c = false;
            y = g.adc(y, 8);
            x = g.inc(x);
        }
        if go != Go.Line {
            g.nz(g.m[S.trackSectionFlag &+ as_usize(y)] & 1);
            if g.z {
                go = Go.Line;
            } else {
                let t = g.nz(g.m[S.trackSectionTurn &+ as_usize(y)]);
                g.m[S.turnCounter] = t;
                if g.z {
                    go = Go.Line;
                }
            }
        }
        if go == Go.Line {
            a = g.nz(g.m[S.sectionSteering &+ as_usize(x)] | 0x40);
        } else {
            let tds = g.m[S.trackDriverSpeed &+ as_usize(y)];
            g.m[S.prevDriverSpeed7] = tds;
            g.m[S.prevDriverSpeed06] = tds & 0x7F;
            a = g.nz(g.m[S.sectionSteering &+ as_usize(x)]);
            g.m[S.previousSteering] = a;
        }
    }
    g.x = x;
    let fsi = g.nz(g.m[S.frontSegmentIndex]);
    g.y = fsi;
    g.m[S.segmentSteering &+ as_usize(fsi)] = a;
    g.a = a;
}

/// Move object `X` forward one segment, into the next track section if
/// need be (`C` returned set if so), counting a lap at the start line.
func MoveObjectForward(_ g: GameState) throws {
    let x = as_usize(g.x);
    let y = g.m[S.objTrackSection &+ x];
    g.c = false;
    let oss = g.m[S.objSectionSegmt &+ x];
    var a = g.adc(oss, 1);
    let tss = g.m[S.trackSectionSize &+ as_usize(y)];
    g.cmp(a, tss);
    let saved = g.php();
    if g.c {
        g.c = false;
        let y_nz = g.nz(y);
        a = g.adc(y_nz, 8);
        let tsc = g.m[S.trackSectionCount];
        g.cmp(a, tsc);
        if g.c {
            a = 0;
        }
        g.m[S.objTrackSection &+ x] = a;
        a = 0;
    }
    g.m[S.objSectionSegmt &+ x] = a;
    let osl = g.m[S.objectSegmentLo &+ x];
    g.m[S.objectSegmentLo &+ x] = g.inc(osl);
    if g.z {
        let osh = g.m[S.objectSegmentHi &+ x];
        g.m[S.objectSegmentHi &+ x] = g.inc(osh);
    }
    g.a = g.m[S.objectSegmentLo &+ x];
    g.y = y;
    if g.a == g.m[S.trackLength] {
        g.a = g.m[S.objectSegmentHi &+ x];
        if g.a == g.m[S.trackLength &+ 1] {
            g.a = 0;
            g.m[S.objectSegmentLo &+ x] = 0;
            g.m[S.objectSegmentHi &+ x] = 0;
            try UpdateLaps(g);
        }
    }
    g.plp(saved);
}

/// Store `(JJ II) - playerYawAngle` at `xVergeRight + Y` (lo and hi), then
/// set `(L K)` to the object's distance (`GetObjectDistance`).
func GetSectionYawAngle(_ g: GameState) throws {
    let y = as_usize(g.y);
    g.c = true;
    let ii = g.m[S.II];
    let pyl = g.m[S.playerYawAngleLo];
    g.m[S.xVergeRightLo &+ y] = g.sbc(ii, pyl);
    let jj = g.m[S.JJ];
    let pyh = g.m[S.playerYawAngleHi];
    let res = g.sbc(jj, pyh);
    g.m[S.xVergeRightHi &+ y] = res;
    g.a = res;
    try GetObjectDistance(g);
}

/// Set `baseSpeed` for race class `X` and build `sectionSteering` from
/// `trackSteering`. `X` is preserved.
func GetSectionSteering(_ g: GameState) throws {
    var a = g.m[S.trackBaseSpeed &+ as_usize(g.x)];
    g.m[S.baseSpeed] = a;
    g.m[S.U] = a;
    let t1 = g.lsr(g.m[S.trackSectionCount]);
    let t2 = g.lsr(t1);
    a = g.lsr(t2);
    var y = g.nz(a);
    let steering = as_usize(g.code16(S.GetSectionSteering &+ 16));
    while true {
        let raw = g.nz(g.m[steering &+ as_usize(y)]);
        a = g.lsr(raw);
        let saved = g.php();
        a = g.lsr(a);
        if !g.c {
            g.a = a;
            g.y = y;
            try Multiply8x8(g);
            a = g.a;
        }
        a = g.asl(a);
        g.plp(saved);
        a = g.ror(a);
        g.m[S.sectionSteering &+ as_usize(y)] = a;
        y = g.dec(y);
        if g.n {
            break;
        }
    }
    g.a = a;
    g.y = y;
}

/// For the segment at coordinate offset `X` (`+120` for the outer verge):
/// compute verge colour/data, outside edge, corner marker, and pitch angle `LL`.
func GetVergeAndMarkers(_ g: GameState) throws {
    let x = g.x;
    let dir = as_usize(g.m[S.segmentDirection]);
    g.cmp(x, 120);
    let raw = if !g.c {
        g.m[S.segmentFlags &+ as_usize(x)]
    } else {
        g.m[S.segmentFlags &- 120 &+ as_usize(x)]
    };
    let mask = g.m[S.segmentFlagMask &+ dir];
    var a = g.nz(raw & mask);
    g.m[S.W] = a;
    var y = g.nz(a & 7);
    g.m[S.V] = g.nz(g.m[S.vergeColour &+ as_usize(y)]);
    let sc = g.m[S.segmentCounter];
    g.cmp(sc, 3);
    if g.c {
        g.c = true;
        let sd = g.m[S.scaleDown];
        let vs = g.m[S.vergeScale &+ as_usize(y)];
        y = g.sbc(sd, vs);
        g.m[S.U] = 0;
        a = g.m[S.scaleUp];
        y = g.dec(y);
        if !g.z {
            if !g.n {
                while true {
                    a = g.asl(a);
                    let u = g.m[S.U];
                    g.m[S.U] = g.rol(u);
                    y = g.dec(y);
                    if g.z {
                        break;
                    }
                }
            } else {
                while true {
                    let u = g.m[S.U];
                    g.m[S.U] = g.lsr(u);
                    a = g.ror(a);
                    y = g.inc(y);
                    if g.z {
                        break;
                    }
                }
            }
        }
        g.m[S.T] = a;
        let sdir = g.lsr(g.m[S.segmentDirection]);
        let df = g.m[S.directionFacing];
        let r = g.ror(sdir);
        g.nz(r ^ df);
        if g.n {
            g.c = true;
            let t = g.m[S.T];
            g.m[S.T] = g.sbc(0, t);
            let u = g.m[S.U];
            g.m[S.U] = g.sbc(0, u);
        }
        let y_slp = as_usize(g.m[S.segmentListPointer]);
        g.c = false;
        let xrl = g.m[S.xVergeRightLo &+ y_slp];
        let t = g.m[S.T];
        g.m[S.xVergeRightLo &+ 16 &+ y_slp] = g.adc(xrl, t);
        let xrh = g.m[S.xVergeRightHi &+ y_slp];
        let u = g.m[S.U];
        g.m[S.xVergeRightHi &+ 16 &+ y_slp] = g.adc(xrh, u);

        if g.nz(g.m[S.W] & 0x18) != 0 {
            let mtd = g.m[S.markersToDraw];
            g.cmp(mtd, 3);
            if !g.c {
                let mtd_i = as_usize(mtd);
                g.m[S.markerListIndex &+ mtd_i] = g.m[S.segmentListPointer];
                a = g.m[S.W];
                g.m[S.markerData &+ mtd_i] = a;
                if g.nz(a & 1) != 0 {
                    let u = g.m[S.U];
                    g.m[S.U] = g.lsr(u);
                    let t = g.m[S.T];
                    g.m[S.T] = g.ror(t);
                }
                g.m[S.xMarkerLo &+ mtd_i] = g.m[S.T];
                g.m[S.xMarkerHi &+ mtd_i] = g.m[S.U];
                let mtd_cur = g.m[S.markersToDraw];
                g.m[S.markersToDraw] = g.inc(mtd_cur);
            }
        }
    }
    let x_nz = g.nz(x);
    let odd = g.nz(x_nz & 1);
    a = (odd != 0 ? g.nz(2) : g.nz(g.m[S.V]))
    let y_slp = g.m[S.segmentListPointer];
    g.m[S.vergeDataRight &+ as_usize(y_slp)] = a;
    a = g.nz(g.m[S.LL]);
    g.m[S.yVergeRight &+ as_usize(y_slp)] = a;
    g.cmp(a, 80);
    if !g.c {
        let hl = g.m[S.horizonLine];
        g.cmp(a, hl);
        if g.c {
            if g.code(S.gmar11 &+ 18) == 0x4C {
                g.a = a;
                g.y = y_slp;
                let target = as_usize(g.code16(S.gmar11 &+ 19));
                try jump_to(g, target);
                return;
            }
            g.m[S.horizonLine] = a;
            g.m[S.horizonListIndex] = y_slp;
        }
    }
    g.a = a;
    g.y = y_slp;
}

/// On a curved section, move `thisVectorNumber` on to the next segment
/// vector in the direction we are facing; on a straight, do nothing.
func UpdateCurveVector(_ g: GameState) throws {
    g.a = g.nz(g.m[S.thisSectionFlags] & 1);
    if g.z {
        return;
    }
    try UpdateVectorNumber(g);
}

/// Add a new segment to the front of the track segment buffer.
func GetTrackSegment(_ g: GameState) throws {
    let fsi = g.nz(g.m[S.frontSegmentIndex]);
    g.m[S.prevSegmentIndex] = fsi;
    g.a = fsi;
    if g.code(S.GetTrackSegment &+ 4) == 0x20 {
        let target = as_usize(g.code16(S.GetTrackSegment &+ 5));
        try call_at(g, target);
        g.a = g.nz(g.a);
    } else {
        g.c = false;
        g.a = g.adc(g.a, 3);
    }
    g.cmp(g.a, 120);
    if g.c {
        g.a = g.nz(0);
    }
    g.m[S.frontSegmentIndex] = g.a;
    g.x = g.nz(23);
    g.a = g.nz(g.m[S.directionFacing]);
    var first_segment_done = false;
    if !g.n {
        g.a = g.lsr(g.m[S.trackSectionCount]);
        let op = g.code(S.gets2 &- 11);
        let n = g.code(S.gets2 &- 10);
        g.a = g.nz(op == 0x29 ? g.a & n : n);
        let ots = g.m[S.objTrackSection &+ as_usize(g.x)];
        g.cmp(g.a, ots);
        if g.z {
            g.a = g.nz(1);
            g.m[S.pastHalfway] = 1;
        }
        try g.jsr(MoveObjectForward);
        if g.c {
            try g.jsr(GetFirstSegment);
            first_segment_done = true;
        }
    } else {
        g.a = g.nz(g.m[S.objTrackSection &+ 23]);
        g.m[S.sectionBehind] = g.a;
        try g.jsr(MoveObjectBack);
        if g.c {
            try g.jsr(GetFirstSegment);
        }
    }
    if !first_segment_done {
        g.y = g.nz(g.m[S.thisVectorNumber]);
        try g.jsr(GetSegmentVector);
        let x = g.nz(g.m[S.frontSegmentIndex]);
        g.x = x;
        let tsf_nz = g.nz(g.m[S.thisSectionFlags]);
        g.a = g.lsr(tsf_nz);
        let saved = g.php();
        g.a = g.nz(g.m[S.thisSectionFlags]);
        if !g.c {
            g.y = g.nz(g.m[S.objSectionSegmt &+ 23]);
            g.cmp(g.y, 1);
            var clear = !g.c;
            if !clear {
                g.cmp(g.y, 10);
                clear = g.c;
            }
            if clear {
                g.a = g.nz(g.a & 0b11111001);
            }
        }
        g.m[S.W] = g.a;
        let y_ots = g.nz(g.m[S.objTrackSection &+ 23]);
        g.y = y_ots;
        g.a = g.nz(g.m[S.trackSectionSize &+ as_usize(y_ots)]);
        g.plp(saved);
        enum Step {
            case Gets8
            case Gets9
            case Gets10
        }
        var step: Step
        if g.c {
            g.a = g.lsr(g.a);
            g.y = g.nz(g.a);
            g.a = g.nz(g.m[S.W]);
            let oss = g.m[S.objSectionSegmt &+ 23];
            g.cmp(g.y, oss);
            if g.z {
                step = Step.Gets10
            } else {
                step = Step.Gets8
            }
        } else {
            g.c = true;
            let oss = g.m[S.objSectionSegmt &+ 23];
            g.a = g.sbc(g.a, oss);
            g.y = g.nz(g.a);
            g.a = g.nz(g.m[S.W]);
            g.cmp(g.y, 7);
            if g.z {
                step = Step.Gets10
            } else {
                g.cmp(g.y, 14);
                if g.z {
                    step = Step.Gets9
                } else {
                    g.cmp(g.y, 21);
                    if g.z {
                        step = Step.Gets9
                    } else {
                        step = Step.Gets8
                    }
                }
            }
        }
        if step == Step.Gets8 {
            g.a = g.nz(g.a & 0b11100111);
            step = Step.Gets9;
        }
        if step == Step.Gets9 {
            g.a = g.nz(g.a & 0b11011111);
        }
        g.a = g.nz(g.a & g.m[S.thisSectionFlags]);
        g.m[S.segmentFlags &+ as_usize(g.x)] = g.a;

        g.y = g.nz(g.m[S.prevSegmentIndex]);
        try g.jsr(AddVectors);
        try g.jsr(CopySectionData);
        g.y = g.nz(g.m[S.thisVectorNumber]);
        g.a = g.nz(0);
        g.m[S.SS] = 0;
        g.m[S.UU] = 0;
        g.a = g.nz(g.m[S.xTrackSegmentO &+ as_usize(g.y)]);
        if g.n {
            let ss = g.m[S.SS];
            g.m[S.SS] = g.dec(ss);
        }
        g.a = g.asl(g.a);
        let ss = g.m[S.SS];
        g.m[S.SS] = g.rol(ss);
        g.a = g.asl(g.a);
        let ss_2 = g.m[S.SS];
        g.m[S.SS] = g.rol(ss_2);
        g.c = false;
        let xi = as_usize(g.x);
        let xilo = g.m[S.xSegmentCoordILo &+ xi];
        g.a = g.adc(g.a, xilo);
        g.m[S.xSegmentCoordOLo &+ xi] = a_assign(g);
        g.a = g.nz(g.m[S.SS]);
        let xihi = g.m[S.xSegmentCoordIHi &+ xi];
        g.a = g.adc(g.a, xihi);
        g.m[S.xSegmentCoordOHi &+ xi] = g.a;

        g.a = g.nz(g.m[S.zTrackSegmentO &+ as_usize(g.y)]);
        if g.n {
            let uu = g.m[S.UU];
            g.m[S.UU] = g.dec(uu);
        }
        g.a = g.asl(g.a);
        let uu = g.m[S.UU];
        g.m[S.UU] = g.rol(uu);
        g.a = g.asl(g.a);
        let uu_2 = g.m[S.UU];
        g.m[S.UU] = g.rol(uu_2);
        g.c = false;
        let zilo = g.m[S.zSegmentCoordILo &+ xi];
        g.a = g.adc(g.a, zilo);
        g.m[S.zSegmentCoordOLo &+ xi] = g.a;
        g.a = g.nz(g.m[S.UU]);
        let zihi = g.m[S.zSegmentCoordIHi &+ xi];
        g.a = g.adc(g.a, zihi);
        g.m[S.zSegmentCoordOHi &+ xi] = g.a;
        try g.jsr_site(S.gets13 &- 3, UpdateCurveVector);
    }
    let fsi_2 = g.nz(g.m[S.frontSegmentIndex]);
    g.x = fsi_2;
    g.a = g.nz(g.m[S.thisVectorNumber]);
    g.m[S.segmentVector &+ as_usize(fsi_2)] = g.a;
    try g.jsr(GetPlayerIndex);
    try g.jsr(GetSegmentSteering);
}

func a_assign(_ g: GameState) -> u8 {
    g.a
}

