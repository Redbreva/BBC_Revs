"""Category: Track geometry."""

from ..harness import routine
from .. import symbols as S
from ..symbols import (directionFacing, frontSegmentIndex, playerSegmentIndex,
                       sectionListPointer, sectionListStart, sectionListValid,
                       thisVectorNumber, trackVectorCount, xSegmentCoordIHi, xSegmentCoordILo,
                       xTrackSectionIHi, xTrackSectionILo, ySegmentCoordIHi, ySegmentCoordILo,
                       ySegmentCoordOHi, ySegmentCoordOLo, yTrackSectionIHi, yTrackSectionILo,
                       zSegmentCoordIHi, zSegmentCoordILo, zTrackSectionIHi, zTrackSectionILo)


@routine()
def GetSectionCoord(g):
    """Copy the inner-verge coordinates of track section Y / 8 into track
    segment X / 3 (or into xCoord2, yCoord2, zCoord2 when X = &FD)."""
    m = g.m
    x, y = g.x, g.y
    for src, dst in ((xTrackSectionILo, xSegmentCoordILo), (yTrackSectionILo, ySegmentCoordILo),
                     (zTrackSectionILo, zSegmentCoordILo), (xTrackSectionIHi, xSegmentCoordIHi),
                     (yTrackSectionIHi, ySegmentCoordIHi), (zTrackSectionIHi, zSegmentCoordIHi)):
        g.a = m[dst + x] = m[src + y]
    g.nz(g.a)


@routine()
def CopySectionData(g):
    """Copy the X-th ySegmentCoordI to ySegmentCoordO."""
    m = g.m
    m[ySegmentCoordOLo + g.x] = m[ySegmentCoordILo + g.x]
    g.a = m[ySegmentCoordOHi + g.x] = g.nz(m[ySegmentCoordIHi + g.x])


@routine()
def GetPlayerIndex(g):
    """Set playerSegmentIndex to 32 segments (96 bytes) behind the front
    segment in the track segment buffer, which is 120 bytes round."""
    g.c = 1
    a = g.sbc(g.m[frontSegmentIndex], 96)
    if g.n:
        g.c = 0
        a = g.adc(a, 120)
    g.a = g.m[playerSegmentIndex] = a


@routine()
def IncSectionPointers(g):
    """Move sectionListValid and sectionListPointer along with a newly
    shuffled track section list."""
    m = g.m
    x = (m[sectionListValid] + 1) & 0xFF
    if x >= 6:
        x = 6
    if x < m[sectionListStart]:
        x = m[sectionListStart]
    m[sectionListValid] = x
    g.x = (m[sectionListPointer] + 1) & 0xFF
    SetSectionPointers(g)


@routine()
def SetSectionPointers(g):
    """Set sectionListPointer to X (kept within the list), and bring
    sectionListValid down to X + 1 if it is higher."""
    m = g.m
    x = (g.x + 1) & 0xFF
    if x < m[sectionListValid]:
        m[sectionListValid] = x
    x = (x - 1) & 0xFF
    g.cmp(x, m[sectionListStart])
    if not g.c:
        x = 5
    g.cmp(x, 6)
    if g.c:
        x = 5
        g.nz(x)
    g.x = m[sectionListPointer] = x


@routine()
def UpdateVectorNumber(g):
    """Move thisVectorNumber to the next segment vector in the direction we
    are facing, wrapping round at either end of the track."""
    m = g.m
    g.a = g.nz(m[directionFacing])
    if not g.n:                             # facing forwards
        y = g.inc(m[thisVectorNumber])
        g.cmp(y, m[trackVectorCount])
        if g.z:
            y = g.nz(0)
    else:                                   # facing backwards
        y = m[thisVectorNumber]
        if y == 0:
            y = m[trackVectorCount]
        y = g.dec(y)
    g.y = m[thisVectorNumber] = y


@routine()
def GetSectionCoords(g):
    """Copy the inner and outer verge coordinates of track section Y / 8
    into track segment X / 3, and set thisVectorNumber to the section's
    first segment vector."""
    m = g.m
    x, y = g.x, g.y
    GetSectionCoord(g)
    m[S.xSegmentCoordOLo + x] = m[S.xTrackSectionOLo + y]
    m[S.zSegmentCoordOLo + x] = m[S.zTrackSectionOLo + y]
    m[S.xSegmentCoordOHi + x] = m[S.xTrackSectionOHi + y]
    m[S.zSegmentCoordOHi + x] = m[S.zTrackSectionOHi + y]
    m[thisVectorNumber] = m[S.trackSectionFrom + y]
    CopySectionData(g)                      # (the 6502 code falls through)


@routine()
def AddVectors(g):
    """Set segment coordinate X = segment coordinate Y + the vector
    [(SS T), (TT U), (UU V)]."""
    m = g.m
    x, y = g.x, g.y
    for lo, hi, add_lo, add_hi in ((xSegmentCoordILo, xSegmentCoordIHi, S.T, S.SS),
                                   (ySegmentCoordILo, ySegmentCoordIHi, S.U, S.TT),
                                   (zSegmentCoordILo, zSegmentCoordIHi, S.V, S.UU)):
        g.c = 0
        m[lo + x] = g.adc(m[lo + y], m[add_lo])
        g.a = m[hi + x] = g.adc(m[hi + y], m[add_hi])


@routine()
def AddScaledVector(g):
    """For one axis (the one in W, which is then decremented), set the road
    sign coordinate to the player's coordinate minus A * 2 ^ (8 - Y), where A
    is that axis of the sign's vector."""
    m = g.m
    a = g.a
    m[S.T] = 0
    m[S.V] = 0xFF if a & 0x80 else 0        # sign-extend A
    y = g.y
    while True:                             # (V A T) = (V A T) >> Y
        m[S.V] = g.lsr(m[S.V])
        a = g.ror(a)
        m[S.T] = g.ror(m[S.T])
        y = g.dec(y)
        if y == 0:
            break
    m[S.U] = a
    y = g.y = m[S.W]
    m[S.W] = g.dec(m[S.W])
    g.c = 1
    m[S.xRoadSignCoordLo + y] = g.sbc(m[S.xPlayerCoordHi + y], m[S.T])
    g.a = m[S.xRoadSignCoordHi + y] = g.sbc(m[S.xPlayerCoordTop + y], m[S.U])
