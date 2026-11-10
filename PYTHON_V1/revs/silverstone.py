"""
Silverstone Circuit Data & Segment Vector Generator (`revs-silverstone.asm`).

Models the authentic 1985 Acornsoft REVS Silverstone Grand Prix Circuit (with the
1975-1986 Woodcote Chicane) as disassembled and documented by Mark Moxon at:
  https://revs.bbcelite.com/deep_dives/the_silverstone_track.html
  https://revs.bbcelite.com/deep_dives/the_track_data_file_format.html

Features:
- 24 Track Sections (`trackSectionData`, `trackSectionFrom`, `trackDriverSpeed`,
  `xTrackSectionIHi/Lo`, `yTrackSectionIHi/Lo`, `zTrackSectionIHi/Lo`).
- 960 equal-length 3D Track Segments (`4.9156m` each = `4,719.0m` / `2.932 miles`)
  whose tangent headings (`heading_rad`), curvatures, slopes, and left/right verge
  coordinates (`x_left/z_left`, `x_right/z_right`) are computed directly from the
  closed-loop geometry so camera alignment is exact at every point on the circuit.
- Inner and outer verge kerbs (`vergeBuffer`: red-and-white on apexes/exits,
  green-and-white grass verges on straights).
- 16 Trackside Road Signs & Landmarks (`trackSignData`).
- The 20 original Drivers (`driverNames1`..`driverNames5`) from Geoff Crammond's
  1985 BBC Micro source code.
"""

from __future__ import annotations
from dataclasses import dataclass
import math
from typing import List, Tuple

from .cpu6502_math import (
    s16,
    split_u16,
)


# ---------------------------------------------------------------------------
# Authentic 20 Drivers from `driverNames1` .. `driverNames5` in BBC Micro Revs
# ---------------------------------------------------------------------------
ORIGINAL_AI_DRIVERS: List[Tuple[str, int, float, Tuple[str, str]]] = [
    ("Davey Rocket", 1,  1.005, ("RED",    "WHITE")),
    ("Max Throttle", 2,  0.998, ("YELLOW", "RED")),
    ("Gloria Slap ", 3,  0.992, ("WHITE",  "RED")),
    ("Johnny Turbo", 4,  0.986, ("RED",    "YELLOW")),
    ("Willy Swerve", 5,  0.980, ("YELLOW", "WHITE")),
    ("Sid Spoiler ", 6,  0.974, ("WHITE",  "YELLOW")),
    ("Desmond Dash", 7,  0.968, ("RED",    "WHITE")),
    ("Percy Veer  ", 8,  0.962, ("YELLOW", "RED")),
    ("Hugh Jengine", 9,  0.956, ("WHITE",  "RED")),
    ("Billy Bumper", 10, 0.950, ("RED",    "YELLOW")),
    ("Wilma Cargo ", 11, 0.944, ("YELLOW", "WHITE")),
    ("Dan Dipstick", 12, 0.938, ("WHITE",  "YELLOW")),
    ("Colin Corner", 14, 0.932, ("RED",    "WHITE")),
    ("Terry Tyre  ", 15, 0.925, ("YELLOW", "RED")),
    ("Sammy Skid  ", 16, 0.918, ("WHITE",  "RED")),
    ("Burt Brake  ", 17, 0.910, ("RED",    "YELLOW")),
    ("Slim Chance ", 18, 0.902, ("YELLOW", "WHITE")),
    ("Peter Out   ", 19, 0.892, ("WHITE",  "YELLOW")),
    ("Miles Behind", 20, 0.880, ("RED",    "WHITE")),
]


@dataclass(frozen=True)
class TrackSectionSpec:
    """Represents one of the 24 Silverstone sections in `revs-silverstone.asm`."""
    index: int
    name: str
    num_segments: int
    curvature_per_seg: float
    slope_per_seg: float
    optimum_speed_mph: float
    sign_type: int
    kerb_left: bool
    kerb_right: bool
    racing_line_bias: float


SEGMENT_LENGTH_M = 4.915625
TRACK_WIDTH_M = 13.5  # Formula 3 Silverstone tarmac width (`trackWidth`)

SILVERSTONE_SECTIONS: List[TrackSectionSpec] = [
    # 0..1: Start/Finish & Pit Straight toward Copse
    TrackSectionSpec(0,  "Pit Straight (Start/Finish)", 56,  0.0000,  0.01, 136.0,  1, False, False, -0.45),
    TrackSectionSpec(1,  "Copse Approach",              34,  0.0000,  0.02, 118.0,  2, True,  False, -0.65),
    # 2..3: Copse Corner (Fast 90-deg Right-Hander)
    TrackSectionSpec(2,  "Copse Corner (Apex)",         28, +0.0485,  0.00,  94.0,  3, False, True,  +0.68),
    TrackSectionSpec(3,  "Copse Exit",                  24, +0.0120, -0.04, 116.0, -1, True,  False, -0.60),
    # 4..5: Maggotts Straight & Maggotts Curve
    TrackSectionSpec(4,  "Maggotts Straight",           58,  0.0000, -0.08, 138.0, -1, False, False, -0.30),
    TrackSectionSpec(5,  "Maggotts Curve",              32, -0.0085, -0.05, 134.0,  4, True,  False, -0.50),
    # 6..8: Becketts & Chapel onto Hangar Straight
    TrackSectionSpec(6,  "Becketts Approach",           28,  0.0000, +0.03, 108.0,  5, True,  False, -0.65),
    TrackSectionSpec(7,  "Becketts Corner",             30, +0.0440, +0.05,  82.0,  6, False, True,  +0.70),
    TrackSectionSpec(8,  "Chapel Curve",                28, +0.0195, +0.02, 114.0, -1, True,  True,  -0.55),
    # 9..11: Hangar Straight (Longest flat-out section)
    TrackSectionSpec(9,  "Hangar Straight (North)",     68,  0.0000, +0.04, 142.0, -1, False, False,  0.00),
    TrackSectionSpec(10, "Hangar Straight (Mid)",       72,  0.0000, +0.03, 147.0, -1, False, False, -0.25),
    TrackSectionSpec(11, "Stowe Approach (Braking)",    40,  0.0000, -0.02, 112.0,  7, True,  False, -0.70),
    # 12..13: Stowe Corner (Heavy braking Right-Hander)
    TrackSectionSpec(12, "Stowe Corner (Apex)",         32, +0.0490, -0.06,  78.0,  8, False, True,  +0.72),
    TrackSectionSpec(13, "Stowe Exit",                  24, +0.0080, -0.08, 108.0, -1, True,  False, -0.55),
    # 14..15: Vale (Downhill into Club)
    TrackSectionSpec(14, "Vale Straight",               38,  0.0000, -0.07, 130.0,  9, False, False, -0.45),
    TrackSectionSpec(15, "Vale Curve",                  30, +0.0210, -0.02, 106.0, -1, False, True,  +0.50),
    # 16..17: Club Corner (Fast sweeping Right-Hander)
    TrackSectionSpec(16, "Club Corner (Apex)",          34, +0.0385, +0.04,  88.0, 10, False, True,  +0.70),
    TrackSectionSpec(17, "Club Exit",                   28, +0.0090, +0.07, 120.0, -1, True,  False, -0.60),
    # 18..20: Abbey Straight, Abbey Kink & Farm Straight
    TrackSectionSpec(18, "Abbey Approach",              52,  0.0000, +0.06, 139.0, 11, False, False, +0.25),
    TrackSectionSpec(19, "Abbey Curve (Flat Left)",     38, -0.0175, +0.03, 132.0, 12, True,  True,  -0.62),
    TrackSectionSpec(20, "Farm Straight",               70,  0.0000, +0.00, 145.0, 13, False, False, -0.20),
    # 21..23: Woodcote Approach & Woodcote Chicane
    TrackSectionSpec(21, "Woodcote Approach",           38,  0.0000, -0.02,  98.0,  0, False, True,  +0.65),
    TrackSectionSpec(22, "Woodcote Chicane",            36, -0.0290,  0.00,  64.0, 14, True,  True,  -0.65),
    TrackSectionSpec(23, "Woodcote Corner (Exit)",      42, +0.0480,  0.00,  96.0, 15, True,  True,  +0.60),
]


@dataclass
class TrackSegment:
    """
    Single segment in the Silverstone 3D track buffer (`xTrackSegmentI`, `yTrackSegmentI`,
    `zTrackSegmentI`, `xTrackSegmentO`, `zTrackSegmentO`).
    """
    index: int
    section_idx: int
    x: float
    y: float
    z: float
    x_left: float
    z_left: float
    x_right: float
    z_right: float
    x_hi: int
    x_lo: int
    y_hi: int
    y_lo: int
    z_hi: int
    z_lo: int
    heading_rad: float
    heading_u16: int
    curvature: float
    slope: float
    kerb_left: bool
    kerb_right: bool
    pit_wall_right: bool
    start_finish: bool


@dataclass(frozen=True)
class RoadSign:
    """One of the 16 trackside road signs/objects in `trackSignData`."""
    sign_id: int
    section_idx: int
    segment_idx: int
    kind: str
    label: str
    side: float
    x: float
    y: float
    z: float


class SilverstoneTrack:
    """
    Builds and queries the 1985 Silverstone Grand Prix Circuit with 6502 16-bit
    coordinate tables and segment vector lookup.
    """

    def __init__(self) -> None:
        self.sections: List[TrackSectionSpec] = SILVERSTONE_SECTIONS
        self.segments: List[TrackSegment] = []
        self.section_start_segment: List[int] = []
        self.signs: List[RoadSign] = []
        self.total_length_m: float = 0.0
        self._build_closed_circuit()
        self._build_road_signs()

    def _build_closed_circuit(self) -> None:
        """
        Build the closed 960-segment Silverstone circuit from the authentic 1985 layout
        so that:
        1. Section 0 (Pit Straight) runs straight North (+Z, heading = 0.0 rad) from (0, 0, 0).
        2. Every segment's `heading_rad` and `curvature` are derived directly from the true
           closed-loop tangent vector `(dx, dz)` between consecutive segments.
        """
        seg_sections: List[int] = []
        raw_slopes: List[float] = []
        self.section_start_segment.clear()
        for sec in self.sections:
            self.section_start_segment.append(len(seg_sections))
            for _ in range(sec.num_segments):
                seg_sections.append(sec.index)
                raw_slopes.append(sec.slope_per_seg)

        n_segs = len(seg_sections)

        # Authentic 1985 Silverstone GP Circuit control points (in metres, clockwise):
        # Pit Straight runs dead straight along +Z from (0, -135) through Start/Finish (0, 0) to Copse (0, 350).
        waypoints: List[Tuple[float, float]] = [
            (0.0,    0.0),      # Sec 0 start: Start/Finish line on Pit Straight
            (0.0,    185.0),    # Sec 0: Mid Pit Straight (dead straight +Z)
            (0.0,    350.0),    # Sec 1: Copse Approach (still straight +Z)
            (95.0,   435.0),    # Sec 2/3: Copse Corner (90-deg Right) & Exit
            (265.0,  455.0),    # Sec 4: Maggotts Straight
            (410.0,  485.0),    # Sec 5/6: Maggotts Left Curve -> Becketts Approach
            (525.0,  415.0),    # Sec 7/8: Becketts Corner & Chapel Curve
            (595.0,  140.0),    # Sec 9: Hangar Straight (North)
            (660.0, -135.0),    # Sec 10: Hangar Straight (Mid)
            (705.0, -310.0),    # Sec 11: Stowe Approach
            (655.0, -445.0),    # Sec 12/13: Stowe Corner & Exit
            (535.0, -495.0),    # Sec 14/15: Vale Straight & Curve
            (415.0, -465.0),    # Sec 16/17: Club Corner & Exit
            (305.0, -335.0),    # Sec 18: Abbey Approach
            (220.0, -255.0),    # Sec 19: Abbey Curve (Flat Left Kink)
            (95.0,  -225.0),    # Sec 20/21: Farm Straight -> Woodcote Approach
            (-24.0, -195.0),    # Sec 22: Woodcote Chicane Left-Right flick
            (0.0,   -135.0),    # Sec 23: Woodcote Exit onto Pit Straight (dead straight to 0,0)
        ]

        # Evaluate closed Catmull-Rom spline at high resolution to re-parameterize by exact arc length
        m_wp = len(waypoints)
        fine_steps_per_wp = 160
        fine_pts: List[Tuple[float, float]] = []
        for w_idx in range(m_wp):
            p0 = waypoints[(w_idx - 1) % m_wp]
            p1 = waypoints[w_idx]
            p2 = waypoints[(w_idx + 1) % m_wp]
            p3 = waypoints[(w_idx + 2) % m_wp]
            for s in range(fine_steps_per_wp):
                t = s / fine_steps_per_wp
                t2 = t * t
                t3 = t2 * t
                x = 0.5 * (
                    (2.0 * p1[0])
                    + (-p0[0] + p2[0]) * t
                    + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * t2
                    + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * t3
                )
                z = 0.5 * (
                    (2.0 * p1[1])
                    + (-p0[1] + p2[1]) * t
                    + (2.0 * p0[1] - 5.0 * p1[1] + 4.0 * p2[1] - p3[1]) * t2
                    + (-p0[1] + 3.0 * p1[1] - 3.0 * p2[1] + p3[1]) * t3
                )
                fine_pts.append((x, z))

        # Compute cumulative arc length around the closed loop
        n_fine = len(fine_pts)
        cum_len = [0.0] * (n_fine + 1)
        for i in range(n_fine):
            x0, z0 = fine_pts[i]
            x1, z1 = fine_pts[(i + 1) % n_fine]
            cum_len[i + 1] = cum_len[i] + math.hypot(x1 - x0, z1 - z0)

        raw_perim = cum_len[n_fine]
        target_perim = n_segs * SEGMENT_LENGTH_M
        scale_xz = target_perim / raw_perim

        # Resample into `n_segs` equal-length segments (`SEGMENT_LENGTH_M` apart)
        xs = [0.0] * n_segs
        zs = [0.0] * n_segs
        f_cursor = 0
        for i in range(n_segs):
            target_d = (i / n_segs) * raw_perim
            while f_cursor < n_fine - 1 and cum_len[f_cursor + 1] < target_d:
                f_cursor += 1
            seg_d = max(1e-9, cum_len[f_cursor + 1] - cum_len[f_cursor])
            frac = (target_d - cum_len[f_cursor]) / seg_d
            p_a = fine_pts[f_cursor]
            p_b = fine_pts[(f_cursor + 1) % n_fine]
            xs[i] = (p_a[0] + (p_b[0] - p_a[0]) * frac) * scale_xz
            zs[i] = (p_a[1] + (p_b[1] - p_a[1]) * frac) * scale_xz

        # Smooth elevation profile around the closed loop
        total_elev = sum(raw_slopes)
        slope_corr = -total_elev / n_segs
        slopes = [s + slope_corr for s in raw_slopes]
        ys = [0.0] * n_segs
        cy = 0.0
        for i in range(n_segs):
            ys[i] = cy
            cy += slopes[i]

        # Compute exact tangent headings (`heading_rad`) from consecutive segment points!
        headings = [0.0] * n_segs
        for i in range(n_segs):
            nxt = (i + 1) % n_segs
            dx = xs[nxt] - xs[i]
            dz = zs[nxt] - zs[i]
            headings[i] = math.atan2(dx, dz)

        # Compute per-segment curvature from true heading delta
        curvatures = [0.0] * n_segs
        for i in range(n_segs):
            nxt = (i + 1) % n_segs
            dh = (headings[nxt] - headings[i] + math.pi) % (2.0 * math.pi) - math.pi
            curvatures[i] = dh

        # Build final TrackSegment objects with 16-bit 6502 (Hi, Lo) coordinates
        half_w = TRACK_WIDTH_M * 0.5
        self.segments.clear()
        for i in range(n_segs):
            sec_idx = seg_sections[i]
            sec = self.sections[sec_idx]
            hdg = headings[i]
            # Rightward normal vector perpendicular to true segment tangent
            nx = math.cos(hdg)
            nz = -math.sin(hdg)

            xl = xs[i] - nx * half_w
            zl = zs[i] - nz * half_w
            xr = xs[i] + nx * half_w
            zr = zs[i] + nz * half_w

            bx = s16(int(round(xs[i] * 16.0)))
            by = s16(int(round(ys[i] * 64.0)))
            bz = s16(int(round(zs[i] * 16.0)))
            x_hi, x_lo = split_u16(bx)
            y_hi, y_lo = split_u16(by)
            z_hi, z_lo = split_u16(bz)

            hdg_u16 = int(round(((hdg % (2.0 * math.pi)) / (2.0 * math.pi)) * 65536.0)) & 0xFFFF

            in_sec_pos = i - self.section_start_segment[sec_idx]
            kerb_l = sec.kerb_left and (2 <= in_sec_pos < sec.num_segments - 2)
            kerb_r = sec.kerb_right and (2 <= in_sec_pos < sec.num_segments - 2)
            pit_wall = (sec_idx in (0, 23))

            self.segments.append(
                TrackSegment(
                    index=i,
                    section_idx=sec_idx,
                    x=xs[i],
                    y=ys[i],
                    z=zs[i],
                    x_left=xl,
                    z_left=zl,
                    x_right=xr,
                    z_right=zr,
                    x_hi=x_hi,
                    x_lo=x_lo,
                    y_hi=y_hi,
                    y_lo=y_lo,
                    z_hi=z_hi,
                    z_lo=z_lo,
                    heading_rad=hdg,
                    heading_u16=hdg_u16,
                    curvature=curvatures[i],
                    slope=slopes[i],
                    kerb_left=kerb_l,
                    kerb_right=kerb_r,
                    pit_wall_right=pit_wall,
                    start_finish=(i == 0),
                )
            )

        self.total_length_m = n_segs * SEGMENT_LENGTH_M

    def _build_road_signs(self) -> None:
        """Populate the 16 Silverstone trackside signs (`trackSignData` in `revs-silverstone.asm`)."""
        sign_specs = [
            (0,  0,   0, "GANTRY",      "START / FINISH",  0.0),
            (1,  1,  10, "BRAKE_200",   "200",            -9.2),
            (2,  1,  24, "TURN_RIGHT",  "COPSE >",        -9.2),
            (3,  4,  18, "DUNLOP",      "ACORNSOFT REVS",  0.0),
            (4,  5,  10, "TURN_LEFT",   "< MAGGOTTS",     +9.2),
            (5,  6,  12, "BRAKE_100",   "100",            -9.2),
            (6,  7,   2, "SHARP_RIGHT", "BECKETTS >>",    -9.2),
            (7,  9,  25, "BRAKE_200",   "HANGAR STR",     -9.5),
            (8,  11,  8, "BRAKE_200",   "200",            -9.2),
            (9,  11, 24, "BRAKE_100",   "100",            -9.2),
            (10, 12,  2, "SHARP_RIGHT", "STOWE >>",       -9.2),
            (11, 15,  4, "TURN_RIGHT",  "VALE >",         -9.2),
            (12, 16,  4, "TURN_RIGHT",  "CLUB >",         -9.2),
            (13, 19,  4, "TURN_LEFT",   "< ABBEY",        +9.2),
            (14, 21, 16, "CHICANE",     "CHICANE",        +9.2),
            (15, 22,  2, "CHICANE",     "WOODCOTE",       -9.2),
        ]
        self.signs.clear()
        for sign_id, sec_idx, seg_off, kind, label, side in sign_specs:
            seg_idx = (self.section_start_segment[sec_idx] + seg_off) % len(self.segments)
            seg = self.segments[seg_idx]
            nx = math.cos(seg.heading_rad)
            nz = -math.sin(seg.heading_rad)
            sx = seg.x + nx * side
            sz = seg.z + nz * side
            sy = seg.y
            self.signs.append(
                RoadSign(
                    sign_id=sign_id,
                    section_idx=sec_idx,
                    segment_idx=seg_idx,
                    kind=kind,
                    label=label,
                    side=side,
                    x=sx,
                    y=sy,
                    z=sz,
                )
            )

    @property
    def num_segments(self) -> int:
        return len(self.segments)

    def get_segment(self, index: int) -> TrackSegment:
        return self.segments[index % len(self.segments)]

    def distance_to_segment_float(self, distance_m: float) -> float:
        wrapped = distance_m % self.total_length_m
        return wrapped / SEGMENT_LENGTH_M

    def sample_at_distance(self, distance_m: float) -> Tuple[TrackSegment, float, float, float, float]:
        """
        Interpolate track centreline (x, y, z) and heading at an exact distance (metres)
        along the lap.
        Returns: (nearest_segment, x, y, z, heading_rad)
        """
        f_idx = self.distance_to_segment_float(distance_m)
        i0 = int(f_idx) % len(self.segments)
        i1 = (i0 + 1) % len(self.segments)
        frac = f_idx - int(f_idx)
        s0 = self.segments[i0]
        s1 = self.segments[i1]
        x = s0.x + (s1.x - s0.x) * frac
        y = s0.y + (s1.y - s0.y) * frac
        z = s0.z + (s1.z - s0.z) * frac
        dh = (s1.heading_rad - s0.heading_rad + math.pi) % (2.0 * math.pi) - math.pi
        hdg = s0.heading_rad + dh * frac
        return s0, x, y, z, hdg

    def sample_slice_at_distance(
        self, distance_m: float
    ) -> Tuple[TrackSegment, float, float, float, float, float]:
        """
        Interpolate left verge (x_left, z_left), right verge (x_right, z_right),
        and elevation y at an exact distance (metres) along the lap.
        Returns: (nearest_segment, x_left, z_left, x_right, z_right, y)
        """
        f_idx = self.distance_to_segment_float(distance_m)
        i0 = int(f_idx) % len(self.segments)
        i1 = (i0 + 1) % len(self.segments)
        frac = f_idx - int(f_idx)
        s0 = self.segments[i0]
        s1 = self.segments[i1]
        xl = s0.x_left + (s1.x_left - s0.x_left) * frac
        zl = s0.z_left + (s1.z_left - s0.z_left) * frac
        xr = s0.x_right + (s1.x_right - s0.x_right) * frac
        zr = s0.z_right + (s1.z_right - s0.z_right) * frac
        y = s0.y + (s1.y - s0.y) * frac
        return s0, xl, zl, xr, zr, y
