"""Category: Driving model."""

from ..harness import routine
from ..symbols import (U, frontWingSetting, rearWingSetting, wingBalance, wingScaleFactor,
                       wingSetting)
from .maths import Multiply8x8


@routine()
def ScaleWingSettings(g):
    """Scale the wing settings (0 to 40) to the range 90 to 218, and set
    wingBalance = 60 + (rearWingSetting * 3 + frontWingSetting) / 2."""
    m = g.m
    for x in (1, 0):                        # 1 = rear wing, 0 = front wing
        g.x = x
        a = g.asl(g.asl(m[frontWingSetting + x]))
        m[U] = a
        g.a = m[wingScaleFactor + x]
        Multiply8x8(g)                      # A = setting * 4 * 205 / 256
        g.c = 0
        g.a = m[wingSetting + x] = g.adc(g.a, 90)
    g.x = 0xFF
    a = g.asl(m[rearWingSetting])
    a = g.adc(a, m[rearWingSetting])
    a = g.adc(a, m[frontWingSetting])
    a = g.lsr(a)
    g.a = m[wingBalance] = g.adc(a, 60)
