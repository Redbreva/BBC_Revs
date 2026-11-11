"""Category: Screen mode."""

from ..harness import routine
from .. import symbols as S
from .text import PrintToken


@routine()
def MoveHorizon(g):
    """Move the point down the screen at which the palette changes from sky
    to track, to follow the horizon as the track pitches: screenTimer1 =
    &04D8 + (60 - horizonLine) * 64, with the offset kept to -11 .. +18 lines."""
    m = g.m
    g.c = 1
    a = g.sbc(60, m[S.horizonLine])
    if g.n:
        g.cmp(a, 0xF5)
        if not g.c:
            a = g.nz(0xF5)
            g.c = 1
    else:
        g.cmp(a, 18)
        if g.c:
            a = g.nz(18)
            g.c = 0
    saved = g.php()                         # C = the sign of the offset
    m[S.U] = a
    m[S.U] = g.ror(m[S.U])                  # (U A) = offset * 64, signed
    a = g.ror(0)
    g.plp(saved)
    m[S.U] = g.ror(m[S.U])
    a = g.ror(a)
    g.c = 0
    m[S.screenTimer1] = g.adc(a, 0xD8)
    g.a = m[S.screenTimer1 + 1] = g.adc(0x04, m[S.U])


@routine()
def SetScreenMode7(g):
    """Switch to mode 7 for the menus (printing token 46, which changes
    mode with VDU codes), and print with OSWRCH from now on."""
    m = g.m
    g.a = m[S.printMode] = g.nz(128)
    g.x = g.nz(46)
    g.jsr(PrintToken)
