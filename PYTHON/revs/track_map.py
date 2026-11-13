"""
The track map overlay: a plan view of the circuit with the player's car on
it, drawn over the finished picture in the window (like the key strip). It
only reads the game's memory, never writes it, so the game plays exactly as
without it.

The circuit comes from the track data the game itself drives on: each track
section's starting point on the inner and outer verge (xTrackSectionI/O and
zTrackSectionI/O, 16-bit signed, high bytes in the first part of the section
data and low bytes in the second). The map draws the line midway between the
verges through those points, so bends show as a few straight chords. The
player's position is xPlayerCoord and zPlayerCoord, whose top and high bytes
are on the same scale as the sections' high and low bytes.

x is drawn to the right and z up the screen.
"""

from __future__ import annotations

import pygame

from . import symbols as S


def _s16(v: int) -> int:
    return v - 0x10000 if v & 0x8000 else v


def _section_point(m, side: str, axis: str, s: int) -> int:
    lo = getattr(S, f"{axis}TrackSection{side}Lo")
    hi = getattr(S, f"{axis}TrackSection{side}Hi")
    return _s16(m[lo + 8 * s] | (m[hi + 8 * s] << 8))


def circuit(m) -> list[tuple[int, int]]:
    """The centre line of the circuit, one point per track section: (x, z)."""
    out = []
    for s in range(m[S.trackSectionCount] >> 3):
        xi, zi = _section_point(m, "I", "x", s), _section_point(m, "I", "z", s)
        xo, zo = _section_point(m, "O", "x", s), _section_point(m, "O", "z", s)
        out.append(((xi + xo) / 2, (zi + zo) / 2))
    return out


def player(m) -> tuple[int, int]:
    """The player's car: (x, z) on the sections' scale."""
    x = _s16((m[S.xPlayerCoordTop] << 8) | m[S.xPlayerCoordHi])
    z = _s16((m[S.zPlayerCoordTop] << 8) | m[S.zPlayerCoordHi])
    return x, z


class TrackMap:
    """Draws the map into a corner of the picture. The circuit is read once,
    the first time the map is drawn on the track (the track data is in
    place by then)."""

    LINE = (235, 235, 235)
    EDGE = (20, 20, 20)
    CAR = (230, 40, 40)

    def __init__(self):
        self.points = None

    def draw(self, screen: pygame.Surface, picture: pygame.Rect, mem):
        if self.points is None:
            self.points = circuit(mem)
            if len(self.points) < 3:
                self.points = None
                return
        # The map's box: in the top right of the picture, in the sky below
        # the text lines (a quarter of the picture's width, short enough to
        # stay above the horizon on the hilly tracks)
        w = picture.w // 4
        h = round(w * 0.6)
        box = pygame.Rect(picture.right - w - picture.w // 40, picture.y + picture.h * 30 // 208,
                          w, h)
        xs = [p[0] for p in self.points]
        zs = [p[1] for p in self.points]
        k = 0.9 * min(box.w / max(max(xs) - min(xs), 1), box.h / max(max(zs) - min(zs), 1))
        cx, cz = (max(xs) + min(xs)) / 2, (max(zs) + min(zs)) / 2

        def to_screen(p):
            return (box.centerx + (p[0] - cx) * k, box.centery - (p[1] - cz) * k)

        pts = [to_screen(p) for p in self.points]
        width = max(2, box.w // 90)
        pygame.draw.lines(screen, self.EDGE, True, pts, width + 2)
        pygame.draw.lines(screen, self.LINE, True, pts, width)
        x, y = to_screen(player(mem))
        r = max(3, box.w // 45)
        pygame.draw.circle(screen, self.EDGE, (x, y), r + 1)
        pygame.draw.circle(screen, self.CAR, (x, y), r)
