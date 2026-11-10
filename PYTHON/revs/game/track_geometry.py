"""Category: Track geometry."""

from ..harness import routine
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
