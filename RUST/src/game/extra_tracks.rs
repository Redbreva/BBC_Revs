#![allow(non_snake_case)]

use crate::game::car_geometry::{gtrm2_plus6, MovePlayerBack, MovePlayerForward};
use crate::game::drawing::CheckVergeOnScreen;
use crate::game::maths::{Absolute16Bit, Absolute8Bit, Multiply8x8};
use crate::game::track_geometry::{MultiplyHeight, UpdateVectorNumber};
use crate::state::GameState;
use crate::symbols as S;
use crate::track_symbols::{track_syms, Track, TrackSyms};

const Y_STORE: usize = 0x1B;
const X_STORE: usize = 0x45;

fn track_width(track: Track) -> u8 {
    match track {
        Track::BrandsHatch => 136,
        Track::DoningtonPark => 134,
        Track::OultonPark => 128,
        Track::Snetterton => 132,
        Track::Nurburgring => 154,
        Track::Silverstone => panic!("Silverstone has no extra track width"),
    }
}

fn syms(g: &GameState) -> &'static TrackSyms {
    track_syms(g.track)
}

/// Look up a track routine by its 6502 address in the loaded track.
pub fn routine_at(track: Track, addr: usize) -> Option<fn(&mut GameState)> {
    if track == Track::Silverstone {
        return None;
    }
    let t = track_syms(track);
    if addr == t.Multiply8x8Signed {
        Some(Multiply8x8Signed)
    } else if addr == t.CalcSegmentVector {
        Some(CalcSegmentVector)
    } else if addr == t.UpdateDataPointers {
        Some(UpdateDataPointers)
    } else if addr == t.MoveToNextVector {
        Some(MoveToNextVector)
    } else if addr == t.SetSegmentVector {
        Some(SetSegmentVector)
    } else if addr == t.HookSectionFrom {
        Some(HookSectionFrom)
    } else if addr == t.HookFirstSegment {
        Some(HookFirstSegment)
    } else if addr == t.HookDataPointers {
        Some(HookDataPointers)
    } else if addr == t.HookSegmentVector {
        Some(HookSegmentVector)
    } else if addr == t.HookMoveBack {
        Some(HookMoveBack)
    } else if addr == t.HookForward && track == Track::DoningtonPark {
        Some(HookForward)
    } else if addr == t.HookFlipAbsolute {
        Some(HookFlipAbsolute)
    } else if addr == t.Hook80Percent {
        Some(if track == Track::DoningtonPark {
            Hook80Percent_donington
        } else {
            Hook80Percent
        })
    } else if addr == t.HookSlopeJump {
        Some(HookSlopeJump)
    } else if addr == t.HookBackground
        && (track == Track::DoningtonPark || track == Track::Snetterton)
    {
        Some(HookBackground)
    } else if addr == t.HookFixHorizon {
        Some(match track {
            Track::Nurburgring => HookFixHorizon_nurburgring,
            Track::DoningtonPark => HookFixHorizon_donington,
            _ => HookFixHorizon,
        })
    } else if addr == t.HookFlattenHills {
        Some(match track {
            Track::Snetterton => HookFlattenHills_snetterton,
            Track::Nurburgring => HookFlattenHills_nurburgring,
            _ => HookFlattenHills,
        })
    } else if addr == t.HookJoystick {
        Some(match track {
            Track::BrandsHatch => HookJoystick_brands,
            Track::OultonPark => HookJoystick_oulton,
            Track::DoningtonPark => HookJoystick_donington,
            Track::Snetterton => HookJoystick_snetterton,
            Track::Nurburgring => HookJoystick_nurburgring,
            Track::Silverstone => unreachable!(),
        })
    } else {
        None
    }
}

/// Call the track routine at `addr` (via `g.jsr`).
pub fn call_at(g: &mut GameState, addr: usize) {
    let f = routine_at(g.track, addr)
        .unwrap_or_else(|| panic!("no converted track routine at &{addr:04X} in {:?}", g.track));
    g.jsr(f);
}

/// Run the loaded track's code that the main game jumps to at `addr`, and
/// return an optional continuation label (e.g. `"gseg13"` for `HookFieldOfView`).
pub fn jump_to(g: &mut GameState, addr: usize) -> Option<&'static str> {
    let t = syms(g);
    if addr == t.HookUpdateHorizon {
        HookUpdateHorizon(g);
        None
    } else if addr == t.HookFieldOfView {
        HookFieldOfView(g)
    } else if addr == t.ModifyGameCode {
        ModifyGameCode(g);
        None
    } else {
        panic!("no converted track jump target at &{addr:04X} in {:?}", g.track);
    }
}

// -- Dynamic track generation --------------------------------------------------

/// A = A * U / 256, keeping the sign of A (PHP : JMP MultiplyHeight+11).
pub fn Multiply8x8Signed(g: &mut GameState) {
    let saved = g.php();
    g.jsr(Absolute8Bit);
    g.jsr(Multiply8x8);
    g.plp(saved);
    g.jsr(Absolute8Bit);
}

/// Store the segment vector for the current segment, from the track's
/// direction in yawAngle(Hi Lo) and its slope in segmentSlope: the inner
/// vector along the track and the outer vector across it.
pub fn CalcSegmentVector(g: &mut GameState) {
    let t = syms(g);
    let ylo = g.nz(g.m[t.yawAngleLo]);
    g.asl(ylo);
    let yhi = g.nz(g.m[t.yawAngleHi]);
    let mut a = g.rol(yhi);
    let pushed = a;
    a = g.rol(a);
    a = g.rol(a);
    a = g.rol(a);
    a = g.nz(a & 7);
    g.m[S::U] = a;
    g.lsr(a);
    let p_nz = g.nz(pushed);
    a = g.nz(p_nz & 0x3F);
    if g.c {
        let flipped = g.nz(a ^ 0x3F);
        a = g.adc(flipped, 0);
    }
    let x = g.nz(a) as usize;
    g.y = g.nz(g.m[t.xTrackCurve + x]);
    g.x = g.nz(g.m[t.zTrackCurve + x]);
    g.c = false;
    let u = g.nz(g.m[S::U]);
    let sum = g.adc(u, 1);
    g.nz(sum & 2);
    if !g.z {
        g.m[S::V] = g.x;
        g.m[S::W] = g.y;
    } else {
        g.m[S::V] = g.y;
        g.m[S::W] = g.x;
    }
    a = g.nz(g.m[S::U]);
    g.cmp(a, 4);
    if g.c {
        g.nz(0);
        g.m[S::V] = g.sbc(0, g.m[S::V]);
    }
    a = g.nz(g.m[S::U]);
    g.cmp(a, 6);
    if !g.c {
        g.cmp(a, 2);
        if g.c {
            g.nz(0);
            g.m[S::W] = g.sbc(0, g.m[S::W]);
        }
    }
    let y = g.nz(g.m[S::thisVectorNumber]);
    g.y = y;
    let yi = y as usize;
    let w = g.nz(track_width(g.track));
    g.m[S::U] = w;
    let v = g.nz(g.m[S::V]);
    g.a = v;
    g.m[S::xTrackSegmentI + yi] = v;
    g.jsr(Multiply8x8Signed);
    g.m[S::zTrackSegmentO + yi] = g.a;
    let wv = g.nz(g.m[S::W]);
    g.a = wv;
    g.m[S::zTrackSegmentI + yi] = wv;
    g.jsr(Multiply8x8Signed);
    g.c = false;
    let inv = g.nz(g.a ^ 0xFF);
    g.m[S::xTrackSegmentO + yi] = g.adc(inv, 1);
    g.a = g.nz(g.m[t.segmentSlope]);
    g.m[S::yTrackSegmentI + yi] = g.a;
}

/// Move subSection and subSectionSegment on to the next segment along
/// the track in the direction we face.
pub fn UpdateDataPointers(g: &mut GameState) {
    let t = syms(g);
    let mut y = g.nz(g.m[t.subSection]);
    let mut a = g.nz(g.m[t.subSectionSegment]);
    g.c = true;
    g.bit(a, g.m[S::directionFacing]);
    if !g.n {
        a = g.adc(a, 0);
        g.cmp(a, g.m[(t.trackSubSize + y as usize) & 0xFFFF]);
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
            a = g.nz(g.m[t.trackSubSize + y as usize]);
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
pub fn MoveToNextVector(g: &mut GameState) {
    g.jsr(UpdateVectorNumber);
    UpdateDataPointers(g);
}

/// Turn and tilt the track by this sub-section's deltas (unless it is
/// straight), and store the segment vector. X is preserved.
pub fn SetSegmentVector(g: &mut GameState) {
    let t = syms(g);
    g.m[X_STORE] = g.x;
    let y = g.nz(g.m[t.subSection]);
    g.y = y;
    if !g.n {
        let yi = y as usize;
        g.m[S::T] = g.nz(g.m[t.trackYawDeltaLo + yi]);
        g.a = g.nz(g.m[t.trackYawDeltaHi + yi]);
        g.bit(g.a, g.m[S::directionFacing]);
        g.jsr(Absolute16Bit);
        g.m[S::U] = g.a;
        g.c = false;
        let tval = g.nz(g.m[S::T]);
        g.a = g.adc(tval, g.m[t.yawAngleLo]);
        g.m[t.yawAngleLo] = g.a;
        let uval = g.nz(g.m[S::U]);
        g.a = g.adc(uval, g.m[t.yawAngleHi]);
        g.m[t.yawAngleHi] = g.a;
        g.a = g.nz(g.m[t.trackSlopeDelta + yi]);
        g.bit(g.a, g.m[S::directionFacing]);
        g.jsr(Absolute8Bit);
        g.c = false;
        g.a = g.adc(g.a, g.m[t.segmentSlope]);
        g.m[t.segmentSlope] = g.a;
    }
    g.jsr(CalcSegmentVector);
    g.x = g.nz(g.m[X_STORE]);
}

// -- Hooks ---------------------------------------------------------------------

pub fn HookSectionFrom(g: &mut GameState) {
    let t = syms(g);
    g.m[Y_STORE] = g.y;
    let from = g.nz(g.m[S::trackSectionFrom + g.y as usize]);
    g.m[S::thisVectorNumber] = from;
    g.a = from;
    let ynz = g.nz(g.y);
    let s1 = g.lsr(ynz);
    let s2 = g.lsr(s1);
    let s3 = g.lsr(s2);
    let y = g.nz(s3);
    g.y = y;
    let yi = y as usize;
    let alo = g.nz(g.m[t.trackYawAngleLo + yi]);
    g.m[t.yawAngleLo] = alo;
    let ahi = g.nz(g.m[t.trackYawAngleHi + yi]);
    g.m[t.yawAngleHi] = ahi;
    let slp = g.nz(g.m[t.trackSlope + yi]);
    g.m[t.segmentSlope] = slp;
    g.a = slp;
    let cfg = g.nz(g.m[t.trackSubConfig + yi]);
    let a = g.lsr(cfg);
    g.m[t.subSection] = g.ror(a);
    let lim_in = g.nz(14);
    g.a = g.ror(lim_in);
    g.cv.section_angles_limit = g.a;
    let z = g.nz(0);
    g.m[t.subSectionSegment] = z;
    g.a = z;
    g.bit(g.a, g.m[S::directionFacing]);
    if !g.n {
        g.jsr(SetSegmentVector);
    }
    g.y = g.nz(g.m[Y_STORE]);
    g.a = g.nz(g.m[S::thisVectorNumber]);
}

pub fn HookFirstSegment(g: &mut GameState) {
    g.jsr(MoveToNextVector);
    CalcSegmentVector(g);
}

pub fn HookDataPointers(g: &mut GameState) {
    g.a = g.nz(g.m[S::thisSectionFlags] & 0x40);
    if !g.z {
        g.jsr(UpdateDataPointers);
    }
    g.a = g.nz(g.m[S::frontSegmentIndex]);
    g.c = false;
    g.a = g.adc(g.a, 3);
}

pub fn HookSegmentVector(g: &mut GameState) {
    g.a = g.nz(g.m[S::thisSectionFlags] & 0x40);
    if !g.z {
        g.jsr(UpdateVectorNumber);
        g.jsr(SetSegmentVector);
    }
}

pub fn HookMoveBack(g: &mut GameState) {
    g.bit(g.a, g.m[S::playerPastSegment]);
    if g.n {
        return;
    }
    MovePlayerBack(g);
}

pub fn HookForward(g: &mut GameState) {
    g.cmp(g.a, 11);
    if !g.c {
        g.jsr(MovePlayerForward);
    }
    MovePlayerForward(g);
}

pub fn HookFlipAbsolute(g: &mut GameState) {
    g.a = g.nz(g.a ^ g.m[S::directionFacing]);
    g.jsr(Absolute8Bit);
}

pub fn Hook80Percent(g: &mut GameState) {
    g.m[S::U] = g.a;
    g.a = g.nz(205);
    Multiply8x8(g);
}

pub fn Hook80Percent_donington(g: &mut GameState) {
    g.jsr(Absolute8Bit);
    g.m[S::U] = g.a;
    g.a = g.nz(205);
    Multiply8x8(g);
}

pub fn HookSlopeJump(g: &mut GameState) {
    if g.z {
        g.a = g.nz(g.m[S::playerSpeedHi]);
        g.jsr(MultiplyHeight);
        if g.n {
            g.m[S::W] = g.dec(g.m[S::W]);
        }
    }
    g.a = g.asl(g.a);
    g.m[S::W] = g.rol(g.m[S::W]);
}

pub fn HookBackground(g: &mut GameState) {
    let y = g.y as usize;
    g.a = g.nz(g.m[S::backgroundColour + 1 + y]);
    g.cmp(g.a, 0b1000_1011);
    if g.z {
        g.a = g.lsr(g.a);
        return;
    }
    g.a = g.nz(g.m[S::backgroundColour + y]);
}

// -- The horizon ---------------------------------------------------------------

fn fix_horizon_loop(g: &mut GameState, zero_verge_data: bool) {
    let mut y = g.y;
    loop {
        let yi = y as usize;
        g.c = true;
        g.sbc(g.m[S::xVergeRightLo + yi], g.m[S::xVergeLeftLo + yi]);
        g.sbc(g.m[S::xVergeRightHi + yi], g.m[S::xVergeLeftHi + yi]);
        if g.n {
            g.m[S::xVergeLeftLo + yi] = g.nz(g.m[S::xVergeRightLo + yi]);
            g.m[S::xVergeLeftHi + yi] = g.nz(g.m[S::xVergeRightHi + yi]);
        }
        let yr = g.nz(g.m[S::yVergeRight + yi]);
        g.m[S::yVergeLeft + yi] = yr;
        g.a = yr;
        if zero_verge_data {
            g.cmp(y, 6);
            if !g.c {
                let z = g.nz(0);
                g.m[S::vergeDataLeft + yi] = z;
                g.m[S::vergeDataRight + yi] = z;
                g.a = z;
            }
        }
        y = g.inc(y);
        g.cmp(y, 9);
        if g.c {
            break;
        }
    }
    g.y = g.nz(g.m[S::horizonListIndex]);
}

pub fn HookFixHorizon(g: &mut GameState) {
    g.cv.object_horizon_line = g.a;
    g.m[S::yVergeLeft + g.y as usize] = g.a;
    fix_horizon_loop(g, false);
}

pub fn HookFixHorizon_nurburgring(g: &mut GameState) {
    g.cv.object_horizon_line = g.a;
    g.m[S::yVergeLeft + g.y as usize] = g.a;
    fix_horizon_loop(g, true);
}

pub fn HookFixHorizon_donington(g: &mut GameState) {
    g.cv.object_horizon_line = g.a;
    g.m[S::yVergeLeft + g.y as usize] = g.a;
}

pub fn HookUpdateHorizon(g: &mut GameState) {
    let pushed = g.a;
    let sc = g.nz(g.m[S::segmentCounter]);
    g.cmp(sc, 12);
    g.a = g.nz(pushed);
    if !g.c {
        g.m[S::horizonLine] = g.a;
        g.m[S::horizonListIndex] = g.y;
    }
}

pub fn HookFieldOfView(g: &mut GameState) -> Option<&'static str> {
    if !g.c {
        return Some("gseg13");
    }
    g.a = g.nz(g.m[S::segmentCounter]);
    g.cmp(g.a, 10);
    if !g.c {
        Some("gseg13")
    } else {
        None
    }
}

fn flatten_hills(g: &mut GameState) {
    let yn = g.nz(g.y);
    g.a = g.nz(yn & 0x20);
    g.m[S::blockOffset] = g.a;
    let a0 = g.nz(0);
    let mut y = g.y;
    g.m[S::topTrackLine] = a0;
    loop {
        y = g.dec(y);
        let a = g.nz(g.m[S::yVergeRight + y as usize]);
        g.cmp(a, g.m[S::horizonLine]);
        if g.c {
            g.a = a;
            break;
        }
        g.cmp(a, g.m[S::topTrackLine]);
        if g.c {
            g.m[S::topTrackLine] = a;
            continue;
        }
        let ttl = g.nz(g.m[S::topTrackLine]);
        let a = g.adc(ttl, 0);
        g.m[S::yVergeRight + y as usize] = a;
        let bo = g.nz(g.m[S::blockOffset]);
        if bo != 0 {
            continue;
        }
        let a = g.nz(g.m[S::topTrackLine]);
        g.cv.object_horizon_line = a;
        g.y = g.inc(y);
        g.a = a;
        g.jsr(gtrm2_plus6);
        y = g.dec(g.y);
        g.c = true;
        g.m[S::blockOffset] = g.ror(g.m[S::blockOffset]);
    }
    let end = g.nz(g.m[S::vergeBufferEnd]);
    y = g.dec(end);
    g.m[S::U] = y;
    g.y = y;
}

pub fn HookFlattenHills(g: &mut GameState) {
    flatten_hills(g);
    CheckVergeOnScreen(g);
}

fn hill4(g: &mut GameState) -> bool {
    g.a = g.nz(g.m[S::playerHeading]);
    g.jsr(Absolute8Bit);
    g.cmp(g.a, 25);
    if g.c {
        return false;
    }
    g.a = g.nz(g.m[S::playerPitchAngle]);
    g.n
}

pub fn HookFlattenHills_snetterton(g: &mut GameState) {
    flatten_hills(g);
    if hill4(g) {
        g.m[S::V] = g.lsr(g.m[S::V]);
        return;
    }
    CheckVergeOnScreen(g);
}

pub fn HookFlattenHills_nurburgring(g: &mut GameState) {
    flatten_hills(g);
    if hill4(g) {
        g.a = g.nz(g.m[S::objTrackSection + 23]);
        g.cmp(g.a, 48);
        if !g.c {
            g.m[S::V] = g.lsr(g.m[S::V]);
            return;
        }
    }
    CheckVergeOnScreen(g);
}

// -- The joystick --------------------------------------------------------------

fn scaled_steering(g: &mut GameState) {
    g.a = g.nz(g.y);
    g.jsr(Multiply8x8);
    g.m[S::U] = g.a;
    g.jsr(Multiply8x8);
    g.m[S::T] = g.asl(g.m[S::T]);
    g.a = g.rol(g.a);
}

fn section(g: &mut GameState) -> u8 {
    g.y = g.nz(g.m[S::currentPlayer]);
    g.a = g.nz(g.m[S::objTrackSection + g.y as usize]);
    g.a
}

pub fn HookJoystick_brands(g: &mut GameState) {
    let a = section(g);
    g.y = g.nz(181);
    g.cmp(a, 32);
    if g.z {
        g.y = g.nz(240);
    }
    scaled_steering(g);
}

pub fn HookJoystick_oulton(g: &mut GameState) {
    let a = section(g);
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
    scaled_steering(g);
}

fn no_drift_from_segment_2(g: &mut GameState) {
    g.a = g.nz(g.m[S::objSectionSegmt + g.y as usize]);
    g.cmp(g.a, 2);
    if g.c {
        g.m[S::playerDrift] = g.lsr(g.m[S::playerDrift]);
    }
}

pub fn HookJoystick_donington(g: &mut GameState) {
    let mut a = section(g);
    g.cmp(a, 16);
    if g.z {
        no_drift_from_segment_2(g);
        g.y = g.nz(215);
        scaled_steering(g);
        return;
    }
    let pushed = a;
    let cancel;
    let mut limit: Option<u8> = None;
    g.cmp(a, 88);
    if g.z {
        limit = Some(g.nz(39));
    } else {
        g.cmp(a, 168);
        if g.z {
            limit = Some(g.nz(33));
        }
    }
    if let Some(lim) = limit {
        g.cmp(lim, g.m[S::objSectionSegmt + g.y as usize]);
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
        g.m[S::playerDrift] = g.lsr(g.m[S::playerDrift]);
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
    scaled_steering(g);
}

pub fn HookJoystick_snetterton(g: &mut GameState) {
    let a = section(g);
    g.cmp(a, 40);
    if g.z {
        no_drift_from_segment_2(g);
        g.y = g.nz(220);
        scaled_steering(g);
        return;
    }
    g.y = g.nz(181);
    g.cmp(a, 160);
    if !g.z {
        g.cmp(a, 168);
        if !g.z {
            scaled_steering(g);
            return;
        }
        g.m[S::playerDrift] = g.lsr(g.m[S::playerDrift]);
    }
    g.y = g.nz(195);
    scaled_steering(g);
}

pub fn HookJoystick_nurburgring(g: &mut GameState) {
    let flags = g.php();
    let axis = g.a;
    let a = section(g);
    g.y = g.nz(181);
    for (sec, scale) in [(88u8, 212u8), (64u8, 205u8), (208u8, 202u8)] {
        g.cmp(a, sec);
        if g.z {
            g.y = g.nz(scale);
        }
    }
    g.a = g.nz(g.y);
    g.m[S::U] = g.a;
    g.a = g.nz(axis);
    g.jsr(Multiply8x8);
    g.plp(flags);
    if g.z {
        Multiply8x8(g);
        return;
    }
    g.m[S::U] = g.a;
    g.jsr(Multiply8x8);
    g.m[S::T] = g.asl(g.m[S::T]);
    g.a = g.rol(g.a);
}

// -- Modifying the game code ---------------------------------------------------

enum PokeVal {
    Byte(u8),
    LoSlopeJump,
    HiSlopeJump,
    LoForward,
    HiForward,
}

pub fn ModifyGameCode(g: &mut GameState) {
    let t = syms(g);
    let table_entries: i16 = match g.track {
        Track::DoningtonPark | Track::Snetterton => 20,
        Track::BrandsHatch | Track::OultonPark | Track::Nurburgring => 19,
        Track::Silverstone => return,
    };
    let mut x = (table_entries - 1) as u8;
    loop {
        let xi = x as usize;
        g.m[S::U] = g.nz(g.m[t.modifyAddressHi + xi]);
        g.m[S::T] = g.nz(g.m[t.modifyAddressLo + xi]);
        let addr = (g.m[S::T] as usize) | ((g.m[S::U] as usize) << 8);
        g.y = g.nz(0);
        g.a = g.nz(g.m[t.newContentLo + xi]);
        g.patch(addr, g.a);
        g.y = g.inc(g.y);
        g.a = g.nz(g.m[t.newContentHi + xi]);
        g.patch(addr + 1, g.a);
        x = g.dec(x);
        if g.n {
            break;
        }
    }
    g.x = x;

    let pokes: &[(PokeVal, &[usize])] = match g.track {
        Track::BrandsHatch | Track::OultonPark => &[
            (PokeVal::Byte(0x4C), &[0x261A, 0x248B]),
            (PokeVal::Byte(0x20), &[0x1248, 0x12FB, 0x2538, 0x45CB]),
            (PokeVal::Byte(0xEA), &[0x2545]),
            (PokeVal::Byte(22), &[0x4F55, 0x4F59]),
            (PokeVal::Byte(13), &[0x24EA]),
            (PokeVal::Byte(0xA2), &[0x1FE9]),
            (PokeVal::Byte(4), &[0x3574]),
            (PokeVal::Byte(11), &[0x35F4]),
            (PokeVal::LoSlopeJump, &[0x45CC]),
            (PokeVal::HiSlopeJump, &[0x45CD]),
            (PokeVal::Byte(75), &[0x2772]),
        ],
        Track::Nurburgring => &[
            (PokeVal::Byte(0x4C), &[0x261A, 0x248B]),
            (PokeVal::Byte(0x20), &[0x1248, 0x12FB, 0x2538, 0x45CB]),
            (PokeVal::Byte(0xEA), &[0x2545]),
            (PokeVal::Byte(22), &[0x4F55, 0x4F59]),
            (PokeVal::Byte(13), &[0x24EA]),
            (PokeVal::Byte(0xA2), &[0x1FE9]),
            (PokeVal::Byte(4), &[0x3574]),
            (PokeVal::Byte(11), &[0x35F4]),
            (PokeVal::LoSlopeJump, &[0x45CC]),
            (PokeVal::HiSlopeJump, &[0x45CD]),
            (PokeVal::Byte(75), &[0x2772]),
            (PokeVal::Byte(0xFF), &[0x298E]),
        ],
        Track::DoningtonPark => &[
            (PokeVal::Byte(0x4C), &[0x261A, 0x248B]),
            (PokeVal::Byte(0x20), &[0x1248, 0x12FB, 0x2538, 0x45CB, 0x2F23]),
            (PokeVal::Byte(0xEA), &[0x2545]),
            (PokeVal::Byte(13), &[0x24EA]),
            (PokeVal::Byte(0xA2), &[0x1FE9]),
            (PokeVal::Byte(0), &[0x231B]),
            (PokeVal::LoForward, &[0x24DF]),
            (PokeVal::HiForward, &[0x24E0]),
            (PokeVal::LoSlopeJump, &[0x45CC]),
            (PokeVal::HiSlopeJump, &[0x45CD]),
            (PokeVal::Byte(75), &[0x2772]),
            (PokeVal::Byte(0xA9), &[0x1310]),
            (PokeVal::Byte(0x88), &[0x1311]),
            (PokeVal::Byte(22), &[0x4F55, 0x4F59]),
        ],
        Track::Snetterton => &[
            (PokeVal::Byte(0x4C), &[0x261A, 0x248B]),
            (PokeVal::Byte(0x20), &[0x1248, 0x12FB, 0x2538, 0x45CB]),
            (PokeVal::Byte(0xEA), &[0x2545]),
            (PokeVal::Byte(22), &[0x4F55, 0x4F59]),
            (PokeVal::Byte(13), &[0x24EA]),
            (PokeVal::Byte(0xA2), &[0x1FE9]),
            (PokeVal::Byte(0x20), &[0x2F23]),
            (PokeVal::Byte(0), &[0x231B]),
            (PokeVal::LoSlopeJump, &[0x45CC]),
            (PokeVal::HiSlopeJump, &[0x45CD]),
            (PokeVal::Byte(75), &[0x2772]),
            (PokeVal::Byte(0xA9), &[0x1310]),
            (PokeVal::Byte(0x10), &[0x1311]),
        ],
        Track::Silverstone => unreachable!(),
    };

    for (pv, addresses) in pokes {
        let value = match pv {
            PokeVal::Byte(b) => *b,
            PokeVal::LoSlopeJump => (t.HookSlopeJump & 0xFF) as u8,
            PokeVal::HiSlopeJump => (t.HookSlopeJump >> 8) as u8,
            PokeVal::LoForward => (t.HookForward & 0xFF) as u8,
            PokeVal::HiForward => (t.HookForward >> 8) as u8,
        };
        g.a = g.nz(value);
        for &addr in *addresses {
            if addr == S::objectTop + 36 || addr == S::objectBottom + 36 {
                g.m[addr] = value;
            } else {
                g.patch(addr, value);
            }
        }
    }
}
