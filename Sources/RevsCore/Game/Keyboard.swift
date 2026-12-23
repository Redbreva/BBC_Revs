import Foundation




/// Scan the keyboard for a specific key press (`X` = negative INKEY value, `&80..&FF`).
/// Returns `Z` set if pressed.
func ScanKeyboard(_ g: GameState) throws {
    g.a = 129;
    g.y = 0xFF;
    g.osbyte();
    g.cmp(g.x, 0xFF);
}

/// Read joystick axis `X` (1 = x, 2 = y).
/// Returns `A` = distance from centre (0..127), `X` = 0 (right/down) or 1 (left/up), `C` clear if A < 10.
func GetADCChannel(_ g: GameState) throws {
    g.a = 128;
    g.osbyte();
    g.x = 1;
    g.c = false;
    var a = g.adc(g.y, 128);
    if g.n {
        a ^= 0xFF;
        g.x = 0;
    }
    g.a = a;
    g.cmp(a, 10);
}

/// Read the steering, throttle, brake and gear change from the keyboard
/// or (if configured) the joystick, and update try steering(Hi Lo),
/// throttleBrake(State), and the gear (printing it on the gear stick).
func ProcessDrivingKeys(_ g: GameState) throws {
    g.a = g.nz(0);
    g.m[S.V] = 0;
    g.m[S.T] = 0;
    g.m[S.gearChangeKey] = 0;
    var (step, a) = (cas() ? try steering_cas(g) : try steering(g));
    if step == "keys11" {
        if let av = a {
            var av = av;
            g.cmp(av, 145);
            if g.c {
                av = g.nz(145);
            }
            g.m[S.steeringHi] = av;
            g.a = g.nz(g.m[S.T]);
            g.m[S.steeringLo] = g.a;
        }
    }

    // Part 3 and 4 (keys13): throttle and brake
    g.a = g.nz(g.m[S.leaveTrackTimer]);
    var step_2 = "keys19";
    if g.z {
        g.bit(g.a, g.m[S.configJoystick]);
        if g.n {
            g.x = g.nz(2);
            try GetADCChannel(g);
            if g.c {
                g.m[S.T] = g.a;
                g.m[S.T] = g.lsr(g.m[S.T]);
                let shifted = g.asl(g.a);
                a = g.adc(shifted, g.m[S.T]);
                var big = g.c;
                if !big {
                    g.cmp(a!, 250);
                    big = g.c;
                }
                if big {
                    g.cmp(g.x, 0);
                    step_2 = (g.z ? "keys18" : "keys16");
                } else {
                    step_2 = "keys20";
                }
            }
        } else {
            g.x = g.nz(0xAE);
            try ScanKeyboard(g);
            if g.z {
                g.x = g.nz(1);
                step_2 = "keys16";
            } else {
                g.x = g.nz(0xBE);
                try ScanKeyboard(g);
                if g.z {
                    g.x = g.nz(0);
                    step_2 = "keys18";
                }
            }
        }
    }
    let final_a: UInt8
    if step_2 == "keys16" {
        final_a = g.nz(255)
    } else if step_2 == "keys18" {
        final_a = g.nz(250)
    } else if step_2 == "keys19" {
        g.x = g.nz(0x80);
        let r = g.nz(g.m[S.revCount]);
        let s1 = g.lsr(r);
        let s2 = g.lsr(s1);
        g.c = false;
        final_a = g.adc(s2, 5)
    } else {
        final_a = a!
    }
    g.m[S.throttleBrakeState] = g.x;
    g.a = final_a;
    g.m[S.throttleBrake] = final_a;

    // Parts 5 and 6: the gear change
    let gear_step: String;
    g.bit(g.a, g.m[S.configJoystick]);
    if g.n {
        g.x = g.nz(0);
        g.a = g.nz(128);
        g.osbyte();
        let xnz = g.nz(g.x);
        g.a = g.nz(xnz & 1);
        if g.z {
            gear_step = "keys22";
        } else {
            let tbs = g.nz(g.m[S.throttleBrakeState]);
            g.y = g.dec(tbs);
            if !g.z {
                gear_step = "keys23";
            } else {
                g.a = g.nz(g.m[S.throttleBrake]);
                g.cmp(g.a, 200);
                gear_step = (g.c ? "keys24" : "keys23");
            }
        }
    } else {
        g.x = g.nz(0x9F);
        try ScanKeyboard(g);
        if g.z {
            gear_step = "keys23";
        } else {
            g.x = g.nz(0xEF);
            try ScanKeyboard(g);
            gear_step = (g.z ? "keys24" : "keys22");
        }
    }
    if gear_step == "keys22" {
        g.a = g.nz(0);
        g.m[S.gearChange] = 0;
        return;
    }
    g.a = g.nz((gear_step == "keys23" ? 0xFF : 1));
    g.m[S.gearChangeKey] = g.dec(g.m[S.gearChangeKey]);
    g.x = g.nz(g.m[S.gearChange]);
    if !g.z {
        return;
    }
    g.m[S.gearChange] = g.a;
    g.c = false;
    var ga = g.adc(g.a, g.m[S.gearNumber]);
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
    g.m[S.gearNumber] = ga;
    try PrintGearNumber(g);
}

func steering(_ g: GameState) throws -> (String, u8?) {
    var step = "keys13";
    var out_a: u8? = nil;
    g.bit(g.a, g.m[S.configJoystick]);
    if g.n {
        g.x = g.nz(0x9D);
        try ScanKeyboard(g);
        let saved = g.php();
        g.x = g.nz(1);
        try GetADCChannel(g);
        g.m[S.U] = g.a;
        try g.jsr_site(S.ProcessDrivingKeys &+ 26, Multiply8x8);
        g.plp(saved);
        var a = g.a;
        if !g.z {
            a = g.lsr(a);
            g.m[S.T] = g.ror(g.m[S.T]);
            a = g.lsr(a);
            g.m[S.T] = g.ror(g.m[S.T]);
        }
        let pushed = a;
        let t_masked = g.nz(g.m[S.T] & 0xFE);
        g.m[S.T] = t_masked;
        let xnz = g.nz(g.x);
        g.m[S.T] = g.nz(xnz | g.m[S.T]);
        out_a = g.nz(pushed);
        step = "keys11";
    } else {
        g.x = g.nz(0xA9);
        try ScanKeyboard(g);
        if g.z {
            g.a = g.nz(2);
            g.m[S.V] = g.a;
        }
        g.x = g.nz(0xA8);
        try ScanKeyboard(g);
        if g.z {
            g.m[S.V] = g.inc(g.m[S.V]);
        }
        g.a = g.nz(3);
        g.m[S.U] = g.a;
        g.x = g.nz(0x9D);
        try ScanKeyboard(g);
        if !g.z {
            g.a = g.nz(0);
            g.x = g.nz(2);
            g.cmp(2, g.m[S.steeringHi]);
            if g.c {
                g.a = g.nz(1);
            }
            g.m[S.U] = g.a;
            g.a = g.nz(128);
            g.m[S.T] = g.a;
        }
        var a = g.nz(g.m[S.V]);
        var inner_step = "keys13";
        if g.z {
            g.m[S.T] = g.nz(g.m[S.xTyreForceNoseLo] & 0xF0);
            g.a = g.nz(g.m[S.xTyreForceNoseHi]);
            try Absolute16Bit(g);
            a = g.lsr(g.a);
            g.m[S.T] = g.ror(g.m[S.T]);
            a = g.lsr(a);
            g.m[S.T] = g.ror(g.m[S.T]);
            g.cmp(a, 12);
            if g.c {
                a = g.nz(12);
            }
            g.m[S.U] = a;
            inner_step = "keys9";
        } else {
            g.cmp(a, 3);
            if g.z {
                step = "keys13";
            } else {
                let xored = g.nz(a ^ g.m[S.steeringLo]);
                g.nz(xored & 1);
                if g.z {
                    inner_step = "keys9";
                } else {
                    try Negate16Bit_plus2(g);
                    g.m[S.U] = g.a;
                    inner_step = "keys9";
                }
            }
        }
        if inner_step == "keys9" {
            a = g.nz(g.m[S.steeringLo]);
            g.c = true;
            a = g.sbc(a, g.m[S.T]);
            g.m[S.T] = a;
            a = g.sbc(g.m[S.steeringHi], g.m[S.U]);
            g.cmp(a, 200);
            if g.c {
                g.a = a;
                try Negate16Bit(g);
                g.m[S.U] = g.a;
                g.m[S.T] = g.nz(g.m[S.T] ^ 1);
                a = g.nz(g.m[S.U]);
            }
            out_a = a;
            step = "keys11";
        }
    }
    return (step, out_a)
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
func steering_cas(_ g: GameState) throws -> (String, u8?) {
    g.x = g.nz(0x9D); // SPACE, scanned first (PHP)
    try ScanKeyboard(g);
    let space = g.php();
    g.bit(g.a, g.m[S.configJoystick]);
    var label: String
    if g.n {
        // Part 1: joystick steering, squared, a quarter as much without SPACE
        g.x = g.nz(1);
        try GetADCChannel(g);
        g.m[S.U] = g.a;
        try g.jsr_site(S.ProcessDrivingKeys &+ 26, Multiply8x8); // (HookJoystick)
        g.plp(space);
        var a = g.a;
        if !g.z {
            a = g.lsr(a);
            g.m[S.T] = g.ror(g.m[S.T]);
            a = g.lsr(a);
            g.m[S.T] = g.ror(g.m[S.T]);
        }
        g.m[S.U] = a; // keys1: STA U
        g.m[S.T] = g.nz(g.m[S.T] & 0xFE);
        let xnz = g.nz(g.x);
        g.m[S.T] = g.nz(xnz | g.m[S.T]); // bit 0 = the direction
        g.a = g.nz(g.m[S.U]);
        label = try assist_steering(g); // JMP AssistSteering
        if label == "keys11" {
            return ("keys11", g.a);
        }
    } else {
        // Part 2: keyboard steering
        g.x = g.nz(0xA9);
        try ScanKeyboard(g);
        if g.z {
            g.a = g.nz(2);
            g.m[S.V] = g.a;
        }
        g.x = g.nz(0xA8);
        try ScanKeyboard(g);
        if g.z {
            g.m[S.V] = g.inc(g.m[S.V]);
        }
        g.a = g.nz(3);
        g.m[S.U] = g.a;
        g.plp(space); // PLP: was SPACE pressed?
        if !g.z {
            g.a = g.nz(0);
            g.x = g.nz(2);
            g.cmp(2, g.m[S.steeringHi]);
            if g.c {
                g.a = g.nz(1);
            }
            g.m[S.U] = g.a;
            g.a = g.nz(128);
            g.m[S.T] = g.a;
        }
        let a = g.nz(g.m[S.V]); // keys6
        if g.z {
            label = "keys7";
        } else {
            g.cmp(a, 3);
            if g.z {
                return ("keys13", nil); // both keys: leave the steering alone
            }
            let xored = g.nz(a ^ g.m[S.steeringLo]);
            g.nz(xored & 1);
            if !g.z {
                try Negate16Bit_plus2(g);
                g.m[S.U] = g.a; // keys8
            }
            label = "keys9";
        }
    }
    if label == "keys7" {
        // centre the wheel
        g.m[S.T] = g.nz(g.m[S.xTyreForceNoseLo] & 0xF0);
        g.a = g.nz(g.m[S.xTyreForceNoseHi]);
        try Absolute16Bit(g);
        var a = g.lsr(g.a);
        g.m[S.T] = g.ror(g.m[S.T]);
        a = g.lsr(a);
        g.m[S.T] = g.ror(g.m[S.T]);
        g.cmp(a, g.m[S.steeringHi]); // no further than the wheel is turned
        g.a = a;
        try g.jsr(set_steering_limit);
        g.m[S.U] = g.a; // keys8
        label = "keys9";
    }
    if label == "keys9" {
        try assist_steering_keys(g); // JMP AssistSteeringKeys (A = steeringLo)
    }
    // keys10: try steering(Hi Lo) - (U T)
    g.c = true;
    let t = g.sbc(g.a, g.m[S.T]);
    g.m[S.T] = t;
    var a = g.sbc(g.m[S.steeringHi], g.m[S.U]);
    g.cmp(a, 200);
    if g.c {
        g.a = a;
        try Negate16Bit(g);
        g.m[S.U] = g.a;
        g.m[S.T] = g.nz(g.m[S.T] ^ 1);
        a = g.nz(g.m[S.U]);
    }
    return ("keys11", a)
}

/// GetSteeringAssist: show or hide the CAS mark on the rev counter, and
/// return X = configAssist (Z set if CAS is off), C = bit 7 of
/// directionFacing (set if the car faces backwards), A preserved.
func get_steering_assist(_ g: GameState) throws {
    let pushed = g.a; // PHA
    let a = g.nz(g.m[S.configAssist]);
    g.scr[S.assistRight1] = a; // (the mark is in the picture)
    let a_4 = g.lsr(a);
    g.scr[S.assistRight2] = a_4;
    let a_5 = g.lsr(a_4);
    g.scr[S.assistLeft2] = a_5;
    g.scr[S.assistLeft1] = g.lsr(a_5);
    let df = g.nz(g.m[S.directionFacing]);
    g.rol(df);
    g.a = g.nz(pushed); // PLA
    g.x = g.nz(g.m[S.configAssist]);
}

/// SetSteeringLimit: after CMP steeringHi, if A >= steeringHi set
/// (A T) = |try steering(Hi Lo)|.
func set_steering_limit(_ g: GameState) throws {
    if g.c {
        g.m[S.T] = g.nz(g.m[S.steeringLo] & 0xFE);
        g.a = g.nz(g.m[S.steeringHi]);
    }
}

/// AssistSteering (the joystick): with A the joystick's steering, return
/// where ProcessDrivingKeys goes on: keys11 (CAS off, or facing backwards:
/// A kept), keys7 (the joystick is hardly steering) or keys10 (CAS applied,
/// A = steeringLo).
func assist_steering(_ g: GameState) throws -> String {
    try g.jsr(get_steering_assist);
    if g.z || g.c {
        return "keys11"; // asst1
    }
    g.cmp(g.a, 5);
    if !g.c {
        return "keys7";
    }
    let a = g.nz(g.m[S.T] ^ 1); // asst4: 3 for right, 2 for left
    g.lsr(a);
    let three = g.nz(3);
    g.a = g.sbc(three, 0);
    try assist(g);
    return "keys10"
}

/// AssistSteeringKeys (the keyboard): apply CAS while a steering key is
/// held, and return A = steeringLo.
func assist_steering_keys(_ g: GameState) throws {
    try g.jsr(get_steering_assist);
    if !g.z && !g.c {
        g.a = g.nz(g.m[S.V]);
        if !g.z {
            try assist(g);
            return;
        }
    }
    g.a = g.nz(g.m[S.steeringLo]); // asst13
}

/// asst5 to asst13: with A = 2 when steering left, set (U T) to the assisted
/// steering change, pulling towards the verge being steered for, harder at
/// low speed and on tighter corners; return A = steeringLo.
func assist(_ g: GameState) throws {
    g.x = g.nz(50); // left: the left verge's entry
    g.cmp(g.a, 2);
    if !g.z {
        g.x = g.nz(10); // right
    }
    // (W V) = try steering(Hi Lo) as a signed number, +256 right or -256 left
    let v = g.nz(g.m[S.steeringLo]);
    g.m[S.V] = v;
    g.lsr(v);
    var a = g.nz(g.m[S.steeringHi]);
    if g.c {
        g.nz(0);
        g.c = true;
        g.m[S.V] = g.sbc(0, g.m[S.V]);
        a = g.sbc(0, g.m[S.steeringHi]);
    }
    g.c = false; // asst7
    a = g.adc(a, 1);
    g.cmp(g.x, 50);
    if g.z {
        a = g.sbc(a, 2);
    }
    g.m[S.W] = a; // asst8
    // (A T) = X-th xVergeRight - (W V), and its size in (V T)
    g.c = true;
    let x = as_usize(g.x);
    g.m[S.T] = g.sbc(g.m[S.xVergeRightLo &+ x], g.m[S.V]);
    g.a = g.sbc(g.m[S.xVergeRightHi &+ x], g.m[S.W]);
    let sign = g.php();
    try g.jsr(Absolute16Bit);
    g.m[S.V] = g.a;
    g.y = g.nz(g.m[S.playerSegmentIndex]);
    // U = max(32 + 2 * max(0, 60 - playerSpeedHi), 16 * the corner's steering)
    g.c = true;
    var a_3 = g.sbc(60, g.m[S.playerSpeedHi]);
    if g.n {
        a_3 = g.nz(0);
    }
    a_3 = g.asl(a_3); // asst9
    a_3 = g.adc(a_3, 32);
    g.m[S.U] = a_3;
    var a_2 = g.nz(g.m[S.segmentSteering &+ as_usize(g.y)]);
    a_2 = g.nz(a_2 & 0x7F);
    g.cmp(a_2, 64);
    if g.c {
        a_2 = g.nz(2);
    }
    g.cmp(a_2, 8); // asst10
    if g.c {
        a_2 = g.nz(7);
    }
    a_2 = g.asl(a_2); // asst11
    a_2 = g.asl(a_2);
    a_2 = g.asl(a_2);
    a_2 = g.asl(a_2);
    g.cmp(a_2, g.m[S.U]);
    if g.c {
        g.m[S.U] = a_2;
    }
    try g.jsr(Multiply8x16); // asst12: (U T) = U * (V T) / 256
    g.a = g.nz(g.m[S.U]);
    g.plp(sign);
    try g.jsr(Absolute16Bit);
    g.m[S.U] = g.a;
    g.m[S.T] = g.nz(g.m[S.T] & 0xFE);
    let lo = g.nz(g.m[S.steeringLo]);
    g.lsr(lo);
    if !g.c {
        try g.jsr(Negate16Bit_plus2);
        g.m[S.U] = g.a;
    }
    g.a = g.nz(g.m[S.steeringLo]); // asst13
}

/// Read a line of up to X characters from the keyboard into the buffer
/// at (Y A), echoing it and padding it with spaces to X characters; SPACE
/// is ignored at the start of the line. Waits for each key.
func GetTextInput(_ g: GameState) throws {
    g.m[S.P] = g.a;
    g.m[S.Q] = g.y;
    g.m[S.W] = g.x;
    g.a = g.nz(2);
    g.x = g.nz(0);
    g.osbyte();
    g.a = g.nz(21);
    g.x = g.nz(0);
    g.osbyte();
    g.y = g.nz(0);
    while true {
        try g.osrdch();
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
        g.cmp(g.a, 0x20);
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
            g.cmp(g.y, g.m[S.W]);
            if g.z {
                g.a = g.nz(7);
            } else {
                let base = (as_usize(g.m[S.P])) | ((as_usize(g.m[S.Q])) << 8);
                g.m[(base &+ as_usize(g.y)) & 0xFFFF] = g.a;
                g.y = g.inc(g.y);
            }
        }
        g.oswrch();
    }
    while true {
        g.cmp(g.y, g.m[S.W]);
        if g.z {
            return;
        }
        g.a = g.nz(0x20);
        let base = (as_usize(g.m[S.P])) | ((as_usize(g.m[S.Q])) << 8);
        g.m[(base &+ as_usize(g.y)) & 0xFFFF] = g.a;
        g.y = g.inc(g.y);
    }
}

/// Read a number of up to two digits from the keyboard into T, asking
/// again (deleting what was typed) until it is a valid number.
func GetNumberInput(_ g: GameState) throws {
    while true {
        g.a = g.nz(as_u8((S.T & 0xFF)));
        g.y = g.nz(as_u8((S.T >> 8)));
        g.x = g.nz(2);
        try GetTextInput(g);
        try g.jsr(GetNumberFromText);
        if !g.c {
            return;
        }
        while true {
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
func GetDriverName(_ g: GameState) throws {
    g.x = g.nz(g.m[S.currentPlayer]);
    try g.jsr(GetDriverAddress);
    g.x = g.nz(12);
    try GetTextInput(g);
}

/// Check the shifted configuration keys (Y is the number of keys to
/// check, less one) and act on them: pause the game (waiting, with the
/// track lines reset, until the unpause key), and change the volume.
func ProcessShiftedKeys(_ g: GameState) throws {
    g.m[S.T] = g.y;
    g.x = g.nz(0xFF);
    try g.jsr(ScanKeyboard);
    if !g.z {
        return;
    }
    g.y = g.nz(g.m[S.T]);
    while true {
        g.m[S.T] = g.y;
        g.x = g.nz(g.m[S.shiftedKeys &+ as_usize(g.y)]);
        try g.jsr(ScanKeyboard);
        if g.z {
            g.y = g.nz(g.m[S.T]);
            g.a = g.nz(g.m[S.configKeys &+ as_usize(g.y)] & 0x0F);
            g.x = g.nz(g.a);
            g.a = g.nz(g.m[S.configKeys &+ as_usize(g.y)] & 0xF0);
            g.m[S.configStop &+ as_usize(g.x)] = g.a;
            break;
        }
        g.y = g.nz(g.m[S.T]);
        g.y = g.dec(g.y);
        if g.n {
            break;
        }
    }
    g.a = g.nz(g.m[S.configPause]);
    if !g.z {
        if g.n {
            try g.jsr(FlushSoundBuffers);
            while true {
                try g.wait(S.shif4);
                try g.jsr(ResetTrackLines);
                g.x = g.nz(0xA6);
                try g.jsr(ScanKeyboard);
                if g.z {
                    break;
                }
            }
        }
        g.m[S.soundRevCount] = g.inc(g.m[S.soundRevCount]);
        g.a = g.nz(0);
        g.m[S.configPause] = g.a;
    }
    g.y = g.nz(g.m[S.volumeLevel]);
    g.a = g.nz(g.m[S.mainLoopCounterLo] & 1);
    if g.z {
        g.a = g.nz(g.m[S.configVolume]);
        if g.z {
            return;
        }
        var change = true;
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
            g.m[S.volumeLevel] = g.y;
            g.a = g.nz(g.y);
            g.a = g.nz(g.a ^ 0xFF);
            g.c = false;
            g.a = g.adc(g.a, 1);
            let s1 = g.asl(g.a);
            let s2 = g.asl(s1);
            g.a = g.asl(s2);
            g.m[S.envelopeData &+ 12] = g.a;
            g.a = g.nz(0);
            try g.jsr(DefineEnvelope);
            g.m[S.soundRevCount] = g.inc(g.m[S.soundRevCount]);
        }
    }
    g.a = g.nz(0);
    g.m[S.configVolume] = g.a;
}

/// If SHIFT and right arrow are pressed (and were not already held),
/// restart the game from the main menu (RestartGame, which never returns);
/// otherwise return.
func CheckRestartKeys(_ g: GameState) throws {
    g.x = g.nz(0xFF);
    try g.jsr(ScanKeyboard);
    if g.z {
        g.x = g.nz(0x86);
        try g.jsr(ScanKeyboard);
        if g.z {
            g.bit(g.a, g.m[S.pressingShiftArrow]);
            if g.n {
                return;
            }
            try RestartGame(g);
        }
    }
    g.m[S.pressingShiftArrow] = g.lsr(g.m[S.pressingShiftArrow]);
}

/// Restart the game: reset the stack to where the game started it and
/// jump to MainLoop (never returns).
func RestartGame(_ g: GameState) throws -> Never {
    g.x = g.nz(g.m[S.startingStack]);
    let s = g.x;
    g.m[S.pressingShiftArrow] = g.ror(g.m[S.pressingShiftArrow]);
    try g.jump(S.MainLoop, s);
}

/// Print a prompt and wait for SPACE (falls into WaitForSpaceReturn with A = 0).
func WaitForSpace(_ g: GameState) throws {
    g.a = g.nz(0);
    try WaitForSpaceReturn(g);
}

/// Print a prompt and wait for SPACE to be released and pressed, or, if
/// bit 7 of A is set, for RETURN too (clearing bit 7 of G if it was RETURN).
/// Checks the restart keys while it waits.
func WaitForSpaceReturn(_ g: GameState) throws {
    g.m[S.G] = g.a;
    g.x = g.nz(30);
    try g.jsr(PrintToken);
    let as_space = return_as_space() && (g.m[S.G] & 0x80) == 0;
    while true {
        try g.wait(S.wait1);
        g.x = g.nz(0x9D);
        try g.jsr(ScanKeyboard);
        if !g.z {
            if as_space {
                g.x = g.nz(0xB6);
                try g.jsr(ScanKeyboard);
                if g.z {
                    continue;
                }
            }
            break;
        }
    }
    while true {
        try g.wait(S.wait2);
        g.x = g.nz(0x9D);
        try g.jsr(ScanKeyboard);
        if g.z {
            return;
        }
        if as_space {
            g.x = g.nz(0xB6);
            try g.jsr(ScanKeyboard);
            if g.z {
                return;
            }
        }
        try g.jsr(CheckRestartKeys);
        g.bit(g.a, g.m[S.G]);
        if !g.n {
            continue;
        }
        g.x = g.nz(0xB6);
        try g.jsr(ScanKeyboard);
        if g.z {
            g.m[S.G] = g.lsr(g.m[S.G]);
            return;
        }
    }
}

/// Wait for a menu choice from keys 1 to X (highlighting it) and then
/// SPACE; return the choice, less one, in X. Checks the restart keys while
/// it waits.
func GetMenuOption(_ g: GameState) throws {
    g.y = g.nz(0);
    g.m[S.W] = g.y;
    g.m[S.U] = g.x;
    while true {
        try g.wait(S.mopt1);
        try g.jsr(CheckRestartKeys);
        g.y = g.nz(g.m[S.U]);
        var pressed = false;
        while true {
            g.m[S.V] = g.y;
            g.x = g.nz(g.m[menu_keys() &+ as_usize(g.y)]); // (menuKeysSup with CAS)
            try g.jsr(ScanKeyboard);
            if !g.z && g.m[S.V] == 0 && return_as_space() {
                g.x = g.nz(0xB6);
                try g.jsr(ScanKeyboard);
            }
            if g.z {
                pressed = true;
                break;
            }
            g.y = g.nz(g.m[S.V]);
            g.y = g.dec(g.y);
            if g.n {
                break;
            }
        }
        if !pressed {
            continue;
        }
        g.y = g.nz(g.m[S.V]);
        if g.z {
            g.a = g.nz(g.m[S.W]);
            if g.z {
                continue;
            }
            g.a = g.nz(152);
            g.scr[S.row24_column5] = g.a;
            g.x = g.nz(g.m[S.G]);
            g.x = g.dec(g.x);
            return;
        }
        g.m[S.G] = g.y;
        g.a = g.nz(g.m[S.W]);
        if g.z {
            g.x = g.nz(30);
            g.m[S.W] = g.x;
            try g.jsr(PrintToken);
        }
        g.x = g.nz(0);
        g.y = g.nz(1);
        while true {
            g.a = g.nz(132);
            g.cmp(g.y, g.m[S.G]);
            if g.z {
                g.a = g.nz(129);
            }
            g.scr[S.row18_column5 &+ as_usize(g.x)] = g.a;
            g.a = g.nz(g.x);
            g.c = false;
            g.a = g.adc(g.a, 80);
            g.x = g.nz(g.a);
            g.y = g.inc(g.y);
            g.cmp(g.y, g.m[S.U]);
            if g.c && !g.z {
                break;
            }
        }
    }
}

/// Ask for the rear and front wing settings, then wait for SPACE.
func GetWingSettings(_ g: GameState) throws {
    g.menu = .wings(0);
    g.x = g.nz(5);
    try g.jsr(PrintHeader);
    g.x = g.nz(24);
    try g.jsr(PrintToken);
    try GetNumberInput(g);
    g.m[S.rearWingSetting] = g.a;
    g.menu = .wings(1);
    g.x = g.nz(25);
    try g.jsr(PrintToken);
    try GetNumberInput(g);
    g.m[S.frontWingSetting] = g.a;
    g.menu = .wings(2);
    try WaitForSpace(g);
    g.menu = nil;
}

