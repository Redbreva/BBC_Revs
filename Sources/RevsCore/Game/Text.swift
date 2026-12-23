import Foundation



/// Set the foreground and background colours in token31 for table row Y
/// (alternating rows), in colour scheme colourScheme.
func SetRowColours(_ g: GameState) throws {
    let ynz = g.nz(g.y);
    let a = g.nz(ynz & 1);
    g.c = false;
    let sum = g.adc(a, g.m[S.colourScheme]);
    let x = g.nz(sum);
    g.x = x;
    let xi = as_usize(x);
    g.m[S.token31 &+ 5] = g.nz(g.m[S.rowColours &+ xi]);
    g.a = g.nz(g.m[S.rowColours &+ 2 &+ xi]);
    g.m[S.token31 &+ 3] = g.a;
}

/// Return A = the two-digit number whose characters are in T and U (a
/// leading space counts as 0), with C clear if it is valid and at most 40,
/// set otherwise.
func GetNumberFromText(_ g: GameState) throws {
    var a = g.nz(g.m[S.T]);
    g.cmp(a, 0x20);
    if g.z {
        a = g.nz(0x30);
    }
    g.c = true;
    a = g.sbc(a, 0x30);
    g.cmp(a, 10);
    g.a = a;
    if g.c {
        return;
    }
    g.m[S.T] = a;
    let x = g.nz(g.m[S.U]);
    g.x = x;
    g.cmp(x, 0x20);
    g.c = false;
    if g.z {
        return;
    }
    let s1 = g.asl(a);
    a = g.asl(s1);
    a = g.adc(a, g.m[S.T]);
    a = g.asl(a);
    g.m[S.T] = a;
    a = g.nz(x);
    g.c = true;
    a = g.sbc(a, 0x30);
    g.cmp(a, 10);
    g.a = a;
    if g.c {
        return;
    }
    a = g.adc(a, g.m[S.T]);
    g.a = a;
    g.cmp(a, 41);
}

/// Draw the chequered lines above and below the header in mode 7.
func PrintHeaderChecks(_ g: GameState) throws {
    var y = UInt8(1);
    var a: UInt8
    var x: UInt8
    while true {
        let yi = as_usize(y);
        g.m[S.T] = g.nz(g.m[S.endChecks &+ yi]);
        x = g.nz(g.m[S.startChecks &+ yi]);
        g.scr[S.row2_column1 &+ as_usize(x)] = g.nz(151);
        a = g.nz(226);
        while true {
            x = g.inc(x);
            g.scr[S.row2_column1 &+ as_usize(x)] = a;
            a = g.nz(230);
            g.cmp(x, g.m[S.T]);
            if g.z {
                break;
            }
        }
        y = g.dec(y);
        if g.n {
            break;
        }
    }
    g.a = a;
    g.x = x;
    g.y = y;
}

/// PrintCharacter at double width, half at a time (bit 7 of W picks the
/// right half; W must be non-zero).
func PrintCharacter_minus6(_ g: GameState) throws {
    g.m[S.characterDef] = g.a;
    try print_character_inner(g);
}

/// Print character A: with OSWRCH in mode 7 (bit 7 of printMode set),
/// or into screen memory at (xCursor, yCursor) in the custom screen mode,
/// moving xCursor on. A, X and Y are preserved.
func PrintCharacter(_ g: GameState) throws {
    g.bit(g.a, g.m[S.printMode]);
    if g.n {
        g.oswrch();
        return;
    }
    g.m[S.characterDef] = g.a;
    character(g, g.a);
    g.a = g.nz(0);
    g.m[S.W] = 0;
    try print_character_inner(g);
}

func print_character_inner(_ g: GameState) throws {
    let saved_x = g.x;
    let saved_y = g.y;
    g.a = g.nz(g.x);
    g.a = g.nz(g.y);
    g.y = g.nz(as_u8((S.characterDef >> 8)));
    g.x = g.nz(as_u8((S.characterDef & 0xFF)));
    g.a = g.nz(10);
    g.osword();
    g.a = g.nz(g.m[S.W]);
    if !g.z {
        var x = UInt8(8);
        while true {
            var a = g.nz(g.m[S.characterDef &+ as_usize(x)]);
            g.bit(a, g.m[S.W]);
            if g.n {
                a = g.asl(a);
                a = g.asl(a);
                a = g.asl(a);
                a = g.asl(a);
            } else {
                a = g.nz(a & 0xF0);
            }
            g.m[S.characterDef &+ as_usize(x)] = a;
            x = g.dec(x);
            if g.z {
                break;
            }
        }
    }
    g.y = g.nz(g.m[S.yCursor]);
    g.a = g.nz(g.m[S.xCursor]);
    try GetScreenAddress_minus2(g);
    var x = UInt8(8);
    var y = g.y;
    while true {
        let a = g.nz(g.m[S.characterDef &+ as_usize(x)]);
        let base = (as_usize(g.m[S.P])) | ((as_usize(g.m[S.Q])) << 8);
        let addr = (base &+ as_usize(y)) & 0xFFFF;
        if in_bitmap(addr) {
            g.scr[addr] = a;
        } else {
            g.m[addr] = a;
        }
        y = g.dec(y);
        if g.n {
            g.c = true;
            g.m[S.P] = g.sbc(g.m[S.P], 0x40);
            g.m[S.Q] = g.sbc(g.m[S.Q], 1);
            y = g.nz(7);
        }
        x = g.dec(x);
        if g.z {
            break;
        }
    }
    g.m[S.xCursor] = g.inc(g.m[S.xCursor]);
    g.y = g.nz(saved_y);
    g.x = g.nz(saved_x);
    g.a = g.nz(g.m[S.characterDef]);
}

/// Print A spaces (1 to 39). Returns Z set.
func PrintSpaces(_ g: GameState) throws {
    g.m[S.T] = g.a;
    while true {
        g.a = g.nz(0x20);
        try PrintCharacter(g);
        g.m[S.T] = g.dec(g.m[S.T]);
        if g.z {
            break;
        }
    }
}

/// Print the 12-character driver name at (Y A).
func PrintDriverName(_ g: GameState) throws {
    g.m[S.S] = g.y;
    g.m[S.R] = g.a;
    g.y = g.nz(0);
    while true {
        let base = (as_usize(g.m[S.R])) | ((as_usize(g.m[S.S])) << 8);
        let addr = (base &+ as_usize(g.y)) & 0xFFFF;
        g.a = g.nz(g.m[addr]);
        try PrintCharacter(g);
        g.y = g.inc(g.y);
        g.cmp(g.y, 12);
        if g.z {
            break;
        }
    }
}

/// Print the current gear on the gear stick, in double-width characters.
func PrintGearNumber(_ g: GameState) throws {
    g.a = g.nz(34);
    g.m[S.xCursor] = g.a;
    g.m[S.W] = g.a;
    g.a = g.nz(215);
    g.m[S.yCursor] = g.a;
    g.x = g.nz(g.m[S.gearNumber]);
    g.a = g.nz(g.m[S.gearNumberText &+ as_usize(g.x)]);
    try PrintCharacter_minus6(g);
    g.x = g.nz(0xFF);
    g.m[S.W] = g.x;
    try PrintCharacter_minus6(g);
}

/// Print2DigitBCD at character column X, pixel row Y.
func Print2DigitBCD_minus6(_ g: GameState) throws {
    g.m[S.xCursor] = g.x;
    g.m[S.yCursor] = g.y;
    try Print2DigitBCD(g);
}

/// Print the BCD number A as two digits: a leading zero as a space
/// unless bit 7 of G is set, and only the first digit if bit 6 is set.
/// G is shifted left two places. (Zeroes print as the letter O.)
func Print2DigitBCD(_ g: GameState) throws {
    let pushed = g.a;
    let s1 = g.lsr(g.a);
    let s2 = g.lsr(s1);
    let s3 = g.lsr(s2);
    var a = g.lsr(s3);
    if g.z {
        a = g.nz(0x1F);
        g.bit(a, g.m[S.G]);
        if !g.n {
            a = g.nz(0xF0);
        }
    }
    g.c = false;
    g.a = g.adc(a, 0x30);
    try PrintCharacter(g);
    g.m[S.G] = g.asl(g.m[S.G]);
    a = g.nz(pushed);
    g.m[S.G] = g.asl(g.m[S.G]);
    if g.c {
        g.a = a;
        return;
    }
    a = g.nz(a & 0x0F);
    if g.z {
        a = g.nz(0x1F);
    }
    g.c = false;
    g.a = g.adc(a, 0x30);
    try PrintCharacter(g);
}

/// Print the name of the driver in race position Y.
func PrintPositionName(_ g: GameState) throws {
    g.x = g.nz(g.m[S.driversInOrder &+ as_usize(g.y)]);
    g.m[S.driverPrinted] = g.x;
    try GetDriverAddress(g);
    try PrintDriverName(g);
}

/// Print the name of the driver in position Y in the header's "In
/// front" (A = 24) or "Behind" (A = 33) slot.
func PrintNearestDriver(_ g: GameState) throws {
    g.m[S.yCursor] = g.a;
    g.a = g.nz(27);
    g.m[S.xCursor] = 27;
    try PrintPositionName(g);
}

/// Print the BCD number (A totalPointsLo,X) as four digits and a
/// space, in the format in G.
func Print4DigitBCD(_ g: GameState) throws {
    try Print2DigitBCD(g);
    try print4_plus3(g);
}

func print4_plus3(_ g: GameState) throws {
    g.a = g.nz(g.m[S.totalPointsLo &+ as_usize(g.x)]);
    try Print2DigitBCD(g);
    g.a = g.nz(1);
    try PrintSpaces(g);
}

/// Print driver X's total points, right-aligned, as two to four digits.
func Print234DigitBCD(_ g: GameState) throws {
    g.a = g.nz(2);
    try PrintSpaces(g);
    g.a = g.nz(0x20);
    g.m[S.G] = 0x20;
    g.a = g.nz(g.m[S.totalPointsHi &+ as_usize(g.x)]);
    if !g.z {
        try Print4DigitBCD(g);
        return;
    }
    g.a = g.nz(2);
    try PrintSpaces(g);
    g.m[S.G] = g.lsr(g.m[S.G]);
    if !g.z {
        try print4_plus3(g);
        return;
    }
    try Print4DigitBCD(g);
}

/// Print driver X's best lap time as minutes:seconds.tenths, in the
/// format in A (bit 5 set: leave off the tenths).
func PrintTimer(_ g: GameState) throws {
    g.m[S.G] = g.a;
    g.a = g.nz(g.m[S.bestLapMinutes &+ as_usize(g.x)]);
    try Print2DigitBCD(g);
    g.a = g.nz(0x3A);
    try PrintCharacter(g);
    g.a = g.nz(g.m[S.bestLapSeconds &+ as_usize(g.x)]);
    try Print2DigitBCD(g);
    g.m[S.G] = g.asl(g.m[S.G]);
    if g.c {
        return;
    }
    g.a = g.nz(0x2E);
    try PrintCharacter(g);
    g.a = g.nz(g.m[S.bestLapTenths &+ as_usize(g.x)]);
    try Print2DigitBCD(g);
}

/// Print the player's best lap time, then the current lap time, in the header.
func PrintBestLapTime(_ g: GameState) throws {
    g.x = g.nz(32);
    g.m[S.xCursor] = 32;
    g.x = g.inc(g.x);
    g.m[S.yCursor] = g.x;
    g.x = g.nz(g.m[S.currentPlayer]);
    g.a = g.nz(0x26);
    try PrintTimer(g);
    try PrintLapTime(g);
}

/// Print the current lap time in the header.
func PrintLapTime(_ g: GameState) throws {
    g.a = g.nz(0x28);
    try PrintLapTime_plus2(g);
}

/// Print the current lap time in the header, in the format in A.
func PrintLapTime_plus2(_ g: GameState) throws {
    g.x = g.nz(10);
    g.m[S.xCursor] = 10;
    g.x = g.nz(33);
    g.m[S.yCursor] = 33;
    g.x = g.nz(21);
    try PrintTimer(g);
}

/// Apply any change to the player's race position and print it, and
/// reprint the drivers in front and behind if they have changed.
func UpdatePositionInfo(_ g: GameState) throws {
    g.a = g.nz(g.m[S.positionChangeBCD]);
    if !g.z {
        g.c = false;
        g.a = g.adc_decimal(g.a, g.m[S.currentPositionBCD]);
        g.m[S.currentPositionBCD] = g.a;
        if !g.z {
            g.cmp(g.a, 0x21);
            if !g.c {
                g.x = g.nz(0);
                g.m[S.positionChangeBCD] = 0;
                g.m[S.G] = 0;
                g.x = g.nz(10);
                g.y = g.nz(24);
                try Print2DigitBCD_minus6(g);
            }
        }
    }
    g.bit(g.a, g.m[S.updateDriverInfo]);
    if g.n {
        g.y = g.nz(g.m[S.positionAhead]);
        g.a = g.nz(24);
        try PrintNearestDriver(g);
        g.y = g.nz(g.m[S.positionBehind]);
        g.a = g.nz(33);
        try PrintNearestDriver(g);
    }
    g.m[S.updateDriverInfo] = g.lsr(g.m[S.updateDriverInfo]);
}

/// Print token X: its characters, runs of spaces (bytes 160 to 199)
/// and other tokens (200 + n; token 54 is printed as header 0), up to a
/// 255 terminator.
func PrintToken(_ g: GameState) throws {
    g.y = g.nz(0);
    while true {
        let s_val = g.nz(g.m[S.tokenHi &+ as_usize(g.x)]);
        g.m[S.S] = s_val;
        let r_val = g.nz(g.m[S.tokenLo &+ as_usize(g.x)]);
        g.m[S.R] = r_val;
        g.a = r_val;
        while true {
            let base = (as_usize(g.m[S.R])) | ((as_usize(g.m[S.S])) << 8);
            let addr = (base &+ as_usize(g.y)) & 0xFFFF;
            g.a = g.nz(g.m[addr]);
            g.cmp(g.a, 255);
            if g.z {
                return;
            }
            g.cmp(g.a, 200);
            if g.c {
                break;
            }
            g.cmp(g.a, 160);
            if g.c {
                g.a = g.sbc(g.a, 160);
                try PrintSpaces(g);
                if !g.z {
                    try PrintCharacter(g);
                }
            } else {
                try PrintCharacter(g);
            }
            g.y = g.inc(g.y);
        }
        g.c = true;
        g.a = g.sbc(g.a, 200);
        g.m[S.T] = g.a;
        let saved_x = g.nz(g.x);
        let saved_y = g.nz(g.y);
        g.x = g.nz(g.m[S.T]);
        g.cmp(g.x, 54);
        if g.z {
            g.x = g.nz(0);
            try g.jsr(PrintHeader);
        } else {
            try g.jsr(PrintToken);
        }
        g.a = g.nz(saved_y);
        g.y = g.nz(g.a);
        g.a = g.nz(saved_x);
        g.x = g.nz(g.a);
        g.y = g.inc(g.y);
    }
}

/// Print header X: token 33 with the header's position, padding and
/// colours patched into it, then token 200 + X.
func PrintHeader(_ g: GameState) throws {
    let xi = as_usize(g.x);
    let xh = g.nz(g.m[S.xHeader &+ xi]);
    g.m[S.token33 &+ 2] = xh;
    let yh = g.nz(g.m[S.yHeader &+ xi]);
    g.m[S.token33 &+ 3] = yh;
    let hs = g.nz(g.m[S.headerSpaces &+ xi]);
    g.m[S.token33 &+ 5] = hs;
    let hb = g.nz(g.m[S.headerBackground &+ xi]);
    g.m[S.token34 &+ 1] = hb;
    let hf = g.nz(g.m[S.headerForeground &+ xi]);
    g.m[S.token34 &+ 3] = hf;
    g.a = g.nz(g.x);
    g.c = false;
    g.a = g.adc(g.a, 200);
    g.m[S.token34 &+ 4] = g.a;
    g.x = g.nz(33);
    try g.jsr(PrintToken);
}

func print_line(_ g: GameState) throws {
    g.m[S.yCursor] = g.a;
    g.a = g.nz(1);
    g.m[S.xCursor] = g.a;
    try PrintToken(g);
}

/// Print token X on the first line of the screen, at (1, 24).
func PrintFirstLine(_ g: GameState) throws {
    g.a = g.nz(24);
    try print_line(g);
}

/// Print token X on the second line of the screen, at (1, 33).
func PrintSecondLine(_ g: GameState) throws {
    g.a = g.nz(33);
    try print_line(g);
}

/// Print token X on the second line, and token 45 (a gap) on the first line.
func PrintSecondLineGap(_ g: GameState) throws {
    try g.jsr(PrintSecondLine);
    g.x = g.nz(45);
    try g.jsr(PrintFirstLine);
}

/// Print the race class (Novice, Amateur or Professional).
func PrintRaceClass(_ g: GameState) throws {
    g.c = false;
    let rc = g.nz(g.m[S.raceClass]);
    g.a = g.adc(rc, 7);
    g.x = g.nz(g.a);
    try g.jsr(PrintToken);
}

/// Update the lap timer and the lap and qualifying messages on the
/// first and second lines.
func UpdateLapTimers(_ g: GameState) throws {
    g.a = g.nz(g.m[S.raceStarted]);
    if g.n {
        g.bit(g.a, g.m[S.updateDrivingInfo]);
        if g.n {
            g.a = g.nz(0);
            g.m[S.updateDrivingInfo] = 0;
            g.m[S.G] = 0;
            g.x = g.nz(g.m[S.currentPlayer]);
            let lap = g.nz(g.m[S.driverLapNumber &+ as_usize(g.x)]);
            g.cmp(lap, 1);
            let inv = g.nz(lap ^ 0xFF);
            g.a = g.adc(inv, g.m[S.numberOfLaps]);
            let saved = g.php();
            try g.jsr(ConvertNumberToBCD);
            g.x = g.nz(12);
            g.y = g.nz(33);
            try g.jsr(Print2DigitBCD_minus6);
            g.plp(saved);
            if g.n {
                g.x = g.nz(53);
                try g.jsr(PrintSecondLineGap);
            }
        }
        g.a = g.nz(g.m[S.leaveTrackTimer]);
        if !g.z {
            return;
        }
        try g.jsr(UpdatePositionInfo);
        return;
    }
    g.x = g.nz(1);
    try g.jsr(AddTimeToTimer);
    g.bit(g.a, g.m[S.updateDrivingInfo]);
    var step: String
    if g.v {
        step = "laps4";
    } else if !g.n {
        step = "laps6";
    } else {
        g.m[S.updateDrivingInfo] = g.lsr(g.m[S.updateDrivingInfo]);
        g.a = g.nz(33);
        g.c = false;
        g.a = g.adc(g.a, g.m[S.firstLapStarted]);
        g.m[S.firstLapStarted] = g.a;
        if !g.z {
            g.a = g.nz(0b0010_0110);
            try g.jsr(PrintLapTime_plus2);
        }
        g.x = g.nz(1);
        try g.jsr(ZeroTimer);
        step = (g.z ? "laps6" : "laps4");
    }
    if step == "laps4" {
        g.a = g.nz(g.m[S.firstLapStarted]);
        if g.z {
            step = "laps5";
        } else {
            g.m[S.firstLapStarted] = g.dec(g.m[S.firstLapStarted]);
            if !g.z {
                step = "laps6";
            } else {
                try g.jsr(PrintBestLapTime);
                g.a = g.nz(2);
                try g.jsr(PrintSpaces);
                step = (g.z ? "laps6" : "laps5");
            }
        }
    }
    if step == "laps5" && g.c {
        try g.jsr(PrintLapTime);
    }
    g.a = g.nz(g.m[S.qualifyingTime]);
    if g.n {
        return;
    }
    g.cmp(g.a, g.m[S.clockMinutes]);
    if !g.c {
        g.a = g.nz(g.m[S.qualifyTimeEnding]);
        if g.n {
            return;
        }
        g.a = g.nz(0b1100_0000);
        g.m[S.qualifyTimeEnding] = g.a;
        g.a = g.nz(60);
        g.m[S.leaveTrackTimer] = g.a;
        g.x = g.nz(42);
        try g.jsr(PrintFirstLine);
        return;
    }
    if !g.z {
        return;
    }
    g.bit(g.a, g.m[S.qualifyTimeEnding]);
    if g.v {
        return;
    }
    g.a = g.nz(0b0100_0000);
    g.m[S.qualifyTimeEnding] = g.a;
    g.x = g.nz(41);
    try g.jsr(PrintFirstLine);
}

/// Print the "DRIVER ->" prompt and the current player's name, then wait
/// for SPACE.
func PrintDriverPrompt(_ g: GameState) throws {
    g.menu = .driver;
    g.x = g.nz(29);
    try g.jsr(PrintToken);
    g.x = g.nz(g.m[S.currentPlayer]);
    try g.jsr(GetDriverAddress);
    try g.jsr(PrintDriverName);
    try g.jsr(WaitForSpace);
}

/// Print the table of drivers under header X, in colour scheme A (bits
/// 0-3), with each driver's lap time (A = 0), race points (bit 7 of A set)
/// or the points for the race positions, then wait for SPACE or RETURN.
func PrintDriverTable(_ g: GameState) throws {
    g.menu = .table(Int(g.x));
    let saved = g.a;
    g.a = g.nz(g.a & 0b0000_1111);
    g.m[S.colourScheme] = g.a;
    try g.jsr(PrintHeader);
    g.y = g.nz(0);
    while true {
        g.m[S.rowCounter] = g.y;
        g.a = g.nz(0);
        g.m[S.G] = g.a;
        try g.jsr(SetRowColours);
        g.x = g.nz(32);
        try g.jsr(PrintToken);
        g.y = g.nz(g.m[S.rowCounter]);
        g.a = g.nz(g.m[S.positionNumber &+ as_usize(g.y)]);
        g.bit(g.a, g.m[S.raceStarted]);
        if !g.n {
            g.a = g.nz(g.y);
        }
        try g.jsr(ConvertNumberToBCD);
        try g.jsr(Print2DigitBCD);
        g.x = g.nz(31);
        try g.jsr(PrintToken);
        g.y = g.nz(g.m[S.rowCounter]);
        try g.jsr(PrintPositionName);
        g.x = g.nz(31);
        try g.jsr(PrintToken);
        g.x = g.nz(g.m[S.driverPrinted]);
        g.a = g.nz(saved);
        if g.z {
            g.a = g.nz(0b0010_0110);
            try g.jsr(PrintTimer);
        } else {
            var step = "dtab4";
            if !g.n {
                g.a = g.nz(g.m[S.rowCounter]);
                g.c = false;
                g.a = g.adc(g.a, 20);
                g.cmp(g.a, 26);
                g.x = g.nz(g.a);
                if !g.c {
                    step = "dtab5";
                } else {
                    g.a = g.nz(7);
                    try g.jsr(PrintSpaces);
                    step = (g.z ? "dtab6" : "dtab4");
                }
            }
            if step == "dtab4" {
                g.a = g.nz(0b0010_1000);
                g.m[S.G] = g.a;
                g.a = g.nz(g.m[S.totalPointsTop &+ as_usize(g.x)]);
                if g.z {
                    step = "dtab5";
                } else {
                    try g.jsr(Print2DigitBCD);
                    g.a = g.nz(g.m[S.totalPointsHi &+ as_usize(g.x)]);
                    try g.jsr(Print4DigitBCD);
                }
            }
            if step == "dtab5" {
                try g.jsr(Print234DigitBCD);
            }
        }
        g.y = g.nz(g.m[S.rowCounter]);
        g.y = g.inc(g.y);
        g.cmp(g.y, 20);
        if g.z {
            break;
        }
    }
    g.a = g.nz(3);
    try g.jsr(PrintSpaces);
    g.a = g.nz(156);
    g.oswrch();
    g.a = g.nz(g.m[S.raceStarted]);
    if g.n {
        g.x = g.nz(49);
        try g.jsr(PrintToken);
        try g.jsr(PrintRaceClass);
        g.a = g.nz(g.m[S.lapsMenuOption]);
        g.c = false;
        g.a = g.adc(g.a, 218);
        g.m[S.token50 &+ 3] = g.a;
        g.x = g.nz(50);
        try g.jsr(PrintToken);
    }
    g.a = g.nz(saved);
    try g.jsr(WaitForSpaceReturn);
}


