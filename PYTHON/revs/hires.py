"""
The Hi-Res renderer (F12): the driving view drawn at the window's resolution
from what the game draws (revs/scene.py) and its own variables, with the
high-resolution dashboard (PYTHON/hires/, approved by Mark on 10 November
2026). It only reads the game; with F12 off the window shows the BBC
picture exactly as before. The menus (mode 7) stay the BBC's.

Coordinates are the original's "view units" (as hires/assets/layout.json):
the 320 x 208 BBC picture, y = 0 at its top. The window stretches them as it
stretches the BBC picture (3.0 across and 2.81 down at its own size, the
BBC's 4:3 display), so each is scaled on its own: ux across, uy down. In
view units:

  * a track line L (0 at the bottom of the track view, 79 at the top) is at
    y = 159 - L;
  * a verge point's yaw is at x = 160 + yaw / 32 (pixel column yaw / 64 +
    80 of the view's 160, two view units each);
  * an object's xPixelCoord (0 to 159) is at x = 2 * xPixelCoord.

Drawing order: the sky (to the game's horizon), the grass, the kerbs along
the road's edges, the road between the track's edges (the scene's verge
edges), the objects (furthest first), the dashboard bitmap, the rev needle
(revCount), the glass, the gear (gearNumber), the steering wheel
(steeringHi/Lo), the text lines.

First slice (14 November 2026): no mirrors' contents and no engine sound yet.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pygame

from . import symbols as S

ASSETS = Path(__file__).resolve().parent.parent / "hires" / "assets"
VIEW_W, VIEW_H = 320, 208
TEXT_LINES = 24                     # the two mode 4 text lines (and a gap) at the top

SKY_TOP, SKY_HORIZON = (58, 104, 182), (176, 206, 236)
GRASS_FAR, GRASS_NEAR = (78, 138, 64), (52, 112, 44)
ROAD_FAR, ROAD_NEAR = (98, 98, 102), (62, 62, 66)
KERB_RED, KERB_WHITE = (172, 58, 52), (214, 214, 206)
KERB_SHARE = 0.06                   # of the road's width, just outside each edge
FENCE = (150, 120, 84)
TEXT = (250, 226, 60)
CARS = [(206, 36, 32), (36, 70, 200), (236, 236, 236), (232, 190, 30)]
WHEEL_DEGREES = 2.5                 # wheel rotation (degrees) per unit of steeringHi


def _lerp(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


class HiResRenderer:
    def __init__(self):
        self.layout = json.loads((ASSETS / "layout.json").read_text())
        self.source: dict = {}          # name -> full-size image
        self.cache: dict = {}           # (name, size) -> scaled image
        self.fonts: dict = {}

    # -- assets ---------------------------------------------------------------

    def _image(self, name: str, size: tuple[int, int]) -> pygame.Surface:
        key = (name, size)
        img = self.cache.get(key)
        if img is None:
            src = self.source.get(name)
            if src is None:
                src = self.source[name] = pygame.image.load(str(ASSETS / name)).convert_alpha()
            img = pygame.transform.smoothscale(src, (max(1, size[0]), max(1, size[1])))
            if len(self.cache) > 12:
                self.cache.clear()
            self.cache[key] = img
        return img

    def _font(self, size: int, names=("dinalternate", "helveticaneue", "arial")) -> pygame.font.Font:
        f = self.fonts.get((size, names))
        if f is None:
            path = next((p for p in (pygame.font.match_font(n, bold=True) for n in names) if p), None)
            f = self.fonts[(size, names)] = pygame.font.Font(path, size)
        return f

    # -- the frame ------------------------------------------------------------

    def frame(self, mc, size: tuple[int, int]) -> pygame.Surface:
        """The driving view at size (the window's picture area)."""
        w, h = size
        ux, uy = w / VIEW_W, h / VIEW_H         # window pixels per view unit
        surf = pygame.Surface((w, h))
        s = getattr(mc, "scene_shown", None)
        m = mc.mem
        horizon_y = (159 - (s.horizon if s else 60)) * uy
        self._sky(surf, horizon_y)
        self._ground(surf, horizon_y)
        if s is not None:
            if s.fence:
                pygame.draw.rect(surf, FENCE, (0, TEXT_LINES * uy, w, horizon_y - TEXT_LINES * uy))
            else:
                scr = getattr(mc, "scr", m)     # (the picture: revs/picture.py)
                # On the road unless both sides of the car are on the grass
                # (one side briefly on it is just a kerb)
                on_road = not (scr[S.leftSurface] == 0xFF and scr[S.rightSurface] == 0xFF)
                self._track(surf, ux, uy, s, on_road)
                self._objects(surf, ux, uy, s)
        self._dashboard(surf, ux, uy, m)
        if s is not None:
            self._text(surf, ux, uy, s)
        return surf

    def _sky(self, surf, horizon_y):
        """A sky that lightens towards the horizon (the BBC's is flat blue)."""
        bands = 48
        for i in range(bands):
            y0, y1 = horizon_y * i / bands, horizon_y * (i + 1) / bands
            t = (i / (bands - 1)) ** 1.6
            pygame.draw.rect(surf, _lerp(SKY_TOP, SKY_HORIZON, t), (0, y0, surf.get_width(), y1 - y0 + 1))

    def _ground(self, surf, horizon_y):
        h = surf.get_height()
        bands = 32
        for i in range(bands):
            y0 = horizon_y + (h - horizon_y) * i / bands
            y1 = horizon_y + (h - horizon_y) * (i + 1) / bands
            pygame.draw.rect(surf, _lerp(GRASS_FAR, GRASS_NEAR, i / (bands - 1)),
                             (0, y0, surf.get_width(), y1 - y0 + 1))

    @staticmethod
    def _extended(points):
        """An edge's points (yaw, line, ...) with one more added past the
        bottom of the view along its last direction: the game records the
        edges only as far as the nearest segment it draws, and the road
        carries on under the dashboard."""
        pts = list(points)
        if len(pts) >= 2:
            (y0, l0, *_), (y1, l1, *r1) = pts[-2], pts[-1]
            if l1 < l0 and l1 > -60:
                t = (l1 - (-60)) / (l0 - l1)
                pts.append((y1 + (y1 - y0) * t, -60, *r1))
        return pts

    @staticmethod
    def _yaw_at(points, line):
        """An edge's yaw at a track line, between its recorded points (or
        None past its ends)."""
        for (y0, l0, *_), (y1, l1, *_) in zip(points, points[1:]):
            if min(l0, l1) <= line <= max(l0, l1):
                return y0 if l0 == l1 else y0 + (y1 - y0) * (line - l0) / (l1 - l0)
        return None

    def _road_gradient(self, size):
        """The road's colour, lighter far away and darker near the car."""
        key = ("road", size)
        g = self.cache.get(key)
        if g is None:
            w, h = size
            g = pygame.Surface(size, pygame.SRCALPHA)
            for y in range(h):
                t = max(0.0, min(1.0, (y / h - 0.35) / 0.65))
                g.fill((*_lerp(ROAD_FAR, ROAD_NEAR, t), 255), (0, y, w, 1))
            self.cache[key] = g
        return g

    def _track(self, surf, ux, uy, s, on_road):
        w, h = surf.get_size()

        def xy(yaw, line):
            return ((160 + yaw / 32) * ux, (159 - line) * uy)

        edges = {e.kind: self._extended(e.points) for e in s.edges if e.points}
        # Kerbs: a band just outside each edge of the road, a share of the
        # road's width at that distance (so the same size on every track,
        # however wide its verges), segment by segment in red and white, and
        # only where the game drew that segment of the verge (not behind a
        # crest or out of view)
        for inner, other in ((1, 2), (2, 1)):
            if inner not in edges or other not in edges:
                continue
            band = []
            for yaw, line, _colour, drawn in edges[inner]:
                across = self._yaw_at(edges[other], line)
                if across is None or not drawn:
                    band.append(None)
                    continue
                outward = -1 if across > yaw else 1
                band.append((yaw, yaw + outward * abs(across - yaw) * KERB_SHARE, line))
            for k, (a, b) in enumerate(zip(band, band[1:])):
                if a and b:
                    quad = [xy(a[0], a[2]), xy(b[0], b[2]), xy(b[1], b[2]), xy(a[1], a[2])]
                    pygame.draw.polygon(surf, KERB_RED if k % 2 else KERB_WHITE, quad)
        if 1 not in edges or 2 not in edges:
            return
        left = [xy(p[0], p[1]) for p in edges[1]]
        right = [xy(p[0], p[1]) for p in edges[2]]
        # The road as one shape: down the left edge, across the bottom of the
        # view while the car is on the road (the game's own flags for the
        # surface under each side of the car: the game records the edges
        # only as far as the nearest segment it draws), up the right edge
        shape = list(left)
        if on_road:
            shape += [(min(left[-1][0], 0), h + 2), (max(right[-1][0], w), h + 2)]
        shape += right[::-1]
        if len(shape) >= 3:
            mask = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.polygon(mask, (255, 255, 255, 255), shape)
            mask.blit(self._road_gradient((w, h)), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            surf.blit(mask, (0, 0))
        for pts in (left, right):           # a crisp white line along each edge
            if len(pts) > 1:
                pygame.draw.aalines(surf, (240, 240, 236), False, pts)

    def _objects(self, surf, ux, uy, s):
        """The cars and signs, furthest first, at the BBC's positions and
        sizes (scaleUp)."""
        for o in s.objects:
            x, y = 2 * o.x * ux, (159 - o.y) * uy
            sx, sy = max(1.0, o.scale_up * 0.75) * ux, max(1.0, o.scale_up * 0.75) * uy
            r = max(1, round(ux))
            if o.number == 23:              # the road sign
                board = pygame.Rect(0, 0, sx * 2.4, sy * 1.1)
                board.midbottom = (x, y - sy * 1.2)
                for dx in (-1, 1):
                    pygame.draw.line(surf, (60, 60, 60), (x + dx * sx, y), (x + dx * sx, board.bottom), r)
                pygame.draw.rect(surf, (236, 236, 236), board, border_radius=r)
                pygame.draw.rect(surf, (30, 30, 30), board, max(1, r // 2), border_radius=r)
            else:                           # a car: body, cockpit, wheels
                body = pygame.Rect(0, 0, sx * 2.2, sy * 0.7)
                body.midbottom = (x, y - sy * 0.15)
                for dx in (-1, 1):
                    wheel = pygame.Rect(0, 0, sx * 0.55, sy * 0.6)
                    wheel.midbottom = (x + dx * sx * 0.95, y)
                    pygame.draw.rect(surf, (24, 24, 24), wheel, border_radius=r)
                pygame.draw.rect(surf, CARS[o.number & 3], body, border_radius=r)
                cockpit = pygame.Rect(0, 0, sx * 0.7, sy * 0.45)
                cockpit.midbottom = (x, body.top + sy * 0.1)
                pygame.draw.rect(surf, (30, 30, 34), cockpit, border_radius=r)

    def _dashboard(self, surf, ux, uy, m):
        lay = self.layout
        size = surf.get_size()
        surf.blit(self._image("dash_base.png", size), (0, 0))
        # The rev needle: the original's own position for revCount, worked
        # out in view units and then stretched like everything else
        revs = m[S.revCount]
        a = ((max(revs, 30) * 0.75 - 76) % 152) * 2 * math.pi / 152
        px, py = lay["rev_needle"]["pivot"]
        length = lay["rev_needle"]["length"]
        sx, sy = math.sin(a), -math.cos(a)
        tip = ((px + length * sx) * ux, (py + length * sy) * uy)
        tail = ((px - length * 0.22 * sx) * ux, (py - length * 0.22 * sy) * uy)
        width = max(2, round(0.9 * ux))
        pygame.draw.line(surf, (0, 0, 0), (tail[0] + 2, tail[1] + 3), (tip[0] + 2, tip[1] + 3), width)
        pygame.draw.line(surf, (242, 100, 24), tail, tip, width)
        surf.blit(self._image("dash_glass.png", size), (0, 0))
        # The gear: gearNumber 0 is reverse, 1 neutral, 2 first...
        gear = m[S.gearNumber]
        name = {0: "R", 1: "N"}.get(gear, str(gear - 1))
        g = self._font(max(8, round(lay["gear_number"]["height"] * uy))).render(name, True, (22, 22, 24))
        gx, gy = lay["gear_number"]["centre"]
        surf.blit(g, (gx * ux - g.get_width() / 2, gy * uy - g.get_height() / 2))
        # The steering wheel, turned by the game's steering (steeringHi, the
        # wheel position; bit 0 of steeringLo, the direction: 1 is left),
        # turned at square scale and then stretched like the rest
        turn = (m[S.steeringHi] + (m[S.steeringLo] & 0xFE) / 256) * WHEEL_DEGREES
        if m[S.steeringLo] & 1:
            turn = -turn
        src = self.source.get("wheel.png") or self._image("wheel.png", (1, 1)) and self.source["wheel.png"]
        k = ux / lay["scale"]
        square = self._image("wheel.png", (round(src.get_width() * k), round(src.get_height() * k)))
        wheel = pygame.transform.rotate(square, -turn)
        wheel = pygame.transform.smoothscale(wheel, (wheel.get_width(),
                                                     round(wheel.get_height() * uy / ux)))
        wx, wy = lay["wheel"]["centre"]
        surf.blit(wheel, (wx * ux - wheel.get_width() / 2, wy * uy - wheel.get_height() / 2))

    def _text(self, surf, ux, uy, s):
        """The two text lines at the top (lap times, messages), as printed."""
        rows: dict = {}
        for (col, row), code in s.text.items():
            rows.setdefault(row, {})[col] = code
        font = self._font(max(8, round(7 * uy)), ("menlo", "monaco", "dejavusansmono"))
        for i, row in enumerate(sorted(rows)[:2]):
            line = "".join(chr(c) if 32 <= (c := rows[row].get(col, 32)) < 127 else " "
                           for col in range(40))
            surf.blit(font.render(line.rstrip(), True, TEXT), (4 * ux, (2 + 10 * i) * uy))
