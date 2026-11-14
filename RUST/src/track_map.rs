//! The track map overlay: a plan view of the circuit with the player's car and
//! (in qualifying and races) the other 19 drivers, drawn over the finished picture.
//! Transliterated from `PYTHON/revs/track_map.py`.

use std::collections::HashMap;
use std::sync::OnceLock;

use crate::symbols as S;
use crate::video::{GAME_H as PIC_H, WIN_W};

const PLAYER: usize = 23;
const CIRCUITS_JSON: &str = include_str!("../../PYTHON/revs/track_circuits.json");

fn track_name_by_length(len: u16) -> Option<&'static str> {
    match len {
        914 => Some("BrandsHatch"),
        719 => Some("DoningtonPark"),
        982 => Some("Nurburgring"),
        819 => Some("OultonPark"),
        1024 => Some("Silverstone"),
        686 => Some("Snetterton"),
        _ => None,
    }
}

fn parse_circuits() -> &'static HashMap<String, Vec<(f64, f64)>> {
    static MAP: OnceLock<HashMap<String, Vec<(f64, f64)>>> = OnceLock::new();
    MAP.get_or_init(|| {
        let mut out = HashMap::new();
        let bytes = CIRCUITS_JSON.as_bytes();
        let mut i = 0;
        let n = bytes.len();
        let skip_ws = |idx: &mut usize| {
            while *idx < n && bytes[*idx].is_ascii_whitespace() {
                *idx += 1;
            }
        };
        let parse_str = |idx: &mut usize| -> Option<String> {
            skip_ws(idx);
            if *idx >= n || bytes[*idx] != b'"' {
                return None;
            }
            *idx += 1;
            let start = *idx;
            while *idx < n && bytes[*idx] != b'"' {
                *idx += 1;
            }
            let s = std::str::from_utf8(&bytes[start..*idx]).ok()?.to_string();
            if *idx < n {
                *idx += 1;
            }
            Some(s)
        };
        let parse_i64 = |idx: &mut usize| -> Option<i64> {
            skip_ws(idx);
            let start = *idx;
            if *idx < n && bytes[*idx] == b'-' {
                *idx += 1;
            }
            while *idx < n && bytes[*idx].is_ascii_digit() {
                *idx += 1;
            }
            std::str::from_utf8(&bytes[start..*idx]).ok()?.parse().ok()
        };

        skip_ws(&mut i);
        if i < n && bytes[i] == b'{' {
            i += 1;
        }
        while i < n {
            skip_ws(&mut i);
            if i >= n || bytes[i] == b'}' {
                break;
            }
            if bytes[i] == b',' {
                i += 1;
                continue;
            }
            let Some(name) = parse_str(&mut i) else { break };
            skip_ws(&mut i);
            if i < n && bytes[i] == b':' {
                i += 1;
            }
            skip_ws(&mut i);
            if i < n && bytes[i] == b'[' {
                i += 1;
            }
            let mut pts = Vec::new();
            while i < n {
                skip_ws(&mut i);
                if i >= n || bytes[i] == b']' {
                    i += 1;
                    break;
                }
                if bytes[i] == b',' {
                    i += 1;
                    continue;
                }
                if bytes[i] == b'[' {
                    i += 1;
                    if let Some(x) = parse_i64(&mut i) {
                        skip_ws(&mut i);
                        if i < n && bytes[i] == b',' {
                            i += 1;
                        }
                        if let Some(z) = parse_i64(&mut i) {
                            pts.push((x as f64, z as f64));
                        }
                    }
                    while i < n && bytes[i] != b']' {
                        i += 1;
                    }
                    if i < n {
                        i += 1;
                    }
                } else {
                    i += 1;
                }
            }
            out.insert(name, pts);
        }
        out
    })
}

fn s16(lo: u8, hi: u8) -> i32 {
    ((lo as u16) | ((hi as u16) << 8)) as i16 as i32
}

fn circuit_fallback(m: &[u8; 65536]) -> Vec<(f64, f64)> {
    let count = (m[S::trackSectionCount] >> 3) as usize;
    let mut out = Vec::with_capacity(count);
    for s in 0..count {
        let off = 8 * s;
        let xi = s16(m[S::xTrackSectionILo + off], m[S::xTrackSectionIHi + off]) as f64;
        let zi = s16(m[S::zTrackSectionILo + off], m[S::zTrackSectionIHi + off]) as f64;
        let xo = s16(m[S::xTrackSectionOLo + off], m[S::xTrackSectionOHi + off]) as f64;
        let zo = s16(m[S::zTrackSectionOLo + off], m[S::zTrackSectionOHi + off]) as f64;
        out.push(((xi + xo) * 0.5, (zi + zo) * 0.5));
    }
    out
}

fn unwrap_near(v: f64, ref_v: f64) -> f64 {
    v + ((ref_v - v) / 65536.0).round() * 65536.0
}

pub struct TrackMap {
    track_len: u16,
    points: Vec<(f64, f64)>,
    is_segment_map: bool,
    box_rect: (i32, i32, i32, i32),
    screen_pts: Vec<(i32, i32)>,
    params: (f64, f64, f64, f64, f64),
    start_tick: Option<((i32, i32), (i32, i32))>,
}

impl Default for TrackMap {
    fn default() -> Self {
        Self::new()
    }
}

impl TrackMap {
    pub fn new() -> Self {
        Self {
            track_len: 0,
            points: Vec::new(),
            is_segment_map: false,
            box_rect: (0, 0, 0, 0),
            screen_pts: Vec::new(),
            params: (0.0, 0.0, 0.0, 0.0, 1.0),
            start_tick: None,
        }
    }

    fn load_and_layout(&mut self, m: &[u8; 65536]) {
        let len = (m[S::trackLength] as u16) | ((m[S::trackLength + 1] as u16) << 8);
        if !self.points.is_empty() && len == self.track_len {
            return;
        }
        self.track_len = len;
        let circuits = parse_circuits();
        if let Some(name) = track_name_by_length(len) {
            if let Some(raw) = circuits.get(name) {
                if raw.len() == len as usize {
                    self.points = raw.clone();
                    self.is_segment_map = true;
                } else {
                    self.points = circuit_fallback(m);
                    self.is_segment_map = false;
                }
            } else {
                self.points = circuit_fallback(m);
                self.is_segment_map = false;
            }
        } else {
            self.points = circuit_fallback(m);
            self.is_segment_map = false;
        }
        if self.points.len() < 3 {
            self.points.clear();
            return;
        }

        let (mut min_x, mut max_x) = (f64::INFINITY, f64::NEG_INFINITY);
        let (mut min_z, mut max_z) = (f64::INFINITY, f64::NEG_INFINITY);
        for &(x, z) in &self.points {
            min_x = min_x.min(x);
            max_x = max_x.max(x);
            min_z = min_z.min(z);
            max_z = max_z.max(z);
        }
        let dx = (max_x - min_x).max(1.0);
        let dz = (max_z - min_z).max(1.0);
        let aspect = dx / dz;

        let pw = WIN_W as i32;
        let ph = PIC_H as i32;
        let margin = (pw / 48).max(8);
        let top = ph * 26 / 208;
        let pad = (pw / 64).max(10);
        let max_w = ((pw as f64 * 0.27).round() as i32 - 2 * pad).max(60);
        let max_h = ((ph as f64 * 0.42).round() as i32 - 2 * pad).max(60);

        let (tw, th) = if aspect >= (max_w as f64) / (max_h as f64) {
            let tw = max_w;
            let th = ((tw as f64) / aspect).round().max(24.0) as i32;
            (tw, th)
        } else {
            let th = max_h;
            let tw = ((th as f64) * aspect).round().max(24.0) as i32;
            (tw, th)
        };

        let bw = tw + 2 * pad;
        let bh = th + 2 * pad;
        let bx = pw - bw - margin;
        let by = top;
        self.box_rect = (bx, by, bw, bh);

        let k = (tw as f64 / dx).min(th as f64 / dz);
        let cx = (max_x + min_x) * 0.5;
        let cz = (max_z + min_z) * 0.5;
        let bcx = bx as f64 + bw as f64 * 0.5;
        let bcy = by as f64 + bh as f64 * 0.5;
        self.params = (bcx, bcy, cx, cz, k);

        self.screen_pts = self
            .points
            .iter()
            .map(|&(px, pz)| {
                (
                    (bcx + (px - cx) * k).round() as i32,
                    (bcy - (pz - cz) * k).round() as i32,
                )
            })
            .collect();

        self.start_tick = None;
        if self.is_segment_map && !self.screen_pts.is_empty() {
            let start_seg = ((m[S::trackStartLine] as usize)
                | ((m[S::trackStartLine + 1] as usize) << 8))
                % self.screen_pts.len();
            let p0 = self.screen_pts[start_seg];
            let p1 = self.screen_pts[(start_seg + 1) % self.screen_pts.len()];
            let vx = (p1.0 - p0.0) as f64;
            let vy = (p1.1 - p0.1) as f64;
            let vlen = (vx * vx + vy * vy).sqrt().max(1.0);
            let nx = -vy / vlen;
            let ny = vx / vlen;
            let tick = (bw.min(bh) / 22).max(4) as f64;
            self.start_tick = Some((
                ((p0.0 as f64 - nx * tick).round() as i32, (p0.1 as f64 - ny * tick).round() as i32),
                ((p0.0 as f64 + nx * tick).round() as i32, (p0.1 as f64 + ny * tick).round() as i32),
            ));
        }
    }

    fn to_screen(&self, px: f64, pz: f64) -> (i32, i32) {
        let (bcx, bcy, cx, cz, k) = self.params;
        (
            (bcx + (px - cx) * k).round() as i32,
            (bcy - (pz - cz) * k).round() as i32,
        )
    }

    pub fn draw(&mut self, buf: &mut [u32], m: &[u8; 65536]) {
        self.load_and_layout(m);
        if self.points.is_empty() {
            return;
        }
        let (bx, by, bw, bh) = self.box_rect;

        // Translucent card background + 1px border.
        for y in by.max(0)..(by + bh).min(PIC_H as i32) {
            let row = (y as usize) * WIN_W;
            for x in bx.max(0)..(bx + bw).min(WIN_W as i32) {
                let border = x == bx || x == bx + bw - 1 || y == by || y == by + bh - 1;
                let dst = buf[row + x as usize];
                buf[row + x as usize] = if border {
                    blend_rgb(dst, 255, 255, 255, 50)
                } else {
                    blend_rgb(dst, 12, 16, 22, 150)
                };
            }
        }

        let width = (bw.min(bh) / 45).max(2);
        let n = self.screen_pts.len();
        for i in 0..n {
            let a = self.screen_pts[i];
            let b = self.screen_pts[(i + 1) % n];
            draw_thick_line(buf, a.0, a.1, b.0, b.1, width + 2, 0x0012_1418);
        }
        for i in 0..n {
            let a = self.screen_pts[i];
            let b = self.screen_pts[(i + 1) % n];
            draw_thick_line(buf, a.0, a.1, b.0, b.1, width, 0x00E1_E4E8);
        }
        if let Some((t0, t1)) = self.start_tick {
            draw_thick_line(buf, t0.0, t0.1, t1.0, t1.1, width.max(2), 0x00F5_D246);
        }

        let show_ai = self.is_segment_map
            && ((m[S::raceStarted] & 0x80) != 0 || (m[S::qualifyingTime] & 0x80) == 0);
        let r_ai = (bw.min(bh) / 36).max(2);
        if show_ai {
            let cur_player = m[S::currentPlayer] as usize;
            for i in 0..20usize {
                if i == cur_player || (m[S::carStatus + i] & 0x80) != 0 {
                    continue;
                }
                // The circuit table is keyed by the player's objectSegment,
                // which is the front of the segment buffer, 32 segments
                // ahead of the player's car (playerSegmentIndex is always
                // frontSegmentIndex - 96); another car's objectSegment is its
                // own position, so its place in the table is 32 further on
                let seg = (((m[S::objectSegmentLo + i] as usize)
                    | ((m[S::objectSegmentHi + i] as usize) << 8))
                    + 32)
                    % n;
                let (ax, ay) = self.screen_pts[seg];
                draw_circle(buf, ax, ay, r_ai + 1, 0x0012_1418);
                draw_circle(buf, ax, ay, r_ai, 0x005A_C8FA);
            }
        }

        let mut px = s16(m[S::xPlayerCoordHi], m[S::xPlayerCoordTop]) as f64;
        let mut pz = s16(m[S::zPlayerCoordHi], m[S::zPlayerCoordTop]) as f64;
        if self.is_segment_map {
            let p_seg = ((m[S::objectSegmentLo + PLAYER] as usize)
                | ((m[S::objectSegmentHi + PLAYER] as usize) << 8))
                % self.points.len();
            let (rx, rz) = self.points[p_seg];
            px = unwrap_near(px, rx);
            pz = unwrap_near(pz, rz);
        }
        let (sx, sy) = self.to_screen(px, pz);
        let r = (bw.min(bh) / 26).max(3);
        draw_circle(buf, sx, sy, r + 2, 0x0012_1418);
        draw_circle(buf, sx, sy, r + 1, 0x00FF_FFFF);
        draw_circle(buf, sx, sy, r, 0x00EB_2D2D);
    }
}

#[inline]
fn blend_rgb(dst: u32, sr: u32, sg: u32, sb: u32, alpha: u32) -> u32 {
    let inv = 255 - alpha;
    let dr = (dst >> 16) & 0xFF;
    let dg = (dst >> 8) & 0xFF;
    let db = dst & 0xFF;
    let r = (sr * alpha + dr * inv) / 255;
    let g = (sg * alpha + dg * inv) / 255;
    let b = (sb * alpha + db * inv) / 255;
    (r << 16) | (g << 8) | b
}

fn draw_circle(buf: &mut [u32], cx: i32, cy: i32, r: i32, col: u32) {
    let r2 = r * r;
    for dy in -r..=r {
        let y = cy + dy;
        if y < 0 || y >= PIC_H as i32 {
            continue;
        }
        let row = (y as usize) * WIN_W;
        for dx in -r..=r {
            if dx * dx + dy * dy <= r2 {
                let x = cx + dx;
                if x >= 0 && x < WIN_W as i32 {
                    buf[row + x as usize] = col;
                }
            }
        }
    }
}

fn draw_thick_line(buf: &mut [u32], x0: i32, y0: i32, x1: i32, y1: i32, width: i32, col: u32) {
    let dx = (x1 - x0) as f64;
    let dy = (y1 - y0) as f64;
    let steps = dx.abs().max(dy.abs()).ceil().max(1.0) as i32;
    let r = (width / 2).max(0);
    for s in 0..=steps {
        let t = s as f64 / steps as f64;
        let x = (x0 as f64 + dx * t).round() as i32;
        let y = (y0 as f64 + dy * t).round() as i32;
        if r == 0 {
            if x >= 0 && x < WIN_W as i32 && y >= 0 && y < PIC_H as i32 {
                buf[y as usize * WIN_W + x as usize] = col;
            }
        } else {
            draw_circle(buf, x, y, r, col);
        }
    }
}

