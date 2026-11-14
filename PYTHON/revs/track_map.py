"""
The track map overlay: a plan view of the circuit with the player's car and
(in qualifying and races) the other 19 drivers, drawn over the finished picture
in the window. It only reads the game's memory, never writes it, so the game
plays exactly as without it.

Segment-by-segment centre lines for all six circuits live in
track_circuits.json (unwrapped from the game's own segment buffer, matched by
trackLength), with a fallback to the section-by-section chords if an unknown
track is loaded. Each circuit is fitted into a per-track portrait or landscape
card in the upper-right corner of the picture.

x is drawn to the right and z up the screen.
"""

from __future__ import annotations

import json
from pathlib import Path

import pygame

from . import symbols as S

PLAYER = 23

_CIRCUITS_FILE = Path(__file__).with_name("track_circuits.json")
_CIRCUITS: dict[str, list[list[int]]] = (
    json.loads(_CIRCUITS_FILE.read_text()) if _CIRCUITS_FILE.exists() else {}
)
_TRACK_BY_LENGTH = {
    914: "BrandsHatch",
    719: "DoningtonPark",
    982: "Nurburgring",
    819: "OultonPark",
    1024: "Silverstone",
    686: "Snetterton",
}


def _s16(v: int) -> int:
    return v - 0x10000 if v & 0x8000 else v


def _section_point(m, side: str, axis: str, s: int) -> int:
    lo = getattr(S, f"{axis}TrackSection{side}Lo")
    hi = getattr(S, f"{axis}TrackSection{side}Hi")
    return _s16(m[lo + 8 * s] | (m[hi + 8 * s] << 8))


def circuit(m) -> list[tuple[float, float]]:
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


def _unwrap_near(v: float, ref: float) -> float:
    return v + round((ref - v) / 65536.0) * 65536.0


class TrackMap:
    """Draws the circuit map into the upper-right corner of the picture,
    sized to the circuit's own aspect ratio and cached per track and size."""

    BG = (12, 16, 22, 150)
    BORDER = (255, 255, 255, 50)
    LINE = (225, 228, 232)
    EDGE = (18, 20, 24)
    START = (245, 210, 70)
    AI = (90, 200, 250)
    CAR = (235, 45, 45)
    RING = (255, 255, 255)

    def __init__(self):
        self.track_len = 0
        self.points: list[tuple[float, float]] | None = None
        self.is_segment_map = False
        self._cache_key = None
        self._box: pygame.Rect | None = None
        self._screen_pts: list[tuple[int, int]] = []
        self._bg_surf: pygame.Surface | None = None
        self._start_tick: tuple[tuple[int, int], tuple[int, int]] | None = None

    def _load_track(self, mem):
        length = mem[S.trackLength] | (mem[S.trackLength + 1] << 8)
        if self.points is not None and length == self.track_len:
            return
        self.track_len = length
        self._cache_key = None
        name = _TRACK_BY_LENGTH.get(length)
        raw = _CIRCUITS.get(name) if name else None
        if raw and len(raw) == length:
            self.points = [(float(x), float(z)) for x, z in raw]
            self.is_segment_map = True
        else:
            pts = circuit(mem)
            self.points = pts if len(pts) >= 3 else None
            self.is_segment_map = False

    def _layout(self, picture: pygame.Rect, mem):
        assert self.points is not None
        xs = [p[0] for p in self.points]
        zs = [p[1] for p in self.points]
        min_x, max_x = min(xs), max(xs)
        min_z, max_z = min(zs), max(zs)
        dx = max(max_x - min_x, 1.0)
        dz = max(max_z - min_z, 1.0)
        aspect = dx / dz

        margin = max(8, picture.w // 48)
        top = picture.y + picture.h * 26 // 208
        pad = max(10, picture.w // 64)
        max_w = max(60, round(picture.w * 0.27) - 2 * pad)
        max_h = max(60, round(picture.h * 0.42) - 2 * pad)

        if aspect >= max_w / max_h:
            tw = max_w
            th = max(24, round(tw / aspect))
        else:
            th = max_h
            tw = max(24, round(th * aspect))

        box = pygame.Rect(
            picture.right - (tw + 2 * pad) - margin,
            top,
            tw + 2 * pad,
            th + 2 * pad,
        )
        k = min(tw / dx, th / dz)
        cx, cz = (max_x + min_x) / 2, (max_z + min_z) / 2

        def to_screen(p: tuple[float, float]) -> tuple[int, int]:
            return (round(box.centerx + (p[0] - cx) * k),
                    round(box.centery - (p[1] - cz) * k))

        self._box = box
        # Thin dense segment lists slightly only for rendering speed if needed;
        # ~1000 points is instantaneous in pygame.draw.lines.
        self._screen_pts = [to_screen(p) for p in self.points]
        self._to_screen_params = (box.centerx, box.centery, cx, cz, k)

        # Start/finish line tick perpendicular to the track at trackStartLine
        self._start_tick = None
        if self.is_segment_map:
            start_seg = (mem[S.trackStartLine] | (mem[S.trackStartLine + 1] << 8)) % len(self.points)
            p0 = self._screen_pts[start_seg]
            p1 = self._screen_pts[(start_seg + 1) % len(self._screen_pts)]
            vx, vy = p1[0] - p0[0], p1[1] - p0[1]
            vlen = max((vx * vx + vy * vy) ** 0.5, 1.0)
            nx, ny = -vy / vlen, vx / vlen
            tick = max(4, min(box.w, box.h) // 22)
            self._start_tick = (
                (round(p0[0] - nx * tick), round(p0[1] - ny * tick)),
                (round(p0[0] + nx * tick), round(p0[1] + ny * tick)),
            )

        bg = pygame.Surface((box.w, box.h), pygame.SRCALPHA)
        bg.fill(self.BG)
        pygame.draw.rect(bg, self.BORDER, bg.get_rect(), width=1)
        if pygame.display.get_surface() is not None:
            bg = bg.convert_alpha()
        self._bg_surf = bg

    def _to_screen(self, p: tuple[float, float]) -> tuple[int, int]:
        bx, by, cx, cz, k = self._to_screen_params
        return round(bx + (p[0] - cx) * k), round(by - (p[1] - cz) * k)

    def draw(self, screen: pygame.Surface, picture: pygame.Rect, mem):
        self._load_track(mem)
        if self.points is None:
            return
        key = (self.track_len, picture.x, picture.y, picture.w, picture.h)
        if self._cache_key != key:
            self._layout(picture, mem)
            self._cache_key = key

        assert self._box is not None and self._bg_surf is not None
        screen.blit(self._bg_surf, self._box.topleft)

        width = max(2, min(self._box.w, self._box.h) // 45)
        pygame.draw.lines(screen, self.EDGE, True, self._screen_pts, width + 2)
        pygame.draw.lines(screen, self.LINE, True, self._screen_pts, width)
        if self._start_tick is not None:
            pygame.draw.line(screen, self.START, self._start_tick[0], self._start_tick[1], max(2, width))

        # Draw all active AI cars during qualifying and races
        show_ai = self.is_segment_map and (
            bool(mem[S.raceStarted] & 0x80) or not (mem[S.qualifyingTime] & 0x80)
        )
        r_ai = max(2, min(self._box.w, self._box.h) // 36)
        if show_ai:
            cur_player = mem[S.currentPlayer]
            n_pts = len(self._screen_pts)
            for i in range(20):
                if i == cur_player or (mem[S.carStatus + i] & 0x80):
                    continue
                # The circuit table is keyed by the player's objectSegment,
                # which is the front of the segment buffer, 32 segments ahead
                # of the player's car (playerSegmentIndex is always
                # frontSegmentIndex - 96); another car's objectSegment is its
                # own position, so its place in the table is 32 further on
                seg = ((mem[S.objectSegmentLo + i] | (mem[S.objectSegmentHi + i] << 8)) + 32) % n_pts
                ax, ay = self._screen_pts[seg]
                pygame.draw.circle(screen, self.EDGE, (ax, ay), r_ai + 1)
                pygame.draw.circle(screen, self.AI, (ax, ay), r_ai)

        # Draw player car on top (unwrapped near its current segment)
        px, pz = player(mem)
        if self.is_segment_map:
            p_seg = (mem[S.objectSegmentLo + PLAYER] | (mem[S.objectSegmentHi + PLAYER] << 8)) % len(self.points)
            ref_x, ref_z = self.points[p_seg]
            px = _unwrap_near(px, ref_x)
            pz = _unwrap_near(pz, ref_z)
        sx, sy = self._to_screen((px, pz))
        r = max(3, min(self._box.w, self._box.h) // 26)
        pygame.draw.circle(screen, self.EDGE, (sx, sy), r + 2)
        pygame.draw.circle(screen, self.RING, (sx, sy), r + 1)
        pygame.draw.circle(screen, self.CAR, (sx, sy), r)
