"""Categories: Car geometry and 3D objects."""

from ..harness import routine
from ..symbols import SS, T, objectNumber, objectStatus


@routine()
def HideObject(g):
    """Hide object objectNumber by setting bit 7 of its status byte."""
    g.y = g.m[objectNumber]
    g.a = g.nz(g.m[objectStatus + g.y] | 0x80)
    SetObjectStatus(g)


@routine()
def SetObjectStatus(g):
    """Set object Y's status byte to A."""
    g.m[objectStatus + g.y] = g.a


@routine()
def HideAllCars(g):
    """Hide all 23 objects (the cars and the track signs)."""
    m = g.m
    for x in range(22, -1, -1):
        g.a = m[objectStatus + x] = m[objectStatus + x] | 0x80
    g.x = g.nz(0xFF)


@routine()
def HalveCoordinate(g):
    """Halve each axis of the signed three-axis coordinate
    [(SS T), (TT U), (UU V)] in place."""
    m = g.m
    for x in (2, 1, 0):
        g.a = m[SS + x]
        g.c = g.a >> 7                      # keep the sign when shifting right
        m[SS + x] = g.ror(m[SS + x])
        m[T + x] = g.ror(m[T + x])
    g.x = g.nz(0xFF)
