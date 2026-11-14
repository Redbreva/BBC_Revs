//! The Hi-Res renderer (F12) and Hi-Res 4-cylinder engine synthesizer.
//! Transliterated from `PYTHON/revs/hires.py` and `PYTHON/hires/engine_sound.py`.

use std::f64::consts::PI;

use crate::scene::{DrawnObject, Scene};
use crate::state::GameState;
use crate::symbols as S;
use crate::video::{GAME_H as PIC_H, WIN_W};

const DASH_BASE_PNG: &[u8] = include_bytes!("../../PYTHON/hires/assets/dash_base.png");
const DASH_GLASS_PNG: &[u8] = include_bytes!("../../PYTHON/hires/assets/dash_glass.png");
const DASH_LAMP_PNG: &[u8] = include_bytes!("../../PYTHON/hires/assets/dash_lamp.png");
const WHEEL_PNG: &[u8] = include_bytes!("../../PYTHON/hires/assets/wheel.png");

const VIEW_W: f64 = 320.0;
const VIEW_H: f64 = 208.0;
const TEXT_LINES: f64 = 24.0;
const LAYOUT_SCALE: f64 = 6.0;

const SKY_TOP: [u8; 3] = [58, 104, 182];
const SKY_HORIZON: [u8; 3] = [176, 206, 236];
const GRASS_FAR: [u8; 3] = [78, 138, 64];
const GRASS_NEAR: [u8; 3] = [52, 112, 44];
const ROAD_FAR: [u8; 3] = [98, 98, 102];
const ROAD_NEAR: [u8; 3] = [62, 62, 66];
const KERB_RED: [u8; 3] = [172, 58, 52];
const KERB_WHITE: [u8; 3] = [214, 214, 206];
const KERB_SHARE: f64 = 0.06;
const FENCE_COL: [u8; 3] = [150, 120, 84];
const TEXT_COL: [u8; 3] = [250, 226, 60];

const BBC_COLOURS: [[u8; 3]; 4] = [
    [18, 18, 20],
    [196, 40, 34],
    [236, 236, 232],
    [60, 150, 60],
];

#[derive(Clone)]
struct RgbaImage {
    w: usize,
    h: usize,
    px: Vec<[u8; 4]>,
}

impl RgbaImage {
    fn from_png(bytes: &[u8]) -> Self {
        let mut decoder = png::Decoder::new(bytes);
        decoder.set_transformations(png::Transformations::EXPAND | png::Transformations::ALPHA);
        let mut reader = decoder.read_info().expect("valid PNG header");
        let mut buf = vec![0u8; reader.output_buffer_size()];
        let info = reader.next_frame(&mut buf).expect("valid PNG frame");
        let w = info.width as usize;
        let h = info.height as usize;
        let mut px = Vec::with_capacity(w * h);
        match info.color_type {
            png::ColorType::Rgba => {
                for c in buf[..w * h * 4].chunks_exact(4) {
                    px.push([c[0], c[1], c[2], c[3]]);
                }
            }
            png::ColorType::Rgb => {
                for c in buf[..w * h * 3].chunks_exact(3) {
                    px.push([c[0], c[1], c[2], 255]);
                }
            }
            _ => panic!("unsupported PNG color type {:?}", info.color_type),
        }
        Self { w, h, px }
    }

    fn scaled_bilinear(&self, dst_w: usize, dst_h: usize) -> Self {
        let mut px = Vec::with_capacity(dst_w * dst_h);
        let sx_scale = self.w as f64 / dst_w.max(1) as f64;
        let sy_scale = self.h as f64 / dst_h.max(1) as f64;
        for y in 0..dst_h {
            let fy = (y as f64 + 0.5) * sy_scale - 0.5;
            let y0 = (fy.floor() as isize).clamp(0, self.h as isize - 1) as usize;
            let y1 = (y0 + 1).min(self.h - 1);
            let ty = (fy - y0 as f64).clamp(0.0, 1.0);
            for x in 0..dst_w {
                let fx = (x as f64 + 0.5) * sx_scale - 0.5;
                let x0 = (fx.floor() as isize).clamp(0, self.w as isize - 1) as usize;
                let x1 = (x0 + 1).min(self.w - 1);
                let tx = (fx - x0 as f64).clamp(0.0, 1.0);

                let c00 = self.px[y0 * self.w + x0];
                let c10 = self.px[y0 * self.w + x1];
                let c01 = self.px[y1 * self.w + x0];
                let c11 = self.px[y1 * self.w + x1];
                let mut out = [0u8; 4];
                for ch in 0..4 {
                    let a = c00[ch] as f64 * (1.0 - tx) + c10[ch] as f64 * tx;
                    let b = c01[ch] as f64 * (1.0 - tx) + c11[ch] as f64 * tx;
                    out[ch] = (a * (1.0 - ty) + b * ty).round().clamp(0.0, 255.0) as u8;
                }
                px.push(out);
            }
        }
        Self {
            w: dst_w,
            h: dst_h,
            px,
        }
    }

    fn blit_onto(&self, buf: &mut [u32], dx: i32, dy: i32, clip: (i32, i32, i32, i32)) {
        let (cx0, cy0, cx1, cy1) = clip;
        let y_start = 0.max(cy0 - dy);
        let y_end = (self.h as i32).min(cy1 - dy);
        let x_start = 0.max(cx0 - dx);
        let x_end = (self.w as i32).min(cx1 - dx);
        for sy in y_start..y_end {
            let row = (dy + sy) as usize * WIN_W;
            let src_row = sy as usize * self.w;
            for sx in x_start..x_end {
                let [r, g, b, a] = self.px[src_row + sx as usize];
                if a == 0 {
                    continue;
                }
                let dst_idx = row + (dx + sx) as usize;
                if a == 255 {
                    buf[dst_idx] = rgb(r, g, b);
                } else {
                    buf[dst_idx] = blend_rgba(buf[dst_idx], [r, g, b], a);
                }
            }
        }
    }
}

#[inline]
fn rgb(r: u8, g: u8, b: u8) -> u32 {
    ((r as u32) << 16) | ((g as u32) << 8) | (b as u32)
}

#[inline]
fn rgb_arr(c: [u8; 3]) -> u32 {
    rgb(c[0], c[1], c[2])
}

#[inline]
fn lerp_col(a: [u8; 3], b: [u8; 3], t: f64) -> [u8; 3] {
    let t = t.clamp(0.0, 1.0);
    [
        (a[0] as f64 + (b[0] as f64 - a[0] as f64) * t).round() as u8,
        (a[1] as f64 + (b[1] as f64 - a[1] as f64) * t).round() as u8,
        (a[2] as f64 + (b[2] as f64 - a[2] as f64) * t).round() as u8,
    ]
}

#[inline]
fn blend_rgba(dst: u32, src: [u8; 3], alpha: u8) -> u32 {
    let a = alpha as u32;
    let inv = 255 - a;
    let dr = (dst >> 16) & 0xFF;
    let dg = (dst >> 8) & 0xFF;
    let db = dst & 0xFF;
    let r = (src[0] as u32 * a + dr * inv) / 255;
    let g = (src[1] as u32 * a + dg * inv) / 255;
    let b = (src[2] as u32 * a + db * inv) / 255;
    (r << 16) | (g << 8) | b
}

#[inline]
fn bbc_colour(byte: u8) -> [u8; 3] {
    let idx = (((byte >> 6) & 2) | ((byte >> 3) & 1)) as usize;
    BBC_COLOURS[idx]
}

pub fn wheel_angle(m: &[u8; 65536]) -> f64 {
    let lo = m[S::steeringLo];
    let mut a = ((m[S::steeringHi] as usize) << 1) | ((lo >> 7) as usize);
    if a > 60 {
        a = 60;
    }
    let angle = if a < 38 {
        (a as f64)
            .atan2(m[S::wheelPixels + a] as f64)
            .to_degrees()
    } else {
        let b = 76 - a;
        90.0 - (b as f64)
            .atan2(m[S::wheelPixels + b] as f64)
            .to_degrees()
    };
    if (lo & 1) != 0 { -angle } else { angle }
}

#[derive(Clone, Copy)]
struct Rect {
    x: i32,
    y: i32,
    w: i32,
    h: i32,
}

impl Rect {
    fn right(self) -> i32 {
        self.x + self.w
    }
    fn bottom(self) -> i32 {
        self.y + self.h
    }
    fn cx(self) -> i32 {
        self.x + self.w / 2
    }
    fn cy(self) -> i32 {
        self.y + self.h / 2
    }
    fn union(self, other: Self) -> Self {
        let x0 = self.x.min(other.x);
        let y0 = self.y.min(other.y);
        let x1 = self.right().max(other.right());
        let y1 = self.bottom().max(other.bottom());
        Self {
            x: x0,
            y: y0,
            w: (x1 - x0).max(0),
            h: (y1 - y0).max(0),
        }
    }
}

pub struct HiResRenderer {
    dash_base: RgbaImage,
    dash_glass: RgbaImage,
    dash_lamp: RgbaImage,
    wheel_square: RgbaImage,
    ux: f64,
    uy: f64,
}

impl Default for HiResRenderer {
    fn default() -> Self {
        Self::new()
    }
}

impl HiResRenderer {
    pub fn new() -> Self {
        let ux = WIN_W as f64 / VIEW_W;
        let uy = PIC_H as f64 / VIEW_H;
        let dash_base = RgbaImage::from_png(DASH_BASE_PNG).scaled_bilinear(WIN_W, PIC_H);
        let dash_glass = RgbaImage::from_png(DASH_GLASS_PNG).scaled_bilinear(WIN_W, PIC_H);
        let dash_lamp = RgbaImage::from_png(DASH_LAMP_PNG).scaled_bilinear(WIN_W, PIC_H);
        let wheel_raw = RgbaImage::from_png(WHEEL_PNG);
        let k = ux / LAYOUT_SCALE;
        let ws_w = (wheel_raw.w as f64 * k).round().max(1.0) as usize;
        let ws_h = (wheel_raw.h as f64 * k).round().max(1.0) as usize;
        let wheel_square = wheel_raw.scaled_bilinear(ws_w, ws_h);
        Self {
            dash_base,
            dash_glass,
            dash_lamp,
            wheel_square,
            ux,
            uy,
        }
    }

    pub fn render(&self, g: &GameState, mos_font: &[u8], buf: &mut [u32]) {
        let ux = self.ux;
        let uy = self.uy;
        let s = &g.scene_shown;
        let horizon_y = (159.0 - if s.horizon != 0 { s.horizon as f64 } else { 60.0 }) * uy;
        let clip = (0, 0, WIN_W as i32, PIC_H as i32);

        Self::draw_sky(buf, horizon_y);
        Self::draw_ground(buf, horizon_y);

        if s.fence {
            fill_rect(
                buf,
                0,
                (TEXT_LINES * uy).round() as i32,
                WIN_W as i32,
                (horizon_y - TEXT_LINES * uy).round().max(0.0) as i32,
                rgb_arr(FENCE_COL),
                clip,
            );
        } else {
            let on_road = !(g.scr[S::leftSurface] == 0xFF && g.scr[S::rightSurface] == 0xFF);
            Self::draw_track(buf, ux, uy, s, on_road, clip);
            Self::draw_objects(buf, ux, uy, s, &g.m, clip);
        }

        self.draw_dashboard(buf, ux, uy, s, &g.m, mos_font, clip);
        Self::draw_text(buf, ux, uy, s, mos_font, clip);
    }

    fn draw_sky(buf: &mut [u32], horizon_y: f64) {
        let hy = horizon_y.ceil().clamp(0.0, PIC_H as f64) as usize;
        let bands = 48usize;
        for y in 0..hy {
            let band = ((y as f64 / horizon_y.max(1.0)) * bands as f64)
                .floor()
                .clamp(0.0, (bands - 1) as f64);
            let t = (band / (bands - 1) as f64).powf(1.6);
            let col = rgb_arr(lerp_col(SKY_TOP, SKY_HORIZON, t));
            let row = y * WIN_W;
            buf[row..row + WIN_W].fill(col);
        }
    }

    fn draw_ground(buf: &mut [u32], horizon_y: f64) {
        let y0 = horizon_y.floor().clamp(0.0, PIC_H as f64) as usize;
        let span = (PIC_H as f64 - horizon_y).max(1.0);
        let bands = 32usize;
        for y in y0..PIC_H {
            let band = (((y as f64 - horizon_y) / span) * bands as f64)
                .floor()
                .clamp(0.0, (bands - 1) as f64);
            let t = band / (bands - 1) as f64;
            let col = rgb_arr(lerp_col(GRASS_FAR, GRASS_NEAR, t));
            let row = y * WIN_W;
            buf[row..row + WIN_W].fill(col);
        }
    }

    fn extended(pts: &[(f64, f64, bool)]) -> Vec<(f64, f64, bool)> {
        let mut out = pts.to_vec();
        if out.len() >= 2 {
            let (y0, l0, _) = out[out.len() - 2];
            let (y1, l1, d1) = out[out.len() - 1];
            if l1 < l0 && l1 > -60.0 {
                let t = (l1 - (-60.0)) / (l0 - l1);
                out.push((y1 + (y1 - y0) * t, -60.0, d1));
            }
        }
        out
    }

    fn yaw_at(pts: &[(f64, f64, bool)], line: f64) -> Option<f64> {
        for w in pts.windows(2) {
            let (y0, l0, _) = w[0];
            let (y1, l1, _) = w[1];
            if l0.min(l1) <= line && line <= l0.max(l1) {
                return Some(if (l0 - l1).abs() < 1e-9 {
                    y0
                } else {
                    y0 + (y1 - y0) * (line - l0) / (l1 - l0)
                });
            }
        }
        None
    }

    fn draw_track(
        buf: &mut [u32],
        ux: f64,
        uy: f64,
        s: &Scene,
        on_road: bool,
        clip: (i32, i32, i32, i32),
    ) {
        let xy = |yaw: f64, line: f64| -> (f64, f64) {
            ((160.0 + yaw / 32.0) * ux, (159.0 - line) * uy)
        };

        let mut edge1: Option<Vec<(f64, f64, bool)>> = None;
        let mut edge2: Option<Vec<(f64, f64, bool)>> = None;
        for e in &s.edges {
            if e.points.is_empty() {
                continue;
            }
            let raw: Vec<(f64, f64, bool)> = e
                .points
                .iter()
                // The line is a signed byte (MapSegmentsToLines: 80 to 127
                // is above the view, 128 and over below its bottom, under
                // the car, as when the car runs wide)
                .map(|p| (p.yaw as f64, p.pitch as i8 as f64, p.drawn))
                .collect();
            if e.kind == 1 {
                edge1 = Some(Self::extended(&raw));
            } else if e.kind == 2 {
                edge2 = Some(Self::extended(&raw));
            }
        }
        let (Some(e1), Some(e2)) = (edge1, edge2) else {
            return;
        };

        // Kerbs along both inner edges
        for (inner, other) in [(&e1, &e2), (&e2, &e1)] {
            let mut band: Vec<Option<(f64, f64, f64)>> = Vec::with_capacity(inner.len());
            for &(yaw, line, drawn) in inner {
                if !drawn {
                    band.push(None);
                    continue;
                }
                let Some(across) = Self::yaw_at(other, line) else {
                    band.push(None);
                    continue;
                };
                let outward = if across > yaw { -1.0 } else { 1.0 };
                band.push(Some((yaw, yaw + outward * (across - yaw).abs() * KERB_SHARE, line)));
            }
            for (k, w) in band.windows(2).enumerate() {
                if let (Some(a), Some(b)) = (w[0], w[1]) {
                    let quad = [
                        xy(a.0, a.2),
                        xy(b.0, b.2),
                        xy(b.1, b.2),
                        xy(a.1, a.2),
                    ];
                    let col = if k % 2 != 0 { KERB_RED } else { KERB_WHITE };
                    fill_polygon(buf, &quad, |_| rgb_arr(col), clip);
                }
            }
        }

        let left: Vec<(f64, f64)> = e1.iter().map(|&(y, l, _)| xy(y, l)).collect();
        let right: Vec<(f64, f64)> = e2.iter().map(|&(y, l, _)| xy(y, l)).collect();

        let mut shape = left.clone();
        if on_road {
            let lx = left.last().map(|p| p.0).unwrap_or(0.0).min(0.0);
            let rx = right
                .last()
                .map(|p| p.0)
                .unwrap_or(WIN_W as f64)
                .max(WIN_W as f64);
            shape.push((lx, PIC_H as f64 + 2.0));
            shape.push((rx, PIC_H as f64 + 2.0));
        }
        shape.extend(right.iter().rev().copied());
        if shape.len() >= 3 {
            fill_polygon(
                buf,
                &shape,
                |y| {
                    let t = ((y as f64 / PIC_H as f64 - 0.35) / 0.65).clamp(0.0, 1.0);
                    rgb_arr(lerp_col(ROAD_FAR, ROAD_NEAR, t))
                },
                clip,
            );
        }

        let line_col = rgb(240, 240, 236);
        for pts in [&left, &right] {
            for w in pts.windows(2) {
                draw_line(
                    buf,
                    w[0].0.round() as i32,
                    w[0].1.round() as i32,
                    w[1].0.round() as i32,
                    w[1].1.round() as i32,
                    1,
                    line_col,
                    clip,
                );
            }
        }
    }

    fn driver_colour(o: &DrawnObject, m: &[u8; 65536]) -> [u8; 3] {
        let mut n = o.number as usize;
        if (20..=22).contains(&n) {
            let ahead = m[S::positionAhead] as usize;
            n = m[S::driversInOrder + ahead] as usize;
        }
        BBC_COLOURS[n & 3]
    }

    fn spans(o: &DrawnObject, ux: f64, uy: f64) -> Vec<(Rect, u8)> {
        let mut out = Vec::new();
        let shift = if o.x >= 200 { 256 } else { 0 };
        for part in &o.parts {
            if part.bottom_line > part.top_line {
                continue;
            }
            let y0 = (159.0 - part.top_line as f64) * uy;
            let y1 = (159.0 - part.bottom_line as f64 + 1.0) * uy;
            if y1 - y0 < 1.0 {
                continue;
            }
            let mut x = part.left_col - shift;
            let mut colour = part.fill_byte;
            let mut pieces = Vec::new();
            for &(at, after) in &part.extra_edges {
                pieces.push((x, at - shift, colour));
                x = at - shift;
                colour = after;
            }
            pieces.push((x, part.right_col - shift, colour));
            for (a, b, byte) in pieces {
                let mut x0 = 2.0 * a as f64 * ux;
                let mut x1 = 2.0 * b as f64 * ux;
                if x0 > x1 {
                    std::mem::swap(&mut x0, &mut x1);
                }
                if x1 - x0 >= 1.0 {
                    out.push((
                        Rect {
                            x: x0.round() as i32,
                            y: y0.round() as i32,
                            w: (x1 - x0).round().max(1.0) as i32,
                            h: (y1 - y0).round().max(1.0) as i32,
                        },
                        byte,
                    ));
                }
            }
        }
        out
    }

    fn union_box(spans: &[(Rect, u8)]) -> Rect {
        let mut r = spans[0].0;
        for (rect, _) in spans.iter().skip(1) {
            r = r.union(*rect);
        }
        r
    }

    fn draw_objects(
        buf: &mut [u32],
        ux: f64,
        uy: f64,
        s: &Scene,
        m: &[u8; 65536],
        clip: (i32, i32, i32, i32),
    ) {
        let mut near: Vec<(Rect, u8)> = Vec::new();
        for o in &s.objects {
            let spans = Self::spans(o, ux, uy);
            if o.kind <= 3 {
                near.extend(spans);
                if o.kind == 3 && !near.is_empty() {
                    let b = Self::union_box(&near);
                    Self::car_art(buf, b, Self::driver_colour(o, m), false, clip);
                    near.clear();
                }
                continue;
            }
            if !near.is_empty() {
                let b = Self::union_box(&near);
                Self::car_art(buf, b, Self::driver_colour(o, m), false, clip);
                near.clear();
            }
            if spans.is_empty() {
                continue;
            }
            if o.kind <= 5 {
                let b = Self::union_box(&spans);
                Self::car_art(buf, b, Self::driver_colour(o, m), false, clip);
            } else if o.kind == 6 {
                Self::marker(buf, &spans, clip);
            } else {
                Self::sign(buf, &spans, o.kind, clip);
            }
        }
        if !near.is_empty() {
            let b = Self::union_box(&near);
            Self::car_art(buf, b, BBC_COLOURS[1], false, clip);
        }
    }

    fn shade(buf: &mut [u32], r: Rect, colour: [u8; 3], clip: (i32, i32, i32, i32)) {
        if r.w <= 0 || r.h <= 0 {
            return;
        }
        let light = lerp_col(colour, [255, 255, 255], 0.22);
        let dark = lerp_col(colour, [0, 0, 0], 0.3);
        fill_rect(buf, r.x, r.y, r.w, r.h, rgb_arr(dark), clip);
        let dx = (r.w / 4).min(1);
        let dy = (r.h / 4).min(1);
        let iw = (r.w - 2 * dx).max(0);
        let ih = (r.h - 2 * dy).max(0);
        fill_rect(buf, r.x + dx, r.y + dy, iw, ih, rgb_arr(colour), clip);
        if ih >= 3 {
            fill_rect(buf, r.x + dx, r.y + dy, iw, (ih / 3).max(1), rgb_arr(light), clip);
        }
    }

    fn tyre(buf: &mut [u32], r: Rect, clip: (i32, i32, i32, i32)) {
        if r.w < 1 || r.h < 1 {
            return;
        }
        fill_rect(buf, r.x, r.y, r.w, r.h, rgb(22, 22, 24), clip);
        if r.w >= 5 && r.h >= 5 {
            fill_rect(
                buf,
                r.x + r.w / 6,
                r.y + 1,
                r.w - r.w / 3,
                (r.h / 6).max(1),
                rgb(58, 58, 62),
                clip,
            );
        }
    }

    fn helmet(buf: &mut [u32], r: Rect, clip: (i32, i32, i32, i32)) {
        if r.w < 1 || r.h < 1 {
            return;
        }
        fill_ellipse(buf, r, rgb(236, 200, 40), clip);
        if r.h >= 4 {
            let visor = Rect {
                x: r.x + r.w / 5,
                y: r.y + r.h / 3,
                w: (r.w * 3 / 5).max(1),
                h: (r.h / 3).max(1),
            };
            fill_ellipse(buf, visor, rgb(30, 30, 36), clip);
        }
    }

    fn car_art(
        buf: &mut [u32],
        box_r: Rect,
        colour: [u8; 3],
        front: bool,
        clip: (i32, i32, i32, i32),
    ) {
        let body = if colour == BBC_COLOURS[0] {
            [40, 40, 48]
        } else {
            colour
        };
        let (w, h) = (box_r.w, box_r.h);
        if w < 6 || h < 4 {
            fill_rect(buf, box_r.x, box_r.y, w, h, rgb_arr(body), clip);
            return;
        }
        let fx = |f: f64| box_r.x + (w as f64 * f).round() as i32;
        let fy = |f: f64| box_r.y + (h as f64 * f).round() as i32;
        let rw = |f: f64| (w as f64 * f).round() as i32;
        let rh = |f: f64| (h as f64 * f).round() as i32;

        if !front {
            Self::tyre(buf, Rect { x: fx(0.14), y: fy(0.36), w: rw(0.17), h: rh(0.34) }, clip);
            Self::tyre(buf, Rect { x: fx(0.69), y: fy(0.36), w: rw(0.17), h: rh(0.34) }, clip);
            let tub = Rect { x: fx(0.3), y: fy(0.34), w: rw(0.4), h: rh(0.5) };
            Self::shade(buf, tub, body, clip);
            let cover = Rect { x: fx(0.4), y: fy(0.24), w: rw(0.2), h: rh(0.2) };
            Self::shade(buf, cover, body, clip);
            Self::helmet(buf, Rect { x: fx(0.42), y: fy(0.2), w: rw(0.16), h: rh(0.17) }, clip);
            let gear = Rect { x: fx(0.36), y: fy(0.66), w: rw(0.28), h: rh(0.22) };
            fill_rect(buf, gear.x, gear.y, gear.w, gear.h, rgb(52, 52, 58), clip);
            fill_circle(
                buf,
                box_r.cx(),
                fy(0.8),
                ((w.min(h) as f64 * 0.035).round() as i32).max(1),
                rgb(230, 40, 30),
                clip,
            );
            Self::tyre(buf, Rect { x: box_r.x, y: fy(0.42), w: rw(0.27), h: rh(0.58) }, clip);
            Self::tyre(buf, Rect { x: fx(0.73), y: fy(0.42), w: rw(0.27), h: rh(0.58) }, clip);
            fill_rect(buf, fx(0.47), fy(0.1), rw(0.06), rh(0.2), rgb(36, 36, 40), clip);
            let wing = Rect { x: fx(0.12), y: box_r.y, w: rw(0.76), h: rh(0.13).max(2) };
            let wing_col = if colour == BBC_COLOURS[0] {
                [210, 210, 206]
            } else {
                body
            };
            Self::shade(buf, wing, wing_col, clip);
            let ew = rw(0.04).max(1);
            for ex in [wing.x, wing.right() - ew] {
                fill_rect(buf, ex, wing.y - (wing.h / 2).max(1), ew, wing.h * 2, rgb(28, 28, 30), clip);
            }
        } else {
            for ex in [box_r.x, fx(0.78)] {
                Self::tyre(buf, Rect { x: ex, y: fy(0.3), w: rw(0.22), h: rh(0.5) }, clip);
            }
            let nose = Rect { x: fx(0.38), y: fy(0.3), w: rw(0.24), h: rh(0.55) };
            Self::shade(buf, nose, body, clip);
            Self::helmet(buf, Rect { x: fx(0.41), y: fy(0.12), w: rw(0.18), h: rh(0.25) }, clip);
            let wing = Rect { x: fx(0.06), y: fy(0.78), w: rw(0.88), h: rh(0.14).max(2) };
            let wing_col = if colour == BBC_COLOURS[0] {
                [210, 210, 206]
            } else {
                body
            };
            Self::shade(buf, wing, wing_col, clip);
        }
    }

    fn marker(buf: &mut [u32], spans: &[(Rect, u8)], clip: (i32, i32, i32, i32)) {
        for &(r, byte) in spans {
            let mut c = bbc_colour(byte);
            if c == BBC_COLOURS[0] {
                c = [70, 70, 74];
            }
            Self::shade(buf, r, c, clip);
        }
    }

    fn sign(buf: &mut [u32], spans: &[(Rect, u8)], kind: u8, clip: (i32, i32, i32, i32)) {
        let Some((board, _)) = spans.iter().max_by_key(|(r, _)| r.w * r.h).copied() else {
            return;
        };
        for &(r, byte) in spans {
            if r.x == board.x && r.y == board.y && r.w == board.w && r.h == board.h {
                continue;
            }
            if r.w <= (board.w / 5).max(3) {
                fill_rect(buf, r.x, r.y, r.w, r.h, rgb(120, 122, 128), clip);
                draw_line(buf, r.x, r.y, r.x, r.bottom(), 1, rgb(170, 172, 178), clip);
            } else {
                Self::shade(buf, r, bbc_colour(byte), clip);
            }
        }
        if kind == 8 {
            fill_rect(buf, board.x, board.y, board.w, board.h, rgb(240, 240, 236), clip);
            let n = 6;
            let cw = board.w as f64 / n as f64;
            let rows = ((n as f64 * board.h as f64 / board.w.max(1) as f64).round() as i32).max(1);
            let ch = board.h as f64 / rows as f64;
            for i in 0..n {
                for j in 0..rows {
                    if (i + j) % 2 != 0 {
                        fill_rect(
                            buf,
                            board.x + (i as f64 * cw).round() as i32,
                            board.y + (j as f64 * ch).round() as i32,
                            cw.ceil() as i32,
                            ch.ceil() as i32,
                            rgb(20, 20, 20),
                            clip,
                        );
                    }
                }
            }
            return;
        }
        fill_rect(buf, board.x, board.y, board.w, board.h, rgb(244, 244, 240), clip);
        let bw = (board.h / 10).max(1);
        let red = rgb(200, 30, 28);
        fill_rect(buf, board.x, board.y, board.w, bw, red, clip);
        fill_rect(buf, board.x, board.bottom() - bw, board.w, bw, red, clip);
        fill_rect(buf, board.x, board.y, bw, board.h, red, clip);
        fill_rect(buf, board.right() - bw, board.y, bw, board.h, red, clip);

        if board.w < 8 || board.h < 6 {
            return;
        }
        let cx = board.cx() as f64;
        let cy = board.cy() as f64;
        let w = board.w as f64 * 0.32;
        let h = board.h as f64 * 0.3;
        let t = (board.h as f64 / 9.0).round().max(1.0) as i32;
        let ink = rgb(20, 20, 24);
        if kind == 11 || kind == 12 {
            let d = if kind == 11 { 1.0 } else { -1.0 };
            let p0 = ((cx - d * w).round() as i32, (cy + h).round() as i32);
            let p1 = ((cx - d * w).round() as i32, (cy - h * 0.2).round() as i32);
            let p2 = ((cx + d * w * 0.5).round() as i32, (cy - h * 0.2).round() as i32);
            draw_line(buf, p0.0, p0.1, p1.0, p1.1, t, ink, clip);
            draw_line(buf, p1.0, p1.1, p2.0, p2.1, t, ink, clip);
            fill_polygon(
                buf,
                &[
                    (cx + d * w * 0.5, cy - h * 0.75),
                    (cx + d * w * 1.1, cy - h * 0.2),
                    (cx + d * w * 0.5, cy + h * 0.35),
                ],
                |_| ink,
                clip,
            );
        } else if kind == 10 {
            let p0 = ((cx - w * 0.3).round() as i32, (cy + h).round() as i32);
            let p1 = ((cx - w * 0.3).round() as i32, (cy + h * 0.3).round() as i32);
            let p2 = ((cx + w * 0.3).round() as i32, (cy - h * 0.1).round() as i32);
            let p3 = ((cx + w * 0.3).round() as i32, (cy - h * 0.55).round() as i32);
            draw_line(buf, p0.0, p0.1, p1.0, p1.1, t, ink, clip);
            draw_line(buf, p1.0, p1.1, p2.0, p2.1, t, ink, clip);
            draw_line(buf, p2.0, p2.1, p3.0, p3.1, t, ink, clip);
            fill_polygon(
                buf,
                &[
                    (cx + w * 0.3 - w * 0.45, cy - h * 0.5),
                    (cx + w * 0.3 + w * 0.45, cy - h * 0.5),
                    (cx + w * 0.3, cy - h * 1.1),
                ],
                |_| ink,
                clip,
            );
        } else if kind == 7 {
            draw_line(
                buf,
                cx.round() as i32,
                (cy + h).round() as i32,
                cx.round() as i32,
                (cy - h * 0.4).round() as i32,
                t,
                ink,
                clip,
            );
            fill_polygon(
                buf,
                &[
                    (cx - w * 0.45, cy - h * 0.35),
                    (cx + w * 0.45, cy - h * 0.35),
                    (cx, cy - h * 1.05),
                ],
                |_| ink,
                clip,
            );
        }
    }

    fn draw_dashboard(
        &self,
        buf: &mut [u32],
        ux: f64,
        uy: f64,
        s: &Scene,
        m: &[u8; 65536],
        mos_font: &[u8],
        clip: (i32, i32, i32, i32),
    ) {
        self.dash_base.blit_onto(buf, 0, 0, clip);
        // The red lamp above the rev counter is lit while computer assisted
        // steering is on (configAssist), as the BBC dashboard's mark under the 12
        if m[S::configAssist] & 0x80 != 0 {
            self.dash_lamp.blit_onto(buf, 0, 0, clip);
        }

        // Rev needle
        // (with the engine off it reads the true revs below 30: zero when
        // stopped, a flicker while the starter turns it over; the BBC needle
        // stops at 30, as its line routine cannot draw lower down cleanly)
        let mut revs = m[S::revCount] as f64;
        if m[S::engineStatus] & 0x80 != 0 {
            revs = revs.max(30.0);
        }
        let a = ((revs * 0.75 - 76.0).rem_euclid(152.0)) * 2.0 * PI / 152.0;
        let (px, py) = (160.0, 175.0);
        let length = 28.38;
        let (sx, sy) = (a.sin(), -a.cos());
        let tip_x = ((px + length * sx) * ux).round() as i32;
        let tip_y = ((py + length * sy) * uy).round() as i32;
        let tail_x = ((px - length * 0.22 * sx) * ux).round() as i32;
        let tail_y = ((py - length * 0.22 * sy) * uy).round() as i32;
        let width = (0.9 * ux).round().max(2.0) as i32;
        draw_line(buf, tail_x + 2, tail_y + 3, tip_x + 2, tip_y + 3, width, rgb(0, 0, 0), clip);
        draw_line(buf, tail_x, tail_y, tip_x, tip_y, width, rgb(242, 100, 24), clip);

        Self::draw_mirrors(buf, ux, uy, s, m);
        self.dash_glass.blit_onto(buf, 0, 0, clip);

        // Gear number (0=R, 1=N, 2..6=1..5)
        let gear = m[S::gearNumber];
        let ch = match gear {
            0 => b'R',
            1 => b'N',
            g => b'0' + (g.saturating_sub(1)).min(9),
        };
        let gx = (280.0 * ux).round() as i32;
        let gy = (194.0 * uy).round() as i32;
        draw_char_scaled(buf, mos_font, ch, gx - 12, gy - 12, 3, rgb(22, 22, 24), clip);

        // Steering wheel rotated by wheel_angle(m) at square scale, then stretched by uy/ux
        let turn_rad = wheel_angle(m).to_radians();
        self.blit_rotated_wheel(buf, turn_rad, 160.0 * ux, 232.0 * uy, uy / ux, clip);
    }

    fn blit_rotated_wheel(
        &self,
        buf: &mut [u32],
        angle_rad: f64,
        cx_dst: f64,
        cy_dst: f64,
        y_stretch: f64,
        clip: (i32, i32, i32, i32),
    ) {
        let src = &self.wheel_square;
        let scx = src.w as f64 * 0.5;
        let scy = src.h as f64 * 0.5;
        let cos_a = angle_rad.cos();
        let sin_a = angle_rad.sin();
        let bound_rx = (scx * cos_a.abs() + scy * sin_a.abs()).ceil() as i32;
        let bound_ry = ((scx * sin_a.abs() + scy * cos_a.abs()) * y_stretch).ceil() as i32;

        let x0 = ((cx_dst as i32) - bound_rx).max(clip.0);
        let x1 = ((cx_dst as i32) + bound_rx + 1).min(clip.2);
        let y0 = ((cy_dst as i32) - bound_ry).max(clip.1);
        let y1 = ((cy_dst as i32) + bound_ry + 1).min(clip.3);

        for dy in y0..y1 {
            let oy = (dy as f64 - cy_dst) / y_stretch;
            let row = dy as usize * WIN_W;
            for dx in x0..x1 {
                let ox = dx as f64 - cx_dst;
                let sx = (ox * cos_a + oy * sin_a + scx).round() as isize;
                let sy = (-ox * sin_a + oy * cos_a + scy).round() as isize;
                if sx >= 0 && sx < src.w as isize && sy >= 0 && sy < src.h as isize {
                    let [r, g, b, a] = src.px[sy as usize * src.w + sx as usize];
                    if a == 0 {
                        continue;
                    }
                    let idx = row + dx as usize;
                    buf[idx] = if a == 255 {
                        rgb(r, g, b)
                    } else {
                        blend_rgba(buf[idx], [r, g, b], a)
                    };
                }
            }
        }
    }

    fn draw_mirrors(buf: &mut [u32], ux: f64, uy: f64, s: &Scene, m: &[u8; 65536]) {
        let behind = BBC_COLOURS[(m[S::driversInOrder + m[S::positionBehind] as usize] & 3) as usize];
        for seg in 0..6u8 {
            let Some(Some((first, last))) = s.mirrors.get(&seg).copied() else {
                continue;
            };
            let start = m[S::startMirror + seg as usize];
            let end = m[S::endMirror + seg as usize];
            let lo = start.min(end) as f64;
            let hi = start.max(end) as f64;
            if hi <= lo {
                continue;
            }
            let (gx, gy, gw, gh) = if seg < 3 {
                (6.2, 134.2, 28.6, 18.6)
            } else {
                (285.2, 134.2, 28.6, 18.6)
            };
            let third = if seg < 3 { seg } else { seg - 3 } as f64;
            let glass = Rect {
                x: (gx * ux).round() as i32,
                y: (gy * uy).round() as i32,
                w: (gw * ux).round() as i32,
                h: (gh * uy).round() as i32,
            };
            let f0 = ((first.min(last) as f64 - lo) / (hi - lo)).clamp(0.0, 1.0);
            let f1 = ((first.max(last) as f64 - lo) / (hi - lo)).clamp(0.0, 1.0);
            if f1 - f0 < 0.05 {
                continue;
            }
            let cx = glass.x as f64 + glass.w as f64 * (third + 0.5) / 3.0;
            let ch = glass.h as f64 * (f1 - f0);
            let cw = (glass.w as f64 / 3.0 * 1.4).min(ch * 2.0);
            let bottom = glass.y as f64 + glass.h as f64 * (0.55 + (f1 - f0) * 0.45);
            let car = Rect {
                x: (cx - cw * 0.5).round() as i32,
                y: (bottom - ch).round() as i32,
                w: cw.round().max(1.0) as i32,
                h: ch.round().max(1.0) as i32,
            };
            let mclip = (glass.x, glass.y, glass.right(), glass.bottom());
            Self::car_art(buf, car, behind, true, mclip);
        }
    }

    fn draw_text(
        buf: &mut [u32],
        ux: f64,
        uy: f64,
        s: &Scene,
        mos_font: &[u8],
        clip: (i32, i32, i32, i32),
    ) {
        let mut rows: Vec<u8> = s.text.keys().map(|&(_, r)| r).collect();
        rows.sort_unstable();
        rows.dedup();
        let col_rgb = rgb_arr(TEXT_COL);
        for (i, &row) in rows.iter().take(2).enumerate() {
            let py = ((2.0 + 10.0 * i as f64) * uy).round() as i32;
            for col in 0..40u8 {
                let code = s.text.get(&(col, row)).copied().unwrap_or(b' ');
                if (32..127).contains(&code) && code != b' ' {
                    let px = ((4.0 + col as f64 * 7.8) * ux).round() as i32;
                    draw_char_scaled(buf, mos_font, code, px, py, 2, col_rgb, clip);
                }
            }
        }
    }
}

fn draw_char_scaled(
    buf: &mut [u32],
    mos_font: &[u8],
    ch: u8,
    dx: i32,
    dy: i32,
    scale: i32,
    col: u32,
    clip: (i32, i32, i32, i32),
) {
    if !(32..127).contains(&ch) {
        return;
    }
    let glyph = &mos_font[(ch as usize - 32) * 8..][..8];
    for (row_idx, &bits) in glyph.iter().enumerate() {
        for bit in 0..8 {
            if (bits & (0x80 >> bit)) != 0 {
                fill_rect(
                    buf,
                    dx + (bit as i32) * scale,
                    dy + (row_idx as i32) * scale,
                    scale,
                    scale,
                    col,
                    clip,
                );
            }
        }
    }
}

fn fill_rect(
    buf: &mut [u32],
    x: i32,
    y: i32,
    w: i32,
    h: i32,
    col: u32,
    clip: (i32, i32, i32, i32),
) {
    let x0 = x.max(clip.0);
    let y0 = y.max(clip.1);
    let x1 = (x + w).min(clip.2);
    let y1 = (y + h).min(clip.3);
    if x0 >= x1 || y0 >= y1 {
        return;
    }
    for py in y0..y1 {
        let row = py as usize * WIN_W;
        buf[row + x0 as usize..row + x1 as usize].fill(col);
    }
}

fn fill_circle(
    buf: &mut [u32],
    cx: i32,
    cy: i32,
    r: i32,
    col: u32,
    clip: (i32, i32, i32, i32),
) {
    let r2 = r * r;
    for dy in -r..=r {
        let py = cy + dy;
        if py < clip.1 || py >= clip.3 {
            continue;
        }
        let row = py as usize * WIN_W;
        for dx in -r..=r {
            if dx * dx + dy * dy <= r2 {
                let px = cx + dx;
                if px >= clip.0 && px < clip.2 {
                    buf[row + px as usize] = col;
                }
            }
        }
    }
}

fn fill_ellipse(buf: &mut [u32], r: Rect, col: u32, clip: (i32, i32, i32, i32)) {
    let rx = (r.w as f64 * 0.5).max(0.5);
    let ry = (r.h as f64 * 0.5).max(0.5);
    let cx = r.x as f64 + rx;
    let cy = r.y as f64 + ry;
    let y0 = r.y.max(clip.1);
    let y1 = r.bottom().min(clip.3);
    let x0 = r.x.max(clip.0);
    let x1 = r.right().min(clip.2);
    for py in y0..y1 {
        let ny = (py as f64 + 0.5 - cy) / ry;
        let ny2 = ny * ny;
        if ny2 > 1.0 {
            continue;
        }
        let row = py as usize * WIN_W;
        for px in x0..x1 {
            let nx = (px as f64 + 0.5 - cx) / rx;
            if nx * nx + ny2 <= 1.0 {
                buf[row + px as usize] = col;
            }
        }
    }
}

fn draw_line(
    buf: &mut [u32],
    x0: i32,
    y0: i32,
    x1: i32,
    y1: i32,
    width: i32,
    col: u32,
    clip: (i32, i32, i32, i32),
) {
    let dx = (x1 - x0) as f64;
    let dy = (y1 - y0) as f64;
    let steps = dx.abs().max(dy.abs()).ceil().max(1.0) as i32;
    let r = (width / 2).max(0);
    for s in 0..=steps {
        let t = s as f64 / steps as f64;
        let x = (x0 as f64 + dx * t).round() as i32;
        let y = (y0 as f64 + dy * t).round() as i32;
        if r == 0 {
            if x >= clip.0 && x < clip.2 && y >= clip.1 && y < clip.3 {
                buf[y as usize * WIN_W + x as usize] = col;
            }
        } else {
            fill_circle(buf, x, y, r, col, clip);
        }
    }
}

fn fill_polygon<F: Fn(i32) -> u32>(
    buf: &mut [u32],
    pts: &[(f64, f64)],
    col_fn: F,
    clip: (i32, i32, i32, i32),
) {
    if pts.len() < 3 {
        return;
    }
    let mut min_y = f64::INFINITY;
    let mut max_y = f64::NEG_INFINITY;
    for &(_, y) in pts {
        min_y = min_y.min(y);
        max_y = max_y.max(y);
    }
    let y0 = (min_y.floor() as i32).max(clip.1);
    let y1 = (max_y.ceil() as i32).min(clip.3 - 1);
    let n = pts.len();
    let mut xs = Vec::with_capacity(8);
    for py in y0..=y1 {
        let fy = py as f64 + 0.5;
        xs.clear();
        for i in 0..n {
            let (x0, y0p) = pts[i];
            let (x1, y1p) = pts[(i + 1) % n];
            if (y0p <= fy && y1p > fy) || (y1p <= fy && y0p > fy) {
                let x = x0 + (fy - y0p) * (x1 - x0) / (y1p - y0p);
                xs.push(x);
            }
        }
        if xs.len() < 2 {
            continue;
        }
        xs.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
        let col = col_fn(py);
        let row = py as usize * WIN_W;
        for pair in xs.chunks_exact(2) {
            let sx0 = (pair[0].ceil() as i32).max(clip.0);
            let sx1 = (pair[1].floor() as i32).min(clip.2 - 1);
            if sx0 <= sx1 {
                buf[row + sx0 as usize..=row + sx1 as usize].fill(col);
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Hi-Res 4-cylinder engine synthesizer (from PYTHON/hires/engine_sound.py)
// ---------------------------------------------------------------------------

const SYNTH_RATE: f64 = 22050.0;
const MIN_RPM: f64 = 700.0;
const MAX_RPM: f64 = 11000.0;
const BANDS: usize = 26;

const RESONANCES: [(f64, f64, f64, f64); 6] = [
    (95.0, 0.90, 1.00, 60.0),
    (210.0, 1.00, 0.70, 95.0),
    (430.0, 0.80, 0.34, 150.0),
    (880.0, 0.62, 0.16, 260.0),
    (1750.0, 0.40, 0.07, 420.0),
    (3100.0, 0.22, 0.03, 700.0),
];
const CYLINDERS: [(f64, f64); 4] = [
    (1.00, 0.000),
    (0.84, 0.012),
    (0.95, -0.006),
    (0.78, 0.009),
];

fn band_rpm(i: usize) -> f64 {
    MIN_RPM * (MAX_RPM / MIN_RPM).powf(i as f64 / (BANDS - 1) as f64)
}

fn make_table(rpm: f64, load: bool) -> Vec<f64> {
    let cycle = 120.0 / rpm;
    let n = (cycle * SYNTH_RATE).round().max(64.0) as usize;
    let firing = cycle / 4.0;
    let mut table = vec![0.0_f64; n];
    let brightness = (rpm / 6500.0).min(1.0);
    for (cyl, &(strength, late)) in CYLINDERS.iter().enumerate() {
        let t0 = (cyl as f64 + late) * firing;
        for back in 0..3 {
            let start = t0 - back as f64 * cycle;
            for &(f, on_level, off_level, decay) in &RESONANCES {
                let mut level = (if load { on_level } else { off_level }) * strength;
                if f > 600.0 {
                    level *= if load { 0.35 + 0.65 * brightness } else { 0.5 };
                }
                if level * (-decay * back as f64 * cycle).exp() < 0.002 {
                    continue;
                }
                let w = 2.0 * PI * f;
                for (i, slot) in table.iter_mut().enumerate() {
                    let t = i as f64 / SYNTH_RATE - start;
                    if t < 0.0 {
                        continue;
                    }
                    let e = (-decay * t).exp();
                    if e < 0.001 {
                        break;
                    }
                    *slot += level * e * (w * t).sin();
                }
            }
        }
        let width = firing * if load { 0.30 } else { 0.45 };
        for (i, slot) in table.iter_mut().enumerate() {
            let t = (i as f64 / SYNTH_RATE - t0).rem_euclid(cycle);
            if t < width {
                let s = (PI * t / width).sin();
                *slot += strength * if load { 1.1 } else { 0.7 } * s * s;
            } else if t < width * 2.4 {
                let u = (t - width) / (width * 1.4);
                *slot -= strength * 0.45 * (PI * u).sin();
            }
        }
    }
    let mean = table.iter().sum::<f64>() / n as f64;
    let peak = table
        .iter()
        .map(|v| (v - mean).abs())
        .fold(0.0_f64, f64::max)
        .max(1.0);
    table.into_iter().map(|v| (v - mean) / peak).collect()
}

fn make_noise() -> Vec<f64> {
    let n = (1.5 * SYNTH_RATE) as usize;
    let mut rng_state: u32 = 7;
    let mut out = Vec::with_capacity(n);
    let (mut low, mut slow) = (0.0_f64, 0.0_f64);
    for _ in 0..n {
        rng_state = rng_state.wrapping_mul(1664525).wrapping_add(1013904223);
        let x = (rng_state as f64 / u32::MAX as f64) * 2.0 - 1.0;
        low += 0.35 * (x - low);
        slow += 0.02 * (low - slow);
        out.push(low - slow);
    }
    let peak = out.iter().map(|v| v.abs()).fold(0.0_f64, f64::max).max(1.0);
    out.into_iter().map(|v| v / peak).collect()
}

pub struct EngineSynth {
    on: Vec<Vec<f64>>,
    off: Vec<Vec<f64>>,
    noise: Vec<f64>,
    phase: f64,
    noise_pos: usize,
    pub target_rpm: f64,
    pub target_throttle: f64,
    pub active: bool,
    /// The starter motor is turning the engine over (heard while active)
    pub starter_on: bool,
    starter: StarterSynth,
    firing_gain: [f64; 4],
    rng: u32,
}

impl Default for EngineSynth {
    fn default() -> Self {
        Self::new()
    }
}

impl EngineSynth {
    pub fn new() -> Self {
        let on = (0..BANDS).map(|i| make_table(band_rpm(i), true)).collect();
        let off = (0..BANDS).map(|i| make_table(band_rpm(i), false)).collect();
        Self {
            on,
            off,
            noise: make_noise(),
            phase: 0.0,
            noise_pos: 0,
            target_rpm: 0.0,
            target_throttle: 0.0,
            active: false,
            starter_on: false,
            starter: StarterSynth::new(),
            firing_gain: [1.0; 4],
            rng: 11,
        }
    }

    pub fn next_sample(&mut self, sample_rate: f64) -> f32 {
        let crank = if self.active {
            self.starter.next_sample(self.starter_on, sample_rate)
        } else {
            0.0
        };
        if !self.active || self.target_rpm <= 150.0 {
            return crank as f32;
        }
        let r = self.target_rpm.clamp(MIN_RPM * 0.6, MAX_RPM);
        let th = self.target_throttle.clamp(0.0, 1.0);
        let span = (MAX_RPM / MIN_RPM).ln();
        let b = ((r.max(MIN_RPM) / MIN_RPM).ln() / span) * (BANDS - 1) as f64;
        let b0 = (b as usize).min(BANDS - 2);
        let bf = if b >= (BANDS - 1) as f64 { 1.0 } else { b - b0 as f64 };

        let p_old = self.phase;
        self.phase += r / (120.0 * sample_rate);
        if self.phase >= 1.0 {
            self.phase -= 1.0;
        }
        let q = ((self.phase * 4.0) as usize).min(3);
        if q != ((p_old * 4.0) as usize).min(3) {
            self.rng = self.rng.wrapping_mul(1664525).wrapping_add(1013904223);
            let u = (self.rng as f64 / u32::MAX as f64) * 2.0 - 1.0;
            self.firing_gain[q] = 1.0 + u * 0.09 * (1.3 - th);
        }

        let t0 = &self.on[b0];
        let t1 = &self.on[b0 + 1];
        let u0 = &self.off[b0];
        let u1 = &self.off[b0 + 1];
        let loaded = t0[(self.phase * t0.len() as f64) as usize % t0.len()] * (1.0 - bf)
            + t1[(self.phase * t1.len() as f64) as usize % t1.len()] * bf;
        let coast = u0[(self.phase * u0.len() as f64) as usize % u0.len()] * (1.0 - bf)
            + u1[(self.phase * u1.len() as f64) as usize % u1.len()] * bf;
        let mut s = (loaded * th + coast * (1.0 - th) * 0.55) * self.firing_gain[q];

        self.noise_pos = (self.noise_pos + 1) % self.noise.len();
        let breath = 0.55 + 0.45 * (self.phase * 8.0 * PI).sin();
        s += self.noise[self.noise_pos] * breath * (0.05 + 0.22 * th) * (0.35 + 0.65 * (r / 7000.0).min(1.0));
        let level = (0.34 + 0.66 * th) * (0.55 + 0.45 * (r / 6000.0).min(1.0));
        let out = (s * level * (1.5 + 1.3 * th)).tanh() * 0.35 + crank;
        out as f32
    }
}

/// The starter motor, as hires/engine_sound.py's StarterSynth (see there
/// for what is heard and why): the solenoid's clack, the motor spinning up
/// with the pinion's whine on the ring gear and the commutator's buzz, the
/// crank labouring and slowing at each of two compressions a turn, and a
/// puff from the exhaust after each.
pub struct StarterSynth {
    spin: f64,
    crank: f64,
    mesh: f64,
    comm: f64,
    engaged: bool,
    clack: f64,
    clack_level: f64,
    clack_t: f64,
    puff: f64,
    puff_phase: f64,
    strength: f64,
    hp: f64,
    rng: u32,
}

impl StarterSynth {
    const CRANK_RPM: f64 = 250.0;
    const RING_RATIO: f64 = 13.0;
    const PINION_TEETH: f64 = 9.0;
    const COMMUTATOR: f64 = 24.0;
    const SPIN_UP: f64 = 0.12;
    const SPIN_DOWN: f64 = 0.07;
    /// The Python's 0.6 of full scale, on this mixer's scale (the engine is
    /// 0.35 here against the Python's 21000 / 32768)
    const LEVEL: f64 = 0.6 * 0.35 / (21000.0 / 32768.0);

    pub fn new() -> Self {
        Self {
            spin: 0.0,
            crank: 0.0,
            mesh: 0.0,
            comm: 0.0,
            engaged: false,
            clack: 0.0,
            clack_level: 0.0,
            clack_t: 0.0,
            puff: 0.0,
            puff_phase: 0.0,
            strength: 1.0,
            hp: 0.0,
            rng: 7,
        }
    }

    fn uniform(&mut self, lo: f64, hi: f64) -> f64 {
        self.rng = self.rng.wrapping_mul(1664525).wrapping_add(1013904223);
        lo + (hi - lo) * (self.rng as f64 / u32::MAX as f64)
    }

    pub fn next_sample(&mut self, active: bool, rate: f64) -> f64 {
        let two_pi = 2.0 * PI;
        if active && !self.engaged {
            (self.clack, self.clack_level, self.clack_t) = (1.0, 1.0, 0.0);
        } else if self.engaged && !active {
            (self.clack, self.clack_level, self.clack_t) = (1.0, 0.55, 0.0);
        }
        self.engaged = active;
        if active {
            self.spin = (self.spin + (1.15 - self.spin) / (Self::SPIN_UP * rate)).min(1.0);
        } else {
            self.spin = (self.spin - 1.0 / (Self::SPIN_DOWN * rate)).max(0.0);
        }
        if self.spin == 0.0 && self.clack < 0.002 && self.puff < 0.002 {
            return 0.0;
        }
        let c_old = (self.crank * 2.0) % 1.0;
        let load = (PI * c_old).sin().max(0.0).powi(3) * self.strength;
        let speed = self.spin * (1.0 - 0.38 * load);
        self.crank = (self.crank + speed * Self::CRANK_RPM / 60.0 / rate) % 1.0;
        let c = (self.crank * 2.0) % 1.0;
        if c < c_old {
            self.strength = 1.0 + self.uniform(-0.15, 0.12);
        }
        if c_old < 0.55 && 0.55 <= c && self.spin > 0.3 {
            self.puff = 1.0;
        }
        let motor_hz = speed * Self::CRANK_RPM / 60.0 * Self::RING_RATIO;
        self.mesh = (self.mesh + motor_hz * Self::PINION_TEETH / rate) % 1.0;
        self.comm = (self.comm + motor_hz * Self::COMMUTATOR / rate) % 1.0;
        let m = two_pi * self.mesh;
        let whine = m.sin() + 0.45 * (2.0 * m + 0.3).sin() + 0.2 * (3.0 * m + 1.1).sin();
        let buzz = if self.comm < 0.5 { 1.0 } else { -1.0 };
        let white = self.uniform(-1.0, 1.0);
        self.hp = 0.6 * self.hp + 0.4 * white;
        let rattle = white - self.hp;
        let level = self.spin * (0.55 + 0.6 * load);
        let mut s = level * (0.30 * whine + 0.06 * buzz + 0.16 * rattle);
        s += self.spin * load * 0.35 * (two_pi * self.crank * 2.0 * 6.0).sin();
        if self.puff > 0.002 {
            self.puff_phase += 82.0 / rate;
            s += self.puff * (0.45 * (two_pi * self.puff_phase).sin() + 0.25 * self.hp);
            self.puff *= (-1.0 / (0.07 * rate)).exp();
        }
        if self.clack > 0.002 {
            self.clack_t += 1.0 / rate;
            s += self.clack * self.clack_level * (0.7 * white + 0.5 * (two_pi * 1900.0 * self.clack_t).sin());
            self.clack *= (-1.0 / (0.012 * rate)).exp();
        }
        (s * 1.4).tanh() * Self::LEVEL
    }
}

impl Default for StarterSynth {
    fn default() -> Self {
        Self::new()
    }
}

