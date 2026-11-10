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
