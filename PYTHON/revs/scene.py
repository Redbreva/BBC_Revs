"""
What the game draws, in its own terms: the drawing interface a renderer
other than the BBC's (the F12 Hi-Res mode) draws from.

The BBC renderer draws from screen memory (revs/picture.py), as the
original does. Every pass of the driving loop also records here *what* it
drew, at the routines that draw it, from the values those routines are
given:

  * the track: the four verge edges, each a run of points from the horizon
    towards the car, in the game's own units (yaw: the verge buffer's 16-bit
    signed yaw, where yaw / 64 + 80 is the pixel column across the view's
    160, so the view's edges are at -5120 and +5120; pitch: the track line,
    0 at the bottom of the track view to 79 at the top), with the verge
    colour of each segment (an index into vergePixelMask) and whether the
    game drew that segment (it skips the first, and those off screen);
  * the background: the colour byte of every track line (backgroundColour,
    sky above the horizon, grass or the verge colour below), and the
    horizon line;
  * the objects, in drawing order (furthest first): type, object or driver
    number (the car's colour), scale (scaleUp, scaleDown) and the position
    the BBC draws it at (xPixelCoord, the pixel column 0 to 159;
    yPixelCoord, a track line);
  * the fence, when the car has hit it and the view is all fence;
  * the mirrors: for each of the six mirror segments, the lines that show a
    car (none, or first and last line);
  * the two text lines at the top of the screen (character codes, by
    column), as printed;
  * the dashboard and lights, read from the game's own variables when the
    pass is shown (revs, steering, gear, speed, CAS, starting lights).

Recording has no effect on the game (it never touches the game's memory or
time), so it cannot change how the game plays; tools/equiv_check.py proves
the game still plays as 1.10.

mc.scene is the pass being drawn; mc.scene_shown is the last one the
driving loop put on the screen (DrawTrackView), which a renderer draws.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import symbols as S


@dataclass
class VergeEdge:
    """One verge edge: verge type (0 left verge's outer edge, 1 left verge's
    inner edge (the track's left edge), 2 right verge's inner edge (the
    track's right edge), 3 right verge's outer edge) and its points, from
    the horizon towards the car: (yaw, pitch, colour index, drawn)."""
    kind: int
    points: list = field(default_factory=list)


@dataclass
class DrawnObject:
    kind: int           # objectType (cars, the sign, corner markers...)
    number: int         # object or driver number (the car's colour)
    scale_up: int
    scale_down: int
    x: int              # xPixelCoord (pixel column, 0 to 159)
    y: int              # yPixelCoord (a track line)
    # The parts the game drew it with (DrawObjectEdges): [top line, bottom
    # line, left column, right column, fill byte, outline byte, extra edges];
    # lines are track lines as clipped by the game, columns pixel columns
    # (0-159, or a byte's worth past either side: 200 and over is off the
    # left), the bytes mode 5 pixel bytes from objectPalette (0 is drawn as
    # black, the game's &55 marker). A four-edge part (the rear
    # tyres) has two extra edges inside it, each (column, fill byte to its
    # right), so it is drawn left to first extra edge in its fill, then to
    # the second in the first's, then to the right edge in the second's
    parts: list = field(default_factory=list)


@dataclass
class Scene:
    edges: list = field(default_factory=list)
    objects: list = field(default_factory=list)
    background: bytes = bytes(80)
    horizon: int = 0
    fence: bool = False
    mirrors: dict = field(default_factory=dict)        # segment -> (first, last) or None
    text: dict = field(default_factory=dict)           # (column, row) -> character code
    dashboard: dict = field(default_factory=dict)


def _scene(g) -> Scene:
    mc = g.mc
    s = getattr(mc, "scene", None)
    if s is None:
        s = mc.scene = Scene()
    return s


def new_pass(g):
    """DrawTrack: a pass starts drawing the track view (the text and the
    mirrors carry over: the game redraws only what changes)."""
    old = _scene(g)
    g.mc.scene = Scene(text=old.text, mirrors=dict(old.mirrors))


def verge_edge(g, kind: int):
    """DrawVergeEdge: a new verge edge of type kind."""
    _scene(g).edges.append(VergeEdge(kind))


def verge_point(g, x: int, y: int, colour: int, drawn: bool):
    """DrawSegmentEdge: the edge's next point, verge buffer entries x (yaw)
    and y (pitch)."""
    s = _scene(g)
    if not s.edges:
        return
    m = g.m
    yaw = m[S.xVergeRightLo + x] | (m[S.xVergeRightHi + x] << 8)
    if yaw & 0x8000:
        yaw -= 0x10000
    s.edges[-1].points.append((yaw, m[S.yVergeRight + y], colour, drawn))


def fence(g):
    """DrawFence: the view is all fence."""
    _scene(g).fence = True


def drawn_object(g):
    """DrawObject: an object goes into the view."""
    m = g.m
    _scene(g).objects.append(DrawnObject(m[S.objectType], g.x, m[S.scaleUp], m[S.scaleDown],
                                         m[S.xPixelCoord], m[S.yPixelCoord]))


def object_part(g):
    """DrawObjectEdges: the part about to be drawn (its edges and colours
    are in thisEdge, nextEdge, topTrackLine, bottomTrackLine and colourData)."""
    s = _scene(g)
    if not s.objects:
        return
    m = g.m

    def column(v):
        # half the scaled measurement, towards zero, plus xPixelCoord (as
        # _half_edge), kept signed so a part off the side stays off it
        v = v - 256 if v & 0x80 else v
        return int(v / 2) + m[S.xPixelCoord]

    c = m[S.colourData]
    s.objects[-1].parts.append([m[S.topTrackLine], m[S.bottomTrackLine], column(m[S.thisEdge]),
                                column(m[S.nextEdge]), m[S.objectPalette + (c & 3)],
                                m[S.objectPalette + ((c >> 2) & 3)], []])


def _column(m, v):
    v = v - 256 if v & 0x80 else v
    return int(v / 2) + m[S.xPixelCoord]


def object_extra_edge(g):
    """DrawObjectEdges (drob10): an extra edge inside the part being drawn,
    at nextEdge, with the fill colourData & 3 to its right."""
    s = _scene(g)
    if s.objects and s.objects[-1].parts:
        m = g.m
        s.objects[-1].parts[-1][6].append((_column(m, m[S.nextEdge]),
                                           m[S.objectPalette + (m[S.colourData] & 3)]))


def mirror(g, segment: int, first: int, last: int):
    """DrawCarInMirror: segment shows a car from line first to last - 1
    (nothing if last is 0)."""
    _scene(g).mirrors[segment] = (first, last) if last else None


def character(g, code: int):
    """PrintCharacter (the custom screen): code at (xCursor, yCursor)."""
    m = g.m
    _scene(g).text[(m[S.xCursor], m[S.yCursor])] = code


def show(g):
    """DrawTrackView: the pass goes on the screen."""
    mc, m = g.mc, g.m
    s = _scene(g)
    s.background = bytes(m[S.backgroundColour:S.backgroundColour + 80])
    s.horizon = m[S.horizonLine]
    s.dashboard = {
        "revs": m[S.revCount],
        "gear": m[S.gearNumber],                # 0 reverse, 1 neutral, 2 first...
        "speed": m[S.playerSpeedHi],
        "steering": (m[S.steeringHi], m[S.steeringLo]),     # as the game keeps it
        "assist": bool(m[S.configAssist] & 0x80),
        "engine": bool(m[S.engineStatus] & 0x80),
        "lights": (m[S.raceStarted], m[S.raceStarting]),
    }
    mc.scene_shown = s
