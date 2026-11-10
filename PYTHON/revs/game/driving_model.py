"""Category: Driving model."""

from ..harness import routine
from ..symbols import (T, U, engineTorque, frontWingSetting, rearWingSetting, revCount,
                       revsOnGearChange, soundRevTarget, wingBalance, wingScaleFactor,
                       wingSetting, xPlayerSpeedHi, xPlayerSpeedTop)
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


@routine()
def ThrobRevsNoTorque(g):
    """Set the rev counter to A plus a random 0 to 7 (the needle throbs), and
    zero the engine torque."""
    m = g.m
    m[T] = g.a
    g.c = 0
    g.a = g.adc(g.sheila(0x68) & 7, m[T])   # User VIA timer 2 as a random number
    SetRevsNoTorque(g)


@routine()
def SetRevsNoTorque(g):
    """Set revCount and revsOnGearChange to A, and zero the engine torque."""
    m = g.m
    m[revCount] = g.a
    m[revsOnGearChange] = g.a
    ZeroEngineTorque(g)


@routine()
def ZeroEngineTorque(g):
    """Zero the engine torque."""
    g.a = 0
    SetEngineTorque(g)


@routine()
def SetEngineTorque(g):
    """Set engineTorque = A and soundRevTarget = revCount + 25."""
    m = g.m
    m[engineTorque] = g.a
    g.c = 0
    g.a = m[soundRevTarget] = g.adc(m[revCount], 25)


@routine()
def AddCoords(g):
    """Add (U T) to the 16-bit variable (xPlayerSpeedTop xPlayerSpeedHi),Y."""
    m = g.m
    g.c = 0
    m[xPlayerSpeedHi + g.y] = g.adc(m[xPlayerSpeedHi + g.y], m[T])
    g.a = m[xPlayerSpeedTop + g.y] = g.adc(m[xPlayerSpeedTop + g.y], m[U])
