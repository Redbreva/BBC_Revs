"""Category: Text."""

from ..harness import routine
from .. import scene, symbols as S
from ..picture import in_bitmap
from .drawing import GetScreenAddress_minus2
from .drivers import AddTimeToTimer, GetDriverAddress, ZeroTimer
from .maths import ConvertNumberToBCD


@routine()
def SetRowColours(g):
    """Set the foreground and background colours in token31 for table row Y
    (alternating rows), in colour scheme colourScheme."""
    m = g.m
    a = g.nz(g.nz(g.y) & 1)
    g.c = 0
    x = g.x = g.nz(g.adc(a, m[S.colourScheme]))
    m[S.token31 + 5] = g.nz(m[S.rowColours + x])
    g.a = m[S.token31 + 3] = g.nz(m[S.rowColours + 2 + x])


@routine()
def GetNumberFromText(g):
    """Return A = the two-digit number whose characters are in T and U (a
    leading space counts as 0), with C clear if it is valid and at most 40,
    set otherwise."""
    m = g.m
    a = g.nz(m[S.T])
    g.cmp(a, 0x20)
    if g.z:
        a = g.nz(0x30)
    g.c = 1
    a = g.sbc(a, 0x30)
    g.cmp(a, 10)
    g.a = a
    if g.c:
        return
    m[S.T] = a
    x = g.x = g.nz(m[S.U])
    g.cmp(x, 0x20)
    g.c = 0
    if g.z:                                 # a single digit
        return
    a = g.asl(g.asl(a))
    a = g.adc(a, m[S.T])
    m[S.T] = a = g.asl(a)                   # 10 * the first digit
    a = g.nz(x)
    g.c = 1
    a = g.sbc(a, 0x30)
    g.cmp(a, 10)
    g.a = a
    if g.c:
        return
    g.a = a = g.adc(a, m[S.T])
    g.cmp(a, 41)


@routine()
def PrintHeaderChecks(g):
    """Draw the chequered lines above and below the header in mode 7."""
    m = g.m
    y = 1
    while True:
        m[S.T] = g.nz(m[S.endChecks + y])
        x = g.nz(m[S.startChecks + y])
        g.scr[S.row2_column1 + x] = g.nz(151)
        a = g.nz(226)
        while True:
            x = g.inc(x)
            g.scr[S.row2_column1 + x] = a
            a = g.nz(230)
            g.cmp(x, m[S.T])
            if g.z:
                break
        y = g.dec(y)
        if g.n:
            break
    g.a, g.x, g.y = a, x, y


@routine("PrintCharacter", offset=-6)
def PrintCharacter_minus6(g):
    """PrintCharacter at double width, half at a time (bit 7 of W picks the
    right half; W must be non-zero)."""
    g.m[S.characterDef] = g.a
    _print_character(g)


@routine()
def PrintCharacter(g):
    """Print character A: with OSWRCH in mode 7 (bit 7 of printMode set),
    or into screen memory at (xCursor, yCursor) in the custom screen mode,
    moving xCursor on. A, X and Y are preserved."""
    m = g.m
    g.bit(g.a, m[S.printMode])
    if g.n:
        g.oswrch()
        return
    m[S.characterDef] = g.a
    scene.character(g, g.a)
    g.a = g.nz(0)
    m[S.W] = 0
    _print_character(g)


def _print_character(g):
    m = g.m
    saved_x, saved_y = g.x, g.y             # (pushed on the stack)
    g.a = g.nz(g.x)
    g.a = g.nz(g.y)
    g.y = g.nz(S.characterDef >> 8)
    g.x = g.nz(S.characterDef & 0xFF)
    g.a = g.nz(10)
    g.osword()                              # read the character definition
    g.a = g.nz(m[S.W])
    if not g.z:                             # double width: keep one half
        x = 8
        while True:
            a = g.nz(m[S.characterDef + x])
            g.bit(a, m[S.W])
            if g.n:
                a = g.asl(g.asl(g.asl(g.asl(a))))
            else:
                a = g.nz(a & 0xF0)
            m[S.characterDef + x] = a
            x = g.dec(x)
            if g.z:
                break
    g.y = g.nz(m[S.yCursor])
    g.a = g.nz(m[S.xCursor])
    GetScreenAddress_minus2(g)
    x = 8
    y = g.y
    while True:
        a = g.nz(m[S.characterDef + x])
        addr = ((m[S.P] | (m[S.Q] << 8)) + y) & 0xFFFF
        # (a character on the last text line runs on into the sky rows,
        # which are the game's memory: revs/picture.py)
        (g.scr if in_bitmap(addr) else m)[addr] = a
        y = g.dec(y)
        if g.n:                             # into the character row above
            g.c = 1
            m[S.P] = g.sbc(m[S.P], 0x40)
            m[S.Q] = g.sbc(m[S.Q], 1)
            y = g.nz(7)
        x = g.dec(x)
        if g.z:
            break
    m[S.xCursor] = g.inc(m[S.xCursor])
    g.y = g.nz(saved_y)
    g.x = g.nz(saved_x)
    g.a = g.nz(m[S.characterDef])


@routine()
def PrintSpaces(g):
    """Print A spaces (1 to 39). Returns Z set."""
    m = g.m
    m[S.T] = g.a
    while True:
        g.a = g.nz(0x20)
        PrintCharacter(g)
        m[S.T] = g.dec(m[S.T])
        if g.z:
            break


@routine()
def PrintDriverName(g):
    """Print the 12-character driver name at (Y A)."""
    m = g.m
    m[S.S] = g.y
    m[S.R] = g.a
    g.y = g.nz(0)
    while True:
        g.a = g.nz(m[((m[S.R] | (m[S.S] << 8)) + g.y) & 0xFFFF])
        PrintCharacter(g)
        g.y = g.inc(g.y)
        g.cmp(g.y, 12)
        if g.z:
            break


@routine()
def PrintGearNumber(g):
    """Print the current gear on the gear stick, in double-width
    characters."""
    m = g.m
    g.a = g.nz(34)
    m[S.xCursor] = m[S.W] = g.a
    g.a = g.nz(215)
    m[S.yCursor] = g.a
    g.x = g.nz(m[S.gearNumber])
    g.a = g.nz(m[S.gearNumberText + g.x])
    PrintCharacter_minus6(g)                # left half
    g.x = g.nz(0xFF)
    m[S.W] = g.x
    PrintCharacter_minus6(g)                # right half


@routine("Print2DigitBCD", offset=-6)
def Print2DigitBCD_minus6(g):
    """Print2DigitBCD at character column X, pixel row Y."""
    g.m[S.xCursor] = g.x
    g.m[S.yCursor] = g.y
    Print2DigitBCD(g)


@routine()
def Print2DigitBCD(g):
    """Print the BCD number A as two digits: a leading zero as a space
    unless bit 7 of G is set, and only the first digit if bit 6 is set.
    G is shifted left two places. (Zeroes print as the letter O.)"""
    m = g.m
    pushed = g.a
    a = g.lsr(g.lsr(g.lsr(g.lsr(g.a))))
    if g.z:
        a = g.nz(0x1F)                      # 'O' - '0'
        g.bit(a, m[S.G])
        if not g.n:
            a = g.nz(0xF0)                  # LO(' ' - '0')
    g.c = 0
    g.a = g.adc(a, 0x30)
    PrintCharacter(g)
    m[S.G] = g.asl(m[S.G])
    a = g.nz(pushed)
    m[S.G] = g.asl(m[S.G])
    if g.c:
        g.a = a
        return
    a = g.nz(a & 0x0F)
    if g.z:
        a = g.nz(0x1F)
    g.c = 0
    g.a = g.adc(a, 0x30)
    PrintCharacter(g)


@routine()
def PrintPositionName(g):
    """Print the name of the driver in race position Y."""
    m = g.m
    g.x = g.nz(m[S.driversInOrder + g.y])
    m[S.driverPrinted] = g.x
    GetDriverAddress(g)
    PrintDriverName(g)


@routine()
def PrintNearestDriver(g):
    """Print the name of the driver in position Y in the header's "In
    front" (A = 24) or "Behind" (A = 33) slot."""
    m = g.m
    m[S.yCursor] = g.a
    g.a = g.nz(27)
    m[S.xCursor] = 27
    PrintPositionName(g)                    # (the 6502 code falls through)


@routine()
def Print4DigitBCD(g):
    """Print the BCD number (A totalPointsLo,X) as four digits and a
    space, in the format in G."""
    Print2DigitBCD(g)
    _print4_plus3(g)


def _print4_plus3(g):
    """Print4DigitBCD+3: the low two digits and the space."""
    g.a = g.nz(g.m[S.totalPointsLo + g.x])
    Print2DigitBCD(g)
    g.a = g.nz(1)
    PrintSpaces(g)


@routine()
def Print234DigitBCD(g):
    """Print driver X's total points, right-aligned, as two to four
    digits."""
    m = g.m
    g.a = g.nz(2)
    PrintSpaces(g)
    g.a = g.nz(0x20)
    m[S.G] = 0x20
    g.a = g.nz(m[S.totalPointsHi + g.x])
    if not g.z:
        return Print4DigitBCD(g)
    g.a = g.nz(2)
    PrintSpaces(g)
    m[S.G] = g.lsr(m[S.G])
    if not g.z:
        return _print4_plus3(g)
    Print4DigitBCD(g)                       # (falls through; G is never 0 here)


@routine()
def PrintTimer(g):
    """Print driver X's best lap time as minutes:seconds.tenths, in the
    format in A (bit 5 set: leave off the tenths)."""
    m = g.m
    m[S.G] = g.a
    g.a = g.nz(m[S.bestLapMinutes + g.x])
    Print2DigitBCD(g)
    g.a = g.nz(0x3A)
    PrintCharacter(g)
    g.a = g.nz(m[S.bestLapSeconds + g.x])
    Print2DigitBCD(g)
    m[S.G] = g.asl(m[S.G])
    if g.c:
        return
    g.a = g.nz(0x2E)
    PrintCharacter(g)
    g.a = g.nz(m[S.bestLapTenths + g.x])
    Print2DigitBCD(g)


@routine()
def PrintBestLapTime(g):
    """Print the player's best lap time, then the current lap time, in the
    header."""
    m = g.m
    g.x = g.nz(32)
    m[S.xCursor] = 32
    g.x = g.inc(g.x)
    m[S.yCursor] = g.x
    g.x = g.nz(m[S.currentPlayer])
    g.a = g.nz(0x26)
    PrintTimer(g)
    PrintLapTime(g)                         # (the 6502 code falls through)


@routine()
def PrintLapTime(g):
    """Print the current lap time in the header."""
    g.a = g.nz(0x28)
    PrintLapTime_plus2(g)


@routine("PrintLapTime", offset=2)
def PrintLapTime_plus2(g):
    """Print the current lap time in the header, in the format in A."""
    m = g.m
    g.x = g.nz(10)
    m[S.xCursor] = 10
    g.x = g.nz(33)
    m[S.yCursor] = 33
    g.x = g.nz(21)
    PrintTimer(g)


@routine()
def UpdatePositionInfo(g):
    """Apply any change to the player's race position and print it, and
    reprint the drivers in front and behind if they have changed."""
    m = g.m
    g.a = g.nz(m[S.positionChangeBCD])
    if not g.z:
        g.c = 0
        g.a = m[S.currentPositionBCD] = g.adc_decimal(g.a, m[S.currentPositionBCD])
        if not g.z:
            g.cmp(g.a, 0x21)
            if not g.c:
                g.x = g.nz(0)
                m[S.positionChangeBCD] = 0
                m[S.G] = 0
                g.x = g.nz(10)
                g.y = g.nz(24)
                Print2DigitBCD_minus6(g)
    g.bit(g.a, m[S.updateDriverInfo])
    if g.n:
        g.y = g.nz(m[S.positionAhead])
        g.a = g.nz(24)
        PrintNearestDriver(g)
        g.y = g.nz(m[S.positionBehind])
        g.a = g.nz(33)
        PrintNearestDriver(g)
    m[S.updateDriverInfo] = g.lsr(m[S.updateDriverInfo])


@routine()
def PrintToken(g):
    """Print token X: its characters, runs of spaces (bytes 160 to 199)
    and other tokens (200 + n; token 54 is printed as header 0), up to a
    255 terminator."""
    m = g.m
    g.y = g.nz(0)
    while True:
        g.a = m[S.S] = g.nz(m[S.tokenHi + g.x])     # toke1
        g.a = m[S.R] = g.nz(m[S.tokenLo + g.x])
        while True:
            g.a = g.nz(m[((m[S.R] | (m[S.S] << 8)) + g.y) & 0xFFFF])   # toke2
            g.cmp(g.a, 255)
            if g.z:
                return                      # toke8
            g.cmp(g.a, 200)
            if g.c:
                break                       # a token within the token
            g.cmp(g.a, 160)                 # toke5
            if g.c:
                g.a = g.sbc(g.a, 160)
                PrintSpaces(g)
                if not g.z:
                    PrintCharacter(g)
            else:
                PrintCharacter(g)           # toke6
            g.y = g.inc(g.y)                # toke7
        g.c = 1
        g.a = m[S.T] = g.sbc(g.a, 200)
        saved_x = g.a = g.nz(g.x)           # TXA : PHA
        saved_y = g.a = g.nz(g.y)           # TYA : PHA
        g.x = g.nz(m[S.T])
        g.cmp(g.x, 54)
        if g.z:
            g.x = g.nz(0)
            g.jsr(PrintHeader)
        else:
            g.jsr(PrintToken)               # toke3
        g.a = g.nz(saved_y)                 # toke4
        g.y = g.nz(g.a)
        g.a = g.nz(saved_x)
        g.x = g.nz(g.a)
        g.y = g.inc(g.y)


@routine()
def PrintHeader(g):
    """Print header X: token 33 with the header's position, padding and
    colours patched into it, then token 200 + X."""
    m = g.m
    g.a = m[S.token33 + 2] = g.nz(m[S.xHeader + g.x])
    g.a = m[S.token33 + 3] = g.nz(m[S.yHeader + g.x])
    g.a = m[S.token33 + 5] = g.nz(m[S.headerSpaces + g.x])
    g.a = m[S.token34 + 1] = g.nz(m[S.headerBackground + g.x])
    g.a = m[S.token34 + 3] = g.nz(m[S.headerForeground + g.x])
    g.a = g.nz(g.x)
    g.c = 0
    g.a = m[S.token34 + 4] = g.adc(g.a, 200)
    g.x = g.nz(33)
    g.jsr(PrintToken)


def _print_line(g):
    """PrintFirstLine+2: print token X at column 1 of text row A."""
    m = g.m
    m[S.yCursor] = g.a
    g.a = m[S.xCursor] = g.nz(1)
    PrintToken(g)                           # (falls through)


@routine()
def PrintFirstLine(g):
    """Print token X on the first line of the screen, at (1, 24)."""
    g.a = g.nz(24)
    _print_line(g)


@routine()
def PrintSecondLine(g):
    """Print token X on the second line of the screen, at (1, 33)."""
    g.a = g.nz(33)
    _print_line(g)                          # (BNE PrintFirstLine+2)


@routine()
def PrintSecondLineGap(g):
    """Print token X on the second line, and token 45 (a gap) on the
    first line."""
    g.jsr(PrintSecondLine)
    g.x = g.nz(45)
    g.jsr(PrintFirstLine)


@routine()
def PrintRaceClass(g):
    """Print the race class (Novice, Amateur or Professional)."""
    g.c = 0
    g.a = g.adc(g.nz(g.m[S.raceClass]), 7)
    g.x = g.nz(g.a)
    g.jsr(PrintToken)


@routine()
def UpdateLapTimers(g):
    """Update the lap timer and the lap and qualifying messages on the
    first and second lines (in a race: the laps to go, then the position
    information). (In the Drivers category; here because it prints.)"""
    m = g.m
    g.a = g.nz(m[S.raceStarted])
    if g.n:
        g.bit(g.a, m[S.updateDrivingInfo])
        if g.n:
            g.a = g.nz(0)
            m[S.updateDrivingInfo] = m[S.G] = 0
            g.x = g.nz(m[S.currentPlayer])
            g.a = g.nz(m[S.driverLapNumber + g.x])
            g.cmp(g.a, 1)
            g.a = g.nz(g.a ^ 0xFF)
            g.a = g.adc(g.a, m[S.numberOfLaps])     # laps to go
            saved = g.php()
            g.jsr(ConvertNumberToBCD)
            g.x = g.nz(12)
            g.y = g.nz(33)
            g.jsr(Print2DigitBCD_minus6)
            g.plp(saved)
            if g.n:
                g.x = g.nz(53)
                g.jsr(PrintSecondLineGap)
        g.a = g.nz(m[S.leaveTrackTimer])    # laps1
        if not g.z:
            return
        g.jsr(UpdatePositionInfo)
        return
    g.x = g.nz(1)                           # laps2
    g.jsr(AddTimeToTimer)
    g.bit(g.a, m[S.updateDrivingInfo])
    if g.v:
        step = "laps4"
    elif not g.n:
        step = "laps6"
    else:
        m[S.updateDrivingInfo] = g.lsr(m[S.updateDrivingInfo])
        g.a = g.nz(33)
        g.c = 0
        g.a = m[S.firstLapStarted] = g.adc(g.a, m[S.firstLapStarted])
        if not g.z:
            g.a = g.nz(0b00100110)
            g.jsr(PrintLapTime_plus2)
        g.x = g.nz(1)                       # laps3
        g.jsr(ZeroTimer)
        step = "laps6" if g.z else "laps4"
    if step == "laps4":
        g.a = g.nz(m[S.firstLapStarted])
        if g.z:
            step = "laps5"
        else:
            m[S.firstLapStarted] = g.dec(m[S.firstLapStarted])
            if not g.z:
                step = "laps6"
            else:
                g.jsr(PrintBestLapTime)
                g.a = g.nz(2)
                g.jsr(PrintSpaces)
                step = "laps6" if g.z else "laps5"
    if step == "laps5":
        if g.c:
            g.jsr(PrintLapTime)
    g.a = g.nz(m[S.qualifyingTime])         # laps6
    if g.n:
        return
    g.cmp(g.a, m[S.clockMinutes])
    if not g.c:                             # laps7: qualifying is over
        g.a = g.nz(m[S.qualifyTimeEnding])
        if g.n:
            return
        g.a = m[S.qualifyTimeEnding] = g.nz(0b11000000)
        g.a = m[S.leaveTrackTimer] = g.nz(60)
        g.x = g.nz(42)
        g.jsr(PrintFirstLine)
        return
    if not g.z:
        return
    g.bit(g.a, m[S.qualifyTimeEnding])
    if g.v:
        return
    g.a = m[S.qualifyTimeEnding] = g.nz(0b01000000)  # a minute to go
    g.x = g.nz(41)
    g.jsr(PrintFirstLine)


@routine()
def PrintDriverPrompt(g):
    """Print the "DRIVER ->" prompt and the current player's name, then wait
    for SPACE."""
    g.x = g.nz(29)
    g.jsr(PrintToken)
    g.x = g.nz(g.m[S.currentPlayer])
    g.jsr(GetDriverAddress)
    g.jsr(PrintDriverName)
    yield from keyboard.WaitForSpace(g)


@routine()
def PrintDriverTable(g):
    """Print the table of drivers under header X, in colour scheme A (bits
    0-3), with each driver's lap time (A = 0), race points (bit 7 of A set)
    or the points for the race positions, then wait for SPACE or RETURN."""
    m = g.m
    saved = g.a                             # PHA
    g.a = m[S.colourScheme] = g.nz(g.a & 0b00001111)
    g.jsr(PrintHeader)
    g.y = g.nz(0)
    while True:                             # dtab1
        m[S.rowCounter] = g.y
        g.a = m[S.G] = g.nz(0)
        g.jsr(SetRowColours)
        g.x = g.nz(32)
        g.jsr(PrintToken)
        g.y = g.nz(m[S.rowCounter])
        g.a = g.nz(m[S.positionNumber + g.y])
        g.bit(g.a, m[S.raceStarted])
        if not g.n:
            g.a = g.nz(g.y)
        g.jsr(ConvertNumberToBCD)           # dtab2
        g.jsr(Print2DigitBCD)
        g.x = g.nz(31)
        g.jsr(PrintToken)
        g.y = g.nz(m[S.rowCounter])
        g.jsr(PrintPositionName)
        g.x = g.nz(31)
        g.jsr(PrintToken)
        g.x = g.nz(m[S.driverPrinted])
        g.a = g.nz(saved)                   # PLA : PHA
        if g.z:                             # lap times
            g.a = g.nz(0b00100110)
            g.jsr(PrintTimer)
        else:
            step = "dtab4"
            if not g.n:                     # dtab3: points for this position
                g.a = g.nz(m[S.rowCounter])
                g.c = 0
                g.a = g.adc(g.a, 20)
                g.cmp(g.a, 26)
                g.x = g.nz(g.a)
                if not g.c:
                    step = "dtab5"
                else:
                    g.a = g.nz(7)
                    g.jsr(PrintSpaces)
                    step = "dtab6" if g.z else "dtab4"
            if step == "dtab4":             # the driver's total points
                g.a = m[S.G] = g.nz(0b00101000)
                g.a = g.nz(m[S.totalPointsTop + g.x])
                if g.z:
                    step = "dtab5"
                else:
                    g.jsr(Print2DigitBCD)
                    g.a = g.nz(m[S.totalPointsHi + g.x])
                    g.jsr(Print4DigitBCD)
            if step == "dtab5":
                g.jsr(Print234DigitBCD)
        g.y = g.nz(m[S.rowCounter])         # dtab6
        g.y = g.inc(g.y)
        g.cmp(g.y, 20)
        if g.z:
            break
    g.a = g.nz(3)
    g.jsr(PrintSpaces)
    g.a = g.nz(156)
    g.oswrch()
    g.a = g.nz(m[S.raceStarted])
    if g.n:
        g.x = g.nz(49)
        g.jsr(PrintToken)
        g.jsr(PrintRaceClass)
        g.a = g.nz(m[S.lapsMenuOption])
        g.c = 0
        g.a = m[S.token50 + 3] = g.adc(g.a, 218)
        g.x = g.nz(50)
        g.jsr(PrintToken)
    g.a = g.nz(saved)                       # dtab7: PLA
    yield from keyboard.WaitForSpaceReturn(g)


# At the end: keyboard.py imports names from this module, so this module must
# be complete before keyboard.py loads (it is only used when the game runs)
from . import keyboard  # noqa: E402
