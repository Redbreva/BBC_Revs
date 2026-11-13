#![allow(non_snake_case)]

use crate::game::keyboard::ScanKeyboard;
use crate::game::maths::{
    Absolute16Bit, Absolute8Bit, GetRotationMatrix, Multiply16x16, Multiply8x16,
    Multiply8x16Signed, Multiply8x8, MultiplyBy1Point5, Negate16Bit, Negate16Bit_plus2, Scale16Bit,
};
use crate::game::sound::{FlushSoundBuffer, MakeSound, MakeSound_minus3};
use crate::game::track_geometry::MultiplyHeight;
use crate::state::GameState;
use crate::symbols as S;

/// Scale the wing settings (0 to 40) to the range 90 to 218, and set
/// wingBalance = 60 + (rearWingSetting * 3 + frontWingSetting) / 2.
pub fn ScaleWingSettings(g: &mut GameState) {
    for x in [1usize, 0usize] {
        g.x = x as u8;
        let a = g.asl(g.m[S::frontWingSetting + x]);
        let a = g.asl(a);
        g.m[S::U] = a;
        g.a = g.m[S::wingScaleFactor + x];
        Multiply8x8(g);
        g.c = false;
        g.a = g.adc(g.a, 90);
        g.m[S::wingSetting + x] = g.a;
    }
    g.x = 0xFF;
    let a = g.asl(g.m[S::rearWingSetting]);
    let a = g.adc(a, g.m[S::rearWingSetting]);
    let a = g.adc(a, g.m[S::frontWingSetting]);
    let a = g.lsr(a);
    g.a = g.adc(a, 60);
    g.m[S::wingBalance] = g.a;
}

/// Set the rev counter to A plus a random 0 to 7 (the needle throbs), and
/// zero the engine torque.
pub fn ThrobRevsNoTorque(g: &mut GameState) {
    g.m[S::T] = g.a;
    g.c = false;
    let rand = g.sheila(0x68) & 7;
    g.a = g.adc(rand, g.m[S::T]);
    SetRevsNoTorque(g);
}

/// Set revCount and revsOnGearChange to A, and zero the engine torque.
pub fn SetRevsNoTorque(g: &mut GameState) {
    g.m[S::revCount] = g.a;
    g.m[S::revsOnGearChange] = g.a;
    ZeroEngineTorque(g);
}

/// Zero the engine torque.
pub fn ZeroEngineTorque(g: &mut GameState) {
    g.a = 0;
    SetEngineTorque(g);
}

/// Set engineTorque = A and soundRevTarget = revCount + 25.
pub fn SetEngineTorque(g: &mut GameState) {
    g.m[S::engineTorque] = g.a;
    g.c = false;
    g.a = g.adc(g.m[S::revCount], 25);
    g.m[S::soundRevTarget] = g.a;
}

/// Add (U T) to the 16-bit variable (xPlayerSpeedTop xPlayerSpeedHi),Y.
pub fn AddCoords(g: &mut GameState) {
    let y = g.y as usize;
    g.c = false;
    g.m[S::xPlayerSpeedHi + y] = g.adc(g.m[S::xPlayerSpeedHi + y], g.m[S::T]);
    g.a = g.adc(g.m[S::xPlayerSpeedTop + y], g.m[S::U]);
    g.m[S::xPlayerSpeedTop + y] = g.a;
}

/// Subtract (U T) from the 16-bit variable at offset Y if the N flag is
/// clear on entry, or add it if N is set.
pub fn SubtractCoords(g: &mut GameState) {
    if !g.n {
        Negate16Bit_plus2(g);
        g.m[S::U] = g.a;
    }
    AddCoords(g);
}

/// Multiply the signed 16-bit variable at offset N by the sign-magnitude
/// variable at offset X, and store the result in the variable at offset K.
/// Bit 7 of A negates the result; bit 6 adds it to variable K instead of
/// overwriting it.
pub fn MultiplyCoords(g: &mut GameState) {
    g.y = g.m[S::N];
    g.m[S::H] = g.a;
    mcoo1(g);
}

/// As MultiplyCoords, with the first variable's offset in Y, the
/// operation in H and the result variable's offset in A.
pub fn MultiplyCoords_plus7(g: &mut GameState) {
    g.m[S::K] = g.a;
    mcoo1(g);
}

fn mcoo1(g: &mut GameState) {
    let y = g.y as usize;
    let x = g.x as usize;
    g.m[S::PP] = g.m[S::xPlayerSpeedHi + y];
    g.m[S::QQ] = g.m[S::xPlayerSpeedTop + y];
    g.m[S::RR] = g.m[S::sinYawAngleLo + x];
    g.m[S::SS] = g.m[S::sinYawAngleHi + x];
    Multiply16x16(g);
    g.m[S::U] = g.a;
    g.y = g.m[S::K];
    let ky = g.y as usize;
    g.bit(g.a, g.m[S::H]);
    if g.v {
        AddCoords(g);
    } else {
        g.m[S::xPlayerSpeedHi + ky] = g.m[S::T];
        g.a = g.nz(g.m[S::U]);
        g.m[S::xPlayerSpeedTop + ky] = g.a;
    }
}

/// Add the steering force to the speed variable at offset X (8 or 10).
pub fn AddSteeringForce(g: &mut GameState) {
    let x = g.x as usize;
    g.c = false;
    g.m[S::xPlayerSpeedHi + x] = g.adc(g.m[S::xPlayerSpeedHi + x], g.m[S::xSteeringForceLo]);
    g.a = g.adc(g.m[S::xPlayerSpeedTop + x], g.m[S::xSteeringForceHi]);
    g.m[S::xPlayerSpeedTop + x] = g.a;
}

/// Set variable G to (A T) * abs(H) if the throttle is being applied,
/// otherwise to max((A T), (NN MM)) * abs(H).
pub fn ApplyLimitThrottle(g: &mut GameState) {
    g.y = g.dec(g.m[S::throttleBrakeState]);
    if g.z {
        lims1(g);
    } else {
        ApplyLimitAndSign(g);
    }
}

/// Set the tyre force variable at offset G to max((A T), (NN MM)), with
/// the sign in bit 7 of H applied.
pub fn ApplyLimitAndSign(g: &mut GameState) {
    g.cmp(g.a, g.m[S::NN]);
    if g.c {
        g.m[S::T] = g.m[S::MM];
        g.a = g.m[S::NN];
    }
    lims1(g);
}

/// Set the tyre force variable at offset G to (A T), with the sign in
/// bit 7 of H applied.
pub fn lims1(g: &mut GameState) {
    g.bit(g.a, g.m[S::H]);
    Absolute16Bit(g);
    g.y = g.m[S::G];
    let y = g.y as usize;
    g.m[S::xTyreForceNoseHi + y] = g.a;
    g.a = g.nz(g.m[S::T]);
    g.m[S::xTyreForceNoseLo + y] = g.a;
}

/// Set clutchEngaged to A, then work out the rev counter.
pub fn CalcRevsNoTorque_minus2(g: &mut GameState) {
    g.m[S::clutchEngaged] = g.a;
    CalcRevsNoTorque(g);
}

/// Work out the rev counter from the throttle when the engine is not
/// driving the wheels, and zero the engine torque.
pub fn CalcRevsNoTorque(g: &mut GameState) {
    let mut a = g.m[S::revCount];
    g.x = g.dec(g.m[S::throttleBrakeState]);
    if g.x == 0 {
        a = g.adc(a, 7);
        g.cmp(a, g.m[S::throttleBrake]);
        if !g.c {
            g.cmp(a, 140);
            if !g.c {
                g.a = a;
                SetRevsNoTorque(g);
                return;
            }
        }
    }
    g.cmp(a, 42);
    if g.c {
        g.a = g.sbc(a, 12);
    } else {
        g.a = g.nz(40);
    }
    ThrobRevsNoTorque(g);
}

/// Process the T key for starting the engine.
pub fn ProcessEngineStart(g: &mut GameState) {
    g.x = 0xDC;
    ScanKeyboard(g);
    if g.z {
        let rand = g.sheila(0x68);
        g.a = g.nz(rand & g.m[S::oddsOfEngineStart]);
        if g.a != 0 {
            ThrobRevsNoTorque(g);
            return;
        }
    } else {
        g.y = g.dec(g.m[S::gearNumber]);
        if g.z || g.nz(g.m[S::playerSpeedHi]) == 0 {
            g.a = g.nz(0);
            SetRevsNoTorque(g);
            return;
        }
        g.a = g.m[S::playerSpeedHi];
    }
    g.m[S::oddsOfEngineStart] = 7;
    g.m[S::engineStatus] = 0xFF;
    g.x = g.nz(0xFF);
    ThrobRevsNoTorque(g);
}

/// Bounce the car off the verge, by an amount that depends on speed.
pub fn ApplyVergeJump(g: &mut GameState) {
    g.a = g.m[S::playerSpeedHi];
    ApplyBounce(g);
}

/// Set yGravityDelta = A / 2 and yJumpHeight = A / 4, lift the car off
/// the track, kick the spin, and make the crash/contact sound.
pub fn ApplyBounce(g: &mut GameState) {
    let a = g.lsr(g.a);
    g.m[S::yGravityDelta] = a;
    g.m[S::yJumpHeight] = g.lsr(a);
    g.m[S::heightAboveTrack] = g.inc(g.m[S::heightAboveTrack]);
    g.c = true;
    g.m[S::spinYawAngleHi] = g.ror(g.m[S::spinYawAngleHi]);
    g.a = 4;
    MakeSound_minus3(g);
}

/// Set spinYawAngleTop to A and make the tyres squeal.
pub fn SquealTyres(g: &mut GameState) {
    g.m[S::spinYawAngleTop] = g.a;
    g.m[S::tyreSqueal] = 0x80;
    g.m[S::tyreSqueal + 1] = 0x80;
    g.a = 4;
    MakeSound_minus3(g);
}

/// xPlayerSpeed += xAcceleration << 5, zPlayerSpeed += zAcceleration << 3
/// and spinYawAngle += spinYawDelta << 3 (24-bit sums).
pub fn UpdateVelocity(g: &mut GameState) {
    for x in [2usize, 1usize, 0usize] {
        g.m[S::V] = if g.m[S::xAccelerationHi + x] & 0x80 != 0 {
            0xFF
        } else {
            0
        };
        g.m[S::T] = g.m[S::xAccelerationLo + x];
        let mut a = g.m[S::xAccelerationHi + x];
        let shifts = if x == 2 { 5 } else { 3 };
        for _ in 0..shifts {
            g.m[S::T] = g.asl(g.m[S::T]);
            a = g.rol(a);
            g.m[S::V] = g.rol(g.m[S::V]);
        }
        g.m[S::U] = a;
        g.c = false;
        g.m[S::xPlayerSpeedLo + x] = g.adc(g.m[S::xPlayerSpeedLo + x], g.m[S::T]);
        g.m[S::xPlayerSpeedHi + x] = g.adc(g.m[S::xPlayerSpeedHi + x], g.m[S::U]);
        g.a = g.adc(g.m[S::xPlayerSpeedTop + x], g.m[S::V]);
        g.m[S::xPlayerSpeedTop + x] = g.a;
    }
    g.y = 0;
    g.x = g.nz(0xFF);
}

/// xPlayerCoord += xPlayerSpeed * 2, zPlayerCoord += zPlayerSpeed * 2 and
/// playerYawAngle += spinYawAngle.
pub fn ApplyDeltas(g: &mut GameState) {
    for (x, y) in [(1usize, 2usize), (0usize, 0usize)] {
        g.m[S::V] = if g.m[S::xPlayerSpeedTop + x] & 0x80 != 0 {
            0xFF
        } else {
            0
        };
        g.m[S::T] = g.asl(g.m[S::xPlayerSpeedHi + x]);
        let a = g.rol(g.m[S::xPlayerSpeedTop + x]);
        g.m[S::V] = g.rol(g.m[S::V]);
        g.m[S::U] = a;
        // (no CLC in the original: the carry out of the shift is added in)
        g.m[S::xPlayerCoordLo + y] = g.adc(g.m[S::xPlayerCoordLo + y], g.m[S::T]);
        g.m[S::xPlayerCoordHi + y] = g.adc(g.m[S::xPlayerCoordHi + y], g.m[S::U]);
        g.m[S::xPlayerCoordTop + y] = g.adc(g.m[S::xPlayerCoordTop + y], g.m[S::V]);
    }
    g.x = 0xFF;
    g.y = 0xFE;
    g.c = false;
    g.m[S::playerYawAngleLo] = g.adc(g.m[S::playerYawAngleLo], g.m[S::spinYawAngleHi]);
    g.a = g.adc(g.m[S::playerYawAngleHi], g.m[S::spinYawAngleTop]);
    g.m[S::playerYawAngleHi] = g.a;
}

/// Rotate the car's velocity by the steering angle:
/// zVelocity += xVelocity * steering, xVelocity -= zVelocity * steering.
pub fn ApplySteeringSpeed(g: &mut GameState) {
    g.x = 2;
    g.y = 9;
    g.m[S::H] = 0x80;
    g.a = 14;
    MultiplyCoords_plus7(g);
    g.x = 2;
    g.y = 8;
    g.m[S::H] = 0x40;
    g.a = 9;
    MultiplyCoords_plus7(g);
    g.x = 8;
    AddSteeringForce(g);
}

/// Rotate the front tyre forces by the steering angle:
/// xTyreForceNose += zTyreForceNose * steering,
/// zTyreForceNose -= xTyreForceNose * steering.
pub fn ApplySteeringForce(g: &mut GameState) {
    g.x = 2;
    g.y = 12;
    g.m[S::H] = 0x00;
    g.a = 14;
    MultiplyCoords_plus7(g);
    g.x = 2;
    g.y = 10;
    g.m[S::H] = 0xC0;
    g.a = 12;
    MultiplyCoords_plus7(g);
    g.x = 10;
    AddSteeringForce(g);
}

/// xVelocity -= spinYawAngle * 0.34, xSpinVelocity = spinYawAngle * 0.52.
pub fn ApplySpinYaw(g: &mut GameState) {
    g.m[S::T] = g.m[S::spinYawAngleHi];
    g.y = 88;
    g.a = g.nz(g.m[S::spinYawAngleTop]);
    Multiply8x16Signed(g);
    g.m[S::U] = g.a;
    g.c = true;
    g.m[S::xVelocityLo] = g.sbc(g.m[S::xVelocityLo], g.m[S::T]);
    g.m[S::xVelocityHi] = g.sbc(g.m[S::xVelocityHi], g.m[S::U]);
    MultiplyBy1Point5(g);
    g.m[S::xSpinVelocityHi] = g.a;
    g.a = g.nz(g.m[S::T]);
    g.m[S::xSpinVelocityLo] = g.a;
}

/// Rotate the player's speed from world coordinates into the car's
/// frame: xVelocity, zVelocity = rotation of xPlayerSpeed, zPlayerSpeed.
pub fn RotateCoordToCar(g: &mut GameState) {
    g.y = 0;
    g.a = 8;
    g.x = 0xC0;
    RotateVector(g);
}

/// Rotate the player's acceleration from the car's frame into world
/// coordinates: xAcceleration, zAcceleration from xPlayerAccel, zPlayerAccel.
pub fn RotateCarToCoord(g: &mut GameState) {
    g.y = 6;
    g.a = 3;
    g.x = 0x40;
    RotateVector(g);
}

/// Rotate the two-axis variable at offset Y by the player's yaw angle
/// and store it at offset A; bit 7 of X gives the direction of rotation.
pub fn RotateVector(g: &mut GameState) {
    g.m[S::N] = g.y;
    g.m[S::K] = g.a;
    g.m[S::GG] = g.x;
    g.x = 1;
    g.a = 0x00;
    MultiplyCoords(g);
    g.x = 0;
    g.m[S::N] = g.m[S::N].wrapping_add(1);
    g.a = g.m[S::GG];
    MultiplyCoords(g);
    g.x = 1;
    g.m[S::K] = g.m[S::K].wrapping_add(1);
    g.a = 0x00;
    MultiplyCoords(g);
    g.x = 0;
    g.m[S::N] = g.m[S::N].wrapping_sub(1);
    g.a = g.m[S::GG] ^ 0x80;
    MultiplyCoords(g);
}

/// Apply the aerodynamic drag of the wings:
/// xPlayerAccel -= scaledSpeed * xPrevVelocityHi,
/// zPlayerAccel -= scaledSpeed * (wingBalance * playerSpeedHi + 2048),
/// where scaledSpeed is the speed, doubled on bumpy grass.
pub fn ApplyWingBalance(g: &mut GameState) {
    g.a = g.nz(g.m[S::xPrevVelocityHi]);
    Absolute8Bit(g);
    g.m[S::U] = g.a;
    g.cmp(g.a, g.m[S::playerSpeedHi]);
    if !g.c {
        g.a = g.m[S::playerSpeedHi];
    }
    g.y = g.m[S::bumpyGrassHeight];
    if g.y != 0 {
        g.a = g.asl(g.a);
    }
    g.m[S::W] = g.a;
    Multiply8x8(g);
    g.m[S::U] = g.a;
    g.y = 6;
    g.a = g.nz(g.m[S::xPrevVelocityHi]);
    SubtractCoords(g);

    g.m[S::U] = g.m[S::playerSpeedHi];
    g.a = g.m[S::wingBalance];
    Multiply8x8(g);
    g.c = false;
    g.m[S::V] = g.adc(g.a, 8);
    g.m[S::U] = g.m[S::W];
    Multiply8x16(g);
    g.y = 7;
    g.a = g.nz(g.m[S::zVelocityHi]);
    SubtractCoords(g);
}

/// Work out the driving or braking force for the front (X = 0) or rear
/// (X = 1) tyres, in (A T), with its sign in H and a limit in (NN MM).
/// Returns C set if there is no force (throttle on, front tyres).
pub fn GetTyreForces(g: &mut GameState) {
    let x = g.x;
    let xi = x as usize;
    g.c = false;
    g.a = g.adc(x, 2);
    g.m[S::G] = g.a;
    g.y = g.dec(g.m[S::throttleBrakeState]);
    let mut a: u8;
    if !g.z {
        g.y = 9;
        Scale16Bit(g);
        g.m[S::H] = g.m[S::zVelocityHi] ^ 0x80;
        a = g.m[S::wingForce + xi];
        g.cmp(x, 1);
        if !g.z {
            a = g.lsr(a);
            g.c = false;
            let sum = g.adc(a, g.m[S::wingForce + xi]);
            a = g.lsr(sum);
        }
    } else {
        g.cmp(x, 1);
        if !g.z {
            g.c = true;
            return;
        }
        g.m[S::H] = g.sbc(g.m[S::gearNumber], 1);
        a = g.m[S::engineTorque];
    }
    g.m[S::U] = a;
    g.a = g.m[S::throttleBrake];
    Multiply8x8(g);
    g.y = g.dec(g.m[S::throttleBrakeState]);
    if g.z {
        g.a = g.lsr(g.a);
        g.m[S::T] = g.ror(g.m[S::T]);
    }
    g.c = false;
}

/// Turn the four tyre forces into the car's acceleration and spin:
/// spinYawDelta = (xTyreForceNose - xTyreForceRear) * 0.3, all four forces
/// are divided by 4, and xPlayerAccel, zPlayerAccel =
/// (rear force * 1.5 + nose force) * 1.6.
pub fn ScaleTyreForces(g: &mut GameState) {
    g.y = 78;
    g.c = true;
    g.m[S::T] = g.sbc(g.m[S::xTyreForceNoseLo], g.m[S::xTyreForceRearLo]);
    g.a = g.sbc(g.m[S::xTyreForceNoseHi], g.m[S::xTyreForceRearHi]);
    Multiply8x16Signed(g);
    g.m[S::spinYawDeltaHi] = g.a;
    g.m[S::spinYawDeltaLo] = g.m[S::T];

    for _ in 0..2 {
        for x in [3usize, 2usize, 1usize, 0usize] {
            g.c = (g.m[S::xTyreForceNoseHi + x] >> 7) != 0;
            g.m[S::xTyreForceNoseHi + x] = g.ror(g.m[S::xTyreForceNoseHi + x]);
            g.m[S::xTyreForceNoseLo + x] = g.ror(g.m[S::xTyreForceNoseLo + x]);
        }
    }

    g.m[S::G] = 1;
    for x in [2usize, 0usize] {
        g.x = x as u8;
        g.m[S::T] = g.m[S::xTyreForceRearLo + x];
        g.m[S::U] = g.m[S::xTyreForceRearHi + x];
        MultiplyBy1Point5(g);
        g.m[S::U] = g.a;
        g.c = false;
        g.m[S::T] = g.adc(g.m[S::T], g.m[S::xTyreForceNoseLo + x]);
        g.y = 205;
        g.a = g.adc(g.m[S::U], g.m[S::xTyreForceNoseHi + x]);
        Multiply8x16Signed(g);
        g.m[S::T] = g.asl(g.m[S::T]);
        g.a = g.rol(g.a);
        g.y = g.m[S::G];
        let gy = g.y as usize;
        g.m[S::xPlayerAccelHi + gy] = g.a;
        g.m[S::xPlayerAccelLo + gy] = g.m[S::T];
        g.m[S::G] = g.m[S::G].wrapping_sub(1);
    }
    g.x = 0xFE;
    g.a = g.nz(g.m[S::zPlayerAccelHi]);
    g.m[S::zTyreForceBoth] = g.a;
}

/// Model the engine: work out the rev count from the road speed and gear
/// (or from the throttle when the clutch is not engaged), handle the clutch
/// after a gear change and at the race start, and look up the engine torque
/// from the power curve.
pub fn ApplyEngine(g: &mut GameState) {
    g.a = g.nz(g.m[S::engineStatus]);
    if g.z {
        ProcessEngineStart(g);
        return;
    }
    g.a = g.nz(g.m[S::heightAboveTrack]);
    if !g.z {
        CalcRevsNoTorque(g);
        return;
    }
    g.a = g.nz(g.m[S::gearChangeKey]);
    if g.n {
        CalcRevsNoTorque_minus2(g);
        return;
    }
    g.y = g.dec(g.m[S::gearNumber]);
    if g.z {
        CalcRevsNoTorque(g);
        return;
    }

    // revs = speed * gear ratio, keeping as much precision as will fit
    g.m[S::T] = g.m[S::playerSpeedLo];
    g.m[S::T] = g.asl(g.m[S::T]);
    let mut a = g.rol(g.m[S::playerSpeedHi]);
    let saved = g.php();
    if !g.n {
        g.m[S::T] = g.asl(g.m[S::T]);
        a = g.rol(a);
    }
    g.m[S::U] = a;
    g.x = g.m[S::gearNumber];
    g.a = g.m[S::trackGearRatio + g.x as usize];
    Multiply8x8(g);
    g.m[S::T] = g.asl(g.m[S::T]);
    a = g.rol(g.a);
    g.plp(saved);
    if g.n {
        g.m[S::T] = g.asl(g.m[S::T]);
        a = g.rol(a);
    }

    g.bit(a, g.m[S::clutchEngaged]);
    if g.n {
        let mut slipping = false;
        g.y = g.dec(g.m[S::throttleBrakeState]);
        if g.z {
            g.y = g.m[S::playerSpeedHi];
            g.cmp(g.y, 22);
            if !g.c {
                g.y = g.nz(g.m[S::raceStarting]);
                let compare = if !g.n {
                    true
                } else {
                    g.cmp(g.y, 160);
                    if g.z {
                        g.cmp(g.m[S::mainLoopCounterLo] & 63, 53);
                        g.nz(a);
                        g.c
                    } else {
                        false
                    }
                };
                if compare {
                    g.cmp(a, g.m[S::revsOnGearChange]);
                    slipping = !g.c;
                }
            }
        }
        if slipping {
            a = g.m[S::revsOnGearChange];
            g.cmp(a, 108);
            if g.c {
                a = g.sbc(a, 2);
                g.m[S::revsOnGearChange] = a;
            }
        } else {
            g.y = g.nz(0);
            g.m[S::clutchEngaged] = 0;
        }
    }

    g.m[S::revCount] = a;
    g.cmp(a, 170);
    if g.c {
        a = 170;
    }
    g.cmp(a, 3);
    if !g.c {
        g.m[S::engineStatus] = g.inc(g.m[S::engineStatus]);
        g.a = a;
        ZeroEngineTorque(g);
        return;
    }

    // The power curve, in four straight-line pieces over the rev range
    g.c = true;
    a = g.sbc(a, 66);
    if !g.n {
        g.cmp(a, 17);
    }
    if g.n || !g.c {
        a = g.asl(a);
        g.c = false;
        a = g.adc(a, 152);
    } else {
        let mut done = false;
        g.c = true;
        a = g.sbc(a, 17);
        g.cmp(a, 4);
        if !g.c {
            g.c = false;
            a = g.adc(a ^ 0xFF, 187);
            done = g.c;
        }
        if !done {
            g.c = true;
            a = g.sbc(a, 4);
            g.cmp(a, 5);
            if !g.c {
                let shifted = g.asl(a);
                let shifted = g.asl(shifted);
                g.c = false;
                a = g.adc(shifted ^ 0xFF, 183);
                done = g.c;
            }
        }
        if !done {
            g.c = true;
            a = g.sbc(a, 5);
            a = g.asl(a) ^ 0xFF;
            g.c = false;
            a = g.adc(a, 163);
        }
    }
    g.m[S::U] = a;
    g.a = g.m[S::trackGearPower + g.x as usize];
    Multiply8x8(g);
    SetEngineTorque(g);
}

/// Work out the downforce and braking grip of each end of the car for the
/// surface it is on, and make the car bump when it is on grass.
pub fn ApplyGrassOrTrack(g: &mut GameState) {
    let mut a = g.nz(0);
    g.y = g.m[S::throttleBrakeState];
    if g.y == 0 {
        a = g.nz(g.m[S::zTyreForceBoth]);
        let saved = g.php();
        a = g.lsr(a);
        a = g.lsr(a);
        a = g.lsr(a);
        g.plp(saved);
        if g.n {
            a = g.nz(a | 0xE0);
        }
    }
    g.m[S::H] = a;
    g.c = false;
    g.m[S::G] = g.adc(a ^ 0xFF, 1);
    g.m[S::U] = g.m[S::playerSpeedHi];
    let mut x = 0u8;
    let (left, right) = (g.scr[S::leftSurface], g.scr[S::rightSurface]);
    g.m[S::W] = left & right;
    if left == 0xFF || right == 0xFF {
        g.a = g.sheila(0x68);
        Multiply8x8(g);
        x = g.a & 7;
        if x == 0 {
            x = 1;
        }
        if g.m[S::bumpyGrassHeight] == 0 && g.m[S::heightAboveTrack] == 0 {
            g.bit(0, g.m[S::playerDrift]);
            if g.n {
                g.x = x;
                ApplyVergeJump(g);
            }
        }
    }
    g.m[S::bumpyGrassHeight] = x;

    for x in [1usize, 0usize] {
        g.x = x as u8;
        let mut a = g.m[S::playerSpeedHi];
        g.cmp(a, 53);
        if g.c {
            a = 53;
        }
        g.m[S::U] = a;
        g.a = g.m[S::wingSetting + x];
        Multiply8x8(g);
        g.bit(g.a, g.m[S::zVelocityHi]);
        Absolute8Bit(g);
        g.c = false;
        let mut a = g.adc(g.a, g.m[S::wingForceTrack + x]);
        g.m[S::U] = 243;
        g.y = g.m[S::W];
        if g.y == 0xFF {
            a = g.m[S::wingForceGrass + x];
        }
        g.c = false;
        g.a = g.adc(a, g.m[S::G + x]);
        g.m[S::wingForce + x] = g.a;
        Multiply8x8(g);
        g.m[S::wingForce95 + x] = g.a;
    }
    g.x = g.nz(0xFF);
}

/// The tyres X (0 = front, 1 = rear) are skidding: the sideways force is
/// capped at the grip available (wingForce95), opposing the sideways
/// velocity, and the driving or braking force is capped the same way.
pub fn ApplySkidForces(g: &mut GameState) {
    let x = g.x as usize;
    g.m[S::zTyreForceNoseHi + x] = 0;
    g.m[S::zTyreForceNoseLo + x] = 0;
    g.y = 8;
    Scale16Bit(g);
    g.m[S::H] = g.m[S::xVelocityHi] ^ 0x80;
    g.m[S::T] = 0;
    g.a = g.nz(g.m[S::wingForce95 + x]);
    g.m[S::G] = x as u8;
    ApplyLimitAndSign(g);
    GetTyreForces(g);
    if g.c {
        return;
    }
    g.cmp(g.a, g.m[S::wingForce95 + x]);
    if g.c {
        g.m[S::T] = 0;
        g.a = g.m[S::wingForce95 + x];
        ApplyLimitThrottle(g);
        g.y = g.dec(g.m[S::throttleBrakeState]);
        if g.z {
            g.cmp(x as u8, 0);
            if !g.z {
                g.a = g.nz(0);
                g.m[S::xTyreForceNoseHi + x] = 0;
                g.m[S::xTyreForceNoseLo + x] = 0;
            }
        }
    } else {
        ApplyLimitThrottle(g);
    }
}

/// The tyres X (0 = front, 1 = rear) are gripping: the sideways force is
/// -xVelocity << 5, plus the driving or braking force. If the combined force
/// reaches the grip available (wingForce), the tyres start to skid, which is
/// recorded by rotating a 1 into tyreSqueal.
pub fn ApplyTyreForces(g: &mut GameState) {
    let x = g.x as usize;
    g.m[S::T] = g.m[S::xVelocityLo];
    g.nz(g.m[S::T] | g.m[S::xVelocityHi]);
    let saved = g.php();
    g.a = g.m[S::xVelocityHi];
    Negate16Bit(g);
    for _ in 0..5 {
        g.m[S::T] = g.asl(g.m[S::T]);
        g.a = g.rol(g.a);
    }
    g.y = 0;
    g.m[S::xTyreForceNoseHi + x] = g.a;
    g.plp(saved);
    let mut overflowed = false;
    if !g.z {
        g.a = g.nz(g.a ^ g.m[S::xVelocityHi]);
        g.c = true;
        overflowed = !g.n;
    }
    if !overflowed {
        g.m[S::xTyreForceNoseLo + x] = g.m[S::T];
        GetTyreForces(g);
        if g.c {
            g.m[S::zTyreForceNoseLo] = 0;
            g.m[S::zTyreForceNoseHi] = 0;
            g.a = g.nz(g.m[S::xTyreForceNoseHi]);
            Absolute8Bit(g);
        } else {
            ApplyLimitThrottle(g);
            g.a = g.nz(g.m[S::zTyreForceNoseHi + x]);
            Absolute8Bit(g);
            g.m[S::T] = g.a;
            g.a = g.nz(g.m[S::xTyreForceNoseHi + x]);
            Absolute8Bit(g);
            g.cmp(g.a, g.m[S::T]);
            if g.c {
                g.m[S::T] = g.lsr(g.m[S::T]);
            } else {
                g.a = g.lsr(g.a);
            }
            g.c = false;
            g.a = g.adc(g.a, g.m[S::T]);
        }
        g.cmp(g.a, g.m[S::wingForce + x]);
        if g.z {
            g.c = false;
        }
    }
    g.m[S::tyreSqueal + x] = g.ror(g.m[S::tyreSqueal + x]);
}

/// Scale a car's heading within its segment (A = 0 to 63):
/// A < 26 gives 3 * A (doubled), 26 to 45 gives 4 * A + 52, otherwise A + 190.
pub fn ScaleCarInSegment(g: &mut GameState) {
    let mut a = g.a;
    g.cmp(a, 26);
    if !g.c {
        g.m[S::T] = a;
        a = g.asl(a);
        g.c = false;
        let sum = g.adc(a, g.m[S::T]);
        g.a = g.asl(sum);
        return;
    }
    g.cmp(a, 46);
    if !g.c {
        a = g.asl(a);
        a = g.asl(a);
        g.c = false;
        g.a = g.adc(a, 52);
    } else {
        g.c = false;
        g.a = g.adc(a, 190);
    }
}

/// Work out the forces from the tyres X (0 = front, 1 = rear), with the
/// skid forces and squeal if they have lost grip.
pub fn ApplyTyresAndSkids(g: &mut GameState) {
    g.a = g.m[S::heightAboveTrack];
    g.cmp(g.a, 2);
    if !g.c {
        ApplyTyreForces(g);
        g.a = g.nz(g.m[S::tyreSqueal + g.x as usize] & 0xC0);
        if g.a != 0 {
            ApplySkidForces(g);
            g.a = g.nz(g.m[S::soundBuffer + 3]);
            if g.a == 0 {
                g.y = 1;
                g.a = 3;
                MakeSound(g);
            }
            return;
        }
        g.a = g.nz(g.m[S::mainLoopCounterLo] & 2);
        if g.a != 0 {
            return;
        }
    }
    g.x = 3;
    FlushSoundBuffer(g);
}

/// Set the car's height and pitch: the nose lifts under power and dips
/// under braking, the car follows the slope of the track across and along
/// its segment, bumps on grass, and falls back to the track after a jump.
pub fn ApplyElevation(g: &mut GameState) {
    // Part 1: nose lift from engine torque (-5 to +3)
    g.nz(g.m[S::heightAboveTrack]);
    if !g.z {
        let h = g.dec(g.m[S::yJumpHeight]);
        g.m[S::yJumpHeight] = g.dec(h);
    } else {
        g.m[S::yJumpHeight] = 0;
        g.m[S::yGravityDelta] = 0;
        let mut y = g.m[S::liftFromTorque];
        let mut go: Option<&str> = if g.nz(g.m[S::gearNumber]) == 0 {
            Some("settle")
        } else {
            g.nz(g.m[S::throttleBrakeState]);
            if g.n {
                Some("settle")
            } else if g.z {
                Some(if g.nz(g.m[S::playerSpeedHi]) != 0 {
                    "dip"
                } else {
                    "settle"
                })
            } else {
                Some(if g.nz(g.m[S::engineTorque]) != 0 {
                    "lift"
                } else {
                    "settle"
                })
            }
        };
        if go == Some("settle") {
            g.nz(y);
            if g.z {
                go = None;
            } else if !g.n {
                go = Some("dip");
            } else {
                y = g.inc(y);
                go = Some("lift");
            }
        }
        if go == Some("lift") {
            y = g.inc(y);
            if !g.n {
                g.cmp(y, 4);
                if g.c {
                    y = g.nz(3);
                }
            }
        } else if go == Some("dip") {
            y = g.dec(y);
            if g.n {
                g.cmp(y, 0xFB);
                if !g.c {
                    y = g.nz(0xFB);
                }
            }
        }
        if go.is_some() {
            g.m[S::liftFromTorque] = y;
        }
    }

    // Part 2: the car's heading relative to the track segment
    let x = g.m[S::playerSegmentIndex];
    g.x = x;
    let y = g.m[S::segmentVector + x as usize];
    g.y = y;
    let yi = y as usize;
    g.m[S::V] = g.m[S::playerPitchAngle];
    g.nz(g.m[S::xTrackSegmentI + yi] ^ g.m[S::zTrackSegmentI + yi]);
    let p1 = g.php();
    g.a = g.nz(g.m[S::zTrackSegmentI + yi]);
    let p2 = g.php();
    Absolute8Bit(g);
    g.cmp(g.a, 60);
    let p3 = g.php();
    if g.c {
        g.a = g.nz(g.m[S::xTrackSegmentI + yi]);
        Absolute8Bit(g);
    }
    g.m[S::T] = g.a;
    let mut a = g.lsr(g.a);
    g.c = false;
    let sum = g.adc(a, g.m[S::T]);
    let s1 = g.lsr(sum);
    a = g.lsr(s1);
    g.plp(p3);
    if !g.c {
        a = g.nz(a ^ 0x3F);
    }
    g.plp(p2);
    if g.n {
        a = g.nz(a ^ 0x80);
    }
    g.plp(p1);
    g.a = a;
    Absolute8Bit(g);
    g.c = true;
    a = g.sbc(g.a, g.m[S::playerYawAngleHi]);
    g.m[S::playerHeading] = a;
    if g.n {
        a = g.nz(a ^ 0xFF);
    }
    g.cmp(a, 64);
    if g.c {
        a = g.nz(a ^ 0x7F);
    }
    g.m[S::playerSideways] = a;

    // Part 3: pitch = average of the old pitch and the slope under the car
    let mut a = g.nz(a ^ 0x3F);
    g.m[S::T] = a;
    a = g.lsr(a);
    g.c = false;
    g.a = g.adc(a, g.m[S::T]);
    MultiplyHeight(g);
    for extra in [
        S::bumpyGrassHeight,
        S::liftFromTorque,
        S::yJumpHeight,
        S::playerPitchAngle,
    ] {
        g.c = false;
        g.a = g.adc(g.a, g.m[extra]);
    }
    g.c = g.n;
    let a = g.ror(g.a);
    g.m[S::playerPitchAngle] = a;
    g.c = true;
    g.m[S::spinPitchAngle] = g.sbc(a, g.m[S::V]);

    // Part 4: gravity
    g.m[S::W] = 0;
    g.c = true;
    let mut a = g.sbc(g.m[S::yGravityDelta], 4);
    if g.v {
        a = g.nz(0xC8);
    }
    g.m[S::yGravityDelta] = a;
    g.c = false;
    a = g.adc(a, g.m[S::heightAboveTrack]);
    if !g.z && g.v {
        a = g.nz(127);
    } else if g.z || g.n {
        g.a = g.nz(g.m[S::yGravityDelta]);
        Absolute8Bit(g);
        g.cmp(g.a, 5);
        if g.c {
            ApplyBounce(g);
            a = g.nz(1);
        } else {
            a = g.nz(0);
        }
    }
    g.m[S::heightAboveTrack] = a;

    // Part 5: the player's y-coordinate, and speed as the other cars see it
    let shifts = if g.code(S::elev18 + 2) == 0x20 {
        g.a = a;
        let target = g.code16(S::elev18 + 3) as usize;
        crate::game::extra_tracks::call_at(g, target);
        a = g.a;
        1
    } else {
        2
    };
    for _ in 0..shifts {
        a = g.asl(a);
        g.m[S::W] = g.rol(g.m[S::W]);
    }
    g.m[S::V] = a;
    let x = g.m[S::currentPlayer];
    g.x = x;
    g.a = g.nz(g.m[S::carProgress + x as usize]);
    MultiplyHeight(g);
    if g.n {
        g.m[S::W] = g.dec(g.m[S::W]);
    }
    let y = g.m[S::playerSegmentIndex];
    g.y = y;
    let yi = y as usize;
    g.c = false;
    let mut a = g.adc(g.a, g.m[S::ySegmentCoordILo + yi]);
    let p1 = g.php();
    g.c = false;
    a = g.adc(a, 172);
    let p2 = g.php();
    g.c = false;
    g.m[S::yPlayerCoordHi] = g.adc(a, g.m[S::V]);
    let mut a = g.adc(g.m[S::ySegmentCoordIHi + yi], g.m[S::W]);
    g.plp(p2);
    a = g.adc(a, 0);
    g.plp(p1);
    g.m[S::yPlayerCoordTop] = g.adc(a, 0);
    g.m[S::U] = g.m[S::playerSpeedHi];
    g.a = 33;
    Multiply8x8(g);
    g.m[S::U] = g.asl(g.m[S::U]);
    g.c = false;
    g.a = g.adc(g.a, g.m[S::U]);
    g.m[S::carSpeedHi + x as usize] = g.a;
}

/// The core driving model, run once per main loop iteration: rotate the
/// car's motion into its own frame, apply spin, surface, engine, tyres,
/// steering and wings, rotate the result back, and move the car.
pub fn ApplyDrivingModel(g: &mut GameState) {
    g.a = g.m[S::playerYawAngleHi];
    g.x = g.m[S::playerYawAngleLo];
    GetRotationMatrix(g);
    RotateCoordToCar(g);
    g.m[S::xPrevVelocityLo] = g.m[S::xVelocityLo];
    g.m[S::xPrevVelocityHi] = g.m[S::xVelocityHi];
    g.m[S::T] = g.m[S::zVelocityLo];
    g.a = g.nz(g.m[S::zVelocityHi]);
    Absolute16Bit(g);
    g.m[S::playerSpeedHi] = g.a;
    g.m[S::playerSpeedLo] = g.m[S::T];
    g.m[S::playerMoving] = if g.m[S::playerSpeedHi] != 0 {
        g.m[S::playerSpeedHi]
    } else {
        g.m[S::T] & 0xF0
    };
    ApplySpinYaw(g);
    ApplyGrassOrTrack(g);
    ApplyEngine(g);
    g.x = 1;
    ApplyTyresAndSkids(g);
    g.c = false;
    g.m[S::xVelocityLo] = g.adc(g.m[S::xPrevVelocityLo], g.m[S::xSpinVelocityLo]);
    g.m[S::xVelocityHi] = g.adc(g.m[S::xPrevVelocityHi], g.m[S::xSpinVelocityHi]);
    ApplySteeringSpeed(g);
    g.x = 0;
    ApplyTyresAndSkids(g);
    ApplySteeringForce(g);
    ScaleTyreForces(g);
    if g.m[S::heightAboveTrack] >= 2 {
        for x in [2usize, 1usize, 0usize] {
            g.m[S::spinYawDeltaLo + x] = 0;
            g.m[S::spinYawDeltaHi + x] = 0;
        }
    }
    ApplyWingBalance(g);
    RotateCarToCoord(g);
    UpdateVelocity(g);
    ApplyDeltas(g);
    ApplyElevation(g);
}

/// Return A = edgeDistanceLo * (A' / 256) * (Y / 256), where A' is A
/// scaled by ScaleCarInSegment.
pub fn GetCarInSegment(g: &mut GameState) {
    ScaleCarInSegment(g);
    g.m[S::U] = g.a;
    g.a = g.nz(g.y);
    Multiply8x8(g);
    g.m[S::U] = g.a;
    g.a = g.nz(g.m[S::edgeDistanceLo]);
    Multiply8x8(g);
}
