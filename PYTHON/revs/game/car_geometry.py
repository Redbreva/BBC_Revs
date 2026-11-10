"""Categories: Car geometry and 3D objects."""

from ..harness import routine
from .. import symbols as S
from .maths import GetObjectDistance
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


@routine()
def SetObjectDetails(g):
    """Store object objectNumber's pitch angle (A) and its size (scaleUp
    shifted by scaleDown - 10 places), and make it visible; or hide it if C
    is set or the pitch angle is zero."""
    m = g.m
    y = g.y = m[objectNumber]
    if g.c:
        return HideObject(g)
    g.c = 1
    a = g.sbc(g.a, 1)
    if g.n:
        g.a = a
        return HideObject(g)
    m[S.objectPitchAngle + y] = a
    g.c = 1
    x = g.sbc(m[S.scaleDown], 9)
    a = m[S.scaleUp]
    x = g.dec(x)
    if not g.z:
        if not g.n:
            while True:                     # scale up
                a = g.asl(a)
                x = g.dec(x)
                if x == 0:
                    break
        else:
            while True:                     # scale down
                a = g.lsr(a)
                x = g.inc(x)
                if x == 0:
                    break
    g.x = x
    m[S.objectSize + y] = a
    g.a = g.nz((m[objectStatus + y] & 0x70) | m[S.objectType])
    SetObjectStatus(g)


@routine("CheckForContact", offset=-2)
def CheckForContact_minus2(g):
    """CheckForContact with Y = 37."""
    g.y = g.nz(37)
    CheckForContact(g)


@routine()
def CheckForContact(g):
    """If object objectNumber is within distance Y of the player's car, flag
    contact (processContact, collisionDriver) and record the distance in
    objectDistance(Hi Lo)."""
    m = g.m
    GetObjectDistance(g)
    g.a = m[S.objectDistanceHi] = g.nz(m[S.L])
    if g.a:
        return                              # too far apart
    g.cmp(g.y, m[S.K])
    if not g.c:
        return
    m[S.processContact] = g.dec(m[S.processContact])
    m[S.objectDistanceLo] = g.nz(m[S.K])
    g.a = m[S.collisionDriver] = g.nz(m[objectNumber])
