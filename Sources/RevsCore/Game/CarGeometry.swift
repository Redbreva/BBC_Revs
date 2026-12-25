import Foundation




/// Hide object objectNumber by setting bit 7 of its status byte.
func HideObject(_ g: GameState) throws {
    g.y = g.m[S.objectNumber];
    g.a = g.nz(g.m[S.objectStatus &+ as_usize(g.y)] | 0x80);
    try SetObjectStatus(g);
}

/// Set object Y's status byte to A.
func SetObjectStatus(_ g: GameState) throws {
    let y = as_usize(g.y);
    g.m[S.objectStatus &+ y] = g.a;
}

/// Hide all 23 objects (the cars and the track signs).
func HideAllCars(_ g: GameState) throws {
    for x in (Int(0)...22).reversed() {
        g.m[S.objectStatus &+ x] |= 0x80;
        g.a = g.m[S.objectStatus &+ x];
    }
    g.x = g.nz(0xFF);
}

/// Halve each axis of the signed three-axis coordinate
/// [(SS T), (TT U), (UU V)] in place.
func HalveCoordinate(_ g: GameState) throws {
    for x in [Int(2), Int(1), Int(0)] {
        g.a = g.m[S.SS &+ x];
        g.c = (g.a >> 7) != 0;
        g.m[S.SS &+ x] = g.ror(g.m[S.SS &+ x]);
        g.m[S.T &+ x] = g.ror(g.m[S.T &+ x]);
    }
    g.x = g.nz(0xFF);
}

/// Store object objectNumber's pitch angle (A) and its size (scaleUp
/// shifted by scaleDown - 10 places), and make it visible; or hide it if C
/// is set or the pitch angle is zero.
func SetObjectDetails(_ g: GameState) throws {
    let y = g.m[S.objectNumber];
    g.y = y;
    let yi = as_usize(y);
    if g.c {
        try HideObject(g);
        return;
    }
    g.c = true;
    let a = g.sbc(g.a, 1);
    if g.n {
        g.a = a;
        try HideObject(g);
        return;
    }
    g.m[S.objectPitchAngle &+ yi] = a;
    g.c = true;
    var x = g.sbc(g.m[S.scaleDown], 9);
    var a_11 = g.m[S.scaleUp];
    x = g.dec(x);
    if !g.z {
        if !g.n {
            while true {
                a_11 = g.asl(a_11);
                x = g.dec(x);
                if x == 0 {
                    break;
                }
            }
        } else {
            while true {
                a_11 = g.lsr(a_11);
                x = g.inc(x);
                if x == 0 {
                    break;
                }
            }
        }
    }
    g.x = x;
    g.m[S.objectSize &+ yi] = a_11;
    g.a = g.nz((g.m[S.objectStatus &+ yi] & 0x70) | g.m[S.objectType]);
    try SetObjectStatus(g);
}

/// CheckForContact with Y = 37.
func CheckForContact_minus2(_ g: GameState) throws {
    g.y = g.nz(37);
    try CheckForContact(g);
}

/// If object objectNumber is within distance Y of the player's car, flag
/// contact (processContact, collisionDriver) and record the distance in
/// objectDistance(Hi Lo).
func CheckForContact(_ g: GameState) throws {
    try GetObjectDistance(g);
    g.a = g.nz(g.m[S.L]);
    g.m[S.objectDistanceHi] = g.a;
    if g.a != 0 {
        return;
    }
    g.cmp(g.y, g.m[S.K]);
    if !g.c {
        return;
    }
    g.m[S.processContact] = g.dec(g.m[S.processContact]);
    g.m[S.objectDistanceLo] = g.nz(g.m[S.K]);
    g.a = g.nz(g.m[S.objectNumber]);
    g.m[S.collisionDriver] = g.a;
}

/// Move the player's car one segment forward (C clear) or back (C set),
/// relative to the way it is facing.
func MovePlayer(_ g: GameState) throws {
    g.x = g.nz(g.m[S.currentPlayer]);
    let rot = g.ror(g.a);
    g.a = g.nz(rot ^ g.m[S.directionFacing]);
    if g.n {
        try MoveObjectBack(g);
    } else {
        try MoveObjectForward(g);
    }
}

/// Set the player's racing line and progress within the current
/// segment, and whether the car is drifting.
func MovePlayerOnTrack(_ g: GameState) throws {
    g.c = true;
    g.a = g.sbc(g.m[S.edgeYawAngle], g.m[S.playerHeading]);
    try g.jsr_site(S.MovePlayerOnTrack &+ 5, Absolute8Bit);
    var a = g.a;
    g.cmp(a, 64);
    g.m[S.playerPastSegment] = g.ror(g.m[S.playerPastSegment]);
    if g.n {
        a = g.nz(a ^ 0x7F);
        g.c = false;
        a = g.adc(a, 1);
    }
    let pushed1 = a;
    g.a = a;
    g.y = 186;
    try GetCarInSegment(g);
    var a_10 = g.a;
    g.x = g.nz(g.m[S.edgeSegmentPointer]);
    g.cmp(g.x, 40);
    if g.c {
        a_10 = g.nz(a_10 ^ 0xFF);
    }
    g.x = g.nz(g.m[S.currentPlayer]);
    g.bit(a_10, g.m[S.directionFacing]);
    g.a = a_10;
    try Absolute8Bit(g);
    var a_9 = g.a;
    let pushed2 = a_9;
    a_9 = g.sbc(a_9, g.m[S.carRacingLine &+ as_usize(g.x)]);
    if !g.c {
        a_9 = g.nz(a_9 ^ 0xFF);
    }
    g.cmp(a_9, 22);
    if g.c && revsplus_drift() {
        let seg = g.nz(g.m[S.objSectionSegmt &+ as_usize(g.x)]);
        g.cmp(seg, 3);
    }
    g.m[S.playerDrift] = g.ror(g.m[S.playerDrift]);
    g.m[S.carRacingLine &+ as_usize(g.x)] = g.nz(pushed2);
    let p1 = g.nz(pushed1);
    let a_8 = g.nz(p1 ^ 0xFF);
    g.c = false;
    g.a = g.adc(a_8, 65);
    g.y = 136;
    try GetCarInSegment(g);
    let s1 = g.asl(g.a);
    var a_7 = g.asl(s1);
    g.bit(a_7, g.m[S.playerPastSegment]);
    if !g.n {
        a_7 = g.nz(a_7 ^ 0xFF);
    }
    g.m[S.carProgress &+ as_usize(g.x)] = a_7;
    g.a = a_7;
}

/// GetObjPitchAngle with Y = 0 (yPlayerCoord).
func GetObjPitchAngle_minus2(_ g: GameState) throws {
    g.y = g.nz(0);
    try GetObjPitchAngle(g);
}

/// Set LL and A to the pitch angle of the object whose y-coordinate is
/// at ySegmentCoordI + X, relative to yPlayerCoord + Y, with scaleUp and
/// scaleDown for its size. C is set if it is off screen.
func GetObjPitchAngle(_ g: GameState) throws {
    let x = as_usize(g.x);
    var y = as_usize(g.y);
    g.c = true;
    g.m[S.QQ] = g.sbc(g.m[S.ySegmentCoordILo &+ x], g.m[S.yPlayerCoordHi &+ y]);
    var a = g.sbc(g.m[S.ySegmentCoordIHi &+ x], g.m[S.yPlayerCoordTop &+ y]);
    g.m[S.WW] = a;
    if g.n {
        g.c = true;
        g.m[S.QQ] = g.sbc(0, g.m[S.QQ]);
        a = g.sbc(0, g.m[S.WW]);
    }
    for _ in 0..<3 {
        a = g.lsr(a);
        g.m[S.QQ] = g.ror(g.m[S.QQ]);
    }
    g.m[S.TT] = a;
    g.cmp(a, g.m[S.L]);
    var visible = !g.c;
    if g.c && g.z {
        a = g.m[S.QQ];
        g.cmp(a, g.m[S.K]);
        visible = !g.c;
    }
    if !visible {
        g.a = a;
        g.c = true;
        return;
    }
    var yb = UInt8(0);
    a = g.nz(g.m[S.L]);
    while true {
        g.m[S.K] = g.asl(g.m[S.K]);
        a = g.rol(a);
        if g.c {
            break;
        }
        g.m[S.QQ] = g.asl(g.m[S.QQ]);
        g.m[S.TT] = g.rol(g.m[S.TT]);
        yb = g.inc(yb);
    }
    a = g.ror(a);
    g.m[S.V] = a;
    g.m[S.scaleDown] = yb;
    y = as_usize(g.nz(a));
    g.m[S.scaleUp] = g.nz(g.m[S.divideX &- 128 &+ y]);
    g.m[S.T] = g.nz(g.m[S.QQ]);
    g.a = g.nz(g.m[S.TT]);
    g.y = as_u8(y);
    try Divide16x16(g);
    a = g.nz(g.m[S.T]);
    g.cmp(a, 128);
    if g.c {
        g.a = a;
        return;
    }
    g.bit(a, g.m[S.WW]);
    if g.n {
        g.c = true;
        a = g.sbc(60, g.m[S.T]);
    } else {
        g.c = false;
        a = g.adc(a, 60);
    }
    g.c = true;
    g.a = g.sbc(a, g.m[S.playerPitchAngle]);
    g.m[S.LL] = g.a;
    g.c = false;
}

/// If the car is well off the track: spin out (squealing the tyres) if
/// the track is not behind it, or crash into the fence if it is.
func CheckForCrash(_ g: GameState) throws {
    let a = g.nz(g.m[S.edgeDistanceHi]);
    g.cmp(a, 2);
    if !g.c {
        g.a = a;
        return;
    }
    g.a = g.nz(g.m[S.edgeYawAngle]);
    try Absolute8Bit(g);
    g.cmp(g.a, 96);
    if !g.c {
        g.a = g.nz(20);
        g.bit(g.a, g.m[S.spinYawAngleTop]);
        try Absolute8Bit(g);
        try SquealTyres(g);
        return;
    }
    g.m[S.crashedIntoFence] = g.dec(g.m[S.crashedIntoFence]);
    g.m[S.horizonLine] = g.inc(g.m[S.horizonLine]);
    try DrawFence(g);
    try FlushSoundBuffers(g);
    g.a = 4;
    try MakeSound_minus3(g);
    g.a = g.nz(0);
    var x = g.nz(30);
    while true {
        g.m[S.xPlayerSpeedHi &+ as_usize(x)] = 0;
        x = g.dec(x);
        if g.n {
            break;
        }
    }
    g.m[S.engineStatus] = 0;
    g.m[S.yGravityDelta] = 0;
    g.m[S.soundRevCount] = 0;
    g.m[S.soundRevTarget] = 0;
    g.m[S.heightAboveTrack] = g.nz(127);
    g.a = g.nz(31);
    g.m[S.oddsOfEngineStart] = g.a;
    g.x = x;
}

/// GetObjYawAngle with Y = 0 (xPlayerCoord).
func GetObjYawAngle_minus2(_ g: GameState) throws {
    g.y = g.nz(0);
    try GetObjYawAngle(g);
}

/// Set (JJ II) to the yaw angle of segment coordinate X from the
/// player coordinate at offset Y, (J I) and (H G) to the larger and smaller
/// axis deltas, and M to the smaller angle (0 to 255 for 0 to 45 degrees).
func GetObjYawAngle(_ g: GameState) throws {
    let x = as_usize(g.x);
    let y = as_usize(g.y);
    g.c = true;
    g.m[S.PP] = g.sbc(g.m[S.xSegmentCoordILo &+ x], g.m[S.xPlayerCoordHi &+ y]);
    var a = g.sbc(g.m[S.xSegmentCoordIHi &+ x], g.m[S.xPlayerCoordTop &+ y]);
    g.m[S.VV] = a;
    if g.n {
        g.c = true;
        g.m[S.PP] = g.sbc(0, g.m[S.PP]);
        a = g.sbc(0, g.m[S.VV]);
    }
    g.m[S.SS] = a;
    g.c = true;
    g.m[S.RR] = g.sbc(g.m[S.zSegmentCoordILo &+ x], g.m[S.zPlayerCoordHi &+ y]);
    a = g.sbc(g.m[S.zSegmentCoordIHi &+ x], g.m[S.zPlayerCoordTop &+ y]);
    g.m[S.GG] = a;
    if g.n {
        g.c = true;
        g.m[S.RR] = g.sbc(0, g.m[S.RR]);
        a = g.sbc(0, g.m[S.GG]);
    }
    g.m[S.UU] = a;
    g.cmp(a, g.m[S.SS]);
    let x_larger: Bool
    if !g.c {
        x_larger = true
    } else if !g.z {
        x_larger = false
    } else {
        let rr = g.nz(g.m[S.RR]);
        g.cmp(rr, g.m[S.PP]);
        x_larger = !g.c
    }
    if x_larger {
        g.m[S.H] = g.nz(g.m[S.UU]);
        g.m[S.G] = g.nz(g.m[S.RR]);
        g.m[S.I] = g.nz(g.m[S.PP]);
        a = g.nz(g.m[S.SS]);
        g.m[S.J] = a;
        try yaw_divide(g, a, S.PP, S.RR, S.UU, true);
        return;
    }
    let saved = g.php();
    g.m[S.H] = g.nz(g.m[S.SS]);
    g.m[S.G] = g.nz(g.m[S.PP]);
    g.m[S.I] = g.nz(g.m[S.RR]);
    a = g.nz(g.m[S.UU]);
    g.m[S.J] = a;
    g.plp(saved);
    if g.z {
        try yaw_diagonal(g);
        return;
    }
    try yaw_divide(g, a, S.RR, S.PP, S.SS, false);
}

func yaw_divide(_ g: GameState, _ a_in: u8, _ big_lo: usize, _ small_lo: usize, _ small_hi: usize, _ part2: Bool) throws {
    var a = a_in
    while true {
        g.m[big_lo] = g.asl(g.m[big_lo]);
        a = g.rol(a);
        if g.c {
            break;
        }
        g.m[small_lo] = g.asl(g.m[small_lo]);
        g.m[small_hi] = g.rol(g.m[small_hi]);
    }
    a = g.ror(a);
    g.m[S.V] = a;
    g.m[S.T] = g.nz(g.m[small_lo]);
    a = g.nz(g.m[small_hi]);
    g.cmp(a, g.m[S.V]);
    if g.z {
        try yaw_diagonal(g);
        return;
    }
    g.a = a;
    try Divide16x16(g);
    g.m[S.II] = g.nz(0);
    g.y = g.nz(g.m[S.T]);
    a = g.nz(g.m[S.arctanY &+ as_usize(g.y)]);
    g.m[S.M] = a;
    for _ in 0..<3 {
        a = g.lsr(a);
        g.m[S.II] = g.ror(g.m[S.II]);
    }
    g.m[S.JJ] = a;
    g.nz(g.m[S.VV] ^ g.m[S.GG]);
    if g.n != part2 {
        g.c = true;
        g.m[S.II] = g.sbc(0, g.m[S.II]);
        g.m[S.JJ] = g.sbc(0, g.m[S.JJ]);
    }
    if part2 {
        a = g.nz(64);
        g.bit(a, g.m[S.VV]);
        if g.n {
            a = g.nz(0xC0);
        }
    } else {
        a = g.nz(0);
        g.bit(a, g.m[S.GG]);
        if g.n {
            a = g.nz(0x80);
        }
    }
    g.c = false;
    g.a = g.adc(a, g.m[S.JJ]);
    g.m[S.JJ] = g.a;
}

func yaw_diagonal(_ g: GameState) throws {
    g.m[S.M] = g.nz(255);
    var a = g.nz(0);
    g.m[S.II] = a;
    g.bit(a, g.m[S.VV]);
    if g.n {
        g.bit(a, g.m[S.GG]);
        a = (g.n ? 0xA0 : 0xE0);
    } else {
        g.bit(a, g.m[S.GG]);
        a = (g.n ? 0x60 : 0x20);
    }
    g.a = g.nz(a);
    g.m[S.JJ] = g.a;
}

/// The yaw angle of segment coordinate X (from xPlayerCoord), stored in
/// the verge buffer at segmentListPointer, with its distance in (L K).
func GetSegmentYawAngle(_ g: GameState) throws {
    try GetObjYawAngle_minus2(g);
    g.y = g.nz(g.m[S.segmentListPointer]);
    try GetSectionYawAngle(g);
}

/// GetObjectAngles for the coordinates in xCoord2 (X = &FD).
func GetObjectAngles_minus2(_ g: GameState) throws {
    g.x = g.nz(0xFD);
    try GetObjectAngles(g);
}

/// Set object objectNumber's type (A), yaw angle, contact with the
/// player, pitch angle and size, from segment coordinate X.
func GetObjectAngles(_ g: GameState) throws {
    g.m[S.objectType] = g.a;
    try GetObjYawAngle_minus2(g);
    let y = g.nz(g.m[S.objectNumber]);
    g.y = y;
    let yi = as_usize(y);
    g.m[S.objYawAngleLo &+ yi] = g.nz(g.m[S.II]);
    g.a = g.nz(g.m[S.JJ]);
    g.m[S.objYawAngleHi &+ yi] = g.a;
    try CheckForContact_minus2(g);
    try GetObjPitchAngle_minus2(g);
    try SetObjectDetails(g);
}

/// Place the road sign for the player's track section (or the next one,
/// if that sign has been passed) as object 23.
func BuildRoadSign(_ g: GameState) throws {
    let x = g.nz(g.m[S.currentPlayer]);
    let y = g.nz(g.m[S.objTrackSection &+ as_usize(x)]);
    let s1 = g.lsr(g.m[S.trackSectionData &+ as_usize(y)]);
    let s2 = g.lsr(s1);
    let s3 = g.lsr(s2);
    var a = g.lsr(s3);
    g.m[S.thisSignNumber] = a;
    g.cmp(a, g.m[S.previousSignNumber]);
    if g.z {
        let sum = g.adc(a, 0);
        a = g.nz(sum & 15);
    }
    g.x = g.nz(a);
    g.y = g.nz(2);
    g.m[S.W] = 2;
    for (axis, operand) in [(UInt8(2), Int(6)), (UInt8(4), Int(14)), (UInt8(2), Int(22))] {
        g.y = g.nz(axis);
        let base = as_usize(g.code16(S.sign1 &+ operand));
        g.a = g.nz(g.m[base &+ as_usize(g.x)]);
        try AddScaledVector(g);
    }
    g.c = false;
    let base28 = as_usize(g.code16(S.sign1 &+ 28));
    let b28 = g.nz(g.m[base28 &+ as_usize(g.x)]);
    let v28 = g.nz(b28 & 7);
    g.m[S.objectType] = g.adc(v28, 7);
    let base38 = as_usize(g.code16(S.sign1 &+ 38));
    let b38 = g.nz(g.m[base38 &+ as_usize(g.x)]);
    g.y = g.nz(b38 & 0xF8);
    g.x = g.nz(0xFD);
    try GetSectionCoord(g);
    g.y = g.nz(6);
    try GetObjYawAngle(g);
    g.m[S.objYawAngleLo &+ 23] = g.nz(g.m[S.II]);
    let a_6 = g.nz(g.m[S.JJ]);
    g.m[S.objYawAngleHi &+ 23] = a_6;
    g.c = true;
    g.a = g.sbc(a_6, g.m[S.playerYawAngleHi]);
    try Absolute8Bit(g);
    let a_5 = g.a;
    g.cmp(a_5, 64);
    if g.c {
        g.y = g.nz(g.m[S.thisSignNumber]);
        g.m[S.previousSignNumber] = g.y;
    }
    g.y = g.nz(37);
    g.cmp(a_5, 110);
    if g.c {
        g.y = g.nz(80);
    }
    g.a = g.nz(23);
    g.m[S.objectNumber] = 23;
    try CheckForContact(g);
    g.y = g.nz(6);
    try GetObjPitchAngle(g);
    try SetObjectDetails(g);
}

/// Update the yaw and pitch angles of the six entries in the track
/// section list (both verges), adding the newly fetched section, and the
/// horizon line and its entry.
func GetSectionAngles(_ g: GameState) throws {
    g.a = g.nz(g.m[S.newSectionFetched]);
    if !g.z {
        try ShuffleSectionList(g);
        g.a = g.nz(0);
        g.m[S.newSectionFetched] = 0;
    }
    g.y = g.nz(g.m[S.sectionListStart]);
    g.cmp(g.y, 6);
    if g.z {
        return;
    }
    g.y = g.nz(g.m[S.sectionListValid]);
    g.cmp(g.y, 6);
    if !g.z {
        let skip_pointer = g.code(S.gsec2 &+ 3) != 0;
        while true {
            g.cmp(g.y, g.m[S.sectionListPointer]);
            if !g.z || !skip_pointer {
                g.m[S.T] = g.y;
                g.c = false;
                let yv = g.nz(g.y);
                let ysum = g.adc(yv, 40);
                g.y = g.nz(ysum);
                try SpinTrackSection(g);
                g.y = g.nz(g.m[S.T]);
                try SpinTrackSection(g);
            }
            g.y = g.inc(g.y);
            g.cmp(g.y, 6);
            if g.c {
                break;
            }
        }
    }
    // Part 2: the number of the track section at sectionListPointer
    g.c = true;
    var a = g.sbc(6, g.m[S.sectionListPointer]);
    a = g.asl(a);
    a = g.asl(a);
    a = g.asl(a);
    g.bit(a, g.m[S.directionFacing]);
    if g.n {
        g.m[S.T] = a;
        g.c = false;
        a = g.adc(g.m[S.objTrackSection &+ 23], 8);
        g.c = true;
        a = g.sbc(a, g.m[S.T]);
        if !g.c {
            a = g.adc(a, g.m[S.trackSectionCount]);
        }
    } else {
        g.c = false;
        a = g.adc(a, g.m[S.objTrackSection &+ 23]);
        g.cmp(a, g.m[S.trackSectionCount]);
        if g.c {
            a = g.sbc(a, g.m[S.trackSectionCount]);
        }
    }
    // Part 3: its angles, inner (right) verge then outer (left)
    var y = g.nz(a);
    g.m[S.thisSectionNumber] = y;
    var x = g.nz(g.m[S.sectionListPointer]);
    while true {
        g.m[S.sectionCounter] = x;
        g.x = g.nz(0xFD);
        g.y = y;
        try GetSectionCoord(g);
        try GetObjYawAngle_minus2(g);
        g.y = g.nz(g.m[S.sectionCounter]);
        g.bit(g.a, g.m[S.directionFacing]);
        if g.n {
            let yv = g.nz(g.y);
            g.y = g.nz(yv ^ 40);
        }
        try GetSectionYawAngle(g);
        x = g.nz(g.m[S.sectionCounter]);
        g.x = x;
        g.cmp(x, 40);
        if !g.c {
            g.x = g.nz(0xFD);
            try GetObjPitchAngle_minus2(g);
            x = g.nz(g.m[S.sectionCounter]);
            g.x = x;
            let xi = as_usize(x);
            let a = g.nz(g.m[S.LL]);
            g.m[S.yVergeRight &+ xi] = a;
            g.m[S.yVergeLeft &+ xi] = a;
            g.a = a;
            g.cmp(a, g.m[S.horizonLine]);
            if g.c {
                let higher: Bool
                if !g.z {
                    higher = true
                } else {
                    g.cmp(x, g.m[S.horizonListIndex]);
                    higher = g.c
                }
                if higher {
                    g.m[S.horizonLine] = a;
                    g.m[S.horizonListIndex] = x;
                }
            }
        }
        g.c = false;
        let xnz = g.nz(x);
        let a = g.adc(xnz, 40);
        g.cmp(a, 60);
        if g.c {
            break;
        }
        x = g.nz(a);
        g.c = false;
        let tsn = g.nz(g.m[S.thisSectionNumber]);
        let ysum = g.adc(tsn, 3);
        y = g.nz(ysum);
    }
    let ptr = g.nz(g.m[S.sectionListPointer]);
    g.x = g.dec(ptr);
    try SetSectionPointers(g);
    let n = g.cv.section_angles_limit;
    g.a = g.nz(n);
    g.cmp(n, g.m[S.prevHorizonIndex]);
    if !g.c {
        g.m[S.horizonLine] = n;
    }
}

/// Work from segment coordinate X towards the player, storing each
/// segment's yaw and pitch angles and verge data in the verge buffer from
/// entry A, and noting the nearest segment's distance (edgeDistance) and
/// direction (edgeYawAngle).
func GetSegmentAngles(_ g: GameState) throws {
    g.m[S.segmentListPointer] = g.a;
    g.a = g.nz(0);
    g.m[S.segmentCounter] = 0;
    var step = "gseg1";
    while true {
        if step == "gseg1" {
            try GetSegmentYawAngle(g);
            g.cmp(g.a, g.m[S.edgeDistanceHi]);
            let nearer: Bool
            if !g.c {
                nearer = true
            } else if !g.z {
                nearer = false
            } else {
                g.a = g.nz(g.m[S.edgeDistanceLo]);
                g.cmp(g.a, g.m[S.K]);
                nearer = g.c
            }
            if nearer {
                g.m[S.edgeDistanceHi] = g.nz(g.m[S.L]);
                g.m[S.edgeDistanceLo] = g.nz(g.m[S.K]);
                g.m[S.edgeSegmentNumber] = g.nz(g.m[S.segmentCounter]);
                let y = g.nz(g.m[S.segmentListPointer]);
                g.y = y;
                g.m[S.edgeSegmentPointer] = y;
                g.a = g.nz(g.m[S.xVergeRightHi &+ as_usize(y)]);
                g.m[S.edgeYawAngle] = g.a;
            }
            try GetObjPitchAngle_minus2(g);
            if g.c {
                step = "gseg4";
            } else if !g.n {
                step = "gseg10";
            } else {
                step = "gseg4";
            }
        }
        if step == "gseg4" {
            g.a = g.nz(g.m[S.segmentCounter]);
            if g.z {
                return;
            }
            g.a = g.nz(0);
            g.m[S.U] = 0;
            var y = g.nz(g.m[S.prevSegmentOffset]);
            var x = g.x;
            g.m[S.W] = x;
            while true {
                g.c = true;
                g.m[S.T] = g.sbc(
                    g.m[S.xSegmentCoordILo &+ as_usize(x)],
                    g.m[S.xSegmentCoordILo &+ as_usize(y)],
                );
                var a = g.sbc(
                    g.m[S.xSegmentCoordIHi &+ as_usize(x)],
                    g.m[S.xSegmentCoordIHi &+ as_usize(y)],
                );
                g.c = g.n;
                let saved = g.php();
                a = g.ror(a);
                g.m[S.T] = g.ror(g.m[S.T]);
                g.plp(saved);
                a = g.ror(a);
                g.m[S.T] = g.ror(g.m[S.T]);
                g.m[S.V] = a;
                x = g.nz(g.m[S.U]);
                g.c = false;
                g.m[S.xCoord1Lo &+ as_usize(x)] =
                    g.adc(g.m[S.xSegmentCoordILo &+ as_usize(y)], g.m[S.T]);
                g.a = g.adc(g.m[S.xSegmentCoordIHi &+ as_usize(y)], g.m[S.V]);
                g.m[S.xCoord1Hi &+ as_usize(x)] = g.a;
                x = g.inc(x);
                g.cmp(x, 3);
                if g.z {
                    break;
                }
                g.m[S.U] = x;
                x = g.nz(g.m[S.W]);
                y = g.inc(y);
                x = g.inc(x);
                g.m[S.W] = x;
            }
            g.x = g.nz(0xFA);
            g.y = y;
            try GetSegmentYawAngle(g);
            try GetObjPitchAngle_minus2(g);
            if g.c {
                return;
            }
            g.x = g.nz(g.m[S.prevSegmentOffset]);
            g.m[S.markerNumber] = g.nz(g.m[S.markersToDraw]);
            try GetVergeAndMarkers(g);
            g.a = g.nz(g.m[S.markerNumber]);
            g.m[S.markersToDraw] = g.a;
            g.m[S.segmentListPointer] = g.inc(g.m[S.segmentListPointer]);
            return;
        }
        if step == "gseg10" {
            try GetVergeAndMarkers(g);
            g.a = g.nz(g.m[S.segmentCounter]);
            g.cmp(g.a, g.m[S.edgeSegmentNumber]);
            if !(g.z || !g.c) {
                g.y = g.nz(g.m[S.segmentListPointer]);
                var a = g.nz(g.m[S.xVergeRightHi &+ as_usize(g.y)]);
                if g.n {
                    a = g.nz(a ^ 0xFF);
                }
                g.cmp(a, 20);
                if g.c {
                    a = g.nz(g.m[S.xVergeRightHi &- 1 &+ as_usize(g.y)]);
                    if g.n {
                        a = g.nz(a ^ 0xFF);
                    }
                    g.a = a;
                    g.cmp(a, 20);
                    if g.code(S.gseg13 &- 5) == 0x4C {
                        let target = as_usize(g.code16(S.gseg13 &- 4));
                        if try jump_to(g, target) != "gseg13" {
                            return;
                        }
                        a = g.a;
                    } else {
                        if g.c {
                            return;
                        }
                        step = "gseg4";
                        continue;
                    }
                }
                g.a = a;
            }
            let x = g.x;
            g.m[S.prevSegmentOffset] = x;
            g.m[S.segmentListPointer] = g.inc(g.m[S.segmentListPointer]);
            g.m[S.segmentCounter] = g.inc(g.m[S.segmentCounter]);
            g.y = g.nz(g.m[S.segmentCounter]);
            g.cmp(g.y, 18);
            if g.c {
                return;
            }
            g.m[S.T] = g.nz(g.m[S.segmentStep &+ as_usize(g.y)]);
            g.c = true;
            let xnz = g.nz(x);
            var a = g.sbc(xnz, g.m[S.segmentOffset]);
            g.cmp(a, g.m[S.T]);
            if g.c {
                a = g.nz(x);
            } else {
                g.c = false;
                let xnz2 = g.nz(x);
                a = g.adc(xnz2, 120);
            }
            g.c = true;
            g.a = g.sbc(a, g.m[S.T]);
            g.x = g.nz(g.a);
            step = "gseg1";
        }
    }
}

/// Move the computer drivers' cars: change each car's speed for the
/// track section and race conditions, move it along the track, and steer
/// it along its racing line.
func MoveCars(_ g: GameState) throws {
    g.a = g.nz(g.m[S.raceStarting]);
    if g.n {
        return;
    }
    var x = g.nz(20);
    var y = g.y;
    var step = "mcar20";
    while true {
        if step == "mcar1" {
            g.a = g.nz(g.m[S.carStatus &+ as_usize(x)]);
            step = (g.n ? "mcar8" : "flag");
        }
        if step == "flag" {
            y = g.nz(g.m[S.objTrackSection &+ as_usize(x)]);
            var a = g.nz(g.m[S.trackSectionFlag &+ as_usize(y)]);
            if g.n {
                let sp = g.nz(g.m[S.carSpeedHi &+ as_usize(x)]);
                g.cmp(sp, g.m[S.carSectionSpeed &+ as_usize(x)]);
                step = (g.c ? "mcar11" : "mcar3");
            } else {
                a = g.lsr(a);
                if g.c {
                    step = "mcar3";
                } else {
                    a = g.nz(g.m[S.trackDriverSpeed &+ as_usize(y)]);
                    g.m[S.carSectionSpeed &+ as_usize(x)] = a;
                    g.c = false;
                    a = g.sbc(a, g.m[S.carSpeedHi &+ as_usize(x)]);
                    if g.c {
                        step = "mcar3";
                    } else {
                        let s1 = g.lsr(a);
                        let s2 = g.lsr(s1);
                        a = g.nz(s2 | 0xC0);
                        g.m[S.T] = a;
                        g.c = true;
                        a = g.sbc(
                            g.m[S.objSectionSegmt &+ as_usize(x)],
                            g.m[S.trackSectionTurn &+ as_usize(y)],
                        );
                        if g.c {
                            step = "mcar11";
                        } else {
                            g.cmp(a, g.m[S.T]);
                            step = (g.c ? "mcar8" : "mcar3");
                        }
                    }
                }
            }
            g.a = a;
        }
        if step == "mcar3" {
            var a = g.nz(g.m[S.carSpeedHi &+ as_usize(x)]);
            g.cmp(a, 60);
            if !g.c {
                a = g.nz(22);
            }
            g.m[S.T] = a;
            let st = g.nz(g.m[S.carStatus &+ as_usize(x)]);
            a = g.nz(st & 0x40);
            if !g.z {
                a = g.nz(5);
            }
            g.c = false;
            a = g.adc(a, g.m[S.driverSpeed &+ as_usize(x)]);
            g.bit(a, g.m[S.raceStarted]);
            if g.n {
                a = g.sbc(a, g.m[S.trackRaceSlowdown]);
            }
            y = g.nz(0);
            g.c = true;
            a = g.sbc(a, g.m[S.T]);
            if !g.c {
                y = g.dec(y);
            }
            g.m[S.U] = y;
            // mcar9 carries on with this A (the speed change)
            g.a = a;
            step = "mcar9";
        }
        if step == "mcar8" {
            g.m[S.U] = g.nz(0xFF);
            g.a = g.nz(0);
            step = "mcar9";
        }
        if step == "mcar9" {
            var a = g.a;
            a = g.asl(a);
            g.m[S.U] = g.rol(g.m[S.U]);
            a = g.asl(a);
            g.m[S.U] = g.rol(g.m[S.U]);
            g.c = false;
            g.m[S.carSpeedLo &+ as_usize(x)] = g.adc(a, g.m[S.carSpeedLo &+ as_usize(x)]);
            let u = g.nz(g.m[S.U]);
            a = g.adc(u, g.m[S.carSpeedHi &+ as_usize(x)]);
            g.cmp(a, 190);
            if g.c {
                a = g.nz(0);
                g.m[S.carSpeedLo &+ as_usize(x)] = 0;
            }
            g.m[S.carSpeedHi &+ as_usize(x)] = a;
            step = "mcar11";
        }
        if step == "mcar11" {
            g.a = g.nz(1);
            g.m[S.V] = 1;
            while true {
                g.c = false;
                let sp = g.nz(g.m[S.carSpeedHi &+ as_usize(x)]);
                g.a = g.adc(sp, g.m[S.carProgress &+ as_usize(x)]);
                g.m[S.carProgress &+ as_usize(x)] = g.a;
                if g.c {
                    g.x = x;
                    g.y = y;
                    try MoveObjectForward(g);
                    x = g.x;
                    y = g.y;
                }
                g.m[S.V] = g.dec(g.m[S.V]);
                if g.n {
                    break;
                }
            }
            let st = g.nz(g.m[S.objectStatus &+ as_usize(x)]);
            var a = g.asl(st);
            if g.c {
                step = "mcar20";
            } else if g.n {
                step = "mcar17";
            } else {
                step = "mcar17";
                let cs = g.nz(g.m[S.carSteering &+ as_usize(x)]);
                if g.nz(cs & 0x40) != 0 {
                    g.nz(g.m[S.carRacingLine &+ as_usize(x)] ^ g.m[S.carSteering &+ as_usize(x)]);
                    if g.n {
                        a = g.nz(g.m[S.carRacingLine &+ as_usize(x)]);
                        if g.n {
                            g.cmp(a, 236);
                            if g.c {
                                g.m[S.carRacingLine &+ as_usize(x)] =
                                    g.dec(g.m[S.carRacingLine &+ as_usize(x)]);
                                step = "mcar20";
                            } else {
                                g.cmp(a, 226);
                                step = (!g.c ? "mcar17" : "mcar20");
                            }
                        } else {
                            g.cmp(a, 20);
                            if !g.c {
                                g.m[S.carRacingLine &+ as_usize(x)] =
                                    g.inc(g.m[S.carRacingLine &+ as_usize(x)]);
                                step = "mcar20";
                            } else {
                                g.cmp(a, 30);
                                step = (!g.c ? "mcar20" : "mcar17");
                            }
                        }
                    }
                }
            }
            g.a = a;
        }
        if step == "mcar17" {
            let cs = g.nz(g.m[S.carSteering &+ as_usize(x)]);
            var a = g.nz(cs & 0xBF);
            g.c = false;
            if g.n {
                let flipped = g.nz(a ^ 0x7F);
                a = g.adc(flipped, g.m[S.carRacingLine &+ as_usize(x)]);
                if g.c {
                    g.m[S.carRacingLine &+ as_usize(x)] = a;
                }
            } else {
                a = g.adc(a, g.m[S.carRacingLine &+ as_usize(x)]);
                if !g.c {
                    g.m[S.carRacingLine &+ as_usize(x)] = a;
                }
            }
            g.a = a;
            step = "mcar20";
        }
        if step == "mcar20" {
            x = g.dec(x);
            if g.n {
                g.x = x;
                g.y = y;
                return;
            }
            g.cmp(x, g.m[S.currentPlayer]);
            if g.z {
                continue;
            }
            step = "mcar1";
        }
    }
}

/// Work out the angles of the track sections and of both verges'
/// segments ahead, the corner markers, the horizon line and the width of
/// the track at the horizon.
func GetTrackAndMarkers(_ g: GameState) throws {
    g.a = g.nz(0);
    g.m[S.horizonLine] = 0;
    try GetSectionAngles(g);
    g.a = g.nz(255);
    g.m[S.edgeDistanceHi] = g.a;
    g.a = g.nz(13);
    g.m[S.edgeSegmentNumber] = g.a;
    g.a = g.nz(0);
    try GetSegmentDetails(g);
    g.a = g.nz(6);
    try GetSegmentAngles(g);
    g.a = g.nz(g.m[S.segmentListPointer]);
    g.m[S.segmentListRight] = g.a;
    g.a = g.nz(0x80);
    try GetSegmentDetails(g);
    g.a = g.nz(46);
    try GetSegmentAngles(g);
    var a = g.nz(g.m[S.horizonListIndex]);
    g.cmp(a, 40);
    if g.c {
        g.c = true;
        a = g.sbc(a, 40);
        g.m[S.horizonListIndex] = a;
    }
    let y = g.nz(a);
    g.m[S.prevHorizonIndex] = y;
    var a_4 = g.nz(g.m[S.horizonLine]);
    g.cmp(a_4, 79);
    if g.c {
        a_4 = g.nz(78);
        g.m[S.horizonLine] = a_4;
    }
    g.m[S.yVergeRight &+ as_usize(y)] = a_4;
    if g.code(S.gtrm2 &+ 3) == 0x20 {
        g.a = a_4;
        g.y = y;
        let target = as_usize(g.code16(S.gtrm2 &+ 4));
        try call_at(g, target);
    } else {
        g.m[S.yVergeLeft &+ as_usize(y)] = a_4;
        g.y = y;
    }
    try gtrm2_plus6(g);
}

/// GetTrackAndMarkers from gtrm2+6 (also called by the extra tracks'
/// HookFlattenHills).
func gtrm2_plus6(_ g: GameState) throws {
    let y = as_usize(g.y);
    g.c = true;
    g.a = g.sbc(g.m[S.xVergeRightHi &+ y], g.m[S.xVergeLeftHi &+ y]);
    try g.jsr_site(S.gtrm2 &+ 13, Absolute8Bit);
    if g.code(S.gtrm2 &+ 16) != 0xEA {
        g.a = g.lsr(g.a);
    }
    g.m[S.horizonTrackWidth] = g.a;
}

/// Build the car of the driver in race position X if it is within 40
/// segments ahead, steering it as the track demands; otherwise hide it.
func BuildVisibleCar(_ g: GameState) throws {
    let a = g.nz(g.m[S.driversInOrder &+ as_usize(g.x)]);
    g.m[S.thisDriver] = a;
    g.m[S.objectNumber] = a;
    g.x = g.nz(a);
    g.y = g.nz(23);
    g.c = true;
    try CompareSegments(g);
    var hide = true;
    if !g.c {
        g.nz(g.a ^ g.m[S.directionFacing]);
        if !g.n {
            g.a = g.nz(g.m[S.T]);
            try Absolute8Bit(g);
            g.m[S.T] = g.a;
            g.cmp(g.a, 40);
            hide = g.c;
        }
    }
    if hide {
        try HideObject(g);
        return;
    }
    var a_3 = g.asl(g.a);
    g.c = false;
    let sum = g.adc(a_3, g.m[S.T]);
    a_3 = g.nz(sum ^ 0xFF);
    g.c = true;
    a_3 = g.adc(a_3, g.m[S.frontSegmentIndex]);
    if g.n {
        g.c = false;
        a_3 = g.adc(a_3, 120);
    }
    g.y = g.nz(a_3);
    let x = as_usize(g.x);
    let st = g.nz(g.m[S.carStatus &+ x]);
    g.a = g.nz(st & 0x10);
    if g.z {
        g.a = g.nz(g.m[S.carSpeedHi &+ x]);
        g.cmp(g.a, 50);
        if g.c {
            g.a = g.nz(g.m[S.segmentSteering &+ as_usize(g.y)]);
            g.m[S.carSteering &+ x] = g.a;
        }
    }
    try BuildCarObjects(g);
}

func car_axis(_ g: GameState, _ x: usize) throws {
    g.m[S.V] = g.nz(0);
    g.a = g.m[S.V];
    let a = g.nz(g.m[S.VV &+ x]);
    if g.n {
        g.c = false;
        let neg = g.nz(a ^ 0xFF);
        g.a = g.adc(neg, 1);
        try Multiply8x8(g);
        g.c = false;
        let neg2 = g.nz(g.a ^ 0xFF);
        g.a = g.adc(neg2, 1);
        if !g.c {
            g.m[S.V] = g.dec(g.m[S.V]);
        }
    } else {
        g.a = a;
        try Multiply8x8(g);
    }
}

/// Work out the 3D coordinates of driver X's car from its progress
/// along segment Y / 3 and its racing line, and its angles; for the car
/// just ahead of us, close up, build its four objects.
func BuildCarObjects(_ g: GameState) throws {
    var y = g.y;
    let a = g.nz(g.m[S.segmentVector &+ as_usize(y)]);
    g.m[S.vectorNumber] = a;
    g.m[S.T] = y;
    let yi = as_usize(g.nz(a));
    g.m[S.TT] = g.nz(g.m[S.carProgress &+ as_usize(g.x)]);
    g.m[S.UU] = g.nz(g.m[S.carRacingLine &+ as_usize(g.x)]);
    g.m[S.VV] = g.nz(g.m[S.xTrackSegmentI &+ yi]);
    g.m[S.VV &+ 1] = g.nz(g.m[S.yTrackSegmentI &+ yi]);
    g.m[S.VV &+ 2] = g.nz(g.m[S.zTrackSegmentI &+ yi]);
    var x = g.nz(0);
    g.m[S.U] = g.nz(g.m[S.TT]);
    y = g.nz(g.m[S.T]);
    while true {
        g.x = x;
        try car_axis(g, as_usize(x));
        g.c = false;
        g.m[S.xCoord2Lo &+ as_usize(x)] = g.adc(g.a, g.m[S.xSegmentCoordILo &+ as_usize(y)]);
        var a = g.nz(g.m[S.xSegmentCoordIHi &+ as_usize(y)]);
        let saved = g.php();
        g.cmp(x, 1);
        if g.z {
            a = g.nz(a & g.code(S.bcar3 &+ 16));
        }
        g.plp(saved);
        g.m[S.xCoord2Hi &+ as_usize(x)] = g.adc(a, g.m[S.V]);
        y = g.inc(y);
        x = g.inc(x);
        g.cmp(x, 3);
        if g.z {
            break;
        }
    }
    // Part 2: out across the track by the racing line, and up off it
    let vy = as_usize(g.nz(g.m[S.vectorNumber]));
    g.m[S.VV] = g.nz(g.m[S.xTrackSegmentO &+ vy]);
    g.m[S.VV &+ 2] = g.nz(g.m[S.zTrackSegmentO &+ vy]);
    var x_3 = g.nz(0);
    g.m[S.U] = g.nz(g.m[S.UU]);
    while true {
        g.x = x_3;
        try car_axis(g, as_usize(x_3));
        var a = g.asl(g.a);
        g.m[S.V] = g.rol(g.m[S.V]);
        a = g.asl(a);
        g.m[S.V] = g.rol(g.m[S.V]);
        g.c = false;
        g.m[S.xCoord2Lo &+ as_usize(x_3)] = g.adc(a, g.m[S.xCoord2Lo &+ as_usize(x_3)]);
        let hi = g.nz(g.m[S.xCoord2Hi &+ as_usize(x_3)]);
        g.m[S.xCoord2Hi &+ as_usize(x_3)] = g.adc(hi, g.m[S.V]);
        let x1 = g.inc(x_3);
        x_3 = g.inc(x1);
        g.cmp(x_3, 4);
        if g.z {
            break;
        }
    }
    g.c = false;
    let y2lo = g.nz(g.m[S.yCoord2Lo]);
    g.a = g.adc(y2lo, 144);
    g.m[S.yCoord2Lo] = g.a;
    if g.c {
        g.m[S.yCoord2Hi] = g.inc(g.m[S.yCoord2Hi]);
    }
    // Part 3: its angles, and its four objects if it is the car just ahead
    g.x = x_3;
    g.y = as_u8(vy);
    g.a = g.nz(4);
    try GetObjectAngles_minus2(g);
    let x_2 = g.nz(g.m[S.thisDriver]);
    g.x = x_2;
    let a_2 = g.nz(g.m[S.objectDistanceHi]);
    g.cmp(a_2, 3);
    if g.c {
        g.cmp(a_2, 5);
        if g.c {
            let st = g.nz(g.m[S.objectStatus &+ as_usize(x_2)]);
            if !g.n {
                g.m[S.objectStatus &+ as_usize(x_2)] = g.inc(g.m[S.objectStatus &+ as_usize(x_2)]);
                g.a = st;
                return;
            }
        }
        g.a = a_2;
        g.x = g.nz(g.m[S.thisDriver]);
        return;
    }
    g.a = g.nz(g.m[S.thisPosition]);
    g.cmp(g.a, g.m[S.positionAhead]);
    if g.z {
        g.nz(g.m[S.objectStatus &+ as_usize(x_2)]);
        if !g.n {
            g.m[S.objectStatus &+ as_usize(x_2)] = g.dec(g.m[S.objectStatus &+ as_usize(x_2)]);
        }
        g.y = g.nz(g.m[S.vectorNumber]);
        try GetSegmentVector(g);
        try HalveCoordinate(g);
        g.y = g.nz(0xFD);
        g.x = g.nz(0xFA);
        try AddVectors(g);
        try HalveCoordinate(g);
        g.x = g.nz(0xF4);
        try AddVectors(g);
        try HalveCoordinate(g);
        g.x = g.nz(0xFD);
        try AddVectors(g);
        for (number, kind, coord) in [(UInt8(20), UInt8(2), nil), (UInt8(21), UInt8(1), UInt8(0xF4)), (UInt8(22), UInt8(0), UInt8(0xFA))] {
            g.a = g.nz(number);
            g.m[S.objectNumber] = g.a;
            g.a = g.nz(kind);
            if let c = coord {
                g.x = g.nz(c);
                try GetObjectAngles(g);
            } else {
                try GetObjectAngles_minus2(g);
            }
        }
    }
    g.x = g.nz(g.m[S.thisDriver]);
}

/// Build the player's car: its 3D coordinates (copied to xPlayerCoord)
/// from its own segment, then its yaw angle from the segment ahead.
func BuildPlayerCar(_ g: GameState) throws {
    g.x = g.nz(g.m[S.currentPlayer]);
    g.m[S.thisDriver] = g.x;
    g.m[S.objectNumber] = g.x;
    g.y = g.nz(g.m[S.playerSegmentIndex]);
    try BuildCarObjects(g);
    var x = UInt8(2);
    while true {
        g.m[S.xPlayerCoordHi &+ as_usize(x)] = g.nz(g.m[S.xCoord2Lo &+ as_usize(x)]);
        g.m[S.xPlayerCoordTop &+ as_usize(x)] = g.nz(g.m[S.xCoord2Hi &+ as_usize(x)]);
        x = g.dec(x);
        if g.n {
            break;
        }
    }
    g.c = false;
    let pseg = g.nz(g.m[S.playerSegmentIndex]);
    var a = g.adc(pseg, 3);
    g.cmp(a, 120);
    if g.c {
        a = g.nz(0);
    }
    g.y = g.nz(a);
    g.x = g.nz(g.m[S.thisDriver]);
    try BuildCarObjects(g);
    g.m[S.playerYawAngleLo] = g.nz(g.m[S.objYawAngleLo &+ as_usize(g.x)]);
    let yaw_hi = g.nz(g.m[S.objYawAngleHi &+ as_usize(g.x)]);
    g.a = g.nz(yaw_hi ^ g.m[S.directionFacing]);
    g.m[S.playerYawAngleHi] = g.a;
}

/// If there has been contact with another car (processContact), push
/// that car off the track if it was hard enough during a race, speed it up
/// if it was behind us, and squeal the tyres with a yaw push in the
/// direction of the contact.
func ProcessContact(_ g: GameState) throws {
    g.a = g.nz(g.m[S.processContact]);
    if g.z {
        return;
    }
    g.a = g.nz(0);
    g.m[S.processContact] = g.a;
    g.c = true;
    g.m[S.V] = g.ror(g.m[S.V]);
    g.c = true;
    g.a = g.sbc(37, g.m[S.objectDistanceLo]);
    if !g.c {
        g.a = g.nz(5);
    }
    g.a = g.asl(g.a);
    g.m[S.U] = g.a;
    g.x = g.nz(g.m[S.collisionDriver]);
    g.y = g.nz(g.m[S.currentPlayer]);
    g.cmp(g.a, 40);
    if g.c {
        g.a = g.nz(g.m[S.raceStarted]);
        if g.n {
            try g.jsr(PushCarOffTrack);
        }
    }
    g.c = true;
    g.a = g.sbc(g.m[S.objYawAngleHi &+ as_usize(g.x)], g.m[S.playerYawAngleHi]);
    let s1 = g.asl(g.a);
    g.a = g.asl(s1);
    let saved = g.php();
    g.a = g.nz(g.m[S.carSpeedHi &+ as_usize(g.y)]);
    g.cmp(g.x, 20);
    if !g.c {
        g.cmp(g.a, g.m[S.carSpeedHi &+ as_usize(g.x)]);
        var speed_up = g.c;
        if !speed_up {
            g.a = g.nz(g.m[S.carSpeedHi &+ as_usize(g.x)]);
            speed_up = g.z;
        }
        if speed_up {
            g.a = g.adc(g.a, 11);
            g.m[S.carSpeedHi &+ as_usize(g.x)] = g.a;
        }
    }
    try g.jsr(Multiply8x8);
    g.cmp(g.a, 16);
    if g.c {
        g.a = g.nz(16);
    }
    g.plp(saved);
    try g.jsr(Absolute16Bit);
    try SquealTyres(g);
}

/// Move the cars round the track, build the visible ones and draw them
/// (or, in qualifying with no cars, pause for the same time).
func MoveAndDrawCars(_ g: GameState) throws {
    g.a = g.nz(g.m[S.qualifyingTime]);
    if g.n {
        try Delay(g);
        return;
    }
    g.x = g.nz(g.m[S.positionBehind]);
    g.y = g.nz(g.m[S.driversInOrder &+ as_usize(g.x)]);
    g.a = g.nz(g.m[S.objectStatus &+ as_usize(g.y)] & 0b0111_1111);
    g.m[S.objectStatus &+ as_usize(g.y)] = g.a;
    try g.jsr(MoveCars);
    if solid_cars() { try g.solid.settle(g) }
    try g.jsr(ProcessOvertaking);
    try g.jsr(HideAllCars);
    try g.jsr(SetPlayerPositions);
    g.x = g.nz(g.m[S.currentPosition]);
    g.y = g.nz(5);
    while true {
        g.bit(g.a, g.m[S.directionFacing]);
        if g.n {
            try g.jsr(GetPositionBehind);
        } else {
            try g.jsr(GetPositionAhead);
        }
        g.m[S.thisDriverNumber] = g.y;
        g.m[S.thisPosition] = g.x;
        try g.jsr(BuildVisibleCar);
        g.x = g.nz(g.m[S.thisPosition]);
        g.y = g.nz(g.m[S.thisDriverNumber]);
        g.y = g.dec(g.y);
        if g.n {
            break;
        }
    }
    try g.jsr(DrawCars);
    g.x = g.nz(g.m[S.positionBehind]);
    try g.jsr(BuildVisibleCar);
}

/// Turn the player round to face the other way, and rebuild X segments
/// of the track segment buffer in the new direction.
func TurnPlayerAround(_ g: GameState) throws {
    g.a = g.nz(g.m[S.directionFacing] ^ 0b1000_0000);
    g.m[S.directionFacing] = g.a;
    try g.jsr_site(S.TurnPlayerAround &+ 6, UpdateCurveVector);
    g.m[S.segmentCounter] = g.x;
    while true {
        try g.jsr(GetTrackSegment);
        g.m[S.segmentCounter] = g.dec(g.m[S.segmentCounter]);
        if g.z {
            break;
        }
    }
}

/// Turn the player round (the car has spun to face the other way).
func ChangeDirection(_ g: GameState) throws {
    g.a = g.nz(6);
    g.m[S.sectionListValid] = g.a;
    g.x = g.nz(64);
    g.m[S.debugSpinning] = g.x;
    try g.jsr(TurnPlayerAround);
    g.a = g.nz(0);
    g.m[S.debugSpinning] = g.a;
}

/// Move the player forward a segment, and add a segment to the front
/// of the track segment buffer (falls into GetTrackSegment).
func MovePlayerForward(_ g: GameState) throws {
    g.c = false;
    try g.jsr(MovePlayer);
    try GetTrackSegment(g);
}

/// Move the player back a segment, rebuilding the track segment buffer
/// by turning round twice.
func MovePlayerBack(_ g: GameState) throws {
    g.c = true;
    try g.jsr(MovePlayer);
    g.x = g.nz(40);
    g.m[S.resetSectionList] = g.x;
    try g.jsr(TurnPlayerAround);
    g.x = g.nz(39);
    try g.jsr(TurnPlayerAround);
    g.a = g.nz(0);
    g.m[S.resetSectionList] = g.a;
}

/// Turn the player round if the car is now facing the other way along
/// the track, or else move forward or back a segment if needed.
func MovePlayerSegment(_ g: GameState) throws {
    g.c = true;
    g.a = g.sbc(g.m[S.playerHeading], g.m[S.spinYawAngleTop]);
    if g.n {
        g.a = g.nz(g.a ^ 0xFF);
    }
    g.a = g.asl(g.a);
    g.cmp(g.a, 128);
    g.a = g.nz(g.a ^ g.m[S.directionFacing]);
    if g.n {
        if g.c {
            g.a = g.nz(g.a ^ 0b0111_1111);
        }
        g.cmp(g.a, 252);
        if !g.c {
            try g.jsr(ChangeDirection);
            return;
        }
    }
    g.a = g.nz(g.m[S.edgeSegmentNumber]);
    g.cmp(g.a, 12);
    if g.z || !g.c {
        if !g.z {
            try g.jsr_site(S.mpla4 &- 3, MovePlayerForward);
        }
        g.bit(g.a, g.m[S.playerPastSegment]);
        if g.n {
            try g.jsr(MovePlayerForward);
        }
        return;
    }
    g.cmp(g.a, g.code(S.mpla5 &+ 1));
    if !g.c {
        return;
    }
    if !g.z {
        try g.jsr(MovePlayerBack);
    }
    try g.jsr_site(S.mpla6, MovePlayerBack);
}

/// Place the cars on the starting grid, in the order of driversInOrder
/// with gaps of A segments, and build the track segment buffer for the
/// player's position.
func PlaceCarsOnTrack(_ g: GameState) throws {
    g.m[S.V] = g.a;
    g.c = true;
    g.m[S.updateLapTimes] = g.ror(g.m[S.updateLapTimes]);
    while true {
        g.x = g.nz(19);
        while true {
            try g.jsr(MoveObjectForward);
            g.x = g.dec(g.x);
            if g.n {
                break;
            }
        }
        g.a = g.nz(g.m[S.objectSegmentLo] | g.m[S.objectSegmentHi]);
        if g.z {
            break;
        }
    }
    g.a = g.nz(0xFF);
    g.m[S.G] = g.a;
    while true {
        g.m[S.G] = g.inc(g.m[S.G]);
        g.x = g.nz(g.m[S.G]);
        g.cmp(g.x, 20);
        if !g.c {
            while true {
                g.a = g.nz(g.m[S.V]);
                g.m[S.W] = g.a;
                while true {
                    g.a = g.nz(g.x);
                    let saved_x = g.a;
                    g.a = g.nz(g.m[S.driversInOrder &+ as_usize(g.x)]);
                    g.x = g.nz(g.a);
                    try g.jsr(MoveObjectBack);
                    g.a = g.nz(saved_x);
                    g.x = g.nz(g.a);
                    g.m[S.W] = g.dec(g.m[S.W]);
                    if g.n {
                        break;
                    }
                }
                g.x = g.inc(g.x);
                g.cmp(g.x, 20);
                if g.c {
                    break;
                }
            }
            continue;
        }
        break;
    }
    while true {
        g.x = g.nz(23);
        try g.jsr(MoveObjectForward);
        g.y = g.nz(23);
        g.x = g.nz(g.m[S.currentPlayer]);
        g.c = true;
        try g.jsr(CompareSegments);
        if g.c {
            continue;
        }
        g.cmp(g.a, 32);
        if g.z {
            break;
        }
    }
    g.x = g.nz(23);
    g.a = g.nz(49);
    g.m[S.V] = g.a;
    g.m[S.segmentCounter] = g.a;
    while true {
        try g.jsr(MoveObjectBack);
        g.m[S.V] = g.dec(g.m[S.V]);
        if g.z {
            break;
        }
    }
    while true {
        g.m[S.segmentCounter] = g.inc(g.m[S.segmentCounter]);
        try g.jsr(MoveObjectBack);
        if g.c {
            break;
        }
    }
    g.a = g.nz(80);
    g.y = g.nz(19);
    while true {
        g.x = g.nz(g.m[S.driversInOrder &+ as_usize(g.y)]);
        g.a = g.nz(g.a ^ 0xFF);
        g.m[S.carRacingLine &+ as_usize(g.x)] = g.a;
        g.y = g.dec(g.y);
        if g.n {
            break;
        }
    }
    g.a = g.nz(0);
    g.m[S.frontSegmentIndex] = g.a;
    while true {
        try g.jsr(GetTrackSegment);
        g.m[S.segmentCounter] = g.dec(g.m[S.segmentCounter]);
        if g.z {
            break;
        }
    }
    g.m[S.updateLapTimes] = g.lsr(g.m[S.updateLapTimes]);
}

