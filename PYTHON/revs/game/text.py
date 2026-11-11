"""Category: Text."""

from ..harness import routine
from .. import symbols as S
from .drawing import GetScreenAddress_minus2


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
        m[S.row2_column1 + x] = g.nz(151)
        a = g.nz(226)
        while True:
            x = g.inc(x)
            m[S.row2_column1 + x] = a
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
        m[((m[S.P] | (m[S.Q] << 8)) + y) & 0xFFFF] = a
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
