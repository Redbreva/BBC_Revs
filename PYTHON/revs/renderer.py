"""
Authentic 1985 BBC Model B Custom Split-Screen Mode 5 & Mode 7 Renderer for REVS.

Implements Geoff Crammond's custom interrupt-driven 5-zone display as documented
by Mark Moxon (https://revs.bbcelite.com/deep_dives/the_custom_screen_mode.html):

1. Top Status & Lap Timer Bar (Black / Red / Yellow / Cyan / White).
2. Upper Sky & Horizon Zone (BBC Cyan sky, distant hills, overhead Start Gantry,
   3D Trackside Road Signs).
3. 3D Silverstone Track & Verges Zone (Perspective-projected tarmac starting right
   at the nosecone, BBC Green grass, alternating Red/White apex kerbs and White edge
   verges, Pit Wall, and multi-part 3D Formula 3 opponent cars sorted back-to-front).
4. Cockpit Upper Zone & Live Rear-View Wing Mirrors (`DrawCarInMirror`: reflects
   track behind and approaching opponent cars in left/right wing mirrors) + Central
   0..9,000 RPM Rev Counter (`DrawRevCounter`).
5. Cockpit Lower Zone & Rotating Steering Wheel (Formula 3 cowling, gear indicator,
   and rotating steering wheel spoke marker).
"""

from __future__ import annotations
import math
from typing import List, Optional, Tuple
import pygame

from .cpu6502_math import adc8, multiply_8x8_signed, s8, sbc8, u8
from .font import BBCBitmapFont
from .physics import AICar, GEAR_NAMES, PlayerCar, RaceSimulation
from .silverstone import (
    RoadSign,
    SEGMENT_LENGTH_M,
    TRACK_WIDTH_M,
    TrackSegment,
)

# Authentic BBC Micro 8-Colour Physical Palette
COL_BLACK = (0, 0, 0)
COL_RED = (242, 28, 28)
COL_GREEN = (32, 232, 40)
COL_YELLOW = (252, 242, 32)
COL_BLUE = (36, 72, 248)
COL_MAGENTA = (240, 40, 240)
COL_CYAN = (40, 238, 238)
COL_WHITE = (255, 255, 255)
COL_DARK_GRAY = (45, 48, 56)


def format_lap_time(seconds: float) -> str:
    """Format lap time in seconds as `M:SS.dd` (or `-:--.--` if unset)."""
    if seconds <= 0.0 or seconds >= 599.0:
        return "-:--.--"
    mins = int(seconds // 60)
    rem = seconds - mins * 60
    return f"{mins}:{rem:05.2f}"


class BBCRenderer:
    """Renders the 256x248 BBC Model B framebuffer (or 1024x992 Hi-Res) and scales to window."""

    LOGICAL_W = 256
    LOGICAL_H = 248
    HI_SCALE = 4
    HI_W = 1024
    HI_H = 992

    # Split-screen Y coordinates in 256x248 BBC logical space
    STATUS_H = 20
    VIEW_TOP_Y = 20
    VIEW_BOT_Y = 172

    def __init__(self) -> None:
        self.fb = pygame.Surface((self.LOGICAL_W, self.LOGICAL_H))
        self.hi_fb = pygame.Surface((self.HI_W, self.HI_H))
        self.composite_fb = pygame.Surface((self.HI_W, self.HI_H + 64))
        self.font = BBCBitmapFont()
        self.scanlines_enabled: bool = True
        self.phosphor_mode: str = "CLASSIC"  # "CLASSIC", "GREEN", "AMBER"
        self.hires_mode: bool = False
        self.show_minimap: bool = True

    # ------------------------------------------------------------------
    # MAIN DRIVING VIEW (5-ZONE SPLIT SCREEN)
    # ------------------------------------------------------------------
    def render_driving_view(
        self,
        sim: RaceSimulation,
        banner_msg: str = "",
        paused: bool = False,
    ) -> None:
        scale = self.HI_SCALE if self.hires_mode else 1
        surf = self.hi_fb if self.hires_mode else self.fb
        surf.fill(COL_BLACK)

        p = sim.player

        # 1. Render Sky, Horizon, 3D Silverstone Track, Signs & Opponent Cars
        self._render_3d_track_and_cars(surf, scale, sim)

        # 2. Render Formula 3 Cockpit, Wing Mirrors, Rev Counter & Steering Wheel
        self._render_cockpit_and_dashboard(surf, scale, sim)

        # 3. Render Top Status / Lap Timer Bar
        self._render_top_status_bar(surf, scale, sim)

        # 4. Optional Live Silverstone Circuit Minimap Overlay
        if self.show_minimap:
            self._render_minimap_overlay(surf, scale, sim)

        # 5. Standing Start Countdown Lights Overlay (`GRID_COUNTDOWN`)
        if sim.session_mode == "GRID_COUNTDOWN":
            self._render_start_lights(surf, scale, sim.start_lights_stage)

        # 6. Engine Start / Gear Prompts in Upper Sky (never obscuring the track horizon!)
        if not p.engine_running and sim.session_mode != "FINISHED":
            self._draw_box(surf, scale, 6, 24, 188, 22, COL_BLACK, COL_YELLOW)
            self.font.draw_text(
                surf, "PRESS 'T' OR (Y/TRIANGLE)", 100, 27, COL_YELLOW,
                center_x=True, hires=self.hires_mode, scale=scale
            )
            self.font.draw_text(
                surf, "TO START F3 ENGINE", 100, 36, COL_WHITE,
                center_x=True, hires=self.hires_mode, scale=scale
            )
        elif p.engine_running and p.gear == 0 and abs(p.speed_mph) < 1.0:
            self._draw_box(surf, scale, 6, 24, 188, 14, COL_BLACK, COL_CYAN)
            self.font.draw_text(
                surf, "SHIFT UP ('Q'/R1) FOR 1ST", 100, 27, COL_CYAN,
                center_x=True, hires=self.hires_mode, scale=scale
            )

        if sim.session_mode == "FINISHED":
            self._draw_box(surf, scale, 24, 34, 208, 38, COL_BLACK, COL_YELLOW)
            self.font.draw_text(
                surf, "CHEQUERED FLAG - RACE FINISHED!", 128, 39, COL_YELLOW,
                center_x=True, hires=self.hires_mode, scale=scale
            )
            self.font.draw_text(
                surf, f"FINISH POSITION: P{p.race_position} OF 20", 128, 49, COL_WHITE,
                center_x=True, hires=self.hires_mode, scale=scale
            )
            self.font.draw_text(
                surf, "PRESS F8 OR ENTER FOR RESULTS", 128, 59, COL_CYAN,
                center_x=True, hires=self.hires_mode, scale=scale
            )

        if paused:
            self._draw_box(surf, scale, 64, 52, 128, 18, COL_BLACK, COL_RED)
            self.font.draw_text(
                surf, "GAME FROZEN (PAUSE)", 128, 57, COL_YELLOW,
                center_x=True, hires=self.hires_mode, scale=scale
            )

        if banner_msg:
            self._draw_box(surf, scale, 12, 122, 232, 14, COL_BLACK, COL_CYAN)
            self.font.draw_text(
                surf, banner_msg[:36], 128, 125, COL_WHITE,
                center_x=True, hires=self.hires_mode, scale=scale
            )

    def _render_top_status_bar(self, surf: pygame.Surface, scale: int, sim: RaceSimulation) -> None:
        p = sim.player
        seg, _, _, _, _ = sim.track.sample_at_distance(p.lap_distance_m)
        sec = sim.track.sections[seg.section_idx]

        pygame.draw.rect(surf, COL_BLACK, (0, 0, self.LOGICAL_W * scale, self.STATUS_H * scale))
        pygame.draw.line(
            surf, COL_WHITE,
            (0, (self.STATUS_H - 1) * scale),
            (self.LOGICAL_W * scale, (self.STATUS_H - 1) * scale),
            max(1, scale),
        )

        # Row 1: LAP timer, BEST lap, POS
        lap_str = f"LAP {format_lap_time(p.current_lap_time)}"
        best_val = p.best_lap_time if p.best_lap_time < 500.0 else p.qualifying_best
        best_str = f"BEST {format_lap_time(best_val)}"
        pos_str = f"P{p.race_position:02d}/20"

        self.font.draw_text(surf, lap_str, 4, 2, COL_YELLOW, hires=self.hires_mode, scale=scale)
        self.font.draw_text(surf, best_str, 94, 2, COL_CYAN, hires=self.hires_mode, scale=scale)
        self.font.draw_text(surf, pos_str, 208, 2, COL_WHITE, hires=self.hires_mode, scale=scale)

        # Row 2: Mode + Current Silverstone Corner/Section Name
        mode_tag = {
            "PRACTICE": "PRAC",
            "QUALIFYING": "QUAL",
            "GRID_COUNTDOWN": "GRID",
            "RACE": f"L{min(sim.race_laps, p.laps_completed + 1)}/{sim.race_laps}",
            "FINISHED": "FIN!",
        }.get(sim.session_mode, "REVS")
        self.font.draw_text(surf, mode_tag, 4, 10, COL_RED, hires=self.hires_mode, scale=scale)
        self.font.draw_text(surf, sec.name.upper(), 44, 10, COL_GREEN, hires=self.hires_mode, scale=scale)

    def _render_3d_track_and_cars(self, surf: pygame.Surface, scale: int, sim: RaceSimulation) -> None:
        """
        Revs `DrawTrack`, `DrawVergeEdge`, `DrawObject`:
        Projects the 3D Silverstone ribbon starting from 1.25m in front of the nosecone
        out to 68 segments ahead, together with kerbs, pit wall, road signs, and opponent
        Formula 3 cars.
        """
        p = sim.player
        track = sim.track

        view_rect = pygame.Rect(
            0,
            self.VIEW_TOP_Y * scale,
            self.LOGICAL_W * scale,
            (self.VIEW_BOT_Y - self.VIEW_TOP_Y) * scale,
        )
        surf.set_clip(view_rect)

        # Dynamic horizon line based on track elevation gradient and car pitch
        base_horizon_y = 74
        pitch_shift = int(round(p.pitch_angle_rad * 110.0))
        horizon_y = max(self.VIEW_TOP_Y + 14, min(self.VIEW_BOT_Y - 45, base_horizon_y + pitch_shift))

        # Sky (BBC Cyan)
        sky_col = COL_RED if p.collision_flash > 0.12 else COL_CYAN
        pygame.draw.rect(
            surf, sky_col,
            (0, self.VIEW_TOP_Y * scale, self.LOGICAL_W * scale, (horizon_y - self.VIEW_TOP_Y) * scale)
        )
        # Grass below horizon (BBC Green)
        pygame.draw.rect(
            surf, COL_GREEN,
            (0, horizon_y * scale, self.LOGICAL_W * scale, (self.VIEW_BOT_Y - horizon_y) * scale)
        )

        # Horizon line
        hy = horizon_y * scale
        pygame.draw.line(surf, COL_WHITE, (0, hy), (self.LOGICAL_W * scale, hy), max(1, scale))

        # Camera position & orientation basis vectors
        # Tuned to match BBC Model B Revs track perspective:
        # At vz = 3.8m (bottom of windshield y=166), track spans x=22..234 with
        # wide verges and green grass visible on both sides all the way to the cockpit!
        cam_x = p.world_x
        cam_y = p.world_y + 3.35
        cam_z = p.world_z
        cos_h = math.cos(p.world_heading_rad)
        sin_h = math.sin(p.world_heading_rad)

        cx = 128.0 * scale
        cy = float(horizon_y * scale)
        fov_x = 62.0 * scale
        fov_y = 104.0 * scale

        def world_to_cam(wx: float, wy: float, wz: float) -> Tuple[float, float, float]:
            dx = wx - cam_x
            dy = wy - cam_y
            dz = wz - cam_z
            vz = dx * sin_h + dz * cos_h
            vx = dx * cos_h - dz * sin_h
            vy = dy
            return vx, vy, vz

        # Build sample distances: one entry per track segment starting from the nosecone
        # (vz = 3.1m ahead) out to 68 segments ahead so every verge block alternates cleanly!
        near_d = p.lap_distance_m + 3.1
        first_seg_int = int(math.floor(track.distance_to_segment_float(near_d)))
        sample_distances: List[Tuple[int, float]] = [(first_seg_int, near_d)]
        for step in range(1, 68):
            seg_idx = first_seg_int + step
            seg_d = seg_idx * SEGMENT_LENGTH_M
            if seg_d > near_d + 0.4:
                sample_distances.append((seg_idx, seg_d))

        projected_slices: List[dict] = []
        for seg_idx, d_val in sample_distances:
            seg = track.get_segment(seg_idx)
            _, xl, zl, xr, zr, sy_world = track.sample_slice_at_distance(d_val)
            vx_l, vy_l, vz_l = world_to_cam(xl, sy_world, zl)
            vx_r, vy_r, vz_r = world_to_cam(xr, sy_world, zr)
            vz = 0.5 * (vz_l + vz_r)
            if vz <= 2.5:
                continue
            eff_z_l = max(2.5, vz_l)
            eff_z_r = max(2.5, vz_r)

            sx_l = cx + (vx_l * fov_x) / eff_z_l
            sy_l = cy - (vy_l * fov_y) / eff_z_l
            sx_r = cx + (vx_r * fov_x) / eff_z_r
            sy_r = cy - (vy_r * fov_y) / eff_z_r
            sy = max(cy + 1.0, 0.5 * (sy_l + sy_r))

            verge_w = max(2.0 * scale, (1.45 * fov_x) / vz)
            projected_slices.append({
                "seg": seg,
                "vz": vz,
                "sx_l": sx_l,
                "sx_r": sx_r,
                "sy": sy,
                "verge_w": verge_w,
            })

        # Draw track surface polygons back-to-front (painter's algorithm)
        for i in range(len(projected_slices) - 1, 0, -1):
            far = projected_slices[i]
            near = projected_slices[i - 1]
            seg: TrackSegment = near["seg"]

            y_far = int(round(far["sy"]))
            y_near = int(round(near["sy"]))
            if y_near < y_far:
                y_near = y_far + 1

            fl = int(round(far["sx_l"]))
            fr = int(round(far["sx_r"]))
            nl = int(round(near["sx_l"]))
            nr = int(round(near["sx_r"]))
            vw_f = int(round(far["verge_w"]))
            vw_n = int(round(near["verge_w"]))

            # 1. Black tarmac road quad
            road_poly = [(fl, y_far), (fr, y_far), (nr, y_near), (nl, y_near)]
            pygame.draw.polygon(surf, COL_BLACK, road_poly)

            # 2. Authentic BBC Revs Verges (`vergeBuffer`):
            #    - Corner Kerbs: alternating Red and White blocks
            #    - Straight Verges: alternating White and Black blocks with outer White edge
            alt_band = (seg.index % 2) == 0
            if seg.kerb_left:
                l_col = COL_RED if alt_band else COL_WHITE
            else:
                l_col = COL_WHITE if alt_band else COL_BLACK

            if seg.kerb_right:
                r_col = COL_RED if alt_band else COL_WHITE
            else:
                r_col = COL_WHITE if alt_band else COL_BLACK

            left_verge = [(fl - vw_f, y_far), (fl, y_far), (nl, y_near), (nl - vw_n, y_near)]
            right_verge = [(fr, y_far), (fr + vw_f, y_far), (nr + vw_n, y_near), (nr, y_near)]
            pygame.draw.polygon(surf, l_col, left_verge)
            pygame.draw.polygon(surf, r_col, right_verge)

            # 3. Start/Finish Line Chequered Banner on Tarmac at Segment 0..1
            if seg.index in (0, 1):
                num_checks = 8
                for c_idx in range(num_checks):
                    if (c_idx + seg.index) % 2 == 0:
                        t0 = c_idx / num_checks
                        t1 = (c_idx + 1) / num_checks
                        bx_f0 = int(fl + (fr - fl) * t0)
                        bx_f1 = int(fl + (fr - fl) * t1)
                        bx_n0 = int(nl + (nr - nl) * t0)
                        bx_n1 = int(nl + (nr - nl) * t1)
                        pygame.draw.polygon(
                            surf, COL_WHITE,
                            [(bx_f0, y_far), (bx_f1, y_far), (bx_n1, y_near), (bx_n0, y_near)]
                        )

        # Collect 3D Objects (Road Signs + Opponent Formula 3 Cars) for depth-sorted rendering
        renderables: List[Tuple[float, str, object]] = []

        for sign in track.signs:
            vx, vy, vz = world_to_cam(sign.x, sign.y, sign.z)
            if 2.0 < vz < 260.0:
                renderables.append((vz, "SIGN", (sign, vx, vy, vz)))

        for ai in sim.ai_cars:
            vx, vy, vz = world_to_cam(ai.world_x, ai.world_y, ai.world_z)
            if 1.8 < vz < 240.0 and abs(vx) < vz * 1.4:
                renderables.append((vz, "CAR", (ai, vx, vy, vz)))

        renderables.sort(key=lambda item: item[0], reverse=True)

        for vz, kind, payload in renderables:
            if kind == "SIGN":
                sign, vx, vy, vz = payload
                self._draw_road_sign_3d(surf, scale, sign, vx, vy, vz, cx, cy, fov_x, fov_y)
            elif kind == "CAR":
                ai, vx, vy, vz = payload
                self._draw_formula3_car_3d(surf, scale, ai, vx, vy, vz, cx, cy, fov_x, fov_y)

        surf.set_clip(None)

    def _draw_road_sign_3d(
        self,
        surf: pygame.Surface,
        scale: int,
        sign: RoadSign,
        vx: float,
        vy: float,
        vz: float,
        cx: float,
        cy: float,
        fov_x: float,
        fov_y: float,
    ) -> None:
        sx = int(round(cx + (vx * fov_x) / vz))
        sy_ground = int(round(cy - (vy * fov_y) / vz))

        if sign.kind in ("GANTRY", "DUNLOP"):
            half_span = int(round((7.8 * fov_x) / vz))
            leg_h = int(round((4.6 * fov_y) / vz))
            banner_h = max(4 * scale, int(round((1.4 * fov_y) / vz)))
            left_x = sx - half_span
            right_x = sx + half_span
            top_y = sy_ground - leg_h
            leg_w = max(2 * scale, int(round((0.5 * fov_x) / vz)))

            pygame.draw.rect(surf, COL_WHITE, (left_x - leg_w, top_y, leg_w, leg_h))
            pygame.draw.rect(surf, COL_WHITE, (right_x, top_y, leg_w, leg_h))
            bg_col = COL_YELLOW if sign.kind == "DUNLOP" else COL_WHITE
            fg_col = COL_BLACK if sign.kind == "DUNLOP" else COL_RED
            pygame.draw.rect(surf, bg_col, (left_x - leg_w, top_y, (right_x - left_x) + 2 * leg_w, banner_h))
            pygame.draw.rect(surf, fg_col, (left_x - leg_w, top_y, (right_x - left_x) + 2 * leg_w, banner_h), max(1, scale))
            if vz < 85.0 and banner_h >= 6 * scale:
                self.font.draw_text(
                    surf, sign.label, sx // scale, (top_y // scale) + 1,
                    fg_col, center_x=True, hires=self.hires_mode, scale=scale
                )
            return

        board_w = max(4 * scale, int(round((2.2 * fov_x) / vz)))
        board_h = max(3 * scale, int(round((1.5 * fov_y) / vz)))
        post_h = max(3 * scale, int(round((1.3 * fov_y) / vz)))
        post_w = max(1 * scale, board_w // 5)

        bx = sx - board_w // 2
        by = sy_ground - post_h - board_h

        pygame.draw.rect(surf, COL_WHITE, (sx - post_w // 2, sy_ground - post_h, post_w, post_h))

        if sign.kind.startswith("BRAKE"):
            bg_col, border_col, sym_col = COL_BLACK, COL_WHITE, COL_WHITE
        elif sign.kind == "CHICANE":
            bg_col, border_col, sym_col = COL_WHITE, COL_RED, COL_BLACK
        else:
            bg_col, border_col, sym_col = COL_WHITE, COL_RED, COL_RED

        pygame.draw.rect(surf, bg_col, (bx, by, board_w, board_h))
        pygame.draw.rect(surf, border_col, (bx, by, board_w, board_h), max(1, scale))

        mx = bx + board_w // 2
        my = by + board_h // 2
        lw = max(1, scale)
        if sign.kind == "CHICANE":
            p1 = (mx + board_w // 5, by + board_h - lw * 2)
            p2 = (mx - board_w // 5, my)
            p3 = (mx + board_w // 5, my)
            p4 = (mx - board_w // 5, by + lw * 2)
            pygame.draw.lines(surf, sym_col, False, [p1, p2, p3, p4], lw * 2)
        elif sign.kind in ("TURN_RIGHT", "SHARP_RIGHT"):
            pygame.draw.line(surf, sym_col, (bx + lw * 2, my), (bx + board_w - lw * 2, my), lw * 2)
            pygame.draw.line(surf, sym_col, (mx, by + lw * 2), (bx + board_w - lw * 2, my), lw * 2)
            pygame.draw.line(surf, sym_col, (mx, by + board_h - lw * 2), (bx + board_w - lw * 2, my), lw * 2)
        elif sign.kind == "TURN_LEFT":
            pygame.draw.line(surf, sym_col, (bx + lw * 2, my), (bx + board_w - lw * 2, my), lw * 2)
            pygame.draw.line(surf, sym_col, (mx, by + lw * 2), (bx + lw * 2, my), lw * 2)
            pygame.draw.line(surf, sym_col, (mx, by + board_h - lw * 2), (bx + lw * 2, my), lw * 2)
        elif sign.kind == "BRAKE_200":
            pygame.draw.line(surf, COL_WHITE, (bx + 2, by + 2), (bx + board_w - 2, by + board_h - 2), lw)
            pygame.draw.line(surf, COL_WHITE, (bx + 2, by + board_h - 2), (bx + board_w - 2, by + 2), lw)
        elif sign.kind == "BRAKE_100":
            pygame.draw.line(surf, COL_YELLOW, (bx + 2, my), (bx + board_w - 2, my), lw * 2)

    def _draw_formula3_car_3d(
        self,
        surf: pygame.Surface,
        scale: int,
        ai: AICar,
        vx: float,
        vy: float,
        vz: float,
        cx: float,
        cy: float,
        fov_x: float,
        fov_y: float,
    ) -> None:
        sx = int(round(cx + (vx * fov_x) / vz))
        sy_ground = int(round(cy - (vy * fov_y) / vz))

        car_w = max(6 * scale, int(round((1.88 * fov_x) / vz)))
        car_h = max(4 * scale, int(round((0.96 * fov_y) / vz)))

        body_col = {
            "RED": COL_RED,
            "YELLOW": COL_YELLOW,
            "WHITE": COL_WHITE,
        }.get(ai.body_color, COL_RED)
        wing_col = {
            "RED": COL_RED,
            "YELLOW": COL_YELLOW,
            "WHITE": COL_WHITE,
        }.get(ai.wing_color, COL_WHITE)

        tire_w = max(2 * scale, car_w // 4)
        tire_h = max(3 * scale, int(car_h * 0.78))
        left_x = sx - car_w // 2
        right_x = sx + car_w // 2 - tire_w
        tire_y = sy_ground - tire_h

        pygame.draw.rect(surf, COL_BLACK, (left_x, tire_y, tire_w, tire_h))
        pygame.draw.rect(surf, COL_BLACK, (right_x, tire_y, tire_w, tire_h))
        pygame.draw.rect(surf, COL_WHITE, (left_x, tire_y, tire_w, max(1, scale)))
        pygame.draw.rect(surf, COL_WHITE, (right_x, tire_y, tire_w, max(1, scale)))

        tub_w = max(2 * scale, car_w - 2 * tire_w)
        tub_h = max(2 * scale, int(tire_h * 0.65))
        tub_x = left_x + tire_w
        tub_y = sy_ground - tub_h - max(1, scale)
        pygame.draw.rect(surf, body_col, (tub_x, tub_y, tub_w, tub_h))

        helm_w = max(2 * scale, tub_w // 2)
        helm_h = max(2 * scale, int(car_h * 0.35))
        pygame.draw.rect(surf, COL_YELLOW if body_col != COL_YELLOW else COL_WHITE, (sx - helm_w // 2, tub_y - helm_h, helm_w, helm_h))

        wing_w = max(4 * scale, int(car_w * 0.76))
        wing_h = max(2 * scale, int(car_h * 0.28))
        wing_x = sx - wing_w // 2
        wing_y = sy_ground - car_h - wing_h // 2
        pygame.draw.rect(surf, wing_col, (wing_x, wing_y, wing_w, wing_h))
        pygame.draw.rect(surf, COL_BLACK, (wing_x, wing_y, wing_w, wing_h), max(1, scale))

    # ------------------------------------------------------------------
    # COCKPIT, WING MIRRORS, REV COUNTER & ROTATING STEERING WHEEL
    # ------------------------------------------------------------------
    def _render_cockpit_and_dashboard(self, surf: pygame.Surface, scale: int, sim: RaceSimulation) -> None:
        p = sim.player

        # 1. Outer Cockpit Side Fairings & Nosecone Cowling (BBC Blue / Red / Black)
        cowling_poly = [
            (0, 180 * scale),
            (58 * scale, 162 * scale),
            (102 * scale, 152 * scale),
            (154 * scale, 152 * scale),
            (198 * scale, 162 * scale),
            (256 * scale, 180 * scale),
            (256 * scale, 248 * scale),
            (0, 248 * scale),
        ]
        pygame.draw.polygon(surf, COL_BLUE, cowling_poly)
        pygame.draw.lines(surf, COL_WHITE, False, cowling_poly[:6], max(1, scale))

        # Inner Black Instrument Binnacle
        binnacle_poly = [
            (24 * scale, 248 * scale),
            (60 * scale, 168 * scale),
            (104 * scale, 156 * scale),
            (152 * scale, 156 * scale),
            (196 * scale, 168 * scale),
            (232 * scale, 248 * scale),
        ]
        pygame.draw.polygon(surf, COL_BLACK, binnacle_poly)
        pygame.draw.lines(surf, COL_RED, False, binnacle_poly, max(1, scale))

        # 2. Left & Right Rear-View Wing Mirrors (`DrawCarInMirror`)
        left_mirror_rect = pygame.Rect(8 * scale, 144 * scale, 48 * scale, 24 * scale)
        right_mirror_rect = pygame.Rect(200 * scale, 144 * scale, 48 * scale, 24 * scale)
        self._render_wing_mirror(surf, scale, left_mirror_rect, sim, is_left=True)
        self._render_wing_mirror(surf, scale, right_mirror_rect, sim, is_left=False)

        # 3. Central Rev Counter (0..90 = 0..9,000 RPM, positioned cleanly above steering wheel!)
        dial_cx = 128 * scale
        dial_cy = 185 * scale
        dial_r = 24 * scale
        pygame.draw.circle(surf, COL_BLACK, (dial_cx, dial_cy), dial_r)
        pygame.draw.circle(surf, COL_WHITE, (dial_cx, dial_cy), dial_r, max(1, scale))

        for rpm_k in range(10):
            frac = rpm_k / 9.0
            ang_deg = 225.0 - frac * 270.0
            ang_rad = math.radians(ang_deg)
            tx0 = dial_cx + int(math.cos(ang_rad) * (dial_r - 4 * scale))
            ty0 = dial_cy - int(math.sin(ang_rad) * (dial_r - 4 * scale))
            tx1 = dial_cx + int(math.cos(ang_rad) * (dial_r - 1 * scale))
            ty1 = dial_cy - int(math.sin(ang_rad) * (dial_r - 1 * scale))
            tick_col = COL_RED if rpm_k >= 8 else COL_YELLOW if rpm_k == 7 else COL_WHITE
            pygame.draw.line(surf, tick_col, (tx0, ty0), (tx1, ty1), max(1, scale))

        self.font.draw_text(
            surf, "REVS", 128, 169, COL_CYAN,
            center_x=True, hires=self.hires_mode, scale=scale
        )

        # Live Rev Counter Needle (`revsOnDial`)
        rpm_frac = max(0.0, min(1.0, p.rpm / 9000.0))
        needle_deg = 225.0 - rpm_frac * 270.0
        needle_rad = math.radians(needle_deg)
        nx = dial_cx + int(math.cos(needle_rad) * (dial_r - 5 * scale))
        ny = dial_cy - int(math.sin(needle_rad) * (dial_r - 5 * scale))
        needle_col = COL_RED if p.rpm >= 7600.0 else COL_WHITE
        pygame.draw.line(surf, needle_col, (dial_cx, dial_cy), (nx, ny), max(2, 2 * scale))
        pygame.draw.circle(surf, COL_YELLOW, (dial_cx, dial_cy), max(2, 2 * scale))

        # 4. Left Instrument Pod: Gear Indicator (`R`, `N`, `1`..`5`)
        gear_str = GEAR_NAMES.get(p.gear, "N")
        self._draw_box(surf, scale, 56, 174, 36, 26, COL_BLACK, COL_YELLOW)
        self.font.draw_text(surf, "GEAR", 74, 177, COL_CYAN, center_x=True, hires=self.hires_mode, scale=scale)
        self.font.draw_text(
            surf, gear_str, 74, 188, COL_YELLOW if p.gear > 0 else COL_RED,
            center_x=True, hires=self.hires_mode, scale=scale
        )

        # 5. Right Instrument Pod: Digital Speedometer (MPH)
        mph_int = int(round(abs(p.speed_mph)))
        self._draw_box(surf, scale, 164, 174, 36, 26, COL_BLACK, COL_CYAN)
        self.font.draw_text(surf, "MPH", 182, 177, COL_CYAN, center_x=True, hires=self.hires_mode, scale=scale)
        self.font.draw_text(
            surf, f"{mph_int:3d}", 182, 188, COL_WHITE,
            center_x=True, hires=self.hires_mode, scale=scale
        )

        # Status lamps on lower dashboard (SKID, GRASS, KERB, WINGS)
        if p.skidding:
            self.font.draw_text(surf, "SKID!", 68, 206, COL_RED, center_x=True, hires=self.hires_mode, scale=scale)
        elif p.on_grass_left or p.on_grass_right:
            self.font.draw_text(surf, "GRASS", 68, 206, COL_GREEN, center_x=True, hires=self.hires_mode, scale=scale)
        elif p.on_kerb:
            self.font.draw_text(surf, "KERB", 68, 206, COL_YELLOW, center_x=True, hires=self.hires_mode, scale=scale)

        wing_txt = f"W:{p.front_wing}/{p.rear_wing}"
        self.font.draw_text(surf, wing_txt, 186, 206, COL_YELLOW, center_x=True, hires=self.hires_mode, scale=scale)

        # 6. Rotating Formula 3 Steering Wheel (`steeringHi`, cleanly below Rev Counter!)
        wheel_cx = 128 * scale
        wheel_cy = 246 * scale
        wheel_r = 33 * scale
        pygame.draw.circle(surf, COL_BLACK, (wheel_cx, wheel_cy), wheel_r, max(4, 5 * scale))
        pygame.draw.circle(surf, COL_WHITE, (wheel_cx, wheel_cy), wheel_r, max(1, scale))

        steer_ang = math.radians(90.0 - p.steering_wheel * 72.0)
        mx = wheel_cx + int(math.cos(steer_ang) * (wheel_r - 3 * scale))
        my = wheel_cy - int(math.sin(steer_ang) * (wheel_r - 3 * scale))
        pygame.draw.line(surf, COL_WHITE, (wheel_cx, wheel_cy), (mx, my), max(2, 3 * scale))
        pygame.draw.circle(surf, COL_RED, (mx, my), max(3, 4 * scale))

        for side_deg in (-105.0, +105.0):
            s_ang = steer_ang + math.radians(side_deg)
            sx = wheel_cx + int(math.cos(s_ang) * (wheel_r - 3 * scale))
            sy = wheel_cy - int(math.sin(s_ang) * (wheel_r - 3 * scale))
            pygame.draw.line(surf, COL_WHITE, (wheel_cx, wheel_cy), (sx, sy), max(2, 2 * scale))

    def _render_wing_mirror(
        self,
        surf: pygame.Surface,
        scale: int,
        rect: pygame.Rect,
        sim: RaceSimulation,
        is_left: bool,
    ) -> None:
        p = sim.player
        lap_len = sim.track.total_length_m

        strut_x = rect.right - 6 * scale if is_left else rect.left + 6 * scale
        pygame.draw.line(
            surf, COL_WHITE,
            (strut_x, rect.bottom),
            (strut_x + (10 * scale if is_left else -10 * scale), rect.bottom + 14 * scale),
            max(2, 2 * scale),
        )

        surf.set_clip(rect)
        mid_y = rect.y + rect.height // 2
        pygame.draw.rect(surf, COL_CYAN, (rect.x, rect.y, rect.width, rect.height // 2))
        pygame.draw.rect(surf, COL_GREEN, (rect.x, mid_y, rect.width, rect.height - rect.height // 2))

        road_poly = [
            (rect.centerx - 8 * scale, mid_y),
            (rect.centerx + 8 * scale, mid_y),
            (rect.right - 2 * scale, rect.bottom),
            (rect.left + 2 * scale, rect.bottom),
        ]
        pygame.draw.polygon(surf, COL_BLACK, road_poly)

        closest_ai: Optional[AICar] = None
        closest_dist = 999.0
        for ai in sim.ai_cars:
            behind_m = (p.lap_distance_m - ai.lap_distance_m + lap_len * 0.5) % lap_len - lap_len * 0.5
            if -0.8 < behind_m < 65.0:
                lat_rel = ai.lateral_offset_m - p.lateral_offset_m
                if (is_left and lat_rel <= 3.2) or (not is_left and lat_rel >= -3.2):
                    if behind_m < closest_dist:
                        closest_dist = behind_m
                        closest_ai = ai

        if closest_ai is not None:
            lat_rel = closest_ai.lateral_offset_m - p.lateral_offset_m
            mx = rect.centerx + int((lat_rel / 6.0) * (rect.width * 0.42))
            eff_dist = max(2.5, closest_dist)
            cw = max(3 * scale, int((18.0 / eff_dist) * rect.width * 0.45))
            ch = max(2 * scale, cw // 2)
            my = mid_y + int((1.0 - min(1.0, max(0.0, closest_dist) / 65.0)) * (rect.height * 0.35))
            bcol = COL_RED if closest_ai.body_color == "RED" else (COL_YELLOW if closest_ai.body_color == "YELLOW" else COL_WHITE)
            pygame.draw.rect(surf, bcol, (mx - cw // 2, my - ch // 2, cw, ch))
            pygame.draw.rect(surf, COL_BLACK, (mx - cw // 2 - scale, my - ch // 2, scale, ch))
            pygame.draw.rect(surf, COL_BLACK, (mx + cw // 2, my - ch // 2, scale, ch))

        surf.set_clip(None)
        pygame.draw.rect(surf, COL_YELLOW, rect, max(2, 2 * scale))

    def _render_minimap_overlay(self, surf: pygame.Surface, scale: int, sim: RaceSimulation) -> None:
        track = sim.track
        box_x, box_y, box_w, box_h = 198, 22, 54, 68
        pygame.draw.rect(surf, COL_BLACK, (box_x * scale, box_y * scale, box_w * scale, box_h * scale))
        pygame.draw.rect(surf, COL_WHITE, (box_x * scale, box_y * scale, box_w * scale, box_h * scale), max(1, scale))

        # Rotate by +32 deg to Geographic North-Up (Copse at top apex, Club at bottom)
        rot_ang = math.radians(32.0)
        ca, sa = math.cos(rot_ang), math.sin(rot_ang)

        def rot_xz(wx: float, wz: float) -> Tuple[float, float]:
            return wx * ca + wz * sa, -wx * sa + wz * ca

        r_pts = [rot_xz(s.x, s.z) for s in track.segments[::4]]
        xs = [p[0] for p in r_pts]
        zs = [p[1] for p in r_pts]
        min_x, max_x = min(xs), max(xs)
        min_z, max_z = min(zs), max(zs)
        span_x = max(1.0, max_x - min_x)
        span_z = max(1.0, max_z - min_z)

        # Uniform 1:1 isotropic scale (never squashed vertically or horizontally)
        pad = 4.0
        avail_w = box_w - 2.0 * pad
        avail_h = box_h - 2.0 * pad
        iso_scale = min(avail_w / span_x, avail_h / span_z)
        off_x = box_x + (box_w - span_x * iso_scale) * 0.5
        off_y = box_y + (box_h - span_z * iso_scale) * 0.5

        def to_map(wx: float, wz: float) -> Tuple[int, int]:
            rx, rz = rot_xz(wx, wz)
            px = int(round((off_x + (rx - min_x) * iso_scale) * scale))
            py = int(round((off_y + (max_z - rz) * iso_scale) * scale))
            return px, py

        pts = [to_map(s.x, s.z) for s in track.segments[::4]]
        if len(pts) > 2:
            pygame.draw.lines(surf, COL_WHITE, True, pts, max(1, scale))

        for ai in sim.ai_cars:
            ax, ay = to_map(ai.world_x, ai.world_z)
            pygame.draw.circle(surf, COL_CYAN, (ax, ay), max(1, scale))

        px, py = to_map(sim.player.world_x, sim.player.world_z)
        pygame.draw.circle(surf, COL_YELLOW, (px, py), max(2, 2 * scale))

    def _render_start_lights(self, surf: pygame.Surface, scale: int, stage: int) -> None:
        self._draw_box(surf, scale, 88, 24, 80, 24, COL_BLACK, COL_WHITE)
        cols = [
            COL_RED if stage >= 1 else COL_DARK_GRAY,
            COL_YELLOW if stage >= 2 else COL_DARK_GRAY,
            COL_GREEN if stage >= 3 else COL_DARK_GRAY,
        ]
        for i, c in enumerate(cols):
            lx = (104 + i * 24) * scale
            ly = 36 * scale
            pygame.draw.circle(surf, c, (lx, ly), 6 * scale)
            pygame.draw.circle(surf, COL_WHITE, (lx, ly), 6 * scale, max(1, scale))

    # ------------------------------------------------------------------
    # MODE 7 TELETEXT MENUS: MAIN MENU, WING SETUP, STANDINGS & 6502 LAB
    # ------------------------------------------------------------------
    def render_main_menu(
        self,
        sim: RaceSimulation,
        cursor: int,
        editing_name: bool,
        controller_name: str,
    ) -> None:
        scale = self.HI_SCALE if self.hires_mode else 1
        surf = self.hi_fb if self.hires_mode else self.fb
        surf.fill(COL_BLACK)
        p = sim.player

        pygame.draw.rect(surf, COL_YELLOW, (2 * scale, 2 * scale, 252 * scale, 244 * scale), max(1, scale))

        self._draw_box(surf, scale, 8, 7, 240, 28, COL_BLUE, COL_WHITE)
        self.font.draw_text(
            surf, "ACORNSOFT  R E V S  (1985)", 128, 11, COL_YELLOW,
            center_x=True, hires=self.hires_mode, scale=scale
        )
        self.font.draw_text(
            surf, "GEOFFREY J. CRAMMOND (SILVERSTONE)", 128, 23, COL_WHITE,
            center_x=True, hires=self.hires_mode, scale=scale
        )

        items = [
            ("1. PRACTICE AT SILVERSTONE", "FREE LAPS & SETUP TESTING"),
            ("2. QUALIFYING SESSION",      "SET GRID TIME VS 19 AI CARS"),
            ("3. START SILVERSTONE GP",    f"{sim.race_laps} LAPS STANDING START RACE"),
            ("4. AERODYNAMIC WING SETUP",  f"FRONT: {p.front_wing:2d}/40   REAR: {p.rear_wing:2d}/40"),
            ("5. RACE LENGTH (LAPS)",      f"{sim.race_laps} LAPS (< / > TO ADJUST)"),
            ("6. ASSISTED STEERING",       "ON (RECOMMENDED)" if p.assisted_steering else "OFF (UNASSISTED)"),
            ("7. DRIVER NAME",             f"{p.driver_name.strip()}{'_' if editing_name else ''}"),
            ("8. QUALIFYING GRID / TIMES", "VIEW ALL 20 FORMULA 3 DRIVERS"),
            ("9. 6502 & TRACK TELEMETRY",  "MOXON DISASSEMBLY & 8-BIT LAB"),
        ]

        y = 43
        for idx, (title, sub) in enumerate(items):
            selected = (idx == cursor)
            if selected:
                pygame.draw.rect(surf, COL_RED, (8 * scale, (y - 2) * scale, 240 * scale, 19 * scale))
            self.font.draw_text(
                surf, title, 12, y, COL_YELLOW if selected else COL_WHITE,
                hires=self.hires_mode, scale=scale
            )
            self.font.draw_text(
                surf, f"   {sub}", 12, y + 8, COL_WHITE if selected else COL_CYAN,
                hires=self.hires_mode, scale=scale
            )
            y += 20

        if controller_name:
            up = controller_name.strip().upper()
            if "DUALSENSE" in up:
                label = "DUALSENSE WIRELESS"
            elif "XBOX" in up:
                label = "XBOX WIRELESS"
            else:
                cleaned = up.replace("CONTROLLER", "").strip()
                label = cleaned[:25]
            ctrl_str = f"PAD: {label}"
        else:
            ctrl_str = "CONNECT XBOX OR PS5 BT CONTROLLER"
        self.font.draw_text(surf, ctrl_str, 128, 227, COL_GREEN, center_x=True, hires=self.hires_mode, scale=scale)
        self.font.draw_text(
            surf, "UP/DN + ENTER OR A/CROSS TO SELECT", 128, 236, COL_YELLOW,
            center_x=True, hires=self.hires_mode, scale=scale
        )

    def render_wing_setup(self, sim: RaceSimulation, cursor: int) -> None:
        scale = self.HI_SCALE if self.hires_mode else 1
        surf = self.hi_fb if self.hires_mode else self.fb
        surf.fill(COL_BLACK)
        p = sim.player
        fw_u8, rw_u8 = p.scale_wing_settings_6502()

        pygame.draw.rect(surf, COL_CYAN, (2 * scale, 2 * scale, 252 * scale, 244 * scale), max(1, scale))
        self.font.draw_text(
            surf, "SILVERSTONE PIT GARAGE - WING SETUP", 128, 10, COL_YELLOW,
            center_x=True, hires=self.hires_mode, scale=scale
        )
        self.font.draw_text(
            surf, "0 (LOW DRAG) TO 40 (MAX DOWNFORCE)", 128, 22, COL_WHITE,
            center_x=True, hires=self.hires_mode, scale=scale
        )

        sel_f = (cursor == 0)
        self._draw_box(surf, scale, 10, 38, 236, 36, COL_BLUE if sel_f else COL_BLACK, COL_YELLOW if sel_f else COL_WHITE)
        self.font.draw_text(
            surf, f"FRONT WING: {p.front_wing:2d}/40  (6502 BYTE: &{fw_u8:02X})",
            16, 43, COL_YELLOW if sel_f else COL_WHITE, hires=self.hires_mode, scale=scale
        )
        bar_w = int((p.front_wing / 40.0) * 216)
        pygame.draw.rect(surf, COL_DARK_GRAY, (16 * scale, 56 * scale, 216 * scale, 10 * scale))
        pygame.draw.rect(surf, COL_RED, (16 * scale, 56 * scale, bar_w * scale, 10 * scale))

        sel_r = (cursor == 1)
        self._draw_box(surf, scale, 10, 82, 236, 36, COL_BLUE if sel_r else COL_BLACK, COL_YELLOW if sel_r else COL_WHITE)
        self.font.draw_text(
            surf, f"REAR WING : {p.rear_wing:2d}/40  (6502 BYTE: &{rw_u8:02X})",
            16, 87, COL_YELLOW if sel_r else COL_WHITE, hires=self.hires_mode, scale=scale
        )
        bar_r = int((p.rear_wing / 40.0) * 216)
        pygame.draw.rect(surf, COL_DARK_GRAY, (16 * scale, 100 * scale, 216 * scale, 10 * scale))
        pygame.draw.rect(surf, COL_GREEN, (16 * scale, 100 * scale, bar_r * scale, 10 * scale))

        sel_p = (cursor == 2)
        self._draw_box(surf, scale, 10, 126, 236, 24, COL_BLUE if sel_p else COL_BLACK, COL_YELLOW if sel_p else COL_WHITE)
        self.font.draw_text(
            surf, "PRESETS: [12/14] [20/20] [34/36]",
            128, 134, COL_YELLOW if sel_p else COL_CYAN, center_x=True, hires=self.hires_mode, scale=scale
        )

        top_mph_est = 151.0 - ((p.front_wing + p.rear_wing) / 80.0) * 11.0
        diff = p.front_wing - p.rear_wing
        if abs(diff) <= 4:
            bal_str = "NEUTRAL CORNERING BALANCE"
        elif diff > 4:
            bal_str = "OVERSTEER (SHARP TURN-IN)"
        else:
            bal_str = "UNDERSTEER (STABLE REAR)"

        self.font.draw_text(surf, f"HANGAR STRAIGHT TOP: {top_mph_est:5.1f} MPH", 14, 162, COL_WHITE, hires=self.hires_mode, scale=scale)
        self.font.draw_text(surf, f"BALANCE: {bal_str}", 14, 174, COL_GREEN, hires=self.hires_mode, scale=scale)
        self.font.draw_text(surf, "TIP: SILVERSTONE SUITS 16/18 OR 20/20", 14, 190, COL_CYAN, hires=self.hires_mode, scale=scale)
        self.font.draw_text(surf, "FOR HANGAR STRAIGHT + COPSE/STOWE.", 14, 200, COL_CYAN, hires=self.hires_mode, scale=scale)

        self.font.draw_text(
            surf, "LEFT/RIGHT ADJUST - ENTER/ESC BACK",
            128, 232, COL_YELLOW, center_x=True, hires=self.hires_mode, scale=scale
        )

    def render_standings(self, sim: RaceSimulation) -> None:
        scale = self.HI_SCALE if self.hires_mode else 1
        surf = self.hi_fb if self.hires_mode else self.fb
        surf.fill(COL_BLACK)

        is_race = sim.session_mode in ("RACE", "GRID_COUNTDOWN", "FINISHED")
        title = "SILVERSTONE GP - RACE STANDINGS" if is_race else "SILVERSTONE GP - QUALIFYING GRID"
        order = sim.get_race_order() if is_race else sim.get_qualifying_order()

        self.font.draw_text(surf, title, 128, 6, COL_YELLOW, center_x=True, hires=self.hires_mode, scale=scale)
        self.font.draw_text(
            surf, "POS NO  DRIVER NAME    BEST LAP   STATUS",
            8, 18, COL_CYAN, hires=self.hires_mode, scale=scale
        )

        y = 29
        for pos, (is_player, obj) in enumerate(order, start=1):
            if is_player:
                p: PlayerCar = obj
                name = p.driver_name[:12].ljust(12)
                num = p.car_number
                best = p.best_lap_time if p.best_lap_time < 500 else p.qualifying_best
                status = f"LAP {p.laps_completed}" if is_race else "PLAYER"
                col = COL_YELLOW
            else:
                ai: AICar = obj
                name = ai.name[:12].ljust(12)
                num = ai.car_number
                best = ai.best_lap_time if ai.best_lap_time < 500 else ai.qualifying_best
                status = f"LAP {ai.laps_completed}" if is_race else f"{int(ai.speed_mph):3d}MPH"
                col = COL_WHITE if (pos % 2 == 1) else COL_GREEN

            line = f"{pos:2d}. #{num:02d} {name}  {format_lap_time(best)}  {status}"
            self.font.draw_text(surf, line, 8, y, col, hires=self.hires_mode, scale=scale)
            y += 10

        self.font.draw_text(
            surf, "PRESS ENTER / ESC / B TO RETURN",
            128, 236, COL_RED, center_x=True, hires=self.hires_mode, scale=scale
        )

    def render_lab_screen(self, sim: RaceSimulation, lab_section_idx: int, adc_a: int, adc_b: int) -> None:
        scale = self.HI_SCALE if self.hires_mode else 1
        surf = self.hi_fb if self.hires_mode else self.fb
        surf.fill(COL_BLACK)
        p = sim.player
        track = sim.track

        pygame.draw.rect(surf, COL_MAGENTA, (2 * scale, 2 * scale, 252 * scale, 244 * scale), max(1, scale))
        self.font.draw_text(
            surf, "MARK MOXON DISASSEMBLY & 6502 LAB", 128, 8, COL_YELLOW,
            center_x=True, hires=self.hires_mode, scale=scale
        )

        res_u8, carry, overflow = adc8(adc_a, adc_b, 0)
        sub_u8, sub_c, _ = sbc8(adc_a, adc_b, 1)
        prod_s16 = multiply_8x8_signed(adc_a, adc_b)

        self._draw_box(surf, scale, 8, 20, 240, 54, COL_BLACK, COL_CYAN)
        self.font.draw_text(
            surf, "1. 6502 8-BIT WRAP (ARROWS ADJUST):",
            12, 24, COL_CYAN, hires=self.hires_mode, scale=scale
        )
        self.font.draw_text(
            surf, f"A={adc_a:3d} (&{adc_a:02X}, s8={s8(adc_a):+4d}) B={adc_b:3d} (&{adc_b:02X}, s8={s8(adc_b):+4d})",
            12, 35, COL_WHITE, hires=self.hires_mode, scale=scale
        )
        self.font.draw_text(
            surf, f"ADC: {adc_a}+{adc_b} = {res_u8:3d} (&{res_u8:02X}) CARRY={carry} V={overflow}",
            12, 46, COL_YELLOW, hires=self.hires_mode, scale=scale
        )
        self.font.draw_text(
            surf, f"SBC: {adc_a}-{adc_b} = {sub_u8:3d} C={sub_c} | Mul8x8S={prod_s16:+6d}",
            12, 57, COL_GREEN, hires=self.hires_mode, scale=scale
        )

        self._draw_box(surf, scale, 8, 78, 240, 56, COL_BLACK, COL_YELLOW)
        self.font.draw_text(
            surf, "2. LIVE REVS 6502 MEMORY REGISTERS:",
            12, 82, COL_YELLOW, hires=self.hires_mode, scale=scale
        )
        self.font.draw_text(
            surf, f"revsOnDial : &{p.reg_revs_u8:02X} ({p.reg_revs_u8:3d}) -> {int(p.rpm):4d} RPM",
            12, 93, COL_WHITE, hires=self.hires_mode, scale=scale
        )
        self.font.draw_text(
            surf, f"playerSpeed: Hi=&{p.reg_speed_hi:02X} Lo=&{p.reg_speed_lo:02X} ({p.speed_mph:5.1f}MPH)",
            12, 103, COL_WHITE, hires=self.hires_mode, scale=scale
        )
        self.font.draw_text(
            surf, f"steeringHi : &{u8(p.reg_steer_s8):02X} (s8={p.reg_steer_s8:+4d}) spin={p.reg_spin_s8:+3d}",
            12, 113, COL_CYAN, hires=self.hires_mode, scale=scale
        )
        self.font.draw_text(
            surf, f"heading16  : &{p.reg_yaw_u16:04X} wings=&{p.reg_wing_front_u8:02X}/&{p.reg_wing_rear_u8:02X}",
            12, 123, COL_GREEN, hires=self.hires_mode, scale=scale
        )

        sec = track.sections[lab_section_idx % len(track.sections)]
        seg0 = track.segments[track.section_start_segment[sec.index]]
        self._draw_box(surf, scale, 8, 138, 240, 88, COL_BLACK, COL_GREEN)
        self.font.draw_text(
            surf, f"3. SILVERSTONE SEC [{sec.index:02d}/23] ('[' / ']'):",
            12, 142, COL_GREEN, hires=self.hires_mode, scale=scale
        )
        self.font.draw_text(
            surf, f"NAME: {sec.name.upper()}",
            12, 153, COL_YELLOW, hires=self.hires_mode, scale=scale
        )
        self.font.draw_text(
            surf, f"SEGS: {sec.num_segments:2d}  AI TARGET: {sec.optimum_speed_mph:5.1f} MPH",
            12, 164, COL_WHITE, hires=self.hires_mode, scale=scale
        )
        self.font.draw_text(
            surf, f"xTrackSecI: Hi=&{seg0.x_hi:02X} Lo=&{seg0.x_lo:02X} ({seg0.x:+6.1f}m)",
            12, 175, COL_CYAN, hires=self.hires_mode, scale=scale
        )
        self.font.draw_text(
            surf, f"yTrackSecI: Hi=&{seg0.y_hi:02X} Lo=&{seg0.y_lo:02X} ({seg0.y:+6.1f}m)",
            12, 185, COL_CYAN, hires=self.hires_mode, scale=scale
        )
        self.font.draw_text(
            surf, f"zTrackSecI: Hi=&{seg0.z_hi:02X} Lo=&{seg0.z_lo:02X} ({seg0.z:+6.1f}m)",
            12, 195, COL_CYAN, hires=self.hires_mode, scale=scale
        )
        kerb_info = f"L={'KERB' if sec.kerb_left else 'VERGE'} R={'KERB' if sec.kerb_right else 'VERGE'}"
        self.font.draw_text(
            surf, f"VERGES: {kerb_info}  SIGN: {sec.sign_type}",
            12, 206, COL_WHITE, hires=self.hires_mode, scale=scale
        )

        self.font.draw_text(
            surf, "P: PHOSPHOR | F11: 15/60 FPS | ESC: BACK",
            128, 234, COL_YELLOW, center_x=True, hires=self.hires_mode, scale=scale
        )

    def _draw_box(
        self,
        surf: pygame.Surface,
        scale: int,
        x: int,
        y: int,
        w: int,
        h: int,
        bg_col: Tuple[int, int, int],
        border_col: Tuple[int, int, int],
    ) -> None:
        r = pygame.Rect(x * scale, y * scale, w * scale, h * scale)
        pygame.draw.rect(surf, bg_col, r)
        pygame.draw.rect(surf, border_col, r, max(1, scale))

    # ------------------------------------------------------------------
    # WINDOW COMPOSITING & CRT SCANLINES / PHOSPHOR MODES
    # ------------------------------------------------------------------
    def present_to_window(
        self,
        window: pygame.Surface,
        strip_surf: Optional[pygame.Surface] = None,
    ) -> Tuple[int, int, int, int]:
        src = self.hi_fb if self.hires_mode else pygame.transform.scale(self.fb, (self.HI_W, self.HI_H))

        if self.scanlines_enabled and not self.hires_mode:
            for y in range(0, self.HI_H, 4):
                pygame.draw.line(src, (0, 0, 0), (0, y + 3), (self.HI_W, y + 3), 1)

        if self.phosphor_mode == "GREEN":
            src.fill((45, 255, 70), special_flags=pygame.BLEND_RGB_MULT)
        elif self.phosphor_mode == "AMBER":
            src.fill((255, 185, 45), special_flags=pygame.BLEND_RGB_MULT)

        win_w, win_h = window.get_size()
        total_src_h = self.HI_H + (strip_surf.get_height() if strip_surf is not None else 0)
        self.composite_fb.fill((0, 0, 0))
        self.composite_fb.blit(src, (0, 0))
        if strip_surf is not None:
            self.composite_fb.blit(strip_surf, (0, self.HI_H))

        scale_factor = min(win_w / self.HI_W, win_h / total_src_h)
        dst_w = max(1, int(round(self.HI_W * scale_factor)))
        dst_h = max(1, int(round(total_src_h * scale_factor)))
        dst_x = (win_w - dst_w) // 2
        dst_y = (win_h - dst_h) // 2

        window.fill((10, 11, 14))
        scaled = pygame.transform.smoothscale(self.composite_fb, (dst_w, dst_h)) if self.hires_mode else pygame.transform.scale(self.composite_fb, (dst_w, dst_h))
        window.blit(scaled, (dst_x, dst_y))
        pygame.display.flip()
        return dst_x, dst_y, dst_w, dst_h
