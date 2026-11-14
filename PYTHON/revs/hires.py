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

Slice 1 (14 November 2026): the view and dashboard. Slice 2: the mirrors'
contents, and the engine sound (HiResSound below).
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


# The track view's palette: mode 5 logical colours 0 to 3 are black, red,
# white and green (the custom screen's palette for the track)
BBC_COLOURS = [(18, 18, 20), (196, 40, 34), (236, 236, 232), (60, 150, 60)]


def _bbc_colour(byte: int):
    """The colour of a mode 5 pixel byte (its first pixel: bits 7 and 3)."""
    return BBC_COLOURS[((byte >> 6) & 2) | ((byte >> 3) & 1)]


def wheel_angle(m) -> float:
    """How far the original turns the line on its steering wheel, in degrees
    from straight up (positive: to the right), exactly as UpdateDashboard
    works it out: a = steering(Hi Lo) shifted left once past its direction
    bit (bit 0 of steeringLo, set for left), so twice steeringHi; up to 37
    the line's end is at (a, wheelPixels[a]) from the hub (wheelPixels is
    53 x the cosine), from 38 to 60 the axes swap and it carries on (76 - a),
    and it stops at 60: 0 to 44 degrees, then on to about 73."""
    lo = m[S.steeringLo]
    a = (m[S.steeringHi] << 1) | (lo >> 7)
    if a > 60:
        a = 60
    if a < 38:
        angle = math.degrees(math.atan2(a, m[S.wheelPixels + a]))
    else:
        b = 76 - a
        angle = 90 - math.degrees(math.atan2(b, m[S.wheelPixels + b]))
    return -angle if lo & 1 else angle


def _lerp(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


class HiResRenderer:
    def __init__(self):
        self.layout = json.loads((ASSETS / "layout.json").read_text())
        self.source: dict = {}          # name -> full-size image
        self.cache: dict = {}           # (name, size) -> scaled image
        self.fonts: dict = {}
        self._scene = None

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
        s = self._scene = getattr(mc, "scene_shown", None)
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
                self._objects(surf, ux, uy, s, m)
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

        # A point's line is a signed byte (MapSegmentsToLines: 80 to 127 is
        # above the view, 128 and over below its bottom, under the car, as
        # when the car runs wide), so 128 and over are negative lines
        edges = {e.kind: self._extended([(p[0], p[1] - 256 if p[1] >= 128 else p[1], *p[2:])
                                         for p in e.points])
                 for e in s.edges if e.points}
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

    @staticmethod
    def _driver_colour(o, m):
        """The car's colour, as the game picks it (DrawObject): drivers 0, 4,
        8... black, 1, 5, 9... red, 2, 6, 10... white, 3, 7, 11... green;
        the four-object car (20-22) is the driver in front's."""
        n = o.number
        if 20 <= n <= 22:
            n = m[S.driversInOrder + m[S.positionAhead]]
        return BBC_COLOURS[n & 3]

    def _objects(self, surf, ux, uy, s, m=None):
        """The cars, signs, flag and corner markers, furthest first, each
        fitted to the box the game's parts fill for it (revs/scene.py), so
        exactly where and as big as on the BBC: cars as a drawn Formula 3
        car from behind (the four objects of the car directly ahead taken
        together as one car), signs as a board on posts with their symbol,
        the start flag chequered, corner markers in their colours."""
        near: list = []                 # the four-object car's parts so far
        for o in s.objects:
            spans = self._spans(o, ux, uy)
            if o.kind <= 3:
                near += spans
                if o.kind == 3 and near:    # (the rear wing comes last)
                    self._car_art(surf, self._box(near), self._driver_colour(o, m))
                    near = []
                continue
            if near:
                self._car_art(surf, self._box(near), self._driver_colour(o, m))
                near = []
            if not spans:
                continue
            if o.kind <= 5:
                self._car_art(surf, self._box(spans), self._driver_colour(o, m))
            elif o.kind == 6:
                self._marker(surf, spans, ux, uy)
            else:
                self._sign(surf, spans, ux, uy, o.kind)
        if near:
            self._car_art(surf, self._box(near), BBC_COLOURS[1])

    @staticmethod
    def _box(spans):
        rects = [r for r, _ in spans]
        return rects[0].unionall(rects[1:])

    @staticmethod
    def _spans(o, ux, uy):
        """The object's parts as screen rectangles: [(rect, colour byte)]."""
        out = []
        # The game keeps an object's column in a byte: 200 and over is off
        # the left of the view (244 is -12), and the screen wraps its parts
        shift = 256 if o.x >= 200 else 0
        for top, bottom, left, right, fill, edge, extra in o.parts:
            if bottom > top:
                continue                    # (nothing left above the horizon)
            y0, y1 = (159 - top) * uy, (159 - bottom + 1) * uy
            if y1 - y0 < 1:
                continue
            # left to right in its fill, or, with extra edges inside it
            # (the rear tyres), a span for each; a 0 the game draws for an
            # object becomes black (its &55 marker), so 0 is black here
            x, colour = left - shift, fill
            pieces = []
            for at, after in extra:
                pieces.append((x, at - shift, colour))
                x, colour = at - shift, after
            pieces.append((x, right - shift, colour))
            for a, b, byte in pieces:
                x0, x1 = sorted((2 * a * ux, 2 * b * ux))
                if x1 - x0 >= 1:
                    out.append((pygame.Rect(round(x0), round(y0), max(1, round(x1 - x0)),
                                            max(1, round(y1 - y0))), byte))
        return out

    @staticmethod
    def _shade(surf, rect, colour, radius):
        """A rounded block lit from above: lighter at the top, darker at the
        bottom, with a fine darker outline."""
        light, dark = _lerp(colour, (255, 255, 255), 0.22), _lerp(colour, (0, 0, 0), 0.3)
        pygame.draw.rect(surf, dark, rect, border_radius=radius)
        inner = rect.inflate(-max(0, min(2, rect.w // 4)), -max(0, min(2, rect.h // 4)))
        pygame.draw.rect(surf, colour, inner, border_radius=radius)
        if inner.h >= 3:
            top = pygame.Rect(inner.x, inner.y, inner.w, max(1, inner.h // 3))
            pygame.draw.rect(surf, light, top, border_top_left_radius=radius,
                             border_top_right_radius=radius)

    @staticmethod
    def _body_colour(colour):
        """Bodywork: a black car is drawn charcoal, so it reads against its
        own tyres and the road."""
        return (40, 40, 48) if colour == BBC_COLOURS[0] else colour

    @staticmethod
    def _tyre(surf, rect):
        """A slick tyre: rounded rubber with a lighter shoulder."""
        if rect.w < 1 or rect.h < 1:
            return
        radius = max(0, min(rect.w, rect.h) // 3)
        pygame.draw.rect(surf, (22, 22, 24), rect, border_radius=radius)
        if rect.w >= 5 and rect.h >= 5:
            shoulder = pygame.Rect(rect.x + rect.w // 6, rect.y + 1, rect.w - rect.w // 3, max(1, rect.h // 6))
            pygame.draw.rect(surf, (58, 58, 62), shoulder, border_radius=max(0, radius // 2))

    def _car_art(self, surf, box, colour, front=False):
        """A 1980s Formula 3 car, drawn into box: from behind (rear tyres at
        the corners, front tyres further in and higher, the tub and engine
        cover between in the driver's colour, the helmet, the rear wing on
        its pillar, a rain light) or, for the mirrors, from in front (front
        wing low across, nose, front tyres, helmet). A small box gets a
        simple blob."""
        body = self._body_colour(colour)
        w, h = box.w, box.h
        if w < 6 or h < 4:
            pygame.draw.rect(surf, body, box, border_radius=1)
            return
        X = lambda f: box.x + round(w * f)          # noqa: E731
        Y = lambda f: box.y + round(h * f)          # noqa: E731
        if not front:
            shadow = pygame.Surface((round(w * 1.1), max(2, round(h * 0.18))), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (0, 0, 0, 95), shadow.get_rect())
            surf.blit(shadow, (box.centerx - shadow.get_width() / 2, box.bottom - shadow.get_height() * 0.55))
            # front tyres, further away: higher and further in
            self._tyre(surf, pygame.Rect(X(0.14), Y(0.36), round(w * 0.17), round(h * 0.34)))
            self._tyre(surf, pygame.Rect(X(0.69), Y(0.36), round(w * 0.17), round(h * 0.34)))
            # the tub and engine cover
            tub = pygame.Rect(X(0.3), Y(0.34), round(w * 0.4), round(h * 0.5))
            self._shade(surf, tub, body, max(1, tub.w // 4))
            cover = pygame.Rect(X(0.4), Y(0.24), round(w * 0.2), round(h * 0.2))
            self._shade(surf, cover, body, max(1, cover.w // 3))
            self._helmet(surf, pygame.Rect(X(0.42), Y(0.2), round(w * 0.16), round(h * 0.17)))
            # gearbox and diffuser between the rear tyres
            gear = pygame.Rect(X(0.36), Y(0.66), round(w * 0.28), round(h * 0.22))
            pygame.draw.rect(surf, (52, 52, 58), gear, border_radius=max(1, gear.h // 3))
            pygame.draw.circle(surf, (230, 40, 30), (box.centerx, Y(0.8)), max(1, round(min(w, h) * 0.035)))
            # rear tyres, nearest: wide, at the corners
            self._tyre(surf, pygame.Rect(box.x, Y(0.42), round(w * 0.27), round(h * 0.58)))
            self._tyre(surf, pygame.Rect(X(0.73), Y(0.42), round(w * 0.27), round(h * 0.58)))
            # the rear wing on its pillar
            pygame.draw.rect(surf, (36, 36, 40), (X(0.47), Y(0.1), round(w * 0.06), round(h * 0.2)))
            wing = pygame.Rect(X(0.12), box.y, round(w * 0.76), max(2, round(h * 0.13)))
            self._shade(surf, wing, body if colour != BBC_COLOURS[0] else (210, 210, 206), max(0, wing.h // 3))
            for x in (wing.x, wing.right - max(1, round(w * 0.04))):
                pygame.draw.rect(surf, (28, 28, 30), (x, wing.y - max(1, wing.h // 2), max(1, round(w * 0.04)),
                                                      round(wing.h * 2)))
        else:
            # from in front: front tyres at the sides, nose and wing low
            for x in (box.x, X(0.78)):
                self._tyre(surf, pygame.Rect(x, Y(0.3), round(w * 0.22), round(h * 0.5)))
            nose = pygame.Rect(X(0.38), Y(0.3), round(w * 0.24), round(h * 0.55))
            self._shade(surf, nose, body, max(1, nose.w // 3))
            self._helmet(surf, pygame.Rect(X(0.41), Y(0.12), round(w * 0.18), round(h * 0.25)))
            wing = pygame.Rect(X(0.06), Y(0.78), round(w * 0.88), max(2, round(h * 0.14)))
            self._shade(surf, wing, body if colour != BBC_COLOURS[0] else (210, 210, 206), max(0, wing.h // 3))

    @staticmethod
    def _helmet(surf, rect):
        """The driver's helmet with a dark visor."""
        if rect.w < 1 or rect.h < 1:
            return
        pygame.draw.ellipse(surf, (236, 200, 40), rect)
        if rect.h >= 4:
            visor = pygame.Rect(rect.x + rect.w // 5, rect.y + rect.h // 3, rect.w * 3 // 5, rect.h // 3)
            pygame.draw.ellipse(surf, (30, 30, 36), visor)

    def _marker(self, surf, spans, ux, uy):
        for rect, byte in spans:
            colour = _bbc_colour(byte)
            if colour == BBC_COLOURS[0]:
                colour = (70, 70, 74)
            self._shade(surf, rect, colour, max(0, min(rect.w, rect.h) // 4))

    def _sign(self, surf, spans, ux, uy, kind):
        """A road sign (7 straight, 9 blank, 10 chicane, 11 right, 12 left)
        or the start flag (8): the biggest part is the board, the narrow
        ones the posts."""
        board, _ = max(spans, key=lambda s: s[0].w * s[0].h)
        for rect, byte in spans:
            if rect is board:
                continue
            if rect.w <= max(3, board.w // 5):          # a post
                pygame.draw.rect(surf, (120, 122, 128), rect)
                pygame.draw.line(surf, (170, 172, 178), rect.topleft, rect.bottomleft)
            else:
                self._shade(surf, rect, _bbc_colour(byte), 0)
        radius = max(0, min(board.w, board.h) // 8)
        if kind == 8:                                   # the start flag: chequered
            pygame.draw.rect(surf, (240, 240, 236), board)
            n = 6
            cw, ch = board.w / n, board.h / max(1, round(n * board.h / max(1, board.w)))
            rows = max(1, round(board.h / max(1, ch)))
            for i in range(n):
                for j in range(rows):
                    if (i + j) % 2:
                        pygame.draw.rect(surf, (20, 20, 20), (board.x + i * cw, board.y + j * ch,
                                                              cw + 1, ch + 1))
            pygame.draw.rect(surf, (40, 40, 40), board, 1)
            return
        pygame.draw.rect(surf, (244, 244, 240), board, border_radius=radius)
        pygame.draw.rect(surf, (200, 30, 28), board, max(1, board.h // 10), border_radius=radius)
        if board.w < 8 or board.h < 6:
            return
        cx, cy = board.center
        w, h = board.w * 0.32, board.h * 0.3
        t = max(1, round(board.h / 9))
        ink = (20, 20, 24)
        if kind == 11 or kind == 12:                    # a bend to the right or left
            d = 1 if kind == 11 else -1
            pts = [(cx - d * w, cy + h), (cx - d * w, cy - h * 0.2), (cx + d * w * 0.5, cy - h * 0.2)]
            pygame.draw.lines(surf, ink, False, pts, t)
            pygame.draw.polygon(surf, ink, [(cx + d * w * 0.5, cy - h * 0.75), (cx + d * w * 1.1, cy - h * 0.2),
                                            (cx + d * w * 0.5, cy + h * 0.35)])
        elif kind == 10:                                # a chicane
            pts = [(cx - w * 0.3, cy + h), (cx - w * 0.3, cy + h * 0.3), (cx + w * 0.3, cy - h * 0.1),
                   (cx + w * 0.3, cy - h * 0.55)]
            pygame.draw.lines(surf, ink, False, pts, t)
            pygame.draw.polygon(surf, ink, [(cx + w * 0.3 - w * 0.45, cy - h * 0.5),
                                            (cx + w * 0.3 + w * 0.45, cy - h * 0.5), (cx + w * 0.3, cy - h * 1.1)])
        elif kind == 7:                                 # straight on
            pygame.draw.line(surf, ink, (cx, cy + h), (cx, cy - h * 0.4), t)
            pygame.draw.polygon(surf, ink, [(cx - w * 0.45, cy - h * 0.35), (cx + w * 0.45, cy - h * 0.35),
                                            (cx, cy - h * 1.05)])

    def _dashboard(self, surf, ux, uy, m):
        lay = self.layout
        size = surf.get_size()
        surf.blit(self._image("dash_base.png", size), (0, 0))
        # The red lamp above the rev counter is lit while computer assisted
        # steering is on (configAssist), as the BBC dashboard's mark under the 12
        if m[S.configAssist] & 0x80:
            surf.blit(self._image("dash_lamp.png", size), (0, 0))
        # The rev needle: the original's own position for revCount, worked
        # out in view units and then stretched like everything else
        # (with the engine off it reads the true revs below 30: zero when
        # stopped, a flicker while the starter turns it over; the BBC needle
        # stops at 30, as its line routine cannot draw lower down cleanly)
        revs = m[S.revCount]
        if m[S.engineStatus] & 0x80:
            revs = max(revs, 30)
        a = ((revs * 0.75 - 76) % 152) * 2 * math.pi / 152
        px, py = lay["rev_needle"]["pivot"]
        length = lay["rev_needle"]["length"]
        sx, sy = math.sin(a), -math.cos(a)
        tip = ((px + length * sx) * ux, (py + length * sy) * uy)
        tail = ((px - length * 0.22 * sx) * ux, (py - length * 0.22 * sy) * uy)
        width = max(2, round(0.9 * ux))
        pygame.draw.line(surf, (0, 0, 0), (tail[0] + 2, tail[1] + 3), (tip[0] + 2, tip[1] + 3), width)
        pygame.draw.line(surf, (242, 100, 24), tail, tip, width)
        self._mirrors(surf, ux, uy, m)
        surf.blit(self._image("dash_glass.png", size), (0, 0))
        # The gear: gearNumber 0 is reverse, 1 neutral, 2 first...
        gear = m[S.gearNumber]
        name = {0: "R", 1: "N"}.get(gear, str(gear - 1))
        g = self._font(max(8, round(lay["gear_number"]["height"] * uy))).render(name, True, (22, 22, 24))
        gx, gy = lay["gear_number"]["centre"]
        surf.blit(g, (gx * ux - g.get_width() / 2, gy * uy - g.get_height() / 2))
        # The steering wheel, turned as far as the original turns the line on
        # its wheel (wheel_angle), turned at square scale and then stretched
        # like the rest
        turn = wheel_angle(m)
        src = self.source.get("wheel.png") or self._image("wheel.png", (1, 1)) and self.source["wheel.png"]
        k = ux / lay["scale"]
        square = self._image("wheel.png", (round(src.get_width() * k), round(src.get_height() * k)))
        wheel = pygame.transform.rotate(square, -turn)
        wheel = pygame.transform.smoothscale(wheel, (wheel.get_width(),
                                                     round(wheel.get_height() * uy / ux)))
        wx, wy = lay["wheel"]["centre"]
        surf.blit(wheel, (wx * ux - wheel.get_width() / 2, wy * uy - wheel.get_height() / 2))

    def _mirrors(self, surf, ux, uy, m):
        """The cars the game shows in the wing mirrors. The BBC's mirrors
        are six one-column segments, 0 to 2 the left mirror (outer to inner)
        and 3 to 5 the right (inner to outer), measured from what
        DrawCarInMirror writes; a car fills lines first to last - 1 of its
        segment's startMirror to endMirror, more of it the closer it is.
        Here each segment is a third of the mirror's glass (layout.json)."""
        s = self._scene
        if s is None:
            return
        # the car behind: the game shows driver driversInOrder[positionBehind]
        behind = BBC_COLOURS[m[S.driversInOrder + m[S.positionBehind]] & 3]
        for seg, car in s.mirrors.items():
            if not car or not 0 <= seg < 6:
                continue
            first, last = car
            start, end = m[S.startMirror + seg], m[S.endMirror + seg]
            lo, hi = min(start, end), max(start, end)
            if hi <= lo:
                continue
            gx, gy, gw, gh = self.layout["mirror_glass"]["left" if seg < 3 else "right"]
            third = seg if seg < 3 else seg - 3
            glass = pygame.Rect(round(gx * ux), round(gy * uy), round(gw * ux), round(gh * uy))
            f0 = max(0.0, min(1.0, (min(first, last) - lo) / (hi - lo)))
            f1 = max(0.0, min(1.0, (max(first, last) - lo) / (hi - lo)))
            if f1 - f0 < 0.05:
                continue
            cx = glass.x + glass.w * (third + 0.5) / 3
            height = glass.h * (f1 - f0)
            width = min(glass.w / 3 * 1.4, height * 2.0)
            bottom = glass.y + glass.h * (0.55 + (f1 - f0) * 0.45)
            old = surf.get_clip()
            surf.set_clip(glass)
            car = pygame.Rect(0, 0, round(width), round(height))
            car.midbottom = (round(cx), round(bottom))
            self._car_art(surf, car, behind, front=True)
            surf.set_clip(old)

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


class HiResSound:
    """The Hi-Res engine sound (PYTHON/hires/engine_sound.py, approved by
    Mark on 10 November 2026) in place of the BBC's engine note. The game's
    engine is BBC sound channels 0 to 2 (MakeDrivingSounds: the noise
    channel below soundRevCount 92, tones 1 and 2 above); channel 3 (the
    tyre squeal) stays the BBC's. Driven by the game's own values: revCount
    (16.89 per 1000 rpm), the throttle (throttleBrake while
    throttleBrakeState is 1) and whether the engine runs (engineStatus).
    The BBC's engine channels also carry its starter; in their place the
    Hi-Res starter motor (StarterSynth) turns while the engine is off and
    the starter key, T (INKEY 36, also the controller's Triangle), is held,
    with the game on the track and not paused, as ProcessEngineStart sees it."""

    STARTER_KEY = 36

    ENGINE_CHANNELS = {0, 1, 2}

    def __init__(self):
        import sys
        sys.path.insert(0, str(ASSETS.parent))
        from engine_sound import EngineSound
        self.engine = EngineSound()
        self.on = False

    def update(self, mc, bbc, on: bool):
        """Each frame: on (F12 on the track) plays the Hi-Res engine and
        silences the BBC's engine channels; off gives them back."""
        if on != self.on:
            self.on = on
            if bbc is not None:
                bbc.mute(self.ENGINE_CHANNELS if on else set())
            if not on:
                self.engine.stop()
        if on:
            m = mc.mem
            if m[S.configPause] & 0x80:
                # Paused: the BBC's own sound stops in the pause, so the
                # Hi-Res engine does too (it starts again on resuming)
                self.engine.stop()
                return
            running = bool(m[S.engineStatus] & 0x80)
            rpm = m[S.revCount] * 1000 / 16.89 if running else 0.0
            throttle = m[S.throttleBrake] / 255 if m[S.throttleBrakeState] == 1 else 0.0
            starter = (not running and self.STARTER_KEY in mc.keys_down
                       and not m[S.configPause] & 0x80)
            self.engine.update(rpm, throttle if running else 0.0, starter)

    def stop(self, bbc=None):
        if self.on and bbc is not None:
            bbc.mute(set())
        self.on = False
        self.engine.stop()
