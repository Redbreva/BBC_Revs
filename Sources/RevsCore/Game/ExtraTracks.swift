import Foundation



let Y_STORE: usize = 0x1B;
let X_STORE: usize = 0x45;

func track_width(_ track: Track) -> u8 {
    switch track {
        case Track.BrandsHatch: 136
        case Track.DoningtonPark: 134
        case Track.OultonPark: 128
        case Track.Snetterton: 132
        case Track.Nurburgring: 154
        case Track.Silverstone: fatalError("Silverstone has no extra track width")
    }
}

func syms(_ g: GameState) -> TrackSyms {
    track_syms(g.track)
}

/// Look up a track routine by its 6502 address in the loaded track.
func routine_at(_ track: Track, _ addr: usize) -> Routine? {
    if track == Track.Silverstone {
        return nil;
    }
    let t = track_syms(track);
    if addr == t.Multiply8x8Signed {
        return Multiply8x8Signed
    } else if addr == t.CalcSegmentVector {
        return CalcSegmentVector
    } else if addr == t.UpdateDataPointers {
        return UpdateDataPointers
    } else if addr == t.MoveToNextVector {
        return MoveToNextVector
    } else if addr == t.SetSegmentVector {
        return SetSegmentVector
    } else if addr == t.HookSectionFrom {
        return HookSectionFrom
    } else if addr == t.HookFirstSegment {
        return HookFirstSegment
    } else if addr == t.HookDataPointers {
        return HookDataPointers
    } else if addr == t.HookSegmentVector {
        return HookSegmentVector
    } else if addr == t.HookMoveBack {
        return HookMoveBack
    } else if addr == t.HookForward && track == Track.DoningtonPark {
        return HookForward
    } else if addr == t.HookFlipAbsolute {
        return HookFlipAbsolute
    } else if addr == t.Hook80Percent {
        return track == Track.DoningtonPark ? Hook80Percent_donington : Hook80Percent
    } else if addr == t.HookSlopeJump {
        return HookSlopeJump
    } else if addr == t.HookBackground
        && (track == Track.DoningtonPark || track == Track.Snetterton)
    {
        return HookBackground
    } else if addr == t.HookFixHorizon {
        return switch track {
            case Track.Nurburgring: HookFixHorizon_nurburgring
            case Track.DoningtonPark: HookFixHorizon_donington
            default: HookFixHorizon
        }
    } else if addr == t.HookFlattenHills {
        return switch track {
            case Track.Snetterton: HookFlattenHills_snetterton
            case Track.Nurburgring: HookFlattenHills_nurburgring
            default: HookFlattenHills
        }
    } else if addr == t.HookJoystick {
        return switch track {
            case Track.BrandsHatch: HookJoystick_brands
            case Track.OultonPark: HookJoystick_oulton
            case Track.DoningtonPark: HookJoystick_donington
            case Track.Snetterton: HookJoystick_snetterton
            case Track.Nurburgring: HookJoystick_nurburgring
            case Track.Silverstone: fatalError()
        }
    } else {
        return nil
    }
}

/// Call the track routine at `addr` (via `g.jsr`).
func call_at(_ g: GameState, _ addr: usize) throws {
    guard let f = routine_at(g.track, addr) else { fatalError("no converted track routine at &\(addr) in \(g.track)") }
    try g.jsr(f);
}

/// Run the loaded track's code that the main game jumps to at `addr`, and
/// return an optional continuation label (e.g. `"gseg13"` for `HookFieldOfView`).
func jump_to(_ g: GameState, _ addr: usize) throws -> String? {
    let t = syms(g);
    if addr == t.HookUpdateHorizon {
        try HookUpdateHorizon(g);
        return nil
    } else if addr == t.HookFieldOfView {
        return try HookFieldOfView(g)
    } else if addr == t.ModifyGameCode {
        try ModifyGameCode(g);
        return nil
    } else {
        fatalError("no converted track jump target at &\(addr) in \(g.track)");
    }
}

// -- Dynamic track generation --------------------------------------------------

/// A = A * U / 256, keeping the sign of A (PHP : JMP MultiplyHeight+11).
func Multiply8x8Signed(_ g: GameState) throws {
    let saved = g.php();
    try g.jsr(Absolute8Bit);
    try g.jsr(Multiply8x8);
    g.plp(saved);
    try g.jsr(Absolute8Bit);
}

/// Store the segment vector for the current segment, from the track's
/// direction in yawAngle(Hi Lo) and its slope in segmentSlope: the inner
/// vector along the track and the outer vector across it.
func CalcSegmentVector(_ g: GameState) throws {
    let t = syms(g);
    let ylo = g.nz(g.m[t.yawAngleLo]);
    g.asl(ylo);
    let yhi = g.nz(g.m[t.yawAngleHi]);
    var a = g.rol(yhi);
    let pushed = a;
    a = g.rol(a);
    a = g.rol(a);
    a = g.rol(a);
    a = g.nz(a & 7);
    g.m[S.U] = a;
    g.lsr(a);
    let p_nz = g.nz(pushed);
    a = g.nz(p_nz & 0x3F);
    if g.c {
        let flipped = g.nz(a ^ 0x3F);
        a = g.adc(flipped, 0);
    }
    let x = as_usize(g.nz(a));
    g.y = g.nz(g.m[t.xTrackCurve &+ x]);
    g.x = g.nz(g.m[t.zTrackCurve &+ x]);
    g.c = false;
    let u = g.nz(g.m[S.U]);
    let sum = g.adc(u, 1);
    g.nz(sum & 2);
    if !g.z {
        g.m[S.V] = g.x;
        g.m[S.W] = g.y;
    } else {
        g.m[S.V] = g.y;
        g.m[S.W] = g.x;
    }
    a = g.nz(g.m[S.U]);
    g.cmp(a, 4);
    if g.c {
        g.nz(0);
        g.m[S.V] = g.sbc(0, g.m[S.V]);
    }
    a = g.nz(g.m[S.U]);
    g.cmp(a, 6);
    if !g.c {
        g.cmp(a, 2);
        if g.c {
            g.nz(0);
            g.m[S.W] = g.sbc(0, g.m[S.W]);
        }
    }
    let y = g.nz(g.m[S.thisVectorNumber]);
    g.y = y;
    let yi = as_usize(y);
    let w = g.nz(track_width(g.track));
    g.m[S.U] = w;
    let v = g.nz(g.m[S.V]);
    g.a = v;
    g.m[S.xTrackSegmentI &+ yi] = v;
    try g.jsr(Multiply8x8Signed);
    g.m[S.zTrackSegmentO &+ yi] = g.a;
    let wv = g.nz(g.m[S.W]);
    g.a = wv;
    g.m[S.zTrackSegmentI &+ yi] = wv;
    try g.jsr(Multiply8x8Signed);
    g.c = false;
    let inv = g.nz(g.a ^ 0xFF);
    g.m[S.xTrackSegmentO &+ yi] = g.adc(inv, 1);
    g.a = g.nz(g.m[t.segmentSlope]);
    g.m[S.yTrackSegmentI &+ yi] = g.a;
}

/// Move subSection and subSectionSegment on to the next segment along
/// the track in the direction we face.
func UpdateDataPointers(_ g: GameState) throws {
    let t = syms(g);
    var y = g.nz(g.m[t.subSection]);
    var a = g.nz(g.m[t.subSectionSegment]);
    g.c = true;
    g.bit(a, g.m[S.directionFacing]);
    if !g.n {
        a = g.adc(a, 0);
        g.cmp(a, g.m[(t.trackSubSize &+ as_usize(y)) & 0xFFFF]);
        if g.c {
            a = g.nz(0);
            y = g.inc(y);
            g.cmp(y, g.m[t.trackSubCount]);
            if g.c {
                y = g.nz(0);
            }
        }
    } else {
        a = g.sbc(a, 1);
        if !g.c {
            let ynz = g.nz(y);
            y = g.nz(ynz & 0x7F);
            g.cmp(y, 1);
            if !g.c {
                y = g.nz(g.m[t.trackSubCount]);
            }
            y = g.dec(y);
            a = g.nz(g.m[t.trackSubSize &+ as_usize(y)]);
            g.c = true;
            a = g.sbc(a, 1);
        }
    }
    g.m[t.subSectionSegment] = a;
    g.m[t.subSection] = y;
    g.a = a;
    g.y = y;
}

/// Move on to the next segment vector, and the data pointers with it.
func MoveToNextVector(_ g: GameState) throws {
    try g.jsr(UpdateVectorNumber);
    try UpdateDataPointers(g);
}

/// Turn and tilt the track by this sub-section's deltas (unless it is
/// straight), and store the segment vector. X is preserved.
func SetSegmentVector(_ g: GameState) throws {
    let t = syms(g);
    g.m[X_STORE] = g.x;
    let y = g.nz(g.m[t.subSection]);
    g.y = y;
    if !g.n {
        let yi = as_usize(y);
        g.m[S.T] = g.nz(g.m[t.trackYawDeltaLo &+ yi]);
        g.a = g.nz(g.m[t.trackYawDeltaHi &+ yi]);
        g.bit(g.a, g.m[S.directionFacing]);
        try g.jsr(Absolute16Bit);
        g.m[S.U] = g.a;
        g.c = false;
        let tval = g.nz(g.m[S.T]);
        g.a = g.adc(tval, g.m[t.yawAngleLo]);
        g.m[t.yawAngleLo] = g.a;
        let uval = g.nz(g.m[S.U]);
        g.a = g.adc(uval, g.m[t.yawAngleHi]);
        g.m[t.yawAngleHi] = g.a;
        g.a = g.nz(g.m[t.trackSlopeDelta &+ yi]);
        g.bit(g.a, g.m[S.directionFacing]);
        try g.jsr(Absolute8Bit);
        g.c = false;
        g.a = g.adc(g.a, g.m[t.segmentSlope]);
        g.m[t.segmentSlope] = g.a;
    }
    try g.jsr(CalcSegmentVector);
    g.x = g.nz(g.m[X_STORE]);
}

// -- Hooks ---------------------------------------------------------------------

func HookSectionFrom(_ g: GameState) throws {
    let t = syms(g);
    g.m[Y_STORE] = g.y;
    let from = g.nz(g.m[S.trackSectionFrom &+ as_usize(g.y)]);
    g.m[S.thisVectorNumber] = from;
    g.a = from;
    let ynz = g.nz(g.y);
    let s1 = g.lsr(ynz);
    let s2 = g.lsr(s1);
    let s3 = g.lsr(s2);
    let y = g.nz(s3);
    g.y = y;
    let yi = as_usize(y);
    let alo = g.nz(g.m[t.trackYawAngleLo &+ yi]);
    g.m[t.yawAngleLo] = alo;
    let ahi = g.nz(g.m[t.trackYawAngleHi &+ yi]);
    g.m[t.yawAngleHi] = ahi;
    let slp = g.nz(g.m[t.trackSlope &+ yi]);
    g.m[t.segmentSlope] = slp;
    g.a = slp;
    let cfg = g.nz(g.m[t.trackSubConfig &+ yi]);
    let a = g.lsr(cfg);
    g.m[t.subSection] = g.ror(a);
    let lim_in = g.nz(14);
    g.a = g.ror(lim_in);
    g.cv.section_angles_limit = g.a;
    let z = g.nz(0);
    g.m[t.subSectionSegment] = z;
    g.a = z;
    g.bit(g.a, g.m[S.directionFacing]);
    if !g.n {
        try g.jsr(SetSegmentVector);
    }
    g.y = g.nz(g.m[Y_STORE]);
    g.a = g.nz(g.m[S.thisVectorNumber]);
}

func HookFirstSegment(_ g: GameState) throws {
    try g.jsr(MoveToNextVector);
    try CalcSegmentVector(g);
}

func HookDataPointers(_ g: GameState) throws {
    g.a = g.nz(g.m[S.thisSectionFlags] & 0x40);
    if !g.z {
        try g.jsr(UpdateDataPointers);
    }
    g.a = g.nz(g.m[S.frontSegmentIndex]);
    g.c = false;
    g.a = g.adc(g.a, 3);
}

func HookSegmentVector(_ g: GameState) throws {
    g.a = g.nz(g.m[S.thisSectionFlags] & 0x40);
    if !g.z {
        try g.jsr(UpdateVectorNumber);
        try g.jsr(SetSegmentVector);
    }
}

func HookMoveBack(_ g: GameState) throws {
    g.bit(g.a, g.m[S.playerPastSegment]);
    if g.n {
        return;
    }
    try MovePlayerBack(g);
}

func HookForward(_ g: GameState) throws {
    g.cmp(g.a, 11);
    if !g.c {
        try g.jsr(MovePlayerForward);
    }
    try MovePlayerForward(g);
}

func HookFlipAbsolute(_ g: GameState) throws {
    g.a = g.nz(g.a ^ g.m[S.directionFacing]);
    try g.jsr(Absolute8Bit);
}

func Hook80Percent(_ g: GameState) throws {
    g.m[S.U] = g.a;
    g.a = g.nz(205);
    try Multiply8x8(g);
}

func Hook80Percent_donington(_ g: GameState) throws {
    try g.jsr(Absolute8Bit);
    g.m[S.U] = g.a;
    g.a = g.nz(205);
    try Multiply8x8(g);
}

func HookSlopeJump(_ g: GameState) throws {
    if g.z {
        g.a = g.nz(g.m[S.playerSpeedHi]);
        try g.jsr(MultiplyHeight);
        if g.n {
            g.m[S.W] = g.dec(g.m[S.W]);
        }
    }
    g.a = g.asl(g.a);
    g.m[S.W] = g.rol(g.m[S.W]);
}

func HookBackground(_ g: GameState) throws {
    let y = as_usize(g.y);
    g.a = g.nz(g.m[S.backgroundColour &+ 1 &+ y]);
    g.cmp(g.a, 0b1000_1011);
    if g.z {
        g.a = g.lsr(g.a);
        return;
    }
    g.a = g.nz(g.m[S.backgroundColour &+ y]);
}

// -- The horizon ---------------------------------------------------------------

func fix_horizon_loop(_ g: GameState, _ zero_verge_data: Bool) throws {
    var y = g.y;
    while true {
        let yi = as_usize(y);
        g.c = true;
        g.sbc(g.m[S.xVergeRightLo &+ yi], g.m[S.xVergeLeftLo &+ yi]);
        g.sbc(g.m[S.xVergeRightHi &+ yi], g.m[S.xVergeLeftHi &+ yi]);
        if g.n {
            g.m[S.xVergeLeftLo &+ yi] = g.nz(g.m[S.xVergeRightLo &+ yi]);
            g.m[S.xVergeLeftHi &+ yi] = g.nz(g.m[S.xVergeRightHi &+ yi]);
        }
        let yr = g.nz(g.m[S.yVergeRight &+ yi]);
        g.m[S.yVergeLeft &+ yi] = yr;
        g.a = yr;
        if zero_verge_data {
            g.cmp(y, 6);
            if !g.c {
                let z = g.nz(0);
                g.m[S.vergeDataLeft &+ yi] = z;
                g.m[S.vergeDataRight &+ yi] = z;
                g.a = z;
            }
        }
        y = g.inc(y);
        g.cmp(y, 9);
        if g.c {
            break;
        }
    }
    g.y = g.nz(g.m[S.horizonListIndex]);
}

func HookFixHorizon(_ g: GameState) throws {
    g.cv.object_horizon_line = g.a;
    g.m[S.yVergeLeft &+ as_usize(g.y)] = g.a;
    try fix_horizon_loop(g, false);
}

func HookFixHorizon_nurburgring(_ g: GameState) throws {
    g.cv.object_horizon_line = g.a;
    g.m[S.yVergeLeft &+ as_usize(g.y)] = g.a;
    try fix_horizon_loop(g, true);
}

func HookFixHorizon_donington(_ g: GameState) throws {
    g.cv.object_horizon_line = g.a;
    g.m[S.yVergeLeft &+ as_usize(g.y)] = g.a;
}

func HookUpdateHorizon(_ g: GameState) throws {
    let pushed = g.a;
    let sc = g.nz(g.m[S.segmentCounter]);
    g.cmp(sc, 12);
    g.a = g.nz(pushed);
    if !g.c {
        g.m[S.horizonLine] = g.a;
        g.m[S.horizonListIndex] = g.y;
    }
}

func HookFieldOfView(_ g: GameState) throws -> String? {
    if !g.c {
        return "gseg13";
    }
    g.a = g.nz(g.m[S.segmentCounter]);
    g.cmp(g.a, 10);
    return !g.c ? "gseg13" : nil
}

func flatten_hills(_ g: GameState) throws {
    let yn = g.nz(g.y);
    g.a = g.nz(yn & 0x20);
    g.m[S.blockOffset] = g.a;
    let a0 = g.nz(0);
    var y = g.y;
    g.m[S.topTrackLine] = a0;
    while true {
        y = g.dec(y);
        let a = g.nz(g.m[S.yVergeRight &+ as_usize(y)]);
        g.cmp(a, g.m[S.horizonLine]);
        if g.c {
            g.a = a;
            break;
        }
        g.cmp(a, g.m[S.topTrackLine]);
        if g.c {
            g.m[S.topTrackLine] = a;
            continue;
        }
        let ttl = g.nz(g.m[S.topTrackLine]);
        let a_3 = g.adc(ttl, 0);
        g.m[S.yVergeRight &+ as_usize(y)] = a_3;
        let bo = g.nz(g.m[S.blockOffset]);
        if bo != 0 {
            continue;
        }
        let a_2 = g.nz(g.m[S.topTrackLine]);
        g.cv.object_horizon_line = a_2;
        g.y = g.inc(y);
        g.a = a_2;
        try g.jsr(gtrm2_plus6);
        y = g.dec(g.y);
        g.c = true;
        g.m[S.blockOffset] = g.ror(g.m[S.blockOffset]);
    }
    let end = g.nz(g.m[S.vergeBufferEnd]);
    y = g.dec(end);
    g.m[S.U] = y;
    g.y = y;
}

func HookFlattenHills(_ g: GameState) throws {
    try flatten_hills(g);
    try CheckVergeOnScreen(g);
}

func hill4(_ g: GameState) throws -> Bool {
    g.a = g.nz(g.m[S.playerHeading]);
    try g.jsr(Absolute8Bit);
    g.cmp(g.a, 25);
    if g.c {
        return false;
    }
    g.a = g.nz(g.m[S.playerPitchAngle]);
    return g.n
}

func HookFlattenHills_snetterton(_ g: GameState) throws {
    try flatten_hills(g);
    if try hill4(g) {
        g.m[S.V] = g.lsr(g.m[S.V]);
        return;
    }
    try CheckVergeOnScreen(g);
}

func HookFlattenHills_nurburgring(_ g: GameState) throws {
    try flatten_hills(g);
    if try hill4(g) {
        g.a = g.nz(g.m[S.objTrackSection &+ 23]);
        g.cmp(g.a, 48);
        if !g.c {
            g.m[S.V] = g.lsr(g.m[S.V]);
            return;
        }
    }
    try CheckVergeOnScreen(g);
}

// -- The joystick --------------------------------------------------------------

func scaled_steering(_ g: GameState) throws {
    g.a = g.nz(g.y);
    try g.jsr(Multiply8x8);
    g.m[S.U] = g.a;
    try g.jsr(Multiply8x8);
    g.m[S.T] = g.asl(g.m[S.T]);
    g.a = g.rol(g.a);
}

func section(_ g: GameState) throws -> u8 {
    g.y = g.nz(g.m[S.currentPlayer]);
    g.a = g.nz(g.m[S.objTrackSection &+ as_usize(g.y)]);
    return g.a
}

func HookJoystick_brands(_ g: GameState) throws {
    let a = try section(g);
    g.y = g.nz(181);
    g.cmp(a, 32);
    if g.z {
        g.y = g.nz(240);
    }
    try scaled_steering(g);
}

func HookJoystick_oulton(_ g: GameState) throws {
    let a = try section(g);
    g.y = g.nz(181);
    g.cmp(a, 72);
    if g.z {
        g.y = g.nz(248);
    }
    g.cmp(a, 184);
    if !g.z {
        g.cmp(a, 176);
    }
    if g.z {
        g.y = g.nz(190);
    }
    try scaled_steering(g);
}

func no_drift_from_segment_2(_ g: GameState) throws {
    g.a = g.nz(g.m[S.objSectionSegmt &+ as_usize(g.y)]);
    g.cmp(g.a, 2);
    if g.c {
        g.m[S.playerDrift] = g.lsr(g.m[S.playerDrift]);
    }
}

func HookJoystick_donington(_ g: GameState) throws {
    var a = try section(g);
    g.cmp(a, 16);
    if g.z {
        try no_drift_from_segment_2(g);
        g.y = g.nz(215);
        try scaled_steering(g);
        return;
    }
    let pushed = a;
    let cancel: Bool
    var limit: u8? = nil;
    g.cmp(a, 88);
    if g.z {
        limit = g.nz(39);
    } else {
        g.cmp(a, 168);
        if g.z {
            limit = g.nz(33);
        }
    }
    if let lim = limit {
        g.cmp(lim, g.m[S.objSectionSegmt &+ as_usize(g.y)]);
        cancel = !g.c;
    } else {
        g.cmp(a, 96);
        if g.z {
            cancel = true;
        } else {
            g.cmp(a, 176);
            cancel = g.z;
        }
    }
    if cancel {
        g.m[S.playerDrift] = g.lsr(g.m[S.playerDrift]);
    }
    a = g.nz(pushed);
    g.a = a;
    g.y = g.nz(181);
    g.cmp(a, 24);
    if g.z {
        g.y = g.nz(205);
    }
    g.cmp(a, 48);
    if !g.z {
        g.cmp(a, 40);
    }
    if g.z {
        g.y = g.nz(188);
    }
    try scaled_steering(g);
}

func HookJoystick_snetterton(_ g: GameState) throws {
    let a = try section(g);
    g.cmp(a, 40);
    if g.z {
        try no_drift_from_segment_2(g);
        g.y = g.nz(220);
        try scaled_steering(g);
        return;
    }
    g.y = g.nz(181);
    g.cmp(a, 160);
    if !g.z {
        g.cmp(a, 168);
        if !g.z {
            try scaled_steering(g);
            return;
        }
        g.m[S.playerDrift] = g.lsr(g.m[S.playerDrift]);
    }
    g.y = g.nz(195);
    try scaled_steering(g);
}

func HookJoystick_nurburgring(_ g: GameState) throws {
    let flags = g.php();
    let axis = g.a;
    let a = try section(g);
    g.y = g.nz(181);
    for (sec, scale) in [(UInt8(88), UInt8(212)), (UInt8(64), UInt8(205)), (UInt8(208), UInt8(202))] {
        g.cmp(a, sec);
        if g.z {
            g.y = g.nz(scale);
        }
    }
    g.a = g.nz(g.y);
    g.m[S.U] = g.a;
    g.a = g.nz(axis);
    try g.jsr(Multiply8x8);
    g.plp(flags);
    if g.z {
        try Multiply8x8(g);
        return;
    }
    g.m[S.U] = g.a;
    try g.jsr(Multiply8x8);
    g.m[S.T] = g.asl(g.m[S.T]);
    g.a = g.rol(g.a);
}

// -- Modifying the game code ---------------------------------------------------

enum PokeVal {
    case Byte(u8)
    case LoSlopeJump
    case HiSlopeJump
    case LoForward
    case HiForward
}

func ModifyGameCode(_ g: GameState) throws {
    let t = syms(g);
    let table_entries: i16 = switch g.track {
        case Track.DoningtonPark, Track.Snetterton: 20
        case Track.BrandsHatch, Track.OultonPark, Track.Nurburgring: 19
        case Track.Silverstone: 0
    }
    if g.track == .Silverstone { return }
    var x = as_u8((table_entries &- 1));
    while true {
        let xi = as_usize(x);
        g.m[S.U] = g.nz(g.m[t.modifyAddressHi &+ xi]);
        g.m[S.T] = g.nz(g.m[t.modifyAddressLo &+ xi]);
        let addr = (as_usize(g.m[S.T])) | ((as_usize(g.m[S.U])) << 8);
        g.y = g.nz(0);
        g.a = g.nz(g.m[t.newContentLo &+ xi]);
        g.patch(addr, g.a);
        g.y = g.inc(g.y);
        g.a = g.nz(g.m[t.newContentHi &+ xi]);
        g.patch(addr &+ 1, g.a);
        x = g.dec(x);
        if g.n {
            break;
        }
    }
    g.x = x;

    let pokes: [(PokeVal, [usize])] = switch g.track {
        case Track.BrandsHatch, Track.OultonPark: [
            (PokeVal.Byte(0x4C), [0x261A, 0x248B]),
            (PokeVal.Byte(0x20), [0x1248, 0x12FB, 0x2538, 0x45CB]),
            (PokeVal.Byte(0xEA), [0x2545]),
            (PokeVal.Byte(22), [0x4F55, 0x4F59]),
            (PokeVal.Byte(13), [0x24EA]),
            (PokeVal.Byte(0xA2), [0x1FE9]),
            (PokeVal.Byte(4), [0x3574]),
            (PokeVal.Byte(11), [0x35F4]),
            (PokeVal.LoSlopeJump, [0x45CC]),
            (PokeVal.HiSlopeJump, [0x45CD]),
            (PokeVal.Byte(75), [0x2772]),
        ]
        case Track.Nurburgring: [
            (PokeVal.Byte(0x4C), [0x261A, 0x248B]),
            (PokeVal.Byte(0x20), [0x1248, 0x12FB, 0x2538, 0x45CB]),
            (PokeVal.Byte(0xEA), [0x2545]),
            (PokeVal.Byte(22), [0x4F55, 0x4F59]),
            (PokeVal.Byte(13), [0x24EA]),
            (PokeVal.Byte(0xA2), [0x1FE9]),
            (PokeVal.Byte(4), [0x3574]),
            (PokeVal.Byte(11), [0x35F4]),
            (PokeVal.LoSlopeJump, [0x45CC]),
            (PokeVal.HiSlopeJump, [0x45CD]),
            (PokeVal.Byte(75), [0x2772]),
            (PokeVal.Byte(0xFF), [0x298E]),
        ]
        case Track.DoningtonPark: [
            (PokeVal.Byte(0x4C), [0x261A, 0x248B]),
            (PokeVal.Byte(0x20), [0x1248, 0x12FB, 0x2538, 0x45CB, 0x2F23]),
            (PokeVal.Byte(0xEA), [0x2545]),
            (PokeVal.Byte(13), [0x24EA]),
            (PokeVal.Byte(0xA2), [0x1FE9]),
            (PokeVal.Byte(0), [0x231B]),
            (PokeVal.LoForward, [0x24DF]),
            (PokeVal.HiForward, [0x24E0]),
            (PokeVal.LoSlopeJump, [0x45CC]),
            (PokeVal.HiSlopeJump, [0x45CD]),
            (PokeVal.Byte(75), [0x2772]),
            (PokeVal.Byte(0xA9), [0x1310]),
            (PokeVal.Byte(0x88), [0x1311]),
            (PokeVal.Byte(22), [0x4F55, 0x4F59]),
        ]
        case Track.Snetterton: [
            (PokeVal.Byte(0x4C), [0x261A, 0x248B]),
            (PokeVal.Byte(0x20), [0x1248, 0x12FB, 0x2538, 0x45CB]),
            (PokeVal.Byte(0xEA), [0x2545]),
            (PokeVal.Byte(22), [0x4F55, 0x4F59]),
            (PokeVal.Byte(13), [0x24EA]),
            (PokeVal.Byte(0xA2), [0x1FE9]),
            (PokeVal.Byte(0x20), [0x2F23]),
            (PokeVal.Byte(0), [0x231B]),
            (PokeVal.LoSlopeJump, [0x45CC]),
            (PokeVal.HiSlopeJump, [0x45CD]),
            (PokeVal.Byte(75), [0x2772]),
            (PokeVal.Byte(0xA9), [0x1310]),
            (PokeVal.Byte(0x10), [0x1311]),
        ]
        case Track.Silverstone: fatalError()
    }

    for (pv, addresses) in pokes {
        let value = switch pv {
            case .Byte(let b): b
            case PokeVal.LoSlopeJump: as_u8((t.HookSlopeJump & 0xFF))
            case PokeVal.HiSlopeJump: as_u8((t.HookSlopeJump >> 8))
            case PokeVal.LoForward: as_u8((t.HookForward & 0xFF))
            case PokeVal.HiForward: as_u8((t.HookForward >> 8))
        }
        g.a = g.nz(value);
        for addr in addresses {
            if addr == S.objectTop &+ 36 || addr == S.objectBottom &+ 36 {
                g.m[addr] = value;
            } else {
                g.patch(addr, value);
            }
        }
    }
}

