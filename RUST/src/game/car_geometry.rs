#![allow(non_snake_case)]

use crate::game::drivers::{
    CompareSegments, GetPositionAhead, GetPositionBehind, ProcessOvertaking, PushCarOffTrack,
    SetPlayerPositions,
};
use crate::game::driving_model::{GetCarInSegment, SquealTyres};
use crate::game::main_loop::Delay;
use crate::game::maths::{
    Absolute16Bit, Absolute8Bit, Divide16x16, GetObjectDistance, Multiply8x8,
};
use crate::game::objects::DrawCars;
use crate::game::screen_buffer::DrawFence;
use crate::game::sound::{FlushSoundBuffers, MakeSound_minus3};
use crate::game::track_geometry::{
    AddScaledVector, AddVectors, GetSectionCoord, GetSectionYawAngle, GetSegmentDetails,
    GetSegmentVector, GetTrackSegment, GetVergeAndMarkers, MoveObjectBack, MoveObjectForward,
    SetSectionPointers, ShuffleSectionList, SpinTrackSection, UpdateCurveVector,
};
use crate::state::GameState;
use crate::symbols as S;

const REVSPLUS_DRIFT: bool = false;

/// Hide object objectNumber by setting bit 7 of its status byte.
pub fn HideObject(g: &mut GameState) {
    g.y = g.m[S::objectNumber];
    g.a = g.nz(g.m[S::objectStatus + g.y as usize] | 0x80);
    SetObjectStatus(g);
}

/// Set object Y's status byte to A.
pub fn SetObjectStatus(g: &mut GameState) {
    let y = g.y as usize;
    g.m[S::objectStatus + y] = g.a;
}

/// Hide all 23 objects (the cars and the track signs).
pub fn HideAllCars(g: &mut GameState) {
    for x in (0usize..=22).rev() {
        g.m[S::objectStatus + x] |= 0x80;
        g.a = g.m[S::objectStatus + x];
    }
    g.x = g.nz(0xFF);
}

/// Halve each axis of the signed three-axis coordinate
/// [(SS T), (TT U), (UU V)] in place.
pub fn HalveCoordinate(g: &mut GameState) {
    for x in [2usize, 1usize, 0usize] {
        g.a = g.m[S::SS + x];
        g.c = (g.a >> 7) != 0;
        g.m[S::SS + x] = g.ror(g.m[S::SS + x]);
        g.m[S::T + x] = g.ror(g.m[S::T + x]);
    }
    g.x = g.nz(0xFF);
}

/// Store object objectNumber's pitch angle (A) and its size (scaleUp
/// shifted by scaleDown - 10 places), and make it visible; or hide it if C
/// is set or the pitch angle is zero.
pub fn SetObjectDetails(g: &mut GameState) {
    let y = g.m[S::objectNumber];
    g.y = y;
    let yi = y as usize;
    if g.c {
        HideObject(g);
        return;
    }
    g.c = true;
    let a = g.sbc(g.a, 1);
    if g.n {
        g.a = a;
        HideObject(g);
        return;
    }
    g.m[S::objectPitchAngle + yi] = a;
    g.c = true;
    let mut x = g.sbc(g.m[S::scaleDown], 9);
    let mut a = g.m[S::scaleUp];
    x = g.dec(x);
    if !g.z {
        if !g.n {
            loop {
                a = g.asl(a);
                x = g.dec(x);
                if x == 0 {
                    break;
                }
            }
        } else {
            loop {
                a = g.lsr(a);
                x = g.inc(x);
                if x == 0 {
                    break;
                }
            }
        }
    }
    g.x = x;
    g.m[S::objectSize + yi] = a;
    g.a = g.nz((g.m[S::objectStatus + yi] & 0x70) | g.m[S::objectType]);
    SetObjectStatus(g);
}

/// CheckForContact with Y = 37.
pub fn CheckForContact_minus2(g: &mut GameState) {
    g.y = g.nz(37);
    CheckForContact(g);
}

/// If object objectNumber is within distance Y of the player's car, flag
/// contact (processContact, collisionDriver) and record the distance in
/// objectDistance(Hi Lo).
pub fn CheckForContact(g: &mut GameState) {
    GetObjectDistance(g);
    g.a = g.nz(g.m[S::L]);
    g.m[S::objectDistanceHi] = g.a;
    if g.a != 0 {
        return;
    }
    g.cmp(g.y, g.m[S::K]);
    if !g.c {
        return;
    }
    g.m[S::processContact] = g.dec(g.m[S::processContact]);
    g.m[S::objectDistanceLo] = g.nz(g.m[S::K]);
    g.a = g.nz(g.m[S::objectNumber]);
    g.m[S::collisionDriver] = g.a;
}

/// Move the player's car one segment forward (C clear) or back (C set),
/// relative to the way it is facing.
pub fn MovePlayer(g: &mut GameState) {
    g.x = g.nz(g.m[S::currentPlayer]);
    let rot = g.ror(g.a);
    g.a = g.nz(rot ^ g.m[S::directionFacing]);
    if g.n {
        MoveObjectBack(g);
    } else {
        MoveObjectForward(g);
    }
}

/// Set the player's racing line and progress within the current
/// segment, and whether the car is drifting.
pub fn MovePlayerOnTrack(g: &mut GameState) {
    g.c = true;
    g.a = g.sbc(g.m[S::edgeYawAngle], g.m[S::playerHeading]);
    g.jsr_site(S::MovePlayerOnTrack + 5, Absolute8Bit);
    let mut a = g.a;
    g.cmp(a, 64);
    g.m[S::playerPastSegment] = g.ror(g.m[S::playerPastSegment]);
    if g.n {
        a = g.nz(a ^ 0x7F);
        g.c = false;
        a = g.adc(a, 1);
    }
    let pushed1 = a;
    g.a = a;
    g.y = 186;
    GetCarInSegment(g);
    let mut a = g.a;
    g.x = g.nz(g.m[S::edgeSegmentPointer]);
    g.cmp(g.x, 40);
    if g.c {
        a = g.nz(a ^ 0xFF);
    }
    g.x = g.nz(g.m[S::currentPlayer]);
    g.bit(a, g.m[S::directionFacing]);
    g.a = a;
    Absolute8Bit(g);
    let mut a = g.a;
    let pushed2 = a;
    a = g.sbc(a, g.m[S::carRacingLine + g.x as usize]);
    if !g.c {
        a = g.nz(a ^ 0xFF);
    }
    g.cmp(a, 22);
    if g.c && REVSPLUS_DRIFT {
        let seg = g.nz(g.m[S::objSectionSegmt + g.x as usize]);
        g.cmp(seg, 3);
    }
    g.m[S::playerDrift] = g.ror(g.m[S::playerDrift]);
    g.m[S::carRacingLine + g.x as usize] = g.nz(pushed2);
    let p1 = g.nz(pushed1);
    let a = g.nz(p1 ^ 0xFF);
    g.c = false;
    g.a = g.adc(a, 65);
    g.y = 136;
    GetCarInSegment(g);
    let s1 = g.asl(g.a);
    let mut a = g.asl(s1);
    g.bit(a, g.m[S::playerPastSegment]);
    if !g.n {
        a = g.nz(a ^ 0xFF);
    }
    g.m[S::carProgress + g.x as usize] = a;
    g.a = a;
}

/// GetObjPitchAngle with Y = 0 (yPlayerCoord).
pub fn GetObjPitchAngle_minus2(g: &mut GameState) {
    g.y = g.nz(0);
    GetObjPitchAngle(g);
}

/// Set LL and A to the pitch angle of the object whose y-coordinate is
/// at ySegmentCoordI + X, relative to yPlayerCoord + Y, with scaleUp and
/// scaleDown for its size. C is set if it is off screen.
pub fn GetObjPitchAngle(g: &mut GameState) {
    let x = g.x as usize;
    let mut y = g.y as usize;
    g.c = true;
    g.m[S::QQ] = g.sbc(g.m[S::ySegmentCoordILo + x], g.m[S::yPlayerCoordHi + y]);
    let mut a = g.sbc(g.m[S::ySegmentCoordIHi + x], g.m[S::yPlayerCoordTop + y]);
    g.m[S::WW] = a;
    if g.n {
        g.c = true;
        g.m[S::QQ] = g.sbc(0, g.m[S::QQ]);
        a = g.sbc(0, g.m[S::WW]);
    }
    for _ in 0..3 {
        a = g.lsr(a);
        g.m[S::QQ] = g.ror(g.m[S::QQ]);
    }
    g.m[S::TT] = a;
    g.cmp(a, g.m[S::L]);
    let mut visible = !g.c;
    if g.c && g.z {
        a = g.m[S::QQ];
        g.cmp(a, g.m[S::K]);
        visible = !g.c;
    }
    if !visible {
        g.a = a;
        g.c = true;
        return;
    }
    let mut yb = 0u8;
    a = g.nz(g.m[S::L]);
    loop {
        g.m[S::K] = g.asl(g.m[S::K]);
        a = g.rol(a);
        if g.c {
            break;
        }
        g.m[S::QQ] = g.asl(g.m[S::QQ]);
        g.m[S::TT] = g.rol(g.m[S::TT]);
        yb = g.inc(yb);
    }
    a = g.ror(a);
    g.m[S::V] = a;
    g.m[S::scaleDown] = yb;
    y = g.nz(a) as usize;
    g.m[S::scaleUp] = g.nz(g.m[S::divideX - 128 + y]);
    g.m[S::T] = g.nz(g.m[S::QQ]);
    g.a = g.nz(g.m[S::TT]);
    g.y = y as u8;
    Divide16x16(g);
    a = g.nz(g.m[S::T]);
    g.cmp(a, 128);
    if g.c {
        g.a = a;
        return;
    }
    g.bit(a, g.m[S::WW]);
    if g.n {
        g.c = true;
        a = g.sbc(60, g.m[S::T]);
    } else {
        g.c = false;
        a = g.adc(a, 60);
    }
    g.c = true;
    g.a = g.sbc(a, g.m[S::playerPitchAngle]);
    g.m[S::LL] = g.a;
    g.c = false;
}

/// If the car is well off the track: spin out (squealing the tyres) if
/// the track is not behind it, or crash into the fence if it is.
pub fn CheckForCrash(g: &mut GameState) {
    let a = g.nz(g.m[S::edgeDistanceHi]);
    g.cmp(a, 2);
    if !g.c {
        g.a = a;
        return;
    }
    g.a = g.nz(g.m[S::edgeYawAngle]);
    Absolute8Bit(g);
    g.cmp(g.a, 96);
    if !g.c {
        g.a = g.nz(20);
        g.bit(g.a, g.m[S::spinYawAngleTop]);
        Absolute8Bit(g);
        SquealTyres(g);
        return;
    }
    g.m[S::crashedIntoFence] = g.dec(g.m[S::crashedIntoFence]);
    g.m[S::horizonLine] = g.inc(g.m[S::horizonLine]);
    DrawFence(g);
    FlushSoundBuffers(g);
    g.a = 4;
    MakeSound_minus3(g);
    g.a = g.nz(0);
    let mut x = g.nz(30);
    loop {
        g.m[S::xPlayerSpeedHi + x as usize] = 0;
        x = g.dec(x);
        if g.n {
            break;
        }
    }
    g.m[S::engineStatus] = 0;
    g.m[S::yGravityDelta] = 0;
    g.m[S::soundRevCount] = 0;
    g.m[S::soundRevTarget] = 0;
    g.m[S::heightAboveTrack] = g.nz(127);
    g.a = g.nz(31);
    g.m[S::oddsOfEngineStart] = g.a;
    g.x = x;
}

/// GetObjYawAngle with Y = 0 (xPlayerCoord).
pub fn GetObjYawAngle_minus2(g: &mut GameState) {
    g.y = g.nz(0);
    GetObjYawAngle(g);
}

/// Set (JJ II) to the yaw angle of segment coordinate X from the
/// player coordinate at offset Y, (J I) and (H G) to the larger and smaller
/// axis deltas, and M to the smaller angle (0 to 255 for 0 to 45 degrees).
pub fn GetObjYawAngle(g: &mut GameState) {
    let x = g.x as usize;
    let y = g.y as usize;
    g.c = true;
    g.m[S::PP] = g.sbc(g.m[S::xSegmentCoordILo + x], g.m[S::xPlayerCoordHi + y]);
    let mut a = g.sbc(g.m[S::xSegmentCoordIHi + x], g.m[S::xPlayerCoordTop + y]);
    g.m[S::VV] = a;
    if g.n {
        g.c = true;
        g.m[S::PP] = g.sbc(0, g.m[S::PP]);
        a = g.sbc(0, g.m[S::VV]);
    }
    g.m[S::SS] = a;
    g.c = true;
    g.m[S::RR] = g.sbc(g.m[S::zSegmentCoordILo + x], g.m[S::zPlayerCoordHi + y]);
    a = g.sbc(g.m[S::zSegmentCoordIHi + x], g.m[S::zPlayerCoordTop + y]);
    g.m[S::GG] = a;
    if g.n {
        g.c = true;
        g.m[S::RR] = g.sbc(0, g.m[S::RR]);
        a = g.sbc(0, g.m[S::GG]);
    }
    g.m[S::UU] = a;
    g.cmp(a, g.m[S::SS]);
    let x_larger = if !g.c {
        true
    } else if !g.z {
        false
    } else {
        let rr = g.nz(g.m[S::RR]);
        g.cmp(rr, g.m[S::PP]);
        !g.c
    };
    if x_larger {
        g.m[S::H] = g.nz(g.m[S::UU]);
        g.m[S::G] = g.nz(g.m[S::RR]);
        g.m[S::I] = g.nz(g.m[S::PP]);
        a = g.nz(g.m[S::SS]);
        g.m[S::J] = a;
        yaw_divide(g, a, S::PP, S::RR, S::UU, true);
        return;
    }
    let saved = g.php();
    g.m[S::H] = g.nz(g.m[S::SS]);
    g.m[S::G] = g.nz(g.m[S::PP]);
    g.m[S::I] = g.nz(g.m[S::RR]);
    a = g.nz(g.m[S::UU]);
    g.m[S::J] = a;
    g.plp(saved);
    if g.z {
        yaw_diagonal(g);
        return;
    }
    yaw_divide(g, a, S::RR, S::PP, S::SS, false);
}

fn yaw_divide(g: &mut GameState, mut a: u8, big_lo: usize, small_lo: usize, small_hi: usize, part2: bool) {
    loop {
        g.m[big_lo] = g.asl(g.m[big_lo]);
        a = g.rol(a);
        if g.c {
            break;
        }
        g.m[small_lo] = g.asl(g.m[small_lo]);
        g.m[small_hi] = g.rol(g.m[small_hi]);
    }
    a = g.ror(a);
    g.m[S::V] = a;
    g.m[S::T] = g.nz(g.m[small_lo]);
    a = g.nz(g.m[small_hi]);
    g.cmp(a, g.m[S::V]);
    if g.z {
        yaw_diagonal(g);
        return;
    }
    g.a = a;
    Divide16x16(g);
    g.m[S::II] = g.nz(0);
    g.y = g.nz(g.m[S::T]);
    a = g.nz(g.m[S::arctanY + g.y as usize]);
    g.m[S::M] = a;
    for _ in 0..3 {
        a = g.lsr(a);
        g.m[S::II] = g.ror(g.m[S::II]);
    }
    g.m[S::JJ] = a;
    g.nz(g.m[S::VV] ^ g.m[S::GG]);
    if g.n != part2 {
        g.c = true;
        g.m[S::II] = g.sbc(0, g.m[S::II]);
        g.m[S::JJ] = g.sbc(0, g.m[S::JJ]);
    }
    if part2 {
        a = g.nz(64);
        g.bit(a, g.m[S::VV]);
        if g.n {
            a = g.nz(0xC0);
        }
    } else {
        a = g.nz(0);
        g.bit(a, g.m[S::GG]);
        if g.n {
            a = g.nz(0x80);
        }
    }
    g.c = false;
    g.a = g.adc(a, g.m[S::JJ]);
    g.m[S::JJ] = g.a;
}

fn yaw_diagonal(g: &mut GameState) {
    g.m[S::M] = g.nz(255);
    let mut a = g.nz(0);
    g.m[S::II] = a;
    g.bit(a, g.m[S::VV]);
    if g.n {
        g.bit(a, g.m[S::GG]);
        a = if g.n { 0xA0 } else { 0xE0 };
    } else {
        g.bit(a, g.m[S::GG]);
        a = if g.n { 0x60 } else { 0x20 };
    }
    g.a = g.nz(a);
    g.m[S::JJ] = g.a;
}

/// The yaw angle of segment coordinate X (from xPlayerCoord), stored in
/// the verge buffer at segmentListPointer, with its distance in (L K).
pub fn GetSegmentYawAngle(g: &mut GameState) {
    GetObjYawAngle_minus2(g);
    g.y = g.nz(g.m[S::segmentListPointer]);
    GetSectionYawAngle(g);
}

/// GetObjectAngles for the coordinates in xCoord2 (X = &FD).
pub fn GetObjectAngles_minus2(g: &mut GameState) {
    g.x = g.nz(0xFD);
    GetObjectAngles(g);
}

/// Set object objectNumber's type (A), yaw angle, contact with the
/// player, pitch angle and size, from segment coordinate X.
pub fn GetObjectAngles(g: &mut GameState) {
    g.m[S::objectType] = g.a;
    GetObjYawAngle_minus2(g);
    let y = g.nz(g.m[S::objectNumber]);
    g.y = y;
    let yi = y as usize;
    g.m[S::objYawAngleLo + yi] = g.nz(g.m[S::II]);
    g.a = g.nz(g.m[S::JJ]);
    g.m[S::objYawAngleHi + yi] = g.a;
    CheckForContact_minus2(g);
    GetObjPitchAngle_minus2(g);
    SetObjectDetails(g);
}

/// Place the road sign for the player's track section (or the next one,
/// if that sign has been passed) as object 23.
pub fn BuildRoadSign(g: &mut GameState) {
    let x = g.nz(g.m[S::currentPlayer]);
    let y = g.nz(g.m[S::objTrackSection + x as usize]);
    let s1 = g.lsr(g.m[S::trackSectionData + y as usize]);
    let s2 = g.lsr(s1);
    let s3 = g.lsr(s2);
    let mut a = g.lsr(s3);
    g.m[S::thisSignNumber] = a;
    g.cmp(a, g.m[S::previousSignNumber]);
    if g.z {
        let sum = g.adc(a, 0);
        a = g.nz(sum & 15);
    }
    g.x = g.nz(a);
    g.y = g.nz(2);
    g.m[S::W] = 2;
    for (axis, operand) in [(2u8, 6usize), (4u8, 14usize), (2u8, 22usize)] {
        g.y = g.nz(axis);
        let base = g.code16(S::sign1 + operand) as usize;
        g.a = g.nz(g.m[base + g.x as usize]);
        AddScaledVector(g);
    }
    g.c = false;
    let base28 = g.code16(S::sign1 + 28) as usize;
    let b28 = g.nz(g.m[base28 + g.x as usize]);
    let v28 = g.nz(b28 & 7);
    g.m[S::objectType] = g.adc(v28, 7);
    let base38 = g.code16(S::sign1 + 38) as usize;
    let b38 = g.nz(g.m[base38 + g.x as usize]);
    g.y = g.nz(b38 & 0xF8);
    g.x = g.nz(0xFD);
    GetSectionCoord(g);
    g.y = g.nz(6);
    GetObjYawAngle(g);
    g.m[S::objYawAngleLo + 23] = g.nz(g.m[S::II]);
    let a = g.nz(g.m[S::JJ]);
    g.m[S::objYawAngleHi + 23] = a;
    g.c = true;
    g.a = g.sbc(a, g.m[S::playerYawAngleHi]);
    Absolute8Bit(g);
    let a = g.a;
    g.cmp(a, 64);
    if g.c {
        g.y = g.nz(g.m[S::thisSignNumber]);
        g.m[S::previousSignNumber] = g.y;
    }
    g.y = g.nz(37);
    g.cmp(a, 110);
    if g.c {
        g.y = g.nz(80);
    }
    g.a = g.nz(23);
    g.m[S::objectNumber] = 23;
    CheckForContact(g);
    g.y = g.nz(6);
    GetObjPitchAngle(g);
    SetObjectDetails(g);
}

/// Update the yaw and pitch angles of the six entries in the track
/// section list (both verges), adding the newly fetched section, and the
/// horizon line and its entry.
pub fn GetSectionAngles(g: &mut GameState) {
    g.a = g.nz(g.m[S::newSectionFetched]);
    if !g.z {
        ShuffleSectionList(g);
        g.a = g.nz(0);
        g.m[S::newSectionFetched] = 0;
    }
    g.y = g.nz(g.m[S::sectionListStart]);
    g.cmp(g.y, 6);
    if g.z {
        return;
    }
    g.y = g.nz(g.m[S::sectionListValid]);
    g.cmp(g.y, 6);
    if !g.z {
        let skip_pointer = g.code(S::gsec2 + 3) != 0;
        loop {
            g.cmp(g.y, g.m[S::sectionListPointer]);
            if !g.z || !skip_pointer {
                g.m[S::T] = g.y;
                g.c = false;
                let yv = g.nz(g.y);
                let ysum = g.adc(yv, 40);
                g.y = g.nz(ysum);
                SpinTrackSection(g);
                g.y = g.nz(g.m[S::T]);
                SpinTrackSection(g);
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
    let mut a = g.sbc(6, g.m[S::sectionListPointer]);
    a = g.asl(a);
    a = g.asl(a);
    a = g.asl(a);
    g.bit(a, g.m[S::directionFacing]);
    if g.n {
        g.m[S::T] = a;
        g.c = false;
        a = g.adc(g.m[S::objTrackSection + 23], 8);
        g.c = true;
        a = g.sbc(a, g.m[S::T]);
        if !g.c {
            a = g.adc(a, g.m[S::trackSectionCount]);
        }
    } else {
        g.c = false;
        a = g.adc(a, g.m[S::objTrackSection + 23]);
        g.cmp(a, g.m[S::trackSectionCount]);
        if g.c {
            a = g.sbc(a, g.m[S::trackSectionCount]);
        }
    }
    // Part 3: its angles, inner (right) verge then outer (left)
    let mut y = g.nz(a);
    g.m[S::thisSectionNumber] = y;
    let mut x = g.nz(g.m[S::sectionListPointer]);
    loop {
        g.m[S::sectionCounter] = x;
        g.x = g.nz(0xFD);
        g.y = y;
        GetSectionCoord(g);
        GetObjYawAngle_minus2(g);
        g.y = g.nz(g.m[S::sectionCounter]);
        g.bit(g.a, g.m[S::directionFacing]);
        if g.n {
            let yv = g.nz(g.y);
            g.y = g.nz(yv ^ 40);
        }
        GetSectionYawAngle(g);
        x = g.nz(g.m[S::sectionCounter]);
        g.x = x;
        g.cmp(x, 40);
        if !g.c {
            g.x = g.nz(0xFD);
            GetObjPitchAngle_minus2(g);
            x = g.nz(g.m[S::sectionCounter]);
            g.x = x;
            let xi = x as usize;
            let a = g.nz(g.m[S::LL]);
            g.m[S::yVergeRight + xi] = a;
            g.m[S::yVergeLeft + xi] = a;
            g.a = a;
            g.cmp(a, g.m[S::horizonLine]);
            if g.c {
                let higher = if !g.z {
                    true
                } else {
                    g.cmp(x, g.m[S::horizonListIndex]);
                    g.c
                };
                if higher {
                    g.m[S::horizonLine] = a;
                    g.m[S::horizonListIndex] = x;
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
        let tsn = g.nz(g.m[S::thisSectionNumber]);
        let ysum = g.adc(tsn, 3);
        y = g.nz(ysum);
    }
    let ptr = g.nz(g.m[S::sectionListPointer]);
    g.x = g.dec(ptr);
    SetSectionPointers(g);
    let n = g.cv.section_angles_limit;
    g.a = g.nz(n);
    g.cmp(n, g.m[S::prevHorizonIndex]);
    if !g.c {
        g.m[S::horizonLine] = n;
    }
}

/// Work from segment coordinate X towards the player, storing each
/// segment's yaw and pitch angles and verge data in the verge buffer from
/// entry A, and noting the nearest segment's distance (edgeDistance) and
/// direction (edgeYawAngle).
pub fn GetSegmentAngles(g: &mut GameState) {
    g.m[S::segmentListPointer] = g.a;
    g.a = g.nz(0);
    g.m[S::segmentCounter] = 0;
    let mut step = "gseg1";
    loop {
        if step == "gseg1" {
            GetSegmentYawAngle(g);
            g.cmp(g.a, g.m[S::edgeDistanceHi]);
            let nearer = if !g.c {
                true
            } else if !g.z {
                false
            } else {
                g.a = g.nz(g.m[S::edgeDistanceLo]);
                g.cmp(g.a, g.m[S::K]);
                g.c
            };
            if nearer {
                g.m[S::edgeDistanceHi] = g.nz(g.m[S::L]);
                g.m[S::edgeDistanceLo] = g.nz(g.m[S::K]);
                g.m[S::edgeSegmentNumber] = g.nz(g.m[S::segmentCounter]);
                let y = g.nz(g.m[S::segmentListPointer]);
                g.y = y;
                g.m[S::edgeSegmentPointer] = y;
                g.a = g.nz(g.m[S::xVergeRightHi + y as usize]);
                g.m[S::edgeYawAngle] = g.a;
            }
            GetObjPitchAngle_minus2(g);
            if g.c {
                step = "gseg4";
            } else if !g.n {
                step = "gseg10";
            } else {
                step = "gseg4";
            }
        }
        if step == "gseg4" {
            g.a = g.nz(g.m[S::segmentCounter]);
            if g.z {
                return;
            }
            g.a = g.nz(0);
            g.m[S::U] = 0;
            let mut y = g.nz(g.m[S::prevSegmentOffset]);
            let mut x = g.x;
            g.m[S::W] = x;
            loop {
                g.c = true;
                g.m[S::T] = g.sbc(
                    g.m[S::xSegmentCoordILo + x as usize],
                    g.m[S::xSegmentCoordILo + y as usize],
                );
                let mut a = g.sbc(
                    g.m[S::xSegmentCoordIHi + x as usize],
                    g.m[S::xSegmentCoordIHi + y as usize],
                );
                g.c = g.n;
                let saved = g.php();
                a = g.ror(a);
                g.m[S::T] = g.ror(g.m[S::T]);
                g.plp(saved);
                a = g.ror(a);
                g.m[S::T] = g.ror(g.m[S::T]);
                g.m[S::V] = a;
                x = g.nz(g.m[S::U]);
                g.c = false;
                g.m[S::xCoord1Lo + x as usize] =
                    g.adc(g.m[S::xSegmentCoordILo + y as usize], g.m[S::T]);
                g.a = g.adc(g.m[S::xSegmentCoordIHi + y as usize], g.m[S::V]);
                g.m[S::xCoord1Hi + x as usize] = g.a;
                x = g.inc(x);
                g.cmp(x, 3);
                if g.z {
                    break;
                }
                g.m[S::U] = x;
                x = g.nz(g.m[S::W]);
                y = g.inc(y);
                x = g.inc(x);
                g.m[S::W] = x;
            }
            g.x = g.nz(0xFA);
            g.y = y;
            GetSegmentYawAngle(g);
            GetObjPitchAngle_minus2(g);
            if g.c {
                return;
            }
            g.x = g.nz(g.m[S::prevSegmentOffset]);
            g.m[S::markerNumber] = g.nz(g.m[S::markersToDraw]);
            GetVergeAndMarkers(g);
            g.a = g.nz(g.m[S::markerNumber]);
            g.m[S::markersToDraw] = g.a;
            g.m[S::segmentListPointer] = g.inc(g.m[S::segmentListPointer]);
            return;
        }
        if step == "gseg10" {
            GetVergeAndMarkers(g);
            g.a = g.nz(g.m[S::segmentCounter]);
            g.cmp(g.a, g.m[S::edgeSegmentNumber]);
            if !(g.z || !g.c) {
                g.y = g.nz(g.m[S::segmentListPointer]);
                let mut a = g.nz(g.m[S::xVergeRightHi + g.y as usize]);
                if g.n {
                    a = g.nz(a ^ 0xFF);
                }
                g.cmp(a, 20);
                if g.c {
                    a = g.nz(g.m[S::xVergeRightHi - 1 + g.y as usize]);
                    if g.n {
                        a = g.nz(a ^ 0xFF);
                    }
                    g.a = a;
                    g.cmp(a, 20);
                    if g.code(S::gseg13 - 5) == 0x4C {
                        let target = g.code16(S::gseg13 - 4) as usize;
                        if crate::game::extra_tracks::jump_to(g, target) != Some("gseg13") {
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
            g.m[S::prevSegmentOffset] = x;
            g.m[S::segmentListPointer] = g.inc(g.m[S::segmentListPointer]);
            g.m[S::segmentCounter] = g.inc(g.m[S::segmentCounter]);
            g.y = g.nz(g.m[S::segmentCounter]);
            g.cmp(g.y, 18);
            if g.c {
                return;
            }
            g.m[S::T] = g.nz(g.m[S::segmentStep + g.y as usize]);
            g.c = true;
            let xnz = g.nz(x);
            let mut a = g.sbc(xnz, g.m[S::segmentOffset]);
            g.cmp(a, g.m[S::T]);
            if g.c {
                a = g.nz(x);
            } else {
                g.c = false;
                let xnz2 = g.nz(x);
                a = g.adc(xnz2, 120);
            }
            g.c = true;
            g.a = g.sbc(a, g.m[S::T]);
            g.x = g.nz(g.a);
            step = "gseg1";
        }
    }
}

/// Move the computer drivers' cars: change each car's speed for the
/// track section and race conditions, move it along the track, and steer
/// it along its racing line.
pub fn MoveCars(g: &mut GameState) {
    g.a = g.nz(g.m[S::raceStarting]);
    if g.n {
        return;
    }
    let mut x = g.nz(20);
    let mut y = g.y;
    let mut step = "mcar20";
    loop {
        if step == "mcar1" {
            g.a = g.nz(g.m[S::carStatus + x as usize]);
            step = if g.n { "mcar8" } else { "flag" };
        }
        if step == "flag" {
            y = g.nz(g.m[S::objTrackSection + x as usize]);
            let mut a = g.nz(g.m[S::trackSectionFlag + y as usize]);
            if g.n {
                let sp = g.nz(g.m[S::carSpeedHi + x as usize]);
                g.cmp(sp, g.m[S::carSectionSpeed + x as usize]);
                step = if g.c { "mcar11" } else { "mcar3" };
            } else {
                a = g.lsr(a);
                if g.c {
                    step = "mcar3";
                } else {
                    a = g.nz(g.m[S::trackDriverSpeed + y as usize]);
                    g.m[S::carSectionSpeed + x as usize] = a;
                    g.c = false;
                    a = g.sbc(a, g.m[S::carSpeedHi + x as usize]);
                    if g.c {
                        step = "mcar3";
                    } else {
                        let s1 = g.lsr(a);
                        let s2 = g.lsr(s1);
                        a = g.nz(s2 | 0xC0);
                        g.m[S::T] = a;
                        g.c = true;
                        a = g.sbc(
                            g.m[S::objSectionSegmt + x as usize],
                            g.m[S::trackSectionTurn + y as usize],
                        );
                        if g.c {
                            step = "mcar11";
                        } else {
                            g.cmp(a, g.m[S::T]);
                            step = if g.c { "mcar8" } else { "mcar3" };
                        }
                    }
                }
            }
            g.a = a;
        }
        if step == "mcar3" {
            let mut a = g.nz(g.m[S::carSpeedHi + x as usize]);
            g.cmp(a, 60);
            if !g.c {
                a = g.nz(22);
            }
            g.m[S::T] = a;
            let st = g.nz(g.m[S::carStatus + x as usize]);
            a = g.nz(st & 0x40);
            if !g.z {
                a = g.nz(5);
            }
            g.c = false;
            a = g.adc(a, g.m[S::driverSpeed + x as usize]);
            g.bit(a, g.m[S::raceStarted]);
            if g.n {
                a = g.sbc(a, g.m[S::trackRaceSlowdown]);
            }
            y = g.nz(0);
            g.c = true;
            a = g.sbc(a, g.m[S::T]);
            if !g.c {
                y = g.dec(y);
            }
            g.m[S::U] = y;
            // mcar9 carries on with this A (the speed change)
            g.a = a;
            step = "mcar9";
        }
        if step == "mcar8" {
            g.m[S::U] = g.nz(0xFF);
            g.a = g.nz(0);
            step = "mcar9";
        }
        if step == "mcar9" {
            let mut a = g.a;
            a = g.asl(a);
            g.m[S::U] = g.rol(g.m[S::U]);
            a = g.asl(a);
            g.m[S::U] = g.rol(g.m[S::U]);
            g.c = false;
            g.m[S::carSpeedLo + x as usize] = g.adc(a, g.m[S::carSpeedLo + x as usize]);
            let u = g.nz(g.m[S::U]);
            a = g.adc(u, g.m[S::carSpeedHi + x as usize]);
            g.cmp(a, 190);
            if g.c {
                a = g.nz(0);
                g.m[S::carSpeedLo + x as usize] = 0;
            }
            g.m[S::carSpeedHi + x as usize] = a;
            step = "mcar11";
        }
        if step == "mcar11" {
            g.a = g.nz(1);
            g.m[S::V] = 1;
            loop {
                g.c = false;
                let sp = g.nz(g.m[S::carSpeedHi + x as usize]);
                g.a = g.adc(sp, g.m[S::carProgress + x as usize]);
                g.m[S::carProgress + x as usize] = g.a;
                if g.c {
                    g.x = x;
                    g.y = y;
                    MoveObjectForward(g);
                    x = g.x;
                    y = g.y;
                }
                g.m[S::V] = g.dec(g.m[S::V]);
                if g.n {
                    break;
                }
            }
            let st = g.nz(g.m[S::objectStatus + x as usize]);
            let mut a = g.asl(st);
            if g.c {
                step = "mcar20";
            } else if g.n {
                step = "mcar17";
            } else {
                step = "mcar17";
                let cs = g.nz(g.m[S::carSteering + x as usize]);
                if g.nz(cs & 0x40) != 0 {
                    g.nz(g.m[S::carRacingLine + x as usize] ^ g.m[S::carSteering + x as usize]);
                    if g.n {
                        a = g.nz(g.m[S::carRacingLine + x as usize]);
                        if g.n {
                            g.cmp(a, 236);
                            if g.c {
                                g.m[S::carRacingLine + x as usize] =
                                    g.dec(g.m[S::carRacingLine + x as usize]);
                                step = "mcar20";
                            } else {
                                g.cmp(a, 226);
                                step = if !g.c { "mcar17" } else { "mcar20" };
                            }
                        } else {
                            g.cmp(a, 20);
                            if !g.c {
                                g.m[S::carRacingLine + x as usize] =
                                    g.inc(g.m[S::carRacingLine + x as usize]);
                                step = "mcar20";
                            } else {
                                g.cmp(a, 30);
                                step = if !g.c { "mcar20" } else { "mcar17" };
                            }
                        }
                    }
                }
            }
            g.a = a;
        }
        if step == "mcar17" {
            let cs = g.nz(g.m[S::carSteering + x as usize]);
            let mut a = g.nz(cs & 0xBF);
            g.c = false;
            if g.n {
                let flipped = g.nz(a ^ 0x7F);
                a = g.adc(flipped, g.m[S::carRacingLine + x as usize]);
                if g.c {
                    g.m[S::carRacingLine + x as usize] = a;
                }
            } else {
                a = g.adc(a, g.m[S::carRacingLine + x as usize]);
                if !g.c {
                    g.m[S::carRacingLine + x as usize] = a;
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
            g.cmp(x, g.m[S::currentPlayer]);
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
pub fn GetTrackAndMarkers(g: &mut GameState) {
    g.a = g.nz(0);
    g.m[S::horizonLine] = 0;
    GetSectionAngles(g);
    g.a = g.nz(255);
    g.m[S::edgeDistanceHi] = g.a;
    g.a = g.nz(13);
    g.m[S::edgeSegmentNumber] = g.a;
    g.a = g.nz(0);
    GetSegmentDetails(g);
    g.a = g.nz(6);
    GetSegmentAngles(g);
    g.a = g.nz(g.m[S::segmentListPointer]);
    g.m[S::segmentListRight] = g.a;
    g.a = g.nz(0x80);
    GetSegmentDetails(g);
    g.a = g.nz(46);
    GetSegmentAngles(g);
    let mut a = g.nz(g.m[S::horizonListIndex]);
    g.cmp(a, 40);
    if g.c {
        g.c = true;
        a = g.sbc(a, 40);
        g.m[S::horizonListIndex] = a;
    }
    let y = g.nz(a);
    g.m[S::prevHorizonIndex] = y;
    let mut a = g.nz(g.m[S::horizonLine]);
    g.cmp(a, 79);
    if g.c {
        a = g.nz(78);
        g.m[S::horizonLine] = a;
    }
    g.m[S::yVergeRight + y as usize] = a;
    if g.code(S::gtrm2 + 3) == 0x20 {
        g.a = a;
        g.y = y;
        let target = g.code16(S::gtrm2 + 4) as usize;
        crate::game::extra_tracks::call_at(g, target);
    } else {
        g.m[S::yVergeLeft + y as usize] = a;
        g.y = y;
    }
    gtrm2_plus6(g);
}

/// GetTrackAndMarkers from gtrm2+6 (also called by the extra tracks'
/// HookFlattenHills).
pub fn gtrm2_plus6(g: &mut GameState) {
    let y = g.y as usize;
    g.c = true;
    g.a = g.sbc(g.m[S::xVergeRightHi + y], g.m[S::xVergeLeftHi + y]);
    g.jsr_site(S::gtrm2 + 13, Absolute8Bit);
    if g.code(S::gtrm2 + 16) != 0xEA {
        g.a = g.lsr(g.a);
    }
    g.m[S::horizonTrackWidth] = g.a;
}

/// Build the car of the driver in race position X if it is within 40
/// segments ahead, steering it as the track demands; otherwise hide it.
pub fn BuildVisibleCar(g: &mut GameState) {
    let a = g.nz(g.m[S::driversInOrder + g.x as usize]);
    g.m[S::thisDriver] = a;
    g.m[S::objectNumber] = a;
    g.x = g.nz(a);
    g.y = g.nz(23);
    g.c = true;
    CompareSegments(g);
    let mut hide = true;
    if !g.c {
        g.nz(g.a ^ g.m[S::directionFacing]);
        if !g.n {
            g.a = g.nz(g.m[S::T]);
            Absolute8Bit(g);
            g.m[S::T] = g.a;
            g.cmp(g.a, 40);
            hide = g.c;
        }
    }
    if hide {
        HideObject(g);
        return;
    }
    let mut a = g.asl(g.a);
    g.c = false;
    let sum = g.adc(a, g.m[S::T]);
    a = g.nz(sum ^ 0xFF);
    g.c = true;
    a = g.adc(a, g.m[S::frontSegmentIndex]);
    if g.n {
        g.c = false;
        a = g.adc(a, 120);
    }
    g.y = g.nz(a);
    let x = g.x as usize;
    let st = g.nz(g.m[S::carStatus + x]);
    g.a = g.nz(st & 0x10);
    if g.z {
        g.a = g.nz(g.m[S::carSpeedHi + x]);
        g.cmp(g.a, 50);
        if g.c {
            g.a = g.nz(g.m[S::segmentSteering + g.y as usize]);
            g.m[S::carSteering + x] = g.a;
        }
    }
    BuildCarObjects(g);
}

fn car_axis(g: &mut GameState, x: usize) {
    g.m[S::V] = g.nz(0);
    g.a = g.m[S::V];
    let a = g.nz(g.m[S::VV + x]);
    if g.n {
        g.c = false;
        let neg = g.nz(a ^ 0xFF);
        g.a = g.adc(neg, 1);
        Multiply8x8(g);
        g.c = false;
        let neg2 = g.nz(g.a ^ 0xFF);
        g.a = g.adc(neg2, 1);
        if !g.c {
            g.m[S::V] = g.dec(g.m[S::V]);
        }
    } else {
        g.a = a;
        Multiply8x8(g);
    }
}

/// Work out the 3D coordinates of driver X's car from its progress
/// along segment Y / 3 and its racing line, and its angles; for the car
/// just ahead of us, close up, build its four objects.
pub fn BuildCarObjects(g: &mut GameState) {
    let mut y = g.y;
    let a = g.nz(g.m[S::segmentVector + y as usize]);
    g.m[S::vectorNumber] = a;
    g.m[S::T] = y;
    let yi = g.nz(a) as usize;
    g.m[S::TT] = g.nz(g.m[S::carProgress + g.x as usize]);
    g.m[S::UU] = g.nz(g.m[S::carRacingLine + g.x as usize]);
    g.m[S::VV] = g.nz(g.m[S::xTrackSegmentI + yi]);
    g.m[S::VV + 1] = g.nz(g.m[S::yTrackSegmentI + yi]);
    g.m[S::VV + 2] = g.nz(g.m[S::zTrackSegmentI + yi]);
    let mut x = g.nz(0);
    g.m[S::U] = g.nz(g.m[S::TT]);
    y = g.nz(g.m[S::T]);
    loop {
        g.x = x;
        car_axis(g, x as usize);
        g.c = false;
        g.m[S::xCoord2Lo + x as usize] = g.adc(g.a, g.m[S::xSegmentCoordILo + y as usize]);
        let mut a = g.nz(g.m[S::xSegmentCoordIHi + y as usize]);
        let saved = g.php();
        g.cmp(x, 1);
        if g.z {
            a = g.nz(a & g.code(S::bcar3 + 16));
        }
        g.plp(saved);
        g.m[S::xCoord2Hi + x as usize] = g.adc(a, g.m[S::V]);
        y = g.inc(y);
        x = g.inc(x);
        g.cmp(x, 3);
        if g.z {
            break;
        }
    }
    // Part 2: out across the track by the racing line, and up off it
    let vy = g.nz(g.m[S::vectorNumber]) as usize;
    g.m[S::VV] = g.nz(g.m[S::xTrackSegmentO + vy]);
    g.m[S::VV + 2] = g.nz(g.m[S::zTrackSegmentO + vy]);
    let mut x = g.nz(0);
    g.m[S::U] = g.nz(g.m[S::UU]);
    loop {
        g.x = x;
        car_axis(g, x as usize);
        let mut a = g.asl(g.a);
        g.m[S::V] = g.rol(g.m[S::V]);
        a = g.asl(a);
        g.m[S::V] = g.rol(g.m[S::V]);
        g.c = false;
        g.m[S::xCoord2Lo + x as usize] = g.adc(a, g.m[S::xCoord2Lo + x as usize]);
        let hi = g.nz(g.m[S::xCoord2Hi + x as usize]);
        g.m[S::xCoord2Hi + x as usize] = g.adc(hi, g.m[S::V]);
        let x1 = g.inc(x);
        x = g.inc(x1);
        g.cmp(x, 4);
        if g.z {
            break;
        }
    }
    g.c = false;
    let y2lo = g.nz(g.m[S::yCoord2Lo]);
    g.a = g.adc(y2lo, 144);
    g.m[S::yCoord2Lo] = g.a;
    if g.c {
        g.m[S::yCoord2Hi] = g.inc(g.m[S::yCoord2Hi]);
    }
    // Part 3: its angles, and its four objects if it is the car just ahead
    g.x = x;
    g.y = vy as u8;
    g.a = g.nz(4);
    GetObjectAngles_minus2(g);
    let x = g.nz(g.m[S::thisDriver]);
    g.x = x;
    let a = g.nz(g.m[S::objectDistanceHi]);
    g.cmp(a, 3);
    if g.c {
        g.cmp(a, 5);
        if g.c {
            let st = g.nz(g.m[S::objectStatus + x as usize]);
            if !g.n {
                g.m[S::objectStatus + x as usize] = g.inc(g.m[S::objectStatus + x as usize]);
                g.a = st;
                return;
            }
        }
        g.a = a;
        g.x = g.nz(g.m[S::thisDriver]);
        return;
    }
    g.a = g.nz(g.m[S::thisPosition]);
    g.cmp(g.a, g.m[S::positionAhead]);
    if g.z {
        g.nz(g.m[S::objectStatus + x as usize]);
        if !g.n {
            g.m[S::objectStatus + x as usize] = g.dec(g.m[S::objectStatus + x as usize]);
        }
        g.y = g.nz(g.m[S::vectorNumber]);
        GetSegmentVector(g);
        HalveCoordinate(g);
        g.y = g.nz(0xFD);
        g.x = g.nz(0xFA);
        AddVectors(g);
        HalveCoordinate(g);
        g.x = g.nz(0xF4);
        AddVectors(g);
        HalveCoordinate(g);
        g.x = g.nz(0xFD);
        AddVectors(g);
        for (number, kind, coord) in [(20u8, 2u8, None), (21u8, 1u8, Some(0xF4u8)), (22u8, 0u8, Some(0xFAu8))] {
            g.a = g.nz(number);
            g.m[S::objectNumber] = g.a;
            g.a = g.nz(kind);
            if let Some(c) = coord {
                g.x = g.nz(c);
                GetObjectAngles(g);
            } else {
                GetObjectAngles_minus2(g);
            }
        }
    }
    g.x = g.nz(g.m[S::thisDriver]);
}

/// Build the player's car: its 3D coordinates (copied to xPlayerCoord)
/// from its own segment, then its yaw angle from the segment ahead.
pub fn BuildPlayerCar(g: &mut GameState) {
    g.x = g.nz(g.m[S::currentPlayer]);
    g.m[S::thisDriver] = g.x;
    g.m[S::objectNumber] = g.x;
    g.y = g.nz(g.m[S::playerSegmentIndex]);
    BuildCarObjects(g);
    let mut x = 2u8;
    loop {
        g.m[S::xPlayerCoordHi + x as usize] = g.nz(g.m[S::xCoord2Lo + x as usize]);
        g.m[S::xPlayerCoordTop + x as usize] = g.nz(g.m[S::xCoord2Hi + x as usize]);
        x = g.dec(x);
        if g.n {
            break;
        }
    }
    g.c = false;
    let pseg = g.nz(g.m[S::playerSegmentIndex]);
    let mut a = g.adc(pseg, 3);
    g.cmp(a, 120);
    if g.c {
        a = g.nz(0);
    }
    g.y = g.nz(a);
    g.x = g.nz(g.m[S::thisDriver]);
    BuildCarObjects(g);
    g.m[S::playerYawAngleLo] = g.nz(g.m[S::objYawAngleLo + g.x as usize]);
    let yaw_hi = g.nz(g.m[S::objYawAngleHi + g.x as usize]);
    g.a = g.nz(yaw_hi ^ g.m[S::directionFacing]);
    g.m[S::playerYawAngleHi] = g.a;
}

/// If there has been contact with another car (processContact), push
/// that car off the track if it was hard enough during a race, speed it up
/// if it was behind us, and squeal the tyres with a yaw push in the
/// direction of the contact.
pub fn ProcessContact(g: &mut GameState) {
    g.a = g.nz(g.m[S::processContact]);
    if g.z {
        return;
    }
    g.a = g.nz(0);
    g.m[S::processContact] = g.a;
    g.c = true;
    g.m[S::V] = g.ror(g.m[S::V]);
    g.c = true;
    g.a = g.sbc(37, g.m[S::objectDistanceLo]);
    if !g.c {
        g.a = g.nz(5);
    }
    g.a = g.asl(g.a);
    g.m[S::U] = g.a;
    g.x = g.nz(g.m[S::collisionDriver]);
    g.y = g.nz(g.m[S::currentPlayer]);
    g.cmp(g.a, 40);
    if g.c {
        g.a = g.nz(g.m[S::raceStarted]);
        if g.n {
            g.jsr(PushCarOffTrack);
        }
    }
    g.c = true;
    g.a = g.sbc(g.m[S::objYawAngleHi + g.x as usize], g.m[S::playerYawAngleHi]);
    let s1 = g.asl(g.a);
    g.a = g.asl(s1);
    let saved = g.php();
    g.a = g.nz(g.m[S::carSpeedHi + g.y as usize]);
    g.cmp(g.x, 20);
    if !g.c {
        g.cmp(g.a, g.m[S::carSpeedHi + g.x as usize]);
        let mut speed_up = g.c;
        if !speed_up {
            g.a = g.nz(g.m[S::carSpeedHi + g.x as usize]);
            speed_up = g.z;
        }
        if speed_up {
            g.a = g.adc(g.a, 11);
            g.m[S::carSpeedHi + g.x as usize] = g.a;
        }
    }
    g.jsr(Multiply8x8);
    g.cmp(g.a, 16);
    if g.c {
        g.a = g.nz(16);
    }
    g.plp(saved);
    g.jsr(Absolute16Bit);
    SquealTyres(g);
}

/// Move the cars round the track, build the visible ones and draw them
/// (or, in qualifying with no cars, pause for the same time).
pub fn MoveAndDrawCars(g: &mut GameState) {
    g.a = g.nz(g.m[S::qualifyingTime]);
    if g.n {
        Delay(g);
        return;
    }
    g.x = g.nz(g.m[S::positionBehind]);
    g.y = g.nz(g.m[S::driversInOrder + g.x as usize]);
    g.a = g.nz(g.m[S::objectStatus + g.y as usize] & 0b0111_1111);
    g.m[S::objectStatus + g.y as usize] = g.a;
    g.jsr(MoveCars);
    g.jsr(ProcessOvertaking);
    g.jsr(HideAllCars);
    g.jsr(SetPlayerPositions);
    g.x = g.nz(g.m[S::currentPosition]);
    g.y = g.nz(5);
    loop {
        g.bit(g.a, g.m[S::directionFacing]);
        if g.n {
            g.jsr(GetPositionBehind);
        } else {
            g.jsr(GetPositionAhead);
        }
        g.m[S::thisDriverNumber] = g.y;
        g.m[S::thisPosition] = g.x;
        g.jsr(BuildVisibleCar);
        g.x = g.nz(g.m[S::thisPosition]);
        g.y = g.nz(g.m[S::thisDriverNumber]);
        g.y = g.dec(g.y);
        if g.n {
            break;
        }
    }
    g.jsr(DrawCars);
    g.x = g.nz(g.m[S::positionBehind]);
    g.jsr(BuildVisibleCar);
}

/// Turn the player round to face the other way, and rebuild X segments
/// of the track segment buffer in the new direction.
pub fn TurnPlayerAround(g: &mut GameState) {
    g.a = g.nz(g.m[S::directionFacing] ^ 0b1000_0000);
    g.m[S::directionFacing] = g.a;
    g.jsr_site(S::TurnPlayerAround + 6, UpdateCurveVector);
    g.m[S::segmentCounter] = g.x;
    loop {
        g.jsr(GetTrackSegment);
        g.m[S::segmentCounter] = g.dec(g.m[S::segmentCounter]);
        if g.z {
            break;
        }
    }
}

/// Turn the player round (the car has spun to face the other way).
pub fn ChangeDirection(g: &mut GameState) {
    g.a = g.nz(6);
    g.m[S::sectionListValid] = g.a;
    g.x = g.nz(64);
    g.m[S::debugSpinning] = g.x;
    g.jsr(TurnPlayerAround);
    g.a = g.nz(0);
    g.m[S::debugSpinning] = g.a;
}

/// Move the player forward a segment, and add a segment to the front
/// of the track segment buffer (falls into GetTrackSegment).
pub fn MovePlayerForward(g: &mut GameState) {
    g.c = false;
    g.jsr(MovePlayer);
    GetTrackSegment(g);
}

/// Move the player back a segment, rebuilding the track segment buffer
/// by turning round twice.
pub fn MovePlayerBack(g: &mut GameState) {
    g.c = true;
    g.jsr(MovePlayer);
    g.x = g.nz(40);
    g.m[S::resetSectionList] = g.x;
    g.jsr(TurnPlayerAround);
    g.x = g.nz(39);
    g.jsr(TurnPlayerAround);
    g.a = g.nz(0);
    g.m[S::resetSectionList] = g.a;
}

/// Turn the player round if the car is now facing the other way along
/// the track, or else move forward or back a segment if needed.
pub fn MovePlayerSegment(g: &mut GameState) {
    g.c = true;
    g.a = g.sbc(g.m[S::playerHeading], g.m[S::spinYawAngleTop]);
    if g.n {
        g.a = g.nz(g.a ^ 0xFF);
    }
    g.a = g.asl(g.a);
    g.cmp(g.a, 128);
    g.a = g.nz(g.a ^ g.m[S::directionFacing]);
    if g.n {
        if g.c {
            g.a = g.nz(g.a ^ 0b0111_1111);
        }
        g.cmp(g.a, 252);
        if !g.c {
            g.jsr(ChangeDirection);
            return;
        }
    }
    g.a = g.nz(g.m[S::edgeSegmentNumber]);
    g.cmp(g.a, 12);
    if g.z || !g.c {
        if !g.z {
            g.jsr_site(S::mpla4 - 3, MovePlayerForward);
        }
        g.bit(g.a, g.m[S::playerPastSegment]);
        if g.n {
            g.jsr(MovePlayerForward);
        }
        return;
    }
    g.cmp(g.a, g.code(S::mpla5 + 1));
    if !g.c {
        return;
    }
    if !g.z {
        g.jsr(MovePlayerBack);
    }
    g.jsr_site(S::mpla6, MovePlayerBack);
}

/// Place the cars on the starting grid, in the order of driversInOrder
/// with gaps of A segments, and build the track segment buffer for the
/// player's position.
pub fn PlaceCarsOnTrack(g: &mut GameState) {
    g.m[S::V] = g.a;
    g.c = true;
    g.m[S::updateLapTimes] = g.ror(g.m[S::updateLapTimes]);
    loop {
        g.x = g.nz(19);
        loop {
            g.jsr(MoveObjectForward);
            g.x = g.dec(g.x);
            if g.n {
                break;
            }
        }
        g.a = g.nz(g.m[S::objectSegmentLo] | g.m[S::objectSegmentHi]);
        if g.z {
            break;
        }
    }
    g.a = g.nz(0xFF);
    g.m[S::G] = g.a;
    loop {
        g.m[S::G] = g.inc(g.m[S::G]);
        g.x = g.nz(g.m[S::G]);
        g.cmp(g.x, 20);
        if !g.c {
            loop {
                g.a = g.nz(g.m[S::V]);
                g.m[S::W] = g.a;
                loop {
                    g.a = g.nz(g.x);
                    let saved_x = g.a;
                    g.a = g.nz(g.m[S::driversInOrder + g.x as usize]);
                    g.x = g.nz(g.a);
                    g.jsr(MoveObjectBack);
                    g.a = g.nz(saved_x);
                    g.x = g.nz(g.a);
                    g.m[S::W] = g.dec(g.m[S::W]);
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
    loop {
        g.x = g.nz(23);
        g.jsr(MoveObjectForward);
        g.y = g.nz(23);
        g.x = g.nz(g.m[S::currentPlayer]);
        g.c = true;
        g.jsr(CompareSegments);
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
    g.m[S::V] = g.a;
    g.m[S::segmentCounter] = g.a;
    loop {
        g.jsr(MoveObjectBack);
        g.m[S::V] = g.dec(g.m[S::V]);
        if g.z {
            break;
        }
    }
    loop {
        g.m[S::segmentCounter] = g.inc(g.m[S::segmentCounter]);
        g.jsr(MoveObjectBack);
        if g.c {
            break;
        }
    }
    g.a = g.nz(80);
    g.y = g.nz(19);
    loop {
        g.x = g.nz(g.m[S::driversInOrder + g.y as usize]);
        g.a = g.nz(g.a ^ 0xFF);
        g.m[S::carRacingLine + g.x as usize] = g.a;
        g.y = g.dec(g.y);
        if g.n {
            break;
        }
    }
    g.a = g.nz(0);
    g.m[S::frontSegmentIndex] = g.a;
    loop {
        g.jsr(GetTrackSegment);
        g.m[S::segmentCounter] = g.dec(g.m[S::segmentCounter]);
        if g.z {
            break;
        }
    }
    g.m[S::updateLapTimes] = g.lsr(g.m[S::updateLapTimes]);
}
