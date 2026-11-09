//! Silverstone Circuit Data & Segment Vector Generator (`revs-silverstone.asm`).
//!
//! Models the authentic 1985 Acornsoft REVS Silverstone Grand Prix Circuit (with the
//! 1975-1986 Woodcote Chicane) as disassembled and documented by Mark Moxon at:
//!   https://revs.bbcelite.com/deep_dives/the_silverstone_track.html
//!
//! - 24 Track Sections (`trackSectionData`, `trackDriverSpeed`, ...).
//! - 960 equal-length 3D Track Segments (4.9156m each = 4,719.0m lap) whose tangent
//!   headings, curvatures, slopes and left/right verge coordinates are computed from the
//!   closed-loop geometry, exactly as in the Python version.
//! - 16 Trackside Road Signs & Landmarks (`trackSignData`).
//! - The 19 original AI drivers (`driverNames1`..`driverNames5`).

#![allow(dead_code)]

use crate::cpu6502_math::{py_mod, py_round, s16, split_u16};
use std::f64::consts::PI;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CarColour {
    Red,
    Yellow,
    White,
}

/// (Name, Car #, Skill, (Body colour, Wing colour)) from `driverNames1`..`driverNames5`.
pub const ORIGINAL_AI_DRIVERS: [(&str, i32, f64, (CarColour, CarColour)); 19] = [
    ("Davey Rocket", 1, 1.005, (CarColour::Red, CarColour::White)),
    ("Max Throttle", 2, 0.998, (CarColour::Yellow, CarColour::Red)),
    ("Gloria Slap ", 3, 0.992, (CarColour::White, CarColour::Red)),
    ("Johnny Turbo", 4, 0.986, (CarColour::Red, CarColour::Yellow)),
    ("Willy Swerve", 5, 0.980, (CarColour::Yellow, CarColour::White)),
    ("Sid Spoiler ", 6, 0.974, (CarColour::White, CarColour::Yellow)),
    ("Desmond Dash", 7, 0.968, (CarColour::Red, CarColour::White)),
    ("Percy Veer  ", 8, 0.962, (CarColour::Yellow, CarColour::Red)),
    ("Hugh Jengine", 9, 0.956, (CarColour::White, CarColour::Red)),
    ("Billy Bumper", 10, 0.950, (CarColour::Red, CarColour::Yellow)),
    ("Wilma Cargo ", 11, 0.944, (CarColour::Yellow, CarColour::White)),
    ("Dan Dipstick", 12, 0.938, (CarColour::White, CarColour::Yellow)),
    ("Colin Corner", 14, 0.932, (CarColour::Red, CarColour::White)),
    ("Terry Tyre  ", 15, 0.925, (CarColour::Yellow, CarColour::Red)),
    ("Sammy Skid  ", 16, 0.918, (CarColour::White, CarColour::Red)),
    ("Burt Brake  ", 17, 0.910, (CarColour::Red, CarColour::Yellow)),
    ("Slim Chance ", 18, 0.902, (CarColour::Yellow, CarColour::White)),
    ("Peter Out   ", 19, 0.892, (CarColour::White, CarColour::Yellow)),
    ("Miles Behind", 20, 0.880, (CarColour::Red, CarColour::White)),
];

/// One of the 24 Silverstone sections in `revs-silverstone.asm`.
#[derive(Clone, Debug)]
pub struct TrackSectionSpec {
    pub index: usize,
    pub name: &'static str,
    pub num_segments: usize,
    pub curvature_per_seg: f64,
    pub slope_per_seg: f64,
    pub optimum_speed_mph: f64,
    pub sign_type: i32,
    pub kerb_left: bool,
    pub kerb_right: bool,
    pub racing_line_bias: f64,
}

pub const SEGMENT_LENGTH_M: f64 = 4.915625;
pub const TRACK_WIDTH_M: f64 = 13.5;

macro_rules! sec {
    ($i:expr, $n:expr, $segs:expr, $c:expr, $s:expr, $spd:expr, $sign:expr, $kl:expr, $kr:expr, $bias:expr) => {
        TrackSectionSpec {
            index: $i,
            name: $n,
            num_segments: $segs,
            curvature_per_seg: $c,
            slope_per_seg: $s,
            optimum_speed_mph: $spd,
            sign_type: $sign,
            kerb_left: $kl,
            kerb_right: $kr,
            racing_line_bias: $bias,
        }
    };
}

pub fn silverstone_sections() -> Vec<TrackSectionSpec> {
    vec![
        // 0..1: Start/Finish & Pit Straight toward Copse
        sec!(0, "Pit Straight (Start/Finish)", 56, 0.0000, 0.01, 136.0, 1, false, false, -0.45),
        sec!(1, "Copse Approach", 34, 0.0000, 0.02, 118.0, 2, true, false, -0.65),
        // 2..3: Copse Corner
        sec!(2, "Copse Corner (Apex)", 28, 0.0485, 0.00, 94.0, 3, false, true, 0.68),
        sec!(3, "Copse Exit", 24, 0.0120, -0.04, 116.0, -1, true, false, -0.60),
        // 4..5: Maggotts
        sec!(4, "Maggotts Straight", 58, 0.0000, -0.08, 138.0, -1, false, false, -0.30),
        sec!(5, "Maggotts Curve", 32, -0.0085, -0.05, 134.0, 4, true, false, -0.50),
        // 6..8: Becketts & Chapel
        sec!(6, "Becketts Approach", 28, 0.0000, 0.03, 108.0, 5, true, false, -0.65),
        sec!(7, "Becketts Corner", 30, 0.0440, 0.05, 82.0, 6, false, true, 0.70),
        sec!(8, "Chapel Curve", 28, 0.0195, 0.02, 114.0, -1, true, true, -0.55),
        // 9..11: Hangar Straight
        sec!(9, "Hangar Straight (North)", 68, 0.0000, 0.04, 142.0, -1, false, false, 0.00),
        sec!(10, "Hangar Straight (Mid)", 72, 0.0000, 0.03, 147.0, -1, false, false, -0.25),
        sec!(11, "Stowe Approach (Braking)", 40, 0.0000, -0.02, 112.0, 7, true, false, -0.70),
        // 12..13: Stowe
        sec!(12, "Stowe Corner (Apex)", 32, 0.0490, -0.06, 78.0, 8, false, true, 0.72),
        sec!(13, "Stowe Exit", 24, 0.0080, -0.08, 108.0, -1, true, false, -0.55),
        // 14..15: Vale
        sec!(14, "Vale Straight", 38, 0.0000, -0.07, 130.0, 9, false, false, -0.45),
        sec!(15, "Vale Curve", 30, 0.0210, -0.02, 106.0, -1, false, true, 0.50),
        // 16..17: Club
        sec!(16, "Club Corner (Apex)", 34, 0.0385, 0.04, 88.0, 10, false, true, 0.70),
        sec!(17, "Club Exit", 28, 0.0090, 0.07, 120.0, -1, true, false, -0.60),
        // 18..20: Abbey & Farm
        sec!(18, "Abbey Approach", 52, 0.0000, 0.06, 139.0, 11, false, false, 0.25),
        sec!(19, "Abbey Curve (Flat Left)", 38, -0.0175, 0.03, 132.0, 12, true, true, -0.62),
        sec!(20, "Farm Straight", 70, 0.0000, 0.00, 145.0, 13, false, false, -0.20),
        // 21..23: Woodcote
        sec!(21, "Woodcote Approach", 38, 0.0000, -0.02, 98.0, 0, false, true, 0.65),
        sec!(22, "Woodcote Chicane", 36, -0.0290, 0.00, 64.0, 14, true, true, -0.65),
        sec!(23, "Woodcote Corner (Exit)", 42, 0.0480, 0.00, 96.0, 15, true, true, 0.60),
    ]
}

/// Single segment in the Silverstone 3D track buffer.
#[derive(Clone, Debug)]
pub struct TrackSegment {
    pub index: usize,
    pub section_idx: usize,
    pub x: f64,
    pub y: f64,
    pub z: f64,
    pub x_left: f64,
    pub z_left: f64,
    pub x_right: f64,
    pub z_right: f64,
    pub x_hi: i64,
    pub x_lo: i64,
    pub y_hi: i64,
    pub y_lo: i64,
    pub z_hi: i64,
    pub z_lo: i64,
    pub heading_rad: f64,
    pub heading_u16: i64,
    pub curvature: f64,
    pub slope: f64,
    pub kerb_left: bool,
    pub kerb_right: bool,
    pub pit_wall_right: bool,
    pub start_finish: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SignKind {
    Gantry,
    Dunlop,
    Brake200,
    Brake100,
    TurnRight,
    SharpRight,
    TurnLeft,
    Chicane,
}

/// One of the 16 trackside road signs/objects in `trackSignData`.
#[derive(Clone, Debug)]
pub struct RoadSign {
    pub sign_id: usize,
    pub section_idx: usize,
    pub segment_idx: usize,
    pub kind: SignKind,
    pub label: &'static str,
    pub side: f64,
    pub x: f64,
    pub y: f64,
    pub z: f64,
}

/// Builds and queries the 1985 Silverstone Grand Prix Circuit.
#[derive(Clone, Debug)]
pub struct SilverstoneTrack {
    pub sections: Vec<TrackSectionSpec>,
    pub segments: Vec<TrackSegment>,
    pub section_start_segment: Vec<usize>,
    pub signs: Vec<RoadSign>,
    pub total_length_m: f64,
}

impl Default for SilverstoneTrack {
    fn default() -> Self {
        Self::new()
    }
}

impl SilverstoneTrack {
    pub fn new() -> Self {
        let mut t = Self {
            sections: silverstone_sections(),
            segments: Vec::new(),
            section_start_segment: Vec::new(),
            signs: Vec::new(),
            total_length_m: 0.0,
        };
        t.build_closed_circuit();
        t.build_road_signs();
        t
    }

    fn build_closed_circuit(&mut self) {
        let mut seg_sections: Vec<usize> = Vec::new();
        let mut raw_slopes: Vec<f64> = Vec::new();
        self.section_start_segment.clear();
        for sec in &self.sections {
            self.section_start_segment.push(seg_sections.len());
            for _ in 0..sec.num_segments {
                seg_sections.push(sec.index);
                raw_slopes.push(sec.slope_per_seg);
            }
        }
        let n_segs = seg_sections.len();

        // Authentic 1985 Silverstone GP control points (metres, clockwise). The Pit
        // Straight runs dead straight along +Z through the Start/Finish line at (0, 0).
        let waypoints: [(f64, f64); 18] = [
            (0.0, 0.0),       // Sec 0: Start/Finish line on Pit Straight
            (0.0, 185.0),     // Sec 0: Mid Pit Straight
            (0.0, 350.0),     // Sec 1: Copse Approach
            (95.0, 435.0),    // Sec 2/3: Copse Corner & Exit
            (265.0, 455.0),   // Sec 4: Maggotts Straight
            (410.0, 485.0),   // Sec 5/6: Maggotts Curve -> Becketts Approach
            (525.0, 415.0),   // Sec 7/8: Becketts Corner & Chapel Curve
            (595.0, 140.0),   // Sec 9: Hangar Straight (North)
            (660.0, -135.0),  // Sec 10: Hangar Straight (Mid)
            (705.0, -310.0),  // Sec 11: Stowe Approach
            (655.0, -445.0),  // Sec 12/13: Stowe Corner & Exit
            (535.0, -495.0),  // Sec 14/15: Vale Straight & Curve
            (415.0, -465.0),  // Sec 16/17: Club Corner & Exit
            (305.0, -335.0),  // Sec 18: Abbey Approach
            (220.0, -255.0),  // Sec 19: Abbey Curve (Flat Left Kink)
            (95.0, -225.0),   // Sec 20/21: Farm Straight -> Woodcote Approach
            (-24.0, -195.0),  // Sec 22: Woodcote Chicane Left-Right flick
            (0.0, -135.0),    // Sec 23: Woodcote Exit onto Pit Straight
        ];

        // Evaluate the closed Catmull-Rom spline at high resolution
        let m_wp = waypoints.len();
        let fine_steps_per_wp = 160usize;
        let mut fine_pts: Vec<(f64, f64)> = Vec::with_capacity(m_wp * fine_steps_per_wp);
        for w_idx in 0..m_wp {
            let p0 = waypoints[(w_idx + m_wp - 1) % m_wp];
            let p1 = waypoints[w_idx];
            let p2 = waypoints[(w_idx + 1) % m_wp];
            let p3 = waypoints[(w_idx + 2) % m_wp];
            for s in 0..fine_steps_per_wp {
                let t = s as f64 / fine_steps_per_wp as f64;
                let t2 = t * t;
                let t3 = t2 * t;
                let x = 0.5
                    * ((2.0 * p1.0)
                        + (-p0.0 + p2.0) * t
                        + (2.0 * p0.0 - 5.0 * p1.0 + 4.0 * p2.0 - p3.0) * t2
                        + (-p0.0 + 3.0 * p1.0 - 3.0 * p2.0 + p3.0) * t3);
                let z = 0.5
                    * ((2.0 * p1.1)
                        + (-p0.1 + p2.1) * t
                        + (2.0 * p0.1 - 5.0 * p1.1 + 4.0 * p2.1 - p3.1) * t2
                        + (-p0.1 + 3.0 * p1.1 - 3.0 * p2.1 + p3.1) * t3);
                fine_pts.push((x, z));
            }
        }

        // Cumulative arc length around the closed loop
        let n_fine = fine_pts.len();
        let mut cum_len = vec![0.0f64; n_fine + 1];
        for i in 0..n_fine {
            let (x0, z0) = fine_pts[i];
            let (x1, z1) = fine_pts[(i + 1) % n_fine];
            cum_len[i + 1] = cum_len[i] + (x1 - x0).hypot(z1 - z0);
        }
        let raw_perim = cum_len[n_fine];
        let target_perim = n_segs as f64 * SEGMENT_LENGTH_M;
        let scale_xz = target_perim / raw_perim;

        // Resample into n_segs equal-length segments
        let mut xs = vec![0.0f64; n_segs];
        let mut zs = vec![0.0f64; n_segs];
        let mut f_cursor = 0usize;
        for i in 0..n_segs {
            let target_d = (i as f64 / n_segs as f64) * raw_perim;
            while f_cursor < n_fine - 1 && cum_len[f_cursor + 1] < target_d {
                f_cursor += 1;
            }
            let seg_d = (cum_len[f_cursor + 1] - cum_len[f_cursor]).max(1e-9);
            let frac = (target_d - cum_len[f_cursor]) / seg_d;
            let p_a = fine_pts[f_cursor];
            let p_b = fine_pts[(f_cursor + 1) % n_fine];
            xs[i] = (p_a.0 + (p_b.0 - p_a.0) * frac) * scale_xz;
            zs[i] = (p_a.1 + (p_b.1 - p_a.1) * frac) * scale_xz;
        }

        // Smooth elevation profile around the closed loop
        let total_elev: f64 = raw_slopes.iter().sum();
        let slope_corr = -total_elev / n_segs as f64;
        let slopes: Vec<f64> = raw_slopes.iter().map(|s| s + slope_corr).collect();
        let mut ys = vec![0.0f64; n_segs];
        let mut cy = 0.0;
        for i in 0..n_segs {
            ys[i] = cy;
            cy += slopes[i];
        }

        // Exact tangent headings from consecutive segment points
        let mut headings = vec![0.0f64; n_segs];
        for i in 0..n_segs {
            let nxt = (i + 1) % n_segs;
            headings[i] = (xs[nxt] - xs[i]).atan2(zs[nxt] - zs[i]);
        }
        let mut curvatures = vec![0.0f64; n_segs];
        for i in 0..n_segs {
            let nxt = (i + 1) % n_segs;
            curvatures[i] = py_mod(headings[nxt] - headings[i] + PI, 2.0 * PI) - PI;
        }

        let half_w = TRACK_WIDTH_M * 0.5;
        self.segments.clear();
        for i in 0..n_segs {
            let sec_idx = seg_sections[i];
            let sec = &self.sections[sec_idx];
            let hdg = headings[i];
            let nx = hdg.cos();
            let nz = -hdg.sin();

            let bx = s16(py_round(xs[i] * 16.0));
            let by = s16(py_round(ys[i] * 64.0));
            let bz = s16(py_round(zs[i] * 16.0));
            let (x_hi, x_lo) = split_u16(bx);
            let (y_hi, y_lo) = split_u16(by);
            let (z_hi, z_lo) = split_u16(bz);
            let hdg_u16 = py_round((py_mod(hdg, 2.0 * PI) / (2.0 * PI)) * 65536.0) & 0xFFFF;

            let in_sec_pos = i - self.section_start_segment[sec_idx];
            let inner = in_sec_pos >= 2 && in_sec_pos + 2 < sec.num_segments;
            self.segments.push(TrackSegment {
                index: i,
                section_idx: sec_idx,
                x: xs[i],
                y: ys[i],
                z: zs[i],
                x_left: xs[i] - nx * half_w,
                z_left: zs[i] - nz * half_w,
                x_right: xs[i] + nx * half_w,
                z_right: zs[i] + nz * half_w,
                x_hi,
                x_lo,
                y_hi,
                y_lo,
                z_hi,
                z_lo,
                heading_rad: hdg,
                heading_u16: hdg_u16,
                curvature: curvatures[i],
                slope: slopes[i],
                kerb_left: sec.kerb_left && inner,
                kerb_right: sec.kerb_right && inner,
                pit_wall_right: sec_idx == 0 || sec_idx == 23,
                start_finish: i == 0,
            });
        }
        self.total_length_m = n_segs as f64 * SEGMENT_LENGTH_M;
    }

    fn build_road_signs(&mut self) {
        use SignKind::*;
        let sign_specs: [(usize, usize, usize, SignKind, &'static str, f64); 16] = [
            (0, 0, 0, Gantry, "START / FINISH", 0.0),
            (1, 1, 10, Brake200, "200", -9.2),
            (2, 1, 24, TurnRight, "COPSE >", -9.2),
            (3, 4, 18, Dunlop, "ACORNSOFT REVS", 0.0),
            (4, 5, 10, TurnLeft, "< MAGGOTTS", 9.2),
            (5, 6, 12, Brake100, "100", -9.2),
            (6, 7, 2, SharpRight, "BECKETTS >>", -9.2),
            (7, 9, 25, Brake200, "HANGAR STR", -9.5),
            (8, 11, 8, Brake200, "200", -9.2),
            (9, 11, 24, Brake100, "100", -9.2),
            (10, 12, 2, SharpRight, "STOWE >>", -9.2),
            (11, 15, 4, TurnRight, "VALE >", -9.2),
            (12, 16, 4, TurnRight, "CLUB >", -9.2),
            (13, 19, 4, TurnLeft, "< ABBEY", 9.2),
            (14, 21, 16, Chicane, "CHICANE", 9.2),
            (15, 22, 2, Chicane, "WOODCOTE", -9.2),
        ];
        self.signs.clear();
        let n = self.segments.len();
        for (sign_id, sec_idx, seg_off, kind, label, side) in sign_specs {
            let seg_idx = (self.section_start_segment[sec_idx] + seg_off) % n;
            let seg = &self.segments[seg_idx];
            let nx = seg.heading_rad.cos();
            let nz = -seg.heading_rad.sin();
            self.signs.push(RoadSign {
                sign_id,
                section_idx: sec_idx,
                segment_idx: seg_idx,
                kind,
                label,
                side,
                x: seg.x + nx * side,
                y: seg.y,
                z: seg.z + nz * side,
            });
        }
    }

    pub fn num_segments(&self) -> usize {
        self.segments.len()
    }

    /// Fetch segment with wrap-around around the Silverstone ring.
    pub fn get_segment(&self, index: i64) -> &TrackSegment {
        let n = self.segments.len() as i64;
        &self.segments[index.rem_euclid(n) as usize]
    }

    pub fn distance_to_segment_float(&self, distance_m: f64) -> f64 {
        py_mod(distance_m, self.total_length_m) / SEGMENT_LENGTH_M
    }

    fn interp_indices(&self, distance_m: f64) -> (usize, usize, f64) {
        let f_idx = self.distance_to_segment_float(distance_m);
        let n = self.segments.len();
        let fi = f_idx.trunc();
        let i0 = (fi as usize) % n;
        let i1 = (i0 + 1) % n;
        (i0, i1, f_idx - fi)
    }

    /// Interpolate centreline (x, y, z) and heading at a lap distance.
    /// Returns: (nearest_segment_index, x, y, z, heading_rad)
    pub fn sample_at_distance(&self, distance_m: f64) -> (usize, f64, f64, f64, f64) {
        let (i0, i1, frac) = self.interp_indices(distance_m);
        let s0 = &self.segments[i0];
        let s1 = &self.segments[i1];
        let x = s0.x + (s1.x - s0.x) * frac;
        let y = s0.y + (s1.y - s0.y) * frac;
        let z = s0.z + (s1.z - s0.z) * frac;
        let dh = py_mod(s1.heading_rad - s0.heading_rad + PI, 2.0 * PI) - PI;
        (i0, x, y, z, s0.heading_rad + dh * frac)
    }

    /// Interpolate left/right verge coordinates and elevation at a lap distance.
    /// Returns: (nearest_segment_index, x_left, z_left, x_right, z_right, y)
    pub fn sample_slice_at_distance(&self, distance_m: f64) -> (usize, f64, f64, f64, f64, f64) {
        let (i0, i1, frac) = self.interp_indices(distance_m);
        let s0 = &self.segments[i0];
        let s1 = &self.segments[i1];
        (
            i0,
            s0.x_left + (s1.x_left - s0.x_left) * frac,
            s0.z_left + (s1.z_left - s0.z_left) * frac,
            s0.x_right + (s1.x_right - s0.x_right) * frac,
            s0.z_right + (s1.z_right - s0.z_right) * frac,
            s0.y + (s1.y - s0.y) * frac,
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_silverstone_track() {
        let track = SilverstoneTrack::new();
        assert_eq!(track.sections.len(), 24);
        assert_eq!(track.num_segments(), 960);
        assert!(track.total_length_m >= 4700.0 && track.total_length_m <= 4740.0);
        assert_eq!(track.signs.len(), 16);
        assert_eq!(ORIGINAL_AI_DRIVERS.len(), 19);
        let s_first = track.get_segment(0);
        let s_last = track.get_segment(track.num_segments() as i64 - 1);
        let gap = (s_first.x - s_last.x).hypot(s_first.z - s_last.z);
        assert!(gap < 8.0, "Loop closure gap too large: {gap:.2}m");
        // Pit Straight starts heading dead straight along +Z
        assert!(track.segments[0].heading_rad.abs() < 0.02);
    }
}
