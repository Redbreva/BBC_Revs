"""Category: Text."""

from ..harness import routine
from .. import symbols as S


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
