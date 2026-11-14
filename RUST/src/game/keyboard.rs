#![allow(non_snake_case)]

use crate::game::drivers::GetDriverAddress;
use crate::game::maths::{Absolute16Bit, Multiply8x16, Multiply8x8, Negate16Bit, Negate16Bit_plus2};
use crate::game::screen_buffer::ResetTrackLines;
use crate::game::sound::{DefineEnvelope, FlushSoundBuffers};
use crate::game::text::{GetNumberFromText, PrintGearNumber, PrintHeader, PrintToken};
use crate::state::GameState;
use crate::symbols as S;


/// Scan the keyboard for a specific key press (`X` = negative INKEY value, `&80..&FF`).
/// Returns `Z` set if pressed.
pub fn ScanKeyboard(g: &mut GameState) {
    g.a = 129;
    g.y = 0xFF;
    g.osbyte();
    g.cmp(g.x, 0xFF);
}

/// Read joystick axis `X` (1 = x, 2 = y).
/// Returns `A` = distance from centre (0..127), `X` = 0 (right/down) or 1 (left/up), `C` clear if A < 10.
pub fn GetADCChannel(g: &mut GameState) {
    g.a = 128;
    g.osbyte();
    g.x = 1;
    g.c = false;
    let mut a = g.adc(g.y, 128);
    if g.n {
        a ^= 0xFF;
        g.x = 0;
    }
    g.a = a;
    g.cmp(a, 10);
}

/// Read the steering, throttle, brake and gear change from the keyboard
/// or (if configured) the joystick, and update steering(Hi Lo),
/// throttleBrake(State), and the gear (printing it on the gear stick).
pub fn ProcessDrivingKeys(g: &mut GameState) {
    g.a = g.nz(0);
    g.m[S::V] = 0;
    g.m[S::T] = 0;
    g.m[S::gearChangeKey] = 0;
    let (step, mut a) = if crate::extras::cas() { steering_cas(g) } else { steering(g) };
    if step == "keys11" {
        if let Some(av) = a {
            let mut av = av;
            g.cmp(av, 145);
            if g.c {
                av = g.nz(145);
            }
            g.m[S::steeringHi] = av;
            g.a = g.nz(g.m[S::T]);
            g.m[S::steeringLo] = g.a;
        }
    }

    // Part 3 and 4 (keys13): throttle and brake
    g.a = g.nz(g.m[S::leaveTrackTimer]);
    let mut step = "keys19";
    if g.z {
        g.bit(g.a, g.m[S::configJoystick]);
        if g.n {
            g.x = g.nz(2);
            GetADCChannel(g);
            if g.c {
                g.m[S::T] = g.a;
                g.m[S::T] = g.lsr(g.m[S::T]);
                let shifted = g.asl(g.a);
                a = Some(g.adc(shifted, g.m[S::T]));
                let mut big = g.c;
                if !big {
                    g.cmp(a.unwrap(), 250);
                    big = g.c;
                }
                if big {
                    g.cmp(g.x, 0);
                    step = if g.z { "keys18" } else { "keys16" };
                } else {
                    step = "keys20";
                }
            }
        } else {
            g.x = g.nz(0xAE);
            ScanKeyboard(g);
            if g.z {
                g.x = g.nz(1);
                step = "keys16";
            } else {
                g.x = g.nz(0xBE);
                ScanKeyboard(g);
                if g.z {
                    g.x = g.nz(0);
                    step = "keys18";
                }
            }
        }
    }
    let final_a = if step == "keys16" {
        g.nz(255)
    } else if step == "keys18" {
        g.nz(250)
    } else if step == "keys19" {
        g.x = g.nz(0x80);
        let r = g.nz(g.m[S::revCount]);
        let s1 = g.lsr(r);
        let s2 = g.lsr(s1);
        g.c = false;
        g.adc(s2, 5)
    } else {
        a.unwrap()
    };
    g.m[S::throttleBrakeState] = g.x;
    g.a = final_a;
    g.m[S::throttleBrake] = final_a;

    // Parts 5 and 6: the gear change
    let gear_step: &str;
    g.bit(g.a, g.m[S::configJoystick]);
    if g.n {
        g.x = g.nz(0);
        g.a = g.nz(128);
        g.osbyte();
        let xnz = g.nz(g.x);
        g.a = g.nz(xnz & 1);
        if g.z {
            gear_step = "keys22";
        } else {
            let tbs = g.nz(g.m[S::throttleBrakeState]);
            g.y = g.dec(tbs);
            if !g.z {
                gear_step = "keys23";
            } else {
                g.a = g.nz(g.m[S::throttleBrake]);
                g.cmp(g.a, 200);
                gear_step = if g.c { "keys24" } else { "keys23" };
            }
        }
    } else {
        g.x = g.nz(0x9F);
        ScanKeyboard(g);
        if g.z {
            gear_step = "keys23";
        } else {
            g.x = g.nz(0xEF);
            ScanKeyboard(g);
            gear_step = if g.z { "keys24" } else { "keys22" };
        }
    }
    if gear_step == "keys22" {
        g.a = g.nz(0);
        g.m[S::gearChange] = 0;
        return;
    }
    g.a = g.nz(if gear_step == "keys23" { 0xFF } else { 1 });
    g.m[S::gearChangeKey] = g.dec(g.m[S::gearChangeKey]);
    g.x = g.nz(g.m[S::gearChange]);
    if !g.z {
        return;
    }
    g.m[S::gearChange] = g.a;
    g.c = false;
    let mut ga = g.adc(g.a, g.m[S::gearNumber]);
    g.cmp(ga, 0xFF);
    if g.z {
        ga = g.nz(0);
    } else {
        g.cmp(ga, 7);
        if g.z {
            ga = g.nz(6);
        }
    }
    g.a = ga;
    g.m[S::gearNumber] = ga;
    PrintGearNumber(g);
}

fn steering(g: &mut GameState) -> (&'static str, Option<u8>) {
    let mut step = "keys13";
    let mut out_a: Option<u8> = None;
    g.bit(g.a, g.m[S::configJoystick]);
    if g.n {
        g.x = g.nz(0x9D);
        ScanKeyboard(g);
        let saved = g.php();
        g.x = g.nz(1);
        GetADCChannel(g);
        g.m[S::U] = g.a;
        g.jsr_site(S::ProcessDrivingKeys + 26, Multiply8x8);
        g.plp(saved);
        let mut a = g.a;
        if !g.z {
            a = g.lsr(a);
            g.m[S::T] = g.ror(g.m[S::T]);
            a = g.lsr(a);
            g.m[S::T] = g.ror(g.m[S::T]);
        }
        let pushed = a;
        let t_masked = g.nz(g.m[S::T] & 0xFE);
        g.m[S::T] = t_masked;
        let xnz = g.nz(g.x);
        g.m[S::T] = g.nz(xnz | g.m[S::T]);
        out_a = Some(g.nz(pushed));
        step = "keys11";
    } else {
        g.x = g.nz(0xA9);
        ScanKeyboard(g);
        if g.z {
            g.a = g.nz(2);
            g.m[S::V] = g.a;
        }
        g.x = g.nz(0xA8);
        ScanKeyboard(g);
        if g.z {
            g.m[S::V] = g.inc(g.m[S::V]);
        }
        g.a = g.nz(3);
        g.m[S::U] = g.a;
        g.x = g.nz(0x9D);
        ScanKeyboard(g);
        if !g.z {
            g.a = g.nz(0);
            g.x = g.nz(2);
            g.cmp(2, g.m[S::steeringHi]);
            if g.c {
                g.a = g.nz(1);
            }
            g.m[S::U] = g.a;
            g.a = g.nz(128);
            g.m[S::T] = g.a;
        }
        let mut a = g.nz(g.m[S::V]);
        let mut inner_step = "keys13";
        if g.z {
            g.m[S::T] = g.nz(g.m[S::xTyreForceNoseLo] & 0xF0);
            g.a = g.nz(g.m[S::xTyreForceNoseHi]);
            Absolute16Bit(g);
            a = g.lsr(g.a);
            g.m[S::T] = g.ror(g.m[S::T]);
            a = g.lsr(a);
            g.m[S::T] = g.ror(g.m[S::T]);
            g.cmp(a, 12);
            if g.c {
                a = g.nz(12);
            }
            g.m[S::U] = a;
            inner_step = "keys9";
        } else {
            g.cmp(a, 3);
            if g.z {
                step = "keys13";
            } else {
                let xored = g.nz(a ^ g.m[S::steeringLo]);
                g.nz(xored & 1);
                if g.z {
                    inner_step = "keys9";
                } else {
                    Negate16Bit_plus2(g);
                    g.m[S::U] = g.a;
                    inner_step = "keys9";
                }
            }
        }
        if inner_step == "keys9" {
            a = g.nz(g.m[S::steeringLo]);
            g.c = true;
            a = g.sbc(a, g.m[S::T]);
            g.m[S::T] = a;
            a = g.sbc(g.m[S::steeringHi], g.m[S::U]);
            g.cmp(a, 200);
            if g.c {
                g.a = a;
                Negate16Bit(g);
                g.m[S::U] = g.a;
                g.m[S::T] = g.nz(g.m[S::T] ^ 1);
                a = g.nz(g.m[S::U]);
            }
            out_a = Some(a);
            step = "keys11";
        }
    }
    (step, out_a)
}

// -- Computer assisted steering (CAS), from the Revs+ / Superior release ------
// Used instead of `steering` when extras::CAS is on, as the Python game's
// _steering_cas. The Revs+ code scans SPACE before choosing joystick or
// keyboard, limits the wheel's self-centring to how far it is turned
// (SetSteeringLimit), and passes the steering through AssistSteering
// (joystick) or AssistSteeringKeys (keyboard). Those are reached by JMP from
// ProcessDrivingKeys and JMP back into it, so they are part of it here.

/// ProcessDrivingKeys parts 1 and 2, as in Revs+: returns where it goes on
/// (keys11 with A, or keys13).
fn steering_cas(g: &mut GameState) -> (&'static str, Option<u8>) {
    g.x = g.nz(0x9D); // SPACE, scanned first (PHP)
    ScanKeyboard(g);
    let space = g.php();
    g.bit(g.a, g.m[S::configJoystick]);
    let mut label;
    if g.n {
        // Part 1: joystick steering, squared, a quarter as much without SPACE
        g.x = g.nz(1);
        GetADCChannel(g);
        g.m[S::U] = g.a;
        g.jsr_site(S::ProcessDrivingKeys + 26, Multiply8x8); // (HookJoystick)
        g.plp(space);
        let mut a = g.a;
        if !g.z {
            a = g.lsr(a);
            g.m[S::T] = g.ror(g.m[S::T]);
            a = g.lsr(a);
            g.m[S::T] = g.ror(g.m[S::T]);
        }
        g.m[S::U] = a; // keys1: STA U
        g.m[S::T] = g.nz(g.m[S::T] & 0xFE);
        let xnz = g.nz(g.x);
        g.m[S::T] = g.nz(xnz | g.m[S::T]); // bit 0 = the direction
        g.a = g.nz(g.m[S::U]);
        label = assist_steering(g); // JMP AssistSteering
        if label == "keys11" {
            return ("keys11", Some(g.a));
        }
    } else {
        // Part 2: keyboard steering
        g.x = g.nz(0xA9);
        ScanKeyboard(g);
        if g.z {
            g.a = g.nz(2);
            g.m[S::V] = g.a;
        }
        g.x = g.nz(0xA8);
        ScanKeyboard(g);
        if g.z {
            g.m[S::V] = g.inc(g.m[S::V]);
        }
        g.a = g.nz(3);
        g.m[S::U] = g.a;
        g.plp(space); // PLP: was SPACE pressed?
        if !g.z {
            g.a = g.nz(0);
            g.x = g.nz(2);
            g.cmp(2, g.m[S::steeringHi]);
            if g.c {
                g.a = g.nz(1);
            }
            g.m[S::U] = g.a;
            g.a = g.nz(128);
            g.m[S::T] = g.a;
        }
        let a = g.nz(g.m[S::V]); // keys6
        if g.z {
            label = "keys7";
        } else {
            g.cmp(a, 3);
            if g.z {
                return ("keys13", None); // both keys: leave the steering alone
            }
            let xored = g.nz(a ^ g.m[S::steeringLo]);
            g.nz(xored & 1);
            if !g.z {
                Negate16Bit_plus2(g);
                g.m[S::U] = g.a; // keys8
            }
            label = "keys9";
        }
    }
    if label == "keys7" {
        // centre the wheel
        g.m[S::T] = g.nz(g.m[S::xTyreForceNoseLo] & 0xF0);
        g.a = g.nz(g.m[S::xTyreForceNoseHi]);
        Absolute16Bit(g);
        let mut a = g.lsr(g.a);
        g.m[S::T] = g.ror(g.m[S::T]);
        a = g.lsr(a);
        g.m[S::T] = g.ror(g.m[S::T]);
        g.cmp(a, g.m[S::steeringHi]); // no further than the wheel is turned
        g.a = a;
        g.jsr(set_steering_limit);
        g.m[S::U] = g.a; // keys8
        label = "keys9";
    }
    if label == "keys9" {
        assist_steering_keys(g); // JMP AssistSteeringKeys (A = steeringLo)
    }
    // keys10: steering(Hi Lo) - (U T)
    g.c = true;
    let t = g.sbc(g.a, g.m[S::T]);
    g.m[S::T] = t;
    let mut a = g.sbc(g.m[S::steeringHi], g.m[S::U]);
    g.cmp(a, 200);
    if g.c {
        g.a = a;
        Negate16Bit(g);
        g.m[S::U] = g.a;
        g.m[S::T] = g.nz(g.m[S::T] ^ 1);
        a = g.nz(g.m[S::U]);
    }
    ("keys11", Some(a))
}

/// GetSteeringAssist: show or hide the CAS mark on the rev counter, and
/// return X = configAssist (Z set if CAS is off), C = bit 7 of
/// directionFacing (set if the car faces backwards), A preserved.
fn get_steering_assist(g: &mut GameState) {
    let pushed = g.a; // PHA
    let a = g.nz(g.m[S::configAssist]);
    g.scr[S::assistRight1] = a; // (the mark is in the picture)
    let a = g.lsr(a);
    g.scr[S::assistRight2] = a;
    let a = g.lsr(a);
    g.scr[S::assistLeft2] = a;
    g.scr[S::assistLeft1] = g.lsr(a);
    let df = g.nz(g.m[S::directionFacing]);
    g.rol(df);
    g.a = g.nz(pushed); // PLA
    g.x = g.nz(g.m[S::configAssist]);
}

/// SetSteeringLimit: after CMP steeringHi, if A >= steeringHi set
/// (A T) = |steering(Hi Lo)|.
fn set_steering_limit(g: &mut GameState) {
    if g.c {
        g.m[S::T] = g.nz(g.m[S::steeringLo] & 0xFE);
        g.a = g.nz(g.m[S::steeringHi]);
    }
}

/// AssistSteering (the joystick): with A the joystick's steering, return
/// where ProcessDrivingKeys goes on: keys11 (CAS off, or facing backwards:
/// A kept), keys7 (the joystick is hardly steering) or keys10 (CAS applied,
/// A = steeringLo).
fn assist_steering(g: &mut GameState) -> &'static str {
    g.jsr(get_steering_assist);
    if g.z || g.c {
        return "keys11"; // asst1
    }
    g.cmp(g.a, 5);
    if !g.c {
        return "keys7";
    }
    let a = g.nz(g.m[S::T] ^ 1); // asst4: 3 for right, 2 for left
    g.lsr(a);
    let three = g.nz(3);
    g.a = g.sbc(three, 0);
    assist(g);
    "keys10"
}

/// AssistSteeringKeys (the keyboard): apply CAS while a steering key is
/// held, and return A = steeringLo.
fn assist_steering_keys(g: &mut GameState) {
    g.jsr(get_steering_assist);
    if !g.z && !g.c {
        g.a = g.nz(g.m[S::V]);
        if !g.z {
            assist(g);
            return;
        }
    }
    g.a = g.nz(g.m[S::steeringLo]); // asst13
}

/// asst5 to asst13: with A = 2 when steering left, set (U T) to the assisted
/// steering change, pulling towards the verge being steered for, harder at
/// low speed and on tighter corners; return A = steeringLo.
fn assist(g: &mut GameState) {
    g.x = g.nz(50); // left: the left verge's entry
    g.cmp(g.a, 2);
    if !g.z {
        g.x = g.nz(10); // right
    }
    // (W V) = steering(Hi Lo) as a signed number, +256 right or -256 left
    let v = g.nz(g.m[S::steeringLo]);
    g.m[S::V] = v;
    g.lsr(v);
    let mut a = g.nz(g.m[S::steeringHi]);
    if g.c {
        g.nz(0);
        g.c = true;
        g.m[S::V] = g.sbc(0, g.m[S::V]);
        a = g.sbc(0, g.m[S::steeringHi]);
    }
    g.c = false; // asst7
    a = g.adc(a, 1);
    g.cmp(g.x, 50);
    if g.z {
        a = g.sbc(a, 2);
    }
    g.m[S::W] = a; // asst8
    // (A T) = X-th xVergeRight - (W V), and its size in (V T)
    g.c = true;
    let x = g.x as usize;
    g.m[S::T] = g.sbc(g.m[S::xVergeRightLo + x], g.m[S::V]);
    g.a = g.sbc(g.m[S::xVergeRightHi + x], g.m[S::W]);
    let sign = g.php();
    g.jsr(Absolute16Bit);
    g.m[S::V] = g.a;
    g.y = g.nz(g.m[S::playerSegmentIndex]);
    // U = max(32 + 2 * max(0, 60 - playerSpeedHi), 16 * the corner's steering)
    g.c = true;
    let mut a = g.sbc(60, g.m[S::playerSpeedHi]);
    if g.n {
        a = g.nz(0);
    }
    a = g.asl(a); // asst9
    a = g.adc(a, 32);
    g.m[S::U] = a;
    let mut a = g.nz(g.m[S::segmentSteering + g.y as usize]);
    a = g.nz(a & 0x7F);
    g.cmp(a, 64);
    if g.c {
        a = g.nz(2);
    }
    g.cmp(a, 8); // asst10
    if g.c {
        a = g.nz(7);
    }
    a = g.asl(a); // asst11
    a = g.asl(a);
    a = g.asl(a);
    a = g.asl(a);
    g.cmp(a, g.m[S::U]);
    if g.c {
        g.m[S::U] = a;
    }
    g.jsr(Multiply8x16); // asst12: (U T) = U * (V T) / 256
    g.a = g.nz(g.m[S::U]);
    g.plp(sign);
    g.jsr(Absolute16Bit);
    g.m[S::U] = g.a;
    g.m[S::T] = g.nz(g.m[S::T] & 0xFE);
    let lo = g.nz(g.m[S::steeringLo]);
    g.lsr(lo);
    if !g.c {
        g.jsr(Negate16Bit_plus2);
        g.m[S::U] = g.a;
    }
    g.a = g.nz(g.m[S::steeringLo]); // asst13
}

/// Read a line of up to X characters from the keyboard into the buffer
/// at (Y A), echoing it and padding it with spaces to X characters; SPACE
/// is ignored at the start of the line. Waits for each key.
pub fn GetTextInput(g: &mut GameState) {
    g.m[S::P] = g.a;
    g.m[S::Q] = g.y;
    g.m[S::W] = g.x;
    g.a = g.nz(2);
    g.x = g.nz(0);
    g.osbyte();
    g.a = g.nz(21);
    g.x = g.nz(0);
    g.osbyte();
    g.y = g.nz(0);
    loop {
        g.osrdch();
        if g.c {
            g.a = g.nz(g.y);
            let saved = g.a;
            g.a = g.nz(126);
            g.osbyte();
            g.a = g.nz(saved);
            g.y = g.nz(g.a);
            continue;
        }
        g.cmp(g.a, 13);
        if g.z {
            break;
        }
        g.cmp(g.a, b' ');
        if !g.c {
            continue;
        }
        if g.z {
            g.cmp(g.y, 0);
            if g.z {
                continue;
            }
        }
        g.cmp(g.a, 127);
        if g.c {
            if !g.z {
                continue;
            }
            g.y = g.dec(g.y);
            if g.n {
                g.y = g.nz(0);
                continue;
            }
        } else {
            g.cmp(g.y, g.m[S::W]);
            if g.z {
                g.a = g.nz(7);
            } else {
                let base = (g.m[S::P] as usize) | ((g.m[S::Q] as usize) << 8);
                g.m[(base + g.y as usize) & 0xFFFF] = g.a;
                g.y = g.inc(g.y);
            }
        }
        g.oswrch();
    }
    loop {
        g.cmp(g.y, g.m[S::W]);
        if g.z {
            return;
        }
        g.a = g.nz(b' ');
        let base = (g.m[S::P] as usize) | ((g.m[S::Q] as usize) << 8);
        g.m[(base + g.y as usize) & 0xFFFF] = g.a;
        g.y = g.inc(g.y);
    }
}

/// Read a number of up to two digits from the keyboard into T, asking
/// again (deleting what was typed) until it is a valid number.
pub fn GetNumberInput(g: &mut GameState) {
    loop {
        g.a = g.nz((S::T & 0xFF) as u8);
        g.y = g.nz((S::T >> 8) as u8);
        g.x = g.nz(2);
        GetTextInput(g);
        g.jsr(GetNumberFromText);
        if !g.c {
            return;
        }
        loop {
            g.y = g.dec(g.y);
            if g.n {
                break;
            }
            g.a = g.nz(127);
            g.oswrch();
        }
    }
}

/// Read the current player's name (12 characters) from the keyboard.
pub fn GetDriverName(g: &mut GameState) {
    g.x = g.nz(g.m[S::currentPlayer]);
    g.jsr(GetDriverAddress);
    g.x = g.nz(12);
    GetTextInput(g);
}

/// Check the shifted configuration keys (Y is the number of keys to
/// check, less one) and act on them: pause the game (waiting, with the
/// track lines reset, until the unpause key), and change the volume.
pub fn ProcessShiftedKeys(g: &mut GameState) {
    g.m[S::T] = g.y;
    g.x = g.nz(0xFF);
    g.jsr(ScanKeyboard);
    if !g.z {
        return;
    }
    g.y = g.nz(g.m[S::T]);
    loop {
        g.m[S::T] = g.y;
        g.x = g.nz(g.m[S::shiftedKeys + g.y as usize]);
        g.jsr(ScanKeyboard);
        if g.z {
            g.y = g.nz(g.m[S::T]);
            g.a = g.nz(g.m[S::configKeys + g.y as usize] & 0x0F);
            g.x = g.nz(g.a);
            g.a = g.nz(g.m[S::configKeys + g.y as usize] & 0xF0);
            g.m[S::configStop + g.x as usize] = g.a;
            break;
        }
        g.y = g.nz(g.m[S::T]);
        g.y = g.dec(g.y);
        if g.n {
            break;
        }
    }
    g.a = g.nz(g.m[S::configPause]);
    if !g.z {
        if g.n {
            g.jsr(FlushSoundBuffers);
            loop {
                g.wait(S::shif4);
                g.jsr(ResetTrackLines);
                g.x = g.nz(0xA6);
                g.jsr(ScanKeyboard);
                if g.z {
                    break;
                }
            }
        }
        g.m[S::soundRevCount] = g.inc(g.m[S::soundRevCount]);
        g.a = g.nz(0);
        g.m[S::configPause] = g.a;
    }
    g.y = g.nz(g.m[S::volumeLevel]);
    g.a = g.nz(g.m[S::mainLoopCounterLo] & 1);
    if g.z {
        g.a = g.nz(g.m[S::configVolume]);
        if g.z {
            return;
        }
        let mut change = true;
        if !g.n {
            g.y = g.dec(g.y);
            g.cmp(g.y, 241);
            change = g.c;
        } else {
            g.y = g.inc(g.y);
            if !g.z && !g.n {
                change = false;
            }
        }
        if change {
            g.m[S::volumeLevel] = g.y;
            g.a = g.nz(g.y);
            g.a = g.nz(g.a ^ 0xFF);
            g.c = false;
            g.a = g.adc(g.a, 1);
            let s1 = g.asl(g.a);
            let s2 = g.asl(s1);
            g.a = g.asl(s2);
            g.m[S::envelopeData + 12] = g.a;
            g.a = g.nz(0);
            g.jsr(DefineEnvelope);
            g.m[S::soundRevCount] = g.inc(g.m[S::soundRevCount]);
        }
    }
    g.a = g.nz(0);
    g.m[S::configVolume] = g.a;
}

/// If SHIFT and right arrow are pressed (and were not already held),
/// restart the game from the main menu (RestartGame, which never returns);
/// otherwise return.
pub fn CheckRestartKeys(g: &mut GameState) {
    g.x = g.nz(0xFF);
    g.jsr(ScanKeyboard);
    if g.z {
        g.x = g.nz(0x86);
        g.jsr(ScanKeyboard);
        if g.z {
            g.bit(g.a, g.m[S::pressingShiftArrow]);
            if g.n {
                return;
            }
            RestartGame(g);
        }
    }
    g.m[S::pressingShiftArrow] = g.lsr(g.m[S::pressingShiftArrow]);
}

/// Restart the game: reset the stack to where the game started it and
/// jump to MainLoop (never returns).
pub fn RestartGame(g: &mut GameState) -> ! {
    g.x = g.nz(g.m[S::startingStack]);
    let s = g.x;
    g.m[S::pressingShiftArrow] = g.ror(g.m[S::pressingShiftArrow]);
    g.jump(S::MainLoop, s);
}

/// Print a prompt and wait for SPACE (falls into WaitForSpaceReturn with A = 0).
pub fn WaitForSpace(g: &mut GameState) {
    g.a = g.nz(0);
    WaitForSpaceReturn(g);
}

/// Print a prompt and wait for SPACE to be released and pressed, or, if
/// bit 7 of A is set, for RETURN too (clearing bit 7 of G if it was RETURN).
/// Checks the restart keys while it waits.
pub fn WaitForSpaceReturn(g: &mut GameState) {
    g.m[S::G] = g.a;
    g.x = g.nz(30);
    g.jsr(PrintToken);
    let as_space = crate::extras::return_as_space() && (g.m[S::G] & 0x80) == 0;
    loop {
        g.wait(S::wait1);
        g.x = g.nz(0x9D);
        g.jsr(ScanKeyboard);
        if !g.z {
            if as_space {
                g.x = g.nz(0xB6);
                g.jsr(ScanKeyboard);
                if g.z {
                    continue;
                }
            }
            break;
        }
    }
    loop {
        g.wait(S::wait2);
        g.x = g.nz(0x9D);
        g.jsr(ScanKeyboard);
        if g.z {
            return;
        }
        if as_space {
            g.x = g.nz(0xB6);
            g.jsr(ScanKeyboard);
            if g.z {
                return;
            }
        }
        g.jsr(CheckRestartKeys);
        g.bit(g.a, g.m[S::G]);
        if !g.n {
            continue;
        }
        g.x = g.nz(0xB6);
        g.jsr(ScanKeyboard);
        if g.z {
            g.m[S::G] = g.lsr(g.m[S::G]);
            return;
        }
    }
}

/// Wait for a menu choice from keys 1 to X (highlighting it) and then
/// SPACE; return the choice, less one, in X. Checks the restart keys while
/// it waits.
pub fn GetMenuOption(g: &mut GameState) {
    g.y = g.nz(0);
    g.m[S::W] = g.y;
    g.m[S::U] = g.x;
    loop {
        g.wait(S::mopt1);
        g.jsr(CheckRestartKeys);
        g.y = g.nz(g.m[S::U]);
        let mut pressed = false;
        loop {
            g.m[S::V] = g.y;
            g.x = g.nz(g.m[crate::extras::menu_keys() + g.y as usize]); // (menuKeysSup with CAS)
            g.jsr(ScanKeyboard);
            if !g.z && g.m[S::V] == 0 && crate::extras::return_as_space() {
                g.x = g.nz(0xB6);
                g.jsr(ScanKeyboard);
            }
            if g.z {
                pressed = true;
                break;
            }
            g.y = g.nz(g.m[S::V]);
            g.y = g.dec(g.y);
            if g.n {
                break;
            }
        }
        if !pressed {
            continue;
        }
        g.y = g.nz(g.m[S::V]);
        if g.z {
            g.a = g.nz(g.m[S::W]);
            if g.z {
                continue;
            }
            g.a = g.nz(152);
            g.scr[S::row24_column5] = g.a;
            g.x = g.nz(g.m[S::G]);
            g.x = g.dec(g.x);
            return;
        }
        g.m[S::G] = g.y;
        g.a = g.nz(g.m[S::W]);
        if g.z {
            g.x = g.nz(30);
            g.m[S::W] = g.x;
            g.jsr(PrintToken);
        }
        g.x = g.nz(0);
        g.y = g.nz(1);
        loop {
            g.a = g.nz(132);
            g.cmp(g.y, g.m[S::G]);
            if g.z {
                g.a = g.nz(129);
            }
            g.scr[S::row18_column5 + g.x as usize] = g.a;
            g.a = g.nz(g.x);
            g.c = false;
            g.a = g.adc(g.a, 80);
            g.x = g.nz(g.a);
            g.y = g.inc(g.y);
            g.cmp(g.y, g.m[S::U]);
            if g.c && !g.z {
                break;
            }
        }
    }
}

/// Ask for the rear and front wing settings, then wait for SPACE.
pub fn GetWingSettings(g: &mut GameState) {
    g.x = g.nz(5);
    g.jsr(PrintHeader);
    g.x = g.nz(24);
    g.jsr(PrintToken);
    GetNumberInput(g);
    g.m[S::rearWingSetting] = g.a;
    g.x = g.nz(25);
    g.jsr(PrintToken);
    GetNumberInput(g);
    g.m[S::frontWingSetting] = g.a;
    WaitForSpace(g);
}
