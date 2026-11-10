"""Category: Main loop."""

from ..harness import routine
from ..symbols import T


@routine()
def Delay(g):
    """Wait for T + 5 * 256 turns of an empty loop. On the BBC this is a
    pause; here the harness charges the equivalent 6502 time."""
    g.m[T] = 0
    g.x = g.nz(0)
