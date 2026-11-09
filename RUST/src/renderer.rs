//! Authentic 1985 BBC Model B Split-Screen Mode 5 & Mode 7 Renderer for REVS.
//!
//! Implements Geoff Crammond's custom interrupt-driven 5-zone display as documented
//! by Mark Moxon (https://revs.bbcelite.com/deep_dives/the_custom_screen_mode.html):
//! 1. Top Status & Lap Timer Bar (Black / Red / Yellow / Cyan / White).
//! 2. Upper Sky & Horizon Zone (BBC Cyan sky, distant hills, overhead Start Gantry,
//!    3D Trackside Road Signs).
//! 3. 3D Silverstone Track & Verges Zone (Perspective-projected tarmac starting right
//!    at the nosecone, BBC Green grass, alternating Red/White apex kerbs and White edge
//!    verges, Pit Wall, and multi-part 3D Formula 3 opponent cars sorted back-to-front).
//! 4. Cockpit Upper Zone & Live Rear-View Wing Mirrors (reflects track behind and approaching
//!    opponent cars in left/right mirrors) + Central 0..9,000 RPM Rev Counter.
//! 5. Cockpit Lower Zone & Rotating Steering Wheel (Formula 3 cowling, gear indicator,
//!    speedometer, and rotating steering wheel spoke marker).

use crate::cpu6502_math::{adc8, multiply_8x8_signed, s8, sbc8, u8w};
use crate::font::bbc_glyph_8x8;
use crate::physics::{AICar, Entrant, RaceSimulation, SessionMode, gear_name};
use crate::silverstone::{CarColour, RoadSign, SignKind, TrackSegment, SEGMENT_LENGTH_M};
use eframe::egui::{
    self, Align2, Color32, ColorImage, FontFamily, FontId, Pos2, Rect, Shape, Stroke,
    TextureHandle, TextureOptions,
};
use std::f64::consts::PI;

pub const COL_BLACK: (u8, u8, u8) = (0, 0, 0);
pub const COL_RED: (u8, u8, u8) = (242, 28, 28);
pub const COL_GREEN: (u8, u8, u8) = (32, 232, 40);
pub const COL_YELLOW: (u8, u8, u8) = (252, 242, 32);
pub const COL_BLUE: (u8, u8, u8) = (36, 72, 248);
pub const COL_MAGENTA: (u8, u8, u8) = (240, 40, 240);
pub const COL_CYAN: (u8, u8, u8) = (40, 238, 238);
pub const COL_WHITE: (u8, u8, u8) = (255, 255, 255);
pub const COL_DARK_GRAY: (u8, u8, u8) = (45, 48, 56);

pub fn format_lap_time(seconds: f64) -> String {
    if seconds <= 0.0 || seconds >= 599.0 {
        return "-:--.--".to_string();
    }
    let mins = (seconds / 60.0).floor() as i32;
    let rem = seconds - (mins as f64 * 60.0);
    format!("{}:{:05.2}", mins, rem)
}

/// Software 256x248 pixel framebuffer for Authentic 1984/1985 BBC Mode 5.
pub struct PixelBuffer {
    pub width: i32,
    pub height: i32,
    pub pixels: Vec<(u8, u8, u8)>,
    pub clip: Option<(i32, i32, i32, i32)>,
}

impl PixelBuffer {
    pub fn new(width: i32, height: i32) -> Self {
        Self {
            width,
            height,
            pixels: vec![COL_BLACK; (width * height) as usize],
            clip: None,
        }
    }

    pub fn clear(&mut self, col: (u8, u8, u8)) {
        self.pixels.fill(col);
    }

    pub fn set_clip(&mut self, rect: Option<(i32, i32, i32, i32)>) {
        self.clip = rect;
    }

    #[inline]
    pub fn set_at(&mut self, x: i32, y: i32, col: (u8, u8, u8)) {
        if x < 0 || x >= self.width || y < 0 || y >= self.height {
            return;
        }
        if let Some((cx, cy, cw, ch)) = self.clip {
            if x < cx || x >= cx + cw || y < cy || y >= cy + ch {
                return;
            }
        }
        self.pixels[(y * self.width + x) as usize] = col;
    }

    pub fn draw_line(&mut self, x0: i32, y0: i32, x1: i32, y1: i32, col: (u8, u8, u8)) {
        let mut x = x0;
        let mut y = y0;
        let dx = (x1 - x0).abs();
        let sx = if x0 < x1 { 1 } else { -1 };
        let dy = -(y1 - y0).abs();
        let sy = if y0 < y1 { 1 } else { -1 };
        let mut err = dx + dy;

        loop {
            self.set_at(x, y, col);
            if x == x1 && y == y1 {
                break;
            }
            let e2 = 2 * err;
            if e2 >= dy {
                err += dy;
                x += sx;
            }
            if e2 <= dx {
                err += dx;
                y += sy;
            }
        }
    }

    pub fn fill_rect(&mut self, rx: i32, ry: i32, rw: i32, rh: i32, col: (u8, u8, u8)) {
        for y in ry..(ry + rh) {
            for x in rx..(rx + rw) {
                self.set_at(x, y, col);
            }
        }
    }

    pub fn stroke_rect(&mut self, rx: i32, ry: i32, rw: i32, rh: i32, col: (u8, u8, u8)) {
        if rw <= 0 || rh <= 0 {
            return;
        }
        self.draw_line(rx, ry, rx + rw - 1, ry, col);
        self.draw_line(rx, ry + rh - 1, rx + rw - 1, ry + rh - 1, col);
        self.draw_line(rx, ry, rx, ry + rh - 1, col);
        self.draw_line(rx + rw - 1, ry, rx + rw - 1, ry + rh - 1, col);
    }

    pub fn draw_circle(&mut self, cx: i32, cy: i32, r: i32, col: (u8, u8, u8), filled: bool) {
        if r <= 0 {
            self.set_at(cx, cy, col);
            return;
        }
        if filled {
            for dy in -r..=r {
                let hw = ((r * r - dy * dy) as f64).sqrt() as i32;
                for dx in -hw..=hw {
                    self.set_at(cx + dx, cy + dy, col);
                }
            }
            return;
        }
        let mut x = r;
        let mut y = 0;
        let mut err = 1 - x;
        while x >= y {
            self.set_at(cx + x, cy + y, col);
            self.set_at(cx + y, cy + x, col);
            self.set_at(cx - y, cy + x, col);
            self.set_at(cx - x, cy + y, col);
            self.set_at(cx - x, cy - y, col);
            self.set_at(cx - y, cy - x, col);
            self.set_at(cx + y, cy - x, col);
            self.set_at(cx + x, cy - y, col);
            y += 1;
            if err < 0 {
                err += 2 * y + 1;
            } else {
                x -= 1;
                err += 2 * (y - x) + 1;
            }
        }
    }

    /// Fills a flat triangle between points (p0, p1, p2).
    fn fill_triangle(&mut self, mut p0: (i32, i32), mut p1: (i32, i32), mut p2: (i32, i32), col: (u8, u8, u8)) {
        if p1.1 < p0.1 { std::mem::swap(&mut p0, &mut p1); }
        if p2.1 < p0.1 { std::mem::swap(&mut p0, &mut p2); }
        if p2.1 < p1.1 { std::mem::swap(&mut p1, &mut p2); }

        let total_height = p2.1 - p0.1;
        if total_height == 0 {
            return;
        }

        for i in 0..total_height {
            let second_half = i > p1.1 - p0.1 || p1.1 == p0.1;
            let segment_height = if second_half { p2.1 - p1.1 } else { p1.1 - p0.1 };
            if segment_height == 0 { continue; }

            let alpha = i as f64 / total_height as f64;
            let beta = (i - if second_half { p1.1 - p0.1 } else { 0 }) as f64 / segment_height as f64;

            let mut ax = p0.0 as f64 + (p2.0 - p0.0) as f64 * alpha;
            let mut bx = if second_half {
                p1.0 as f64 + (p2.0 - p1.0) as f64 * beta
            } else {
                p0.0 as f64 + (p1.0 - p0.0) as f64 * beta
            };

            if ax > bx { std::mem::swap(&mut ax, &mut bx); }
            let y = p0.1 + i;
            let x_start = ax.round() as i32;
            let x_end = bx.round() as i32;
            for x in x_start..=x_end {
                self.set_at(x, y, col);
            }
        }
    }

    /// Fills an arbitrary convex polygon using triangle fan from vertex 0.
    pub fn fill_polygon(&mut self, points: &[(i32, i32)], col: (u8, u8, u8)) {
        if points.len() < 3 {
            return;
        }
        for i in 1..points.len() - 1 {
            self.fill_triangle(points[0], points[i], points[i + 1], col);
        }
    }

    pub fn draw_text(&mut self, text: &str, mut x: i32, y: i32, col: (u8, u8, u8), center_x: bool) {
        let char_count = text.chars().count() as i32;
        let pitch = 7;
        if center_x {
            x -= (char_count * pitch) / 2;
        }
        let mut cx = x;
        for ch in text.chars() {
            if ch != ' ' {
                let rows = bbc_glyph_8x8(ch);
                for (ry, &row_byte) in rows.iter().enumerate() {
                    if row_byte == 0 {
                        continue;
                    }
                    let shifted = row_byte << 1;
                    for rx in 0..8 {
                        if (shifted & (0x80 >> rx)) != 0 {
                            self.set_at(cx + rx, y + ry as i32, col);
                        }
                    }
                }
            }
            cx += pitch;
        }
    }
}

pub struct BBCRenderer {
    pub fb: PixelBuffer,
    pub scanlines_enabled: bool,
    pub phosphor_mode: String,
    pub hires_mode: bool,
    pub show_minimap: bool,
    bbc_texture: Option<TextureHandle>,
}

impl BBCRenderer {
    pub const LOGICAL_W: i32 = 256;
    pub const LOGICAL_H: i32 = 248;
    pub const HI_SCALE: f32 = 4.0;
    pub const HI_W: f32 = 1024.0;
    pub const HI_H: f32 = 992.0;

    pub const STATUS_H: i32 = 20;
    pub const VIEW_TOP_Y: i32 = 20;
    pub const VIEW_BOT_Y: i32 = 172;

    pub fn new() -> Self {
        Self {
            fb: PixelBuffer::new(Self::LOGICAL_W, Self::LOGICAL_H),
            scanlines_enabled: true,
            phosphor_mode: "CLASSIC".to_string(),
            hires_mode: false,
            show_minimap: true,
            bbc_texture: None,
        }
    }

    #[inline]
    fn tint_rgb(&self, col: (u8, u8, u8)) -> Color32 {
        match self.phosphor_mode.as_str() {
            "GREEN" => Color32::from_rgb(
                ((col.0 as u16 * 60) / 255) as u8,
                col.1,
                ((col.2 as u16 * 90) / 255) as u8,
            ),
            "AMBER" => Color32::from_rgb(
                col.0,
                ((col.1 as u16 * 185) / 255) as u8,
                ((col.2 as u16 * 45) / 255) as u8,
            ),
            _ => Color32::from_rgb(col.0, col.1, col.2),
        }
    }

    #[inline]
    fn map_pt(&self, game_rect: Rect, hx: f32, hy: f32) -> Pos2 {
        let s = game_rect.width() / Self::HI_W;
        Pos2::new(game_rect.left() + hx * s, game_rect.top() + hy * s)
    }

    #[inline]
    fn map_rect(&self, game_rect: Rect, hx: f32, hy: f32, hw: f32, hh: f32) -> Rect {
        let s = game_rect.width() / Self::HI_W;
        Rect::from_min_size(
            Pos2::new(game_rect.left() + hx * s, game_rect.top() + hy * s),
            egui::vec2(hw * s, hh * s),
        )
    }

    // ------------------------------------------------------------------
    // DUAL-MODE DRAWING PRIMITIVES (HI-RES VECTOR / BBC 1985 SOFTWARE FB)
    // ------------------------------------------------------------------
    fn fill_rect_dual(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        x: i32,
        y: i32,
        w: i32,
        h: i32,
        col: (u8, u8, u8),
    ) {
        if self.hires_mode {
            let r = self.map_rect(game_rect, x as f32 * 4.0, y as f32 * 4.0, w as f32 * 4.0, h as f32 * 4.0);
            painter.rect_filled(r, 0.0, self.tint_rgb(col));
        } else {
            self.fb.fill_rect(x, y, w, h, col);
        }
    }

    fn stroke_rect_dual(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        x: i32,
        y: i32,
        w: i32,
        h: i32,
        col: (u8, u8, u8),
        lw: f32,
    ) {
        if self.hires_mode {
            let s = game_rect.width() / Self::HI_W;
            let r = self.map_rect(game_rect, x as f32 * 4.0, y as f32 * 4.0, w as f32 * 4.0, h as f32 * 4.0);
            painter.rect_stroke(r, 0.0, Stroke::new((lw * 4.0 * s).max(1.0), self.tint_rgb(col)), egui::StrokeKind::Inside);
        } else {
            self.fb.stroke_rect(x, y, w, h, col);
        }
    }

    fn draw_line_dual(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        x0: f32,
        y0: f32,
        x1: f32,
        y1: f32,
        col: (u8, u8, u8),
        stroke_w: f32,
    ) {
        if self.hires_mode {
            let s = game_rect.width() / Self::HI_W;
            let p0 = self.map_pt(game_rect, x0 * 4.0, y0 * 4.0);
            let p1 = self.map_pt(game_rect, x1 * 4.0, y1 * 4.0);
            painter.line_segment([p0, p1], Stroke::new((stroke_w * 4.0 * s).max(1.0), self.tint_rgb(col)));
        } else {
            self.fb.draw_line(x0.round() as i32, y0.round() as i32, x1.round() as i32, y1.round() as i32, col);
        }
    }

    fn draw_polygon_dual(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        pts: &[(f32, f32)],
        col: (u8, u8, u8),
    ) {
        if pts.len() < 3 {
            return;
        }
        if self.hires_mode {
            let mapped: Vec<Pos2> = pts.iter().map(|&(x, y)| self.map_pt(game_rect, x * 4.0, y * 4.0)).collect();
            painter.add(Shape::convex_polygon(mapped, self.tint_rgb(col), Stroke::NONE));
        } else {
            let i_pts: Vec<(i32, i32)> = pts.iter().map(|&(x, y)| (x.round() as i32, y.round() as i32)).collect();
            self.fb.fill_polygon(&i_pts, col);
        }
    }

    fn draw_circle_dual(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        cx: f32,
        cy: f32,
        r: f32,
        col: (u8, u8, u8),
        filled: bool,
        stroke_w: f32,
    ) {
        if self.hires_mode {
            let s = game_rect.width() / Self::HI_W;
            let center = self.map_pt(game_rect, cx * 4.0, cy * 4.0);
            let rad = r * 4.0 * s;
            if filled {
                painter.circle_filled(center, rad, self.tint_rgb(col));
            } else {
                painter.circle_stroke(center, rad, Stroke::new((stroke_w * 4.0 * s).max(1.0), self.tint_rgb(col)));
            }
        } else {
            self.fb.draw_circle(cx.round() as i32, cy.round() as i32, r.round() as i32, col, filled);
        }
    }

    fn draw_text_dual(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        text: &str,
        x: i32,
        y: i32,
        col: (u8, u8, u8),
        center_x: bool,
    ) {
        if self.hires_mode {
            let s = game_rect.width() / Self::HI_W;
            let font = FontId::new(20.0 * s, FontFamily::Monospace);
            let c32 = self.tint_rgb(col);
            let hx = x as f32 * 4.0;
            let hy = y as f32 * 4.0;
            let pos = self.map_pt(game_rect, hx, hy);
            if center_x {
                painter.text(pos, Align2::CENTER_TOP, text, font, c32);
            } else {
                painter.text(pos, Align2::LEFT_TOP, text, font, c32);
            }
        } else {
            self.fb.draw_text(text, x, y, col, center_x);
        }
    }

    fn draw_box_dual(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        x: i32,
        y: i32,
        w: i32,
        h: i32,
        bg_col: (u8, u8, u8),
        border_col: (u8, u8, u8),
    ) {
        self.fill_rect_dual(painter, game_rect, x, y, w, h, bg_col);
        self.stroke_rect_dual(painter, game_rect, x, y, w, h, border_col, 1.0);
    }

    // ------------------------------------------------------------------
    // 1. DRIVING VIEW (5-ZONE SPLIT SCREEN)
    // ------------------------------------------------------------------
    pub fn render_driving_view(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        sim: &RaceSimulation,
        banner_msg: &str,
        paused: bool,
    ) {
        if !self.hires_mode {
            self.fb.clear(COL_BLACK);
        } else {
            painter.rect_filled(game_rect, 0.0, Color32::BLACK);
        }

        let p = &sim.player;

        // 1. Track & Opponents
        self.render_3d_track_and_cars(painter, game_rect, sim);

        // 2. Cockpit & Dashboard
        self.render_cockpit_and_dashboard(painter, game_rect, sim);

        // 3. Top Status / Lap Bar
        self.render_top_status_bar(painter, game_rect, sim);

        // 4. Live Minimap Overlay
        if self.show_minimap {
            self.render_minimap_overlay(painter, game_rect, sim);
        }

        // 5. Standing Start Countdown Lights
        if sim.session_mode == SessionMode::GridCountdown {
            self.render_start_lights(painter, game_rect, sim.start_lights_stage);
        }

        // 6. Prompts & Overlays
        if !p.engine_running && sim.session_mode != SessionMode::Finished {
            self.draw_box_dual(painter, game_rect, 6, 24, 188, 22, COL_BLACK, COL_YELLOW);
            self.draw_text_dual(painter, game_rect, "PRESS 'T' OR (Y/TRIANGLE)", 100, 27, COL_YELLOW, true);
            self.draw_text_dual(painter, game_rect, "TO START F3 ENGINE", 100, 36, COL_WHITE, true);
        } else if p.engine_running && p.gear == 0 && p.speed_mph.abs() < 1.0 {
            self.draw_box_dual(painter, game_rect, 6, 24, 188, 14, COL_BLACK, COL_CYAN);
            self.draw_text_dual(painter, game_rect, "SHIFT UP ('Q'/R1) FOR 1ST", 100, 27, COL_CYAN, true);
        }

        if sim.session_mode == SessionMode::Finished {
            self.draw_box_dual(painter, game_rect, 24, 34, 208, 38, COL_BLACK, COL_YELLOW);
            self.draw_text_dual(painter, game_rect, "CHEQUERED FLAG - RACE FINISHED!", 128, 39, COL_YELLOW, true);
            self.draw_text_dual(painter, game_rect, &format!("FINISH POSITION: P{} OF 20", p.race_position), 128, 49, COL_WHITE, true);
            self.draw_text_dual(painter, game_rect, "PRESS F8 OR ENTER FOR RESULTS", 128, 59, COL_CYAN, true);
        }

        if paused {
            self.draw_box_dual(painter, game_rect, 64, 52, 128, 18, COL_BLACK, COL_RED);
            self.draw_text_dual(painter, game_rect, "GAME FROZEN (PAUSE)", 128, 57, COL_YELLOW, true);
        }

        if !banner_msg.is_empty() {
            let short: String = banner_msg.chars().take(36).collect();
            self.draw_box_dual(painter, game_rect, 12, 122, 232, 14, COL_BLACK, COL_CYAN);
            self.draw_text_dual(painter, game_rect, &short, 128, 125, COL_WHITE, true);
        }
    }

    fn render_top_status_bar(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        sim: &RaceSimulation,
    ) {
        let p = &sim.player;
        let (seg_idx, _, _, _, _) = sim.track.sample_at_distance(p.lap_distance_m);
        let sec = &sim.track.sections[sim.track.segments[seg_idx].section_idx];

        self.fill_rect_dual(painter, game_rect, 0, 0, Self::LOGICAL_W, Self::STATUS_H, COL_BLACK);
        self.draw_line_dual(painter, game_rect, 0.0, (Self::STATUS_H - 1) as f32, Self::LOGICAL_W as f32, (Self::STATUS_H - 1) as f32, COL_WHITE, 1.0);

        let lap_str = format!("LAP {}", format_lap_time(p.current_lap_time));
        let best_val = if p.best_lap_time < 500.0 { p.best_lap_time } else { p.qualifying_best };
        let best_str = format!("BEST {}", format_lap_time(best_val));
        let pos_str = format!("P{:02}/20", p.race_position);

        self.draw_text_dual(painter, game_rect, &lap_str, 4, 2, COL_YELLOW, false);
        self.draw_text_dual(painter, game_rect, &best_str, 94, 2, COL_CYAN, false);
        self.draw_text_dual(painter, game_rect, &pos_str, 208, 2, COL_WHITE, false);

        let mode_tag = match sim.session_mode {
            SessionMode::Practice => "PRAC",
            SessionMode::Qualifying => "QUAL",
            SessionMode::GridCountdown => "GRID",
            SessionMode::Race => "RACE",
            SessionMode::Finished => "FIN!",
        };
        self.draw_text_dual(painter, game_rect, mode_tag, 4, 10, COL_RED, false);
        self.draw_text_dual(painter, game_rect, &sec.name.to_uppercase(), 44, 10, COL_GREEN, false);
    }

    fn render_3d_track_and_cars(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        sim: &RaceSimulation,
    ) {
        let p = &sim.player;
        let track = &sim.track;

        if !self.hires_mode {
            self.fb.set_clip(Some((0, Self::VIEW_TOP_Y, Self::LOGICAL_W, Self::VIEW_BOT_Y - Self::VIEW_TOP_Y)));
        }

        let base_horizon_y = 74;
        let pitch_shift = (p.pitch_angle_rad * 110.0).round() as i32;
        let horizon_y = (base_horizon_y + pitch_shift).clamp(Self::VIEW_TOP_Y + 14, Self::VIEW_BOT_Y - 45);

        // Sky (BBC Cyan)
        let sky_col = if p.collision_flash > 0.12 { COL_RED } else { COL_CYAN };
        self.fill_rect_dual(painter, game_rect, 0, Self::VIEW_TOP_Y, Self::LOGICAL_W, horizon_y - Self::VIEW_TOP_Y, sky_col);

        // Grass (BBC Green)
        self.fill_rect_dual(painter, game_rect, 0, horizon_y, Self::LOGICAL_W, Self::VIEW_BOT_Y - horizon_y, COL_GREEN);

        // Horizon white line
        self.draw_line_dual(painter, game_rect, 0.0, horizon_y as f32, Self::LOGICAL_W as f32, horizon_y as f32, COL_WHITE, 1.0);

        let cam_x = p.world_x;
        let cam_y = p.world_y + 3.35;
        let cam_z = p.world_z;
        let cos_h = p.world_heading_rad.cos();
        let sin_h = p.world_heading_rad.sin();

        let cx = 128.0_f32;
        let cy = horizon_y as f32;
        let fov_x = 62.0_f32;
        let fov_y = 104.0_f32;

        let world_to_cam = |wx: f64, wy: f64, wz: f64| -> (f64, f64, f64) {
            let dx = wx - cam_x;
            let dy = wy - cam_y;
            let dz = wz - cam_z;
            let vz = dx * sin_h + dz * cos_h;
            let vx = dx * cos_h - dz * sin_h;
            let vy = dy;
            (vx, vy, vz)
        };

        let near_d = p.lap_distance_m + 3.1;
        let first_seg_int = track.distance_to_segment_float(near_d).floor() as i32;
        let mut sample_distances: Vec<(i32, f64)> = vec![(first_seg_int, near_d)];
        for step in 1..68 {
            let seg_idx = first_seg_int + step;
            let seg_d = seg_idx as f64 * SEGMENT_LENGTH_M;
            if seg_d > near_d + 0.4 {
                sample_distances.push((seg_idx, seg_d));
            }
        }

        struct ProjectedSlice {
            seg: TrackSegment,
            sx_l: f32,
            sx_r: f32,
            sy: f32,
            verge_w: f32,
        }

        let mut projected_slices: Vec<ProjectedSlice> = Vec::new();
        for (seg_idx, d_val) in sample_distances {
            let seg = track.get_segment(seg_idx as i64);
            let (_, xl, zl, xr, zr, sy_world) = track.sample_slice_at_distance(d_val);
            let (vx_l, vy_l, vz_l) = world_to_cam(xl, sy_world, zl);
            let (vx_r, vy_r, vz_r) = world_to_cam(xr, sy_world, zr);
            let vz = 0.5 * (vz_l + vz_r);
            if vz <= 2.5 {
                continue;
            }
            let eff_z_l = vz_l.max(2.5) as f32;
            let eff_z_r = vz_r.max(2.5) as f32;

            let sx_l = cx + (vx_l as f32 * fov_x) / eff_z_l;
            let sy_l = cy - (vy_l as f32 * fov_y) / eff_z_l;
            let sx_r = cx + (vx_r as f32 * fov_x) / eff_z_r;
            let sy_r = cy - (vy_r as f32 * fov_y) / eff_z_r;
            let sy = (cy + 1.0).max(0.5 * (sy_l + sy_r));
            let verge_w = (2.0_f32).max((1.45 * fov_x) / vz as f32);

            projected_slices.push(ProjectedSlice {
                seg: seg.clone(),
                sx_l,
                sx_r,
                sy,
                verge_w,
            });
        }

        // Draw track surface polygons back-to-front
        if projected_slices.len() > 1 {
            for i in (1..projected_slices.len()).rev() {
                let far = &projected_slices[i];
                let near = &projected_slices[i - 1];
                let seg = &near.seg;

                let y_far = far.sy;
                let mut y_near = near.sy;
                if y_near < y_far {
                    y_near = y_far + 1.0;
                }

                let fl = far.sx_l;
                let fr = far.sx_r;
                let nl = near.sx_l;
                let nr = near.sx_r;
                let vw_f = far.verge_w;
                let vw_n = near.verge_w;

                // 1. Black tarmac road quad
                let road_poly = [(fl, y_far), (fr, y_far), (nr, y_near), (nl, y_near)];
                self.draw_polygon_dual(painter, game_rect, &road_poly, COL_BLACK);

                // 2. Alternating kerbs / verges
                let alt_band = (seg.index % 2) == 0;
                let l_col = if seg.kerb_left {
                    if alt_band { COL_RED } else { COL_WHITE }
                } else if alt_band {
                    COL_WHITE
                } else {
                    COL_BLACK
                };

                let r_col = if seg.kerb_right {
                    if alt_band { COL_RED } else { COL_WHITE }
                } else if alt_band {
                    COL_WHITE
                } else {
                    COL_BLACK
                };

                let left_verge = [(fl - vw_f, y_far), (fl, y_far), (nl, y_near), (nl - vw_n, y_near)];
                let right_verge = [(fr, y_far), (fr + vw_f, y_far), (nr + vw_n, y_near), (nr, y_near)];
                self.draw_polygon_dual(painter, game_rect, &left_verge, l_col);
                self.draw_polygon_dual(painter, game_rect, &right_verge, r_col);

                // 3. Start/finish chequered markings
                if seg.index == 0 || seg.index == 1 {
                    let num_checks = 8;
                    for c_idx in 0..num_checks {
                        if (c_idx + seg.index) % 2 == 0 {
                            let t0 = c_idx as f32 / num_checks as f32;
                            let t1 = (c_idx + 1) as f32 / num_checks as f32;
                            let bx_f0 = fl + (fr - fl) * t0;
                            let bx_f1 = fl + (fr - fl) * t1;
                            let bx_n0 = nl + (nr - nl) * t0;
                            let bx_n1 = nl + (nr - nl) * t1;
                            let check_poly = [(bx_f0, y_far), (bx_f1, y_far), (bx_n1, y_near), (bx_n0, y_near)];
                            self.draw_polygon_dual(painter, game_rect, &check_poly, COL_WHITE);
                        }
                    }
                }
            }
        }

        // 3D Objects (Road signs and Opponents) sorted by distance
        enum RenderItem<'a> {
            Sign(&'a RoadSign, f64, f64, f64),
            Car(&'a AICar, f64, f64, f64),
        }

        let mut renderables: Vec<(f64, RenderItem)> = Vec::new();

        for sign in &track.signs {
            let (vx, vy, vz) = world_to_cam(sign.x, sign.y, sign.z);
            if vz > 2.0 && vz < 260.0 {
                renderables.push((vz, RenderItem::Sign(sign, vx, vy, vz)));
            }
        }

        for ai in &sim.ai_cars {
            let (vx, vy, vz) = world_to_cam(ai.world_x, ai.world_y, ai.world_z);
            if vz > 1.8 && vz < 240.0 && vx.abs() < vz * 1.4 {
                renderables.push((vz, RenderItem::Car(ai, vx, vy, vz)));
            }
        }

        renderables.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap());

        for (_, item) in renderables {
            match item {
                RenderItem::Sign(sign, vx, vy, vz) => {
                    self.draw_road_sign_3d(painter, game_rect, sign, vx as f32, vy as f32, vz as f32, cx, cy, fov_x, fov_y);
                }
                RenderItem::Car(ai, vx, vy, vz) => {
                    self.draw_formula3_car_3d(painter, game_rect, ai, vx as f32, vy as f32, vz as f32, cx, cy, fov_x, fov_y);
                }
            }
        }

        if !self.hires_mode {
            self.fb.set_clip(None);
        }
    }

    fn draw_road_sign_3d(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        sign: &RoadSign,
        vx: f32,
        vy: f32,
        vz: f32,
        cx: f32,
        cy: f32,
        fov_x: f32,
        fov_y: f32,
    ) {
        let sx = cx + (vx * fov_x) / vz;
        let sy_ground = cy - (vy * fov_y) / vz;

        if sign.kind == SignKind::Gantry || sign.kind == SignKind::Dunlop {
            let half_span = (7.8 * fov_x) / vz;
            let leg_h = (4.6 * fov_y) / vz;
            let banner_h = (4.0_f32).max((1.4 * fov_y) / vz);
            let left_x = sx - half_span;
            let right_x = sx + half_span;
            let top_y = sy_ground - leg_h;
            let leg_w = (2.0_f32).max((0.5 * fov_x) / vz);

            self.fill_rect_dual(painter, game_rect, (left_x - leg_w) as i32, top_y as i32, leg_w as i32, leg_h as i32, COL_WHITE);
            self.fill_rect_dual(painter, game_rect, right_x as i32, top_y as i32, leg_w as i32, leg_h as i32, COL_WHITE);
            let bg_col = if sign.kind == SignKind::Dunlop { COL_YELLOW } else { COL_WHITE };
            let fg_col = if sign.kind == SignKind::Dunlop { COL_BLACK } else { COL_RED };
            let span_w = (right_x - left_x) + 2.0 * leg_w;
            self.fill_rect_dual(painter, game_rect, (left_x - leg_w) as i32, top_y as i32, span_w as i32, banner_h as i32, bg_col);
            self.stroke_rect_dual(painter, game_rect, (left_x - leg_w) as i32, top_y as i32, span_w as i32, banner_h as i32, fg_col, 1.0);
            if vz < 85.0 && banner_h >= 6.0 {
                self.draw_text_dual(painter, game_rect, sign.label, sx as i32, top_y as i32 + 1, fg_col, true);
            }
            return;
        }

        let board_w = (4.0_f32).max((2.2 * fov_x) / vz);
        let board_h = (3.0_f32).max((1.5 * fov_y) / vz);
        let post_h = (3.0_f32).max((1.3 * fov_y) / vz);
        let post_w = (1.0_f32).max(board_w / 5.0);

        let bx = sx - board_w * 0.5;
        let by = sy_ground - post_h - board_h;

        self.fill_rect_dual(painter, game_rect, (sx - post_w * 0.5) as i32, (sy_ground - post_h) as i32, post_w as i32, post_h as i32, COL_WHITE);

        let (bg_col, border_col, sym_col) = match sign.kind {
            SignKind::Brake200 | SignKind::Brake100 => (COL_BLACK, COL_WHITE, COL_WHITE),
            SignKind::Chicane => (COL_WHITE, COL_RED, COL_BLACK),
            _ => (COL_WHITE, COL_RED, COL_RED),
        };

        self.fill_rect_dual(painter, game_rect, bx as i32, by as i32, board_w as i32, board_h as i32, bg_col);
        self.stroke_rect_dual(painter, game_rect, bx as i32, by as i32, board_w as i32, board_h as i32, border_col, 1.0);

        let mx = bx + board_w * 0.5;
        let my = by + board_h * 0.5;
        match sign.kind {
            SignKind::TurnRight | SignKind::SharpRight => {
                self.draw_line_dual(painter, game_rect, bx + 2.0, my, bx + board_w - 2.0, my, sym_col, 2.0);
                self.draw_line_dual(painter, game_rect, mx, by + 2.0, bx + board_w - 2.0, my, sym_col, 2.0);
                self.draw_line_dual(painter, game_rect, mx, by + board_h - 2.0, bx + board_w - 2.0, my, sym_col, 2.0);
            }
            SignKind::TurnLeft => {
                self.draw_line_dual(painter, game_rect, bx + 2.0, my, bx + board_w - 2.0, my, sym_col, 2.0);
                self.draw_line_dual(painter, game_rect, mx, by + 2.0, bx + 2.0, my, sym_col, 2.0);
                self.draw_line_dual(painter, game_rect, mx, by + board_h - 2.0, bx + 2.0, my, sym_col, 2.0);
            }
            SignKind::Brake200 => {
                self.draw_line_dual(painter, game_rect, bx + 2.0, by + 2.0, bx + board_w - 2.0, by + board_h - 2.0, COL_WHITE, 1.0);
                self.draw_line_dual(painter, game_rect, bx + 2.0, by + board_h - 2.0, bx + board_w - 2.0, by + 2.0, COL_WHITE, 1.0);
            }
            SignKind::Brake100 => {
                self.draw_line_dual(painter, game_rect, bx + 2.0, my, bx + board_w - 2.0, my, COL_YELLOW, 2.0);
            }
            _ => {}
        }
    }

    fn draw_formula3_car_3d(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        ai: &AICar,
        vx: f32,
        vy: f32,
        vz: f32,
        cx: f32,
        cy: f32,
        fov_x: f32,
        fov_y: f32,
    ) {
        let sx = cx + (vx * fov_x) / vz;
        let sy_ground = cy - (vy * fov_y) / vz;

        let car_w = (6.0_f32).max((1.88 * fov_x) / vz);
        let car_h = (4.0_f32).max((0.96 * fov_y) / vz);

        let body_col = match ai.body_color {
            CarColour::Yellow => COL_YELLOW,
            CarColour::White => COL_WHITE,
            CarColour::Red => COL_RED,
        };
        let wing_col = match ai.wing_color {
            CarColour::Red => COL_RED,
            CarColour::Yellow => COL_YELLOW,
            CarColour::White => COL_WHITE,
        };

        let tire_w = (2.0_f32).max(car_w / 4.0);
        let tire_h = (3.0_f32).max(car_h * 0.78);
        let left_x = sx - car_w * 0.5;
        let right_x = sx + car_w * 0.5 - tire_w;
        let tire_y = sy_ground - tire_h;

        // Tyres
        self.fill_rect_dual(painter, game_rect, left_x as i32, tire_y as i32, tire_w as i32, tire_h as i32, COL_BLACK);
        self.fill_rect_dual(painter, game_rect, right_x as i32, tire_y as i32, tire_w as i32, tire_h as i32, COL_BLACK);
        self.stroke_rect_dual(painter, game_rect, left_x as i32, tire_y as i32, tire_w as i32, 1, COL_WHITE, 1.0);
        self.stroke_rect_dual(painter, game_rect, right_x as i32, tire_y as i32, tire_w as i32, 1, COL_WHITE, 1.0);

        // Body tub
        let tub_w = (2.0_f32).max(car_w - 2.0 * tire_w);
        let tub_h = (2.0_f32).max(tire_h * 0.65);
        let tub_x = left_x + tire_w;
        let tub_y = sy_ground - tub_h - 1.0;
        self.fill_rect_dual(painter, game_rect, tub_x as i32, tub_y as i32, tub_w as i32, tub_h as i32, body_col);

        // Driver helmet
        let helm_w = (2.0_f32).max(tub_w * 0.5);
        let helm_h = (2.0_f32).max(car_h * 0.35);
        let helm_col = if body_col != COL_YELLOW { COL_YELLOW } else { COL_WHITE };
        self.fill_rect_dual(painter, game_rect, (sx - helm_w * 0.5) as i32, (tub_y - helm_h) as i32, helm_w as i32, helm_h as i32, helm_col);

        // Rear Wing
        let wing_w = (4.0_f32).max(car_w * 0.76);
        let wing_h = (2.0_f32).max(car_h * 0.28);
        let wing_x = sx - wing_w * 0.5;
        let wing_y = sy_ground - car_h - wing_h * 0.5;
        self.fill_rect_dual(painter, game_rect, wing_x as i32, wing_y as i32, wing_w as i32, wing_h as i32, wing_col);
        self.stroke_rect_dual(painter, game_rect, wing_x as i32, wing_y as i32, wing_w as i32, wing_h as i32, COL_BLACK, 1.0);
    }

    // ------------------------------------------------------------------
    // 2. COCKPIT, INSTRUMENTS, MIRRORS & STEERING WHEEL
    // ------------------------------------------------------------------
    fn render_cockpit_and_dashboard(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        sim: &RaceSimulation,
    ) {
        let p = &sim.player;

        // Cowling (BBC Blue)
        let cowling_pts = [
            (0.0, 180.0),
            (58.0, 162.0),
            (102.0, 152.0),
            (154.0, 152.0),
            (198.0, 162.0),
            (256.0, 180.0),
            (256.0, 248.0),
            (0.0, 248.0),
        ];
        self.draw_polygon_dual(painter, game_rect, &cowling_pts, COL_BLUE);
        for i in 0..5 {
            self.draw_line_dual(painter, game_rect, cowling_pts[i].0, cowling_pts[i].1, cowling_pts[i + 1].0, cowling_pts[i + 1].1, COL_WHITE, 1.0);
        }

        // Inner Binnacle (Black)
        let binnacle_pts = [
            (24.0, 248.0),
            (60.0, 168.0),
            (104.0, 156.0),
            (152.0, 156.0),
            (196.0, 168.0),
            (232.0, 248.0),
        ];
        self.draw_polygon_dual(painter, game_rect, &binnacle_pts, COL_BLACK);
        for i in 0..5 {
            self.draw_line_dual(painter, game_rect, binnacle_pts[i].0, binnacle_pts[i].1, binnacle_pts[i + 1].0, binnacle_pts[i + 1].1, COL_RED, 1.0);
        }

        // Wing Mirrors (Left: 8,144,48,24  Right: 200,144,48,24)
        self.render_wing_mirror(painter, game_rect, 8, 144, 48, 24, sim, true);
        self.render_wing_mirror(painter, game_rect, 200, 144, 48, 24, sim, false);

        // Rev Counter Dial (Center: 128, 185, Radius: 24)
        let dial_cx = 128.0_f32;
        let dial_cy = 185.0_f32;
        let dial_r = 24.0_f32;
        self.draw_circle_dual(painter, game_rect, dial_cx, dial_cy, dial_r, COL_BLACK, true, 1.0);
        self.draw_circle_dual(painter, game_rect, dial_cx, dial_cy, dial_r, COL_WHITE, false, 1.0);

        for rpm_k in 0..10 {
            let frac = rpm_k as f64 / 9.0;
            let ang_deg = 225.0 - frac * 270.0;
            let ang_rad = ang_deg * (PI / 180.0);
            let tx0 = dial_cx + (ang_rad.cos() * (dial_r - 4.0) as f64) as f32;
            let ty0 = dial_cy - (ang_rad.sin() * (dial_r - 4.0) as f64) as f32;
            let tx1 = dial_cx + (ang_rad.cos() * (dial_r - 1.0) as f64) as f32;
            let ty1 = dial_cy - (ang_rad.sin() * (dial_r - 1.0) as f64) as f32;
            let tick_col = if rpm_k >= 8 { COL_RED } else if rpm_k == 7 { COL_YELLOW } else { COL_WHITE };
            self.draw_line_dual(painter, game_rect, tx0, ty0, tx1, ty1, tick_col, 1.0);
        }

        self.draw_text_dual(painter, game_rect, "REVS", 128, 169, COL_CYAN, true);

        // Rev Counter Needle
        let rpm_frac = (p.rpm / 9000.0).clamp(0.0, 1.0);
        let needle_deg = 225.0 - rpm_frac * 270.0;
        let needle_rad = needle_deg * (PI / 180.0);
        let nx = dial_cx + (needle_rad.cos() * (dial_r - 5.0) as f64) as f32;
        let ny = dial_cy - (needle_rad.sin() * (dial_r - 5.0) as f64) as f32;
        let needle_col = if p.rpm >= 7600.0 { COL_RED } else { COL_WHITE };
        self.draw_line_dual(painter, game_rect, dial_cx, dial_cy, nx, ny, needle_col, 2.0);
        self.draw_circle_dual(painter, game_rect, dial_cx, dial_cy, 2.0, COL_YELLOW, true, 1.0);

        // Left Pod: Gear Indicator
        let gear_str = gear_name(p.gear);
        self.draw_box_dual(painter, game_rect, 56, 174, 36, 26, COL_BLACK, COL_YELLOW);
        self.draw_text_dual(painter, game_rect, "GEAR", 74, 177, COL_CYAN, true);
        let gear_col = if p.gear > 0 { COL_YELLOW } else { COL_RED };
        self.draw_text_dual(painter, game_rect, gear_str, 74, 188, gear_col, true);

        // Right Pod: Speedometer
        let mph_int = p.speed_mph.abs().round() as i32;
        self.draw_box_dual(painter, game_rect, 164, 174, 36, 26, COL_BLACK, COL_CYAN);
        self.draw_text_dual(painter, game_rect, "MPH", 182, 177, COL_CYAN, true);
        self.draw_text_dual(painter, game_rect, &format!("{:3}", mph_int), 182, 188, COL_WHITE, true);

        // Status Lamps
        if p.skidding {
            self.draw_text_dual(painter, game_rect, "SKID!", 68, 206, COL_RED, true);
        } else if p.on_grass_left || p.on_grass_right {
            self.draw_text_dual(painter, game_rect, "GRASS", 68, 206, COL_GREEN, true);
        } else if p.on_kerb {
            self.draw_text_dual(painter, game_rect, "KERB", 68, 206, COL_YELLOW, true);
        }

        let wing_txt = format!("W:{}/{}", p.front_wing, p.rear_wing);
        self.draw_text_dual(painter, game_rect, &wing_txt, 186, 206, COL_YELLOW, true);

        // Steering Wheel (Center: 128, 246, Radius: 33)
        let wheel_cx = 128.0_f32;
        let wheel_cy = 246.0_f32;
        let wheel_r = 33.0_f32;
        self.draw_circle_dual(painter, game_rect, wheel_cx, wheel_cy, wheel_r, COL_BLACK, true, 1.0);
        self.draw_circle_dual(painter, game_rect, wheel_cx, wheel_cy, wheel_r, COL_WHITE, false, 1.0);

        let steer_ang = (90.0 - p.steering_wheel * 72.0) * (PI / 180.0);
        let mx = wheel_cx + (steer_ang.cos() * (wheel_r - 3.0) as f64) as f32;
        let my = wheel_cy - (steer_ang.sin() * (wheel_r - 3.0) as f64) as f32;
        self.draw_line_dual(painter, game_rect, wheel_cx, wheel_cy, mx, my, COL_WHITE, 3.0);
        self.draw_circle_dual(painter, game_rect, mx, my, 4.0, COL_RED, true, 1.0);

        for side_deg in [-105.0_f64, 105.0_f64] {
            let s_ang = steer_ang + side_deg * (PI / 180.0);
            let sx = wheel_cx + (s_ang.cos() * (wheel_r - 3.0) as f64) as f32;
            let sy = wheel_cy - (s_ang.sin() * (wheel_r - 3.0) as f64) as f32;
            self.draw_line_dual(painter, game_rect, wheel_cx, wheel_cy, sx, sy, COL_WHITE, 2.0);
        }
    }

    fn render_wing_mirror(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        rx: i32,
        ry: i32,
        rw: i32,
        rh: i32,
        sim: &RaceSimulation,
        is_left: bool,
    ) {
        let p = &sim.player;
        let lap_len = sim.track.total_length_m;

        // Strut
        let strut_x = if is_left { rx + rw - 6 } else { rx + 6 } as f32;
        let strut_end_x = strut_x + if is_left { 10.0 } else { -10.0 };
        self.draw_line_dual(painter, game_rect, strut_x, (ry + rh) as f32, strut_end_x, (ry + rh + 14) as f32, COL_WHITE, 2.0);

        // Hi-res painter clipped to mirror interior bounds
        let mirror_clip_rect = self.map_rect(
            game_rect,
            (rx + 1) as f32 * 4.0,
            (ry + 1) as f32 * 4.0,
            (rw - 2) as f32 * 4.0,
            (rh - 2) as f32 * 4.0,
        );
        let clipped_painter = painter.with_clip_rect(mirror_clip_rect);
        let mp = if self.hires_mode { &clipped_painter } else { painter };

        if !self.hires_mode {
            self.fb.set_clip(Some((rx + 1, ry + 1, rw - 2, rh - 2)));
        }

        let mid_y = ry + rh / 2;
        self.fill_rect_dual(mp, game_rect, rx, ry, rw, rh / 2, COL_CYAN);
        self.fill_rect_dual(mp, game_rect, rx, mid_y, rw, rh - rh / 2, COL_GREEN);

        let cx = rx as f32 + rw as f32 * 0.5;
        let road_poly = [
            (cx - 8.0, mid_y as f32),
            (cx + 8.0, mid_y as f32),
            ((rx + rw - 2) as f32, (ry + rh) as f32),
            ((rx + 2) as f32, (ry + rh) as f32),
        ];
        self.draw_polygon_dual(mp, game_rect, &road_poly, COL_BLACK);

        // Approaching AI car in mirror
        let mut closest_ai: Option<&AICar> = None;
        let mut closest_dist = 999.0_f64;
        for ai in &sim.ai_cars {
            let behind_m = ((p.lap_distance_m - ai.lap_distance_m + lap_len * 0.5).rem_euclid(lap_len)) - lap_len * 0.5;
            if behind_m > -0.8 && behind_m < 65.0 {
                let lat_rel = ai.lateral_offset_m - p.lateral_offset_m;
                if (is_left && lat_rel <= 3.2) || (!is_left && lat_rel >= -3.2) {
                    if behind_m < closest_dist {
                        closest_dist = behind_m;
                        closest_ai = Some(ai);
                    }
                }
            }
        }

        if let Some(ai) = closest_ai {
            let lat_rel = ai.lateral_offset_m - p.lateral_offset_m;
            let mx = cx + (lat_rel as f32 / 6.0) * (rw as f32 * 0.42);
            let eff_dist = closest_dist.max(2.5);
            let cw = (3.0_f32).max((18.0 / eff_dist as f32) * rw as f32 * 0.45);
            let ch = (2.0_f32).max(cw * 0.5);
            let my = mid_y as f32 + (1.0 - (closest_dist.max(0.0) / 65.0).min(1.0)) as f32 * (rh as f32 * 0.35);
            let bcol = match ai.body_color {
                CarColour::Yellow => COL_YELLOW,
                CarColour::White => COL_WHITE,
                CarColour::Red => COL_RED,
            };
            self.fill_rect_dual(mp, game_rect, (mx - cw * 0.5) as i32, (my - ch * 0.5) as i32, cw as i32, ch as i32, bcol);
            self.fill_rect_dual(mp, game_rect, (mx - cw * 0.5 - 1.0) as i32, (my - ch * 0.5) as i32, 1, ch as i32, COL_BLACK);
            self.fill_rect_dual(mp, game_rect, (mx + cw * 0.5) as i32, (my - ch * 0.5) as i32, 1, ch as i32, COL_BLACK);
        }

        if !self.hires_mode {
            self.fb.set_clip(None);
        }
        self.stroke_rect_dual(painter, game_rect, rx, ry, rw, rh, COL_YELLOW, 2.0);
    }

    fn render_minimap_overlay(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        sim: &RaceSimulation,
    ) {
        let track = &sim.track;
        let box_x = 198.0_f32;
        let box_y = 22.0_f32;
        let box_w = 54.0_f32;
        let box_h = 68.0_f32;

        self.fill_rect_dual(painter, game_rect, box_x as i32, box_y as i32, box_w as i32, box_h as i32, COL_BLACK);
        self.stroke_rect_dual(painter, game_rect, box_x as i32, box_y as i32, box_w as i32, box_h as i32, COL_WHITE, 1.0);

        // Rotate by +32 deg to Geographic North-Up
        let rot_ang = 32.0_f64 * (PI / 180.0);
        let ca = rot_ang.cos();
        let sa = rot_ang.sin();

        let rot_xz = |wx: f64, wz: f64| -> (f64, f64) {
            (wx * ca + wz * sa, -wx * sa + wz * ca)
        };

        let mut xs = Vec::new();
        let mut zs = Vec::new();
        for s in track.segments.iter().step_by(4) {
            let (rx, rz) = rot_xz(s.x, s.z);
            xs.push(rx);
            zs.push(rz);
        }

        let min_x = xs.iter().cloned().fold(f64::INFINITY, f64::min);
        let max_x = xs.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
        let min_z = zs.iter().cloned().fold(f64::INFINITY, f64::min);
        let max_z = zs.iter().cloned().fold(f64::NEG_INFINITY, f64::max);

        let span_x = (max_x - min_x).max(1.0);
        let span_z = (max_z - min_z).max(1.0);

        let pad = 4.0_f64;
        let avail_w = box_w as f64 - 2.0 * pad;
        let avail_h = box_h as f64 - 2.0 * pad;
        let iso_scale = (avail_w / span_x).min(avail_h / span_z);
        let off_x = box_x as f64 + (box_w as f64 - span_x * iso_scale) * 0.5;
        let off_y = box_y as f64 + (box_h as f64 - span_z * iso_scale) * 0.5;

        let to_map = |wx: f64, wz: f64| -> (f32, f32) {
            let (rx, rz) = rot_xz(wx, wz);
            let px = off_x + (rx - min_x) * iso_scale;
            let py = off_y + (max_z - rz) * iso_scale;
            (px as f32, py as f32)
        };

        let mut prev_pt: Option<(f32, f32)> = None;
        let first_pt = to_map(track.segments[0].x, track.segments[0].z);
        for s in track.segments.iter().step_by(4) {
            let pt = to_map(s.x, s.z);
            if let Some(prev) = prev_pt {
                self.draw_line_dual(painter, game_rect, prev.0, prev.1, pt.0, pt.1, COL_WHITE, 1.0);
            }
            prev_pt = Some(pt);
        }
        if let Some(prev) = prev_pt {
            self.draw_line_dual(painter, game_rect, prev.0, prev.1, first_pt.0, first_pt.1, COL_WHITE, 1.0);
        }

        // AI opponent dots in Cyan
        for ai in &sim.ai_cars {
            let (ax, ay) = to_map(ai.world_x, ai.world_z);
            self.draw_circle_dual(painter, game_rect, ax, ay, 1.0, COL_CYAN, true, 1.0);
        }

        // Player dot in Yellow
        let (px, py) = to_map(sim.player.world_x, sim.player.world_z);
        self.draw_circle_dual(painter, game_rect, px, py, 2.0, COL_YELLOW, true, 1.0);
    }

    fn render_start_lights(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        stage: i32,
    ) {
        self.draw_box_dual(painter, game_rect, 88, 24, 80, 24, COL_BLACK, COL_WHITE);
        let cols = [
            if stage >= 1 { COL_RED } else { COL_DARK_GRAY },
            if stage >= 2 { COL_YELLOW } else { COL_DARK_GRAY },
            if stage >= 3 { COL_GREEN } else { COL_DARK_GRAY },
        ];
        for (i, &c) in cols.iter().enumerate() {
            let lx = (104 + i * 24) as f32;
            let ly = 36.0_f32;
            self.draw_circle_dual(painter, game_rect, lx, ly, 6.0, c, true, 1.0);
            self.draw_circle_dual(painter, game_rect, lx, ly, 6.0, COL_WHITE, false, 1.0);
        }
    }

    // ------------------------------------------------------------------
    // 3. MODE 7 MENUS: MAIN MENU, WING SETUP, STANDINGS & 6502 LAB
    // ------------------------------------------------------------------
    pub fn render_main_menu(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        sim: &RaceSimulation,
        cursor: usize,
        editing_name: bool,
        controller_name: &str,
    ) {
        if !self.hires_mode {
            self.fb.clear(COL_BLACK);
        } else {
            painter.rect_filled(game_rect, 0.0, Color32::BLACK);
        }

        let p = &sim.player;
        self.stroke_rect_dual(painter, game_rect, 2, 2, 252, 244, COL_YELLOW, 1.0);

        self.draw_box_dual(painter, game_rect, 8, 7, 240, 28, COL_BLUE, COL_WHITE);
        self.draw_text_dual(painter, game_rect, "ACORNSOFT  R E V S  (1985)", 128, 11, COL_YELLOW, true);
        self.draw_text_dual(painter, game_rect, "GEOFFREY J. CRAMMOND (SILVERSTONE)", 128, 23, COL_WHITE, true);

        let assist_str = if p.assisted_steering { "ON (RECOMMENDED)" } else { "OFF (UNASSISTED)" };
        let name_str = format!("{}{}", p.driver_name.trim(), if editing_name { "_" } else { "" });

        let items = [
            ("1. PRACTICE AT SILVERSTONE", "FREE LAPS & SETUP TESTING".to_string()),
            ("2. QUALIFYING SESSION", "SET GRID TIME VS 19 AI CARS".to_string()),
            ("3. START SILVERSTONE GP", format!("{} LAPS STANDING START RACE", sim.race_laps)),
            ("4. AERODYNAMIC WING SETUP", format!("FRONT: {:2}/40   REAR: {:2}/40", p.front_wing, p.rear_wing)),
            ("5. RACE LENGTH (LAPS)", format!("{} LAPS (< / > TO ADJUST)", sim.race_laps)),
            ("6. ASSISTED STEERING", assist_str.to_string()),
            ("7. DRIVER NAME", name_str),
            ("8. QUALIFYING GRID / TIMES", "VIEW ALL 20 FORMULA 3 DRIVERS".to_string()),
            ("9. 6502 & TRACK TELEMETRY", "MOXON DISASSEMBLY & 8-BIT LAB".to_string()),
        ];

        let mut y = 43;
        for (idx, (title, sub)) in items.iter().enumerate() {
            let selected = idx == cursor;
            if selected {
                self.fill_rect_dual(painter, game_rect, 8, y - 2, 240, 19, COL_RED);
            }
            self.draw_text_dual(painter, game_rect, title, 12, y, if selected { COL_YELLOW } else { COL_WHITE }, false);
            self.draw_text_dual(painter, game_rect, &format!("   {}", sub), 12, y + 8, if selected { COL_WHITE } else { COL_CYAN }, false);
            y += 20;
        }

        let ctrl_str = if !controller_name.is_empty() {
            let up = controller_name.trim().to_uppercase();
            let label = if up.contains("DUALSENSE") {
                "DUALSENSE WIRELESS".to_string()
            } else if up.contains("XBOX") {
                "XBOX WIRELESS".to_string()
            } else {
                let cleaned = up.replace("CONTROLLER", "").trim().to_string();
                if cleaned.len() > 25 {
                    cleaned.chars().take(25).collect()
                } else {
                    cleaned
                }
            };
            format!("PAD: {}", label)
        } else {
            "CONNECT XBOX OR PS5 BT CONTROLLER".to_string()
        };
        self.draw_text_dual(painter, game_rect, &ctrl_str, 128, 227, COL_GREEN, true);
        self.draw_text_dual(painter, game_rect, "UP/DN + ENTER OR A/CROSS TO SELECT", 128, 236, COL_YELLOW, true);
    }

    pub fn render_wing_setup(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        sim: &RaceSimulation,
        cursor: usize,
    ) {
        if !self.hires_mode {
            self.fb.clear(COL_BLACK);
        } else {
            painter.rect_filled(game_rect, 0.0, Color32::BLACK);
        }

        let p = &sim.player;
        let fw_u8 = p.reg_wing_front_u8;
        let rw_u8 = p.reg_wing_rear_u8;

        self.stroke_rect_dual(painter, game_rect, 2, 2, 252, 244, COL_CYAN, 1.0);
        self.draw_text_dual(painter, game_rect, "SILVERSTONE PIT GARAGE - WING SETUP", 128, 10, COL_YELLOW, true);
        self.draw_text_dual(painter, game_rect, "0 (LOW DRAG) TO 40 (MAX DOWNFORCE)", 128, 22, COL_WHITE, true);

        let sel_f = cursor == 0;
        self.draw_box_dual(painter, game_rect, 10, 38, 236, 36, if sel_f { COL_BLUE } else { COL_BLACK }, if sel_f { COL_YELLOW } else { COL_WHITE });
        self.draw_text_dual(painter, game_rect, &format!("FRONT WING: {:2}/40  (6502 BYTE: &{:02X})", p.front_wing, fw_u8), 16, 43, if sel_f { COL_YELLOW } else { COL_WHITE }, false);
        let bar_w = ((p.front_wing as f32 / 40.0) * 216.0).round() as i32;
        self.fill_rect_dual(painter, game_rect, 16, 56, 216, 10, COL_DARK_GRAY);
        self.fill_rect_dual(painter, game_rect, 16, 56, bar_w, 10, COL_RED);

        let sel_r = cursor == 1;
        self.draw_box_dual(painter, game_rect, 10, 82, 236, 36, if sel_r { COL_BLUE } else { COL_BLACK }, if sel_r { COL_YELLOW } else { COL_WHITE });
        self.draw_text_dual(painter, game_rect, &format!("REAR WING : {:2}/40  (6502 BYTE: &{:02X})", p.rear_wing, rw_u8), 16, 87, if sel_r { COL_YELLOW } else { COL_WHITE }, false);
        let bar_r = ((p.rear_wing as f32 / 40.0) * 216.0).round() as i32;
        self.fill_rect_dual(painter, game_rect, 16, 100, 216, 10, COL_DARK_GRAY);
        self.fill_rect_dual(painter, game_rect, 16, 100, bar_r, 10, COL_GREEN);

        let sel_p = cursor == 2;
        self.draw_box_dual(painter, game_rect, 10, 126, 236, 24, if sel_p { COL_BLUE } else { COL_BLACK }, if sel_p { COL_YELLOW } else { COL_WHITE });
        self.draw_text_dual(painter, game_rect, "PRESETS: [12/14] [20/20] [34/36]", 128, 134, if sel_p { COL_YELLOW } else { COL_CYAN }, true);

        let top_mph_est = 151.0 - ((p.front_wing + p.rear_wing) as f64 / 80.0) * 11.0;
        let diff = p.front_wing - p.rear_wing;
        let bal_str = if diff.abs() <= 4 {
            "NEUTRAL CORNERING BALANCE"
        } else if diff > 4 {
            "OVERSTEER (SHARP TURN-IN)"
        } else {
            "UNDERSTEER (STABLE REAR)"
        };

        self.draw_text_dual(painter, game_rect, &format!("HANGAR STRAIGHT TOP: {:5.1} MPH", top_mph_est), 14, 162, COL_WHITE, false);
        self.draw_text_dual(painter, game_rect, &format!("BALANCE: {}", bal_str), 14, 174, COL_GREEN, false);
        self.draw_text_dual(painter, game_rect, "TIP: SILVERSTONE SUITS 16/18 OR 20/20", 14, 190, COL_CYAN, false);
        self.draw_text_dual(painter, game_rect, "FOR HANGAR STRAIGHT + COPSE/STOWE.", 14, 200, COL_CYAN, false);

        self.draw_text_dual(painter, game_rect, "LEFT/RIGHT ADJUST - ENTER/ESC BACK", 128, 232, COL_YELLOW, true);
    }

    pub fn render_standings(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        sim: &RaceSimulation,
    ) {
        if !self.hires_mode {
            self.fb.clear(COL_BLACK);
        } else {
            painter.rect_filled(game_rect, 0.0, Color32::BLACK);
        }

        let is_race = sim.session_mode.is_race_like();
        let title = if is_race { "SILVERSTONE GP - RACE STANDINGS" } else { "SILVERSTONE GP - QUALIFYING GRID" };
        let order = if is_race { sim.get_race_order() } else { sim.get_qualifying_order() };

        self.draw_text_dual(painter, game_rect, title, 128, 6, COL_YELLOW, true);
        self.draw_text_dual(painter, game_rect, "POS NO  DRIVER NAME    BEST LAP   STATUS", 8, 18, COL_CYAN, false);

        let mut y = 29;
        for (pos, entrant) in order.iter().enumerate() {
            let (num, name, best, status, col) = match *entrant {
                Entrant::Player => {
                    let p = &sim.player;
                    let n: String = p.driver_name.chars().take(12).collect();
                    let b = if p.best_lap_time < 500.0 { p.best_lap_time } else { p.qualifying_best };
                    let st = if is_race { format!("LAP {}", p.laps_completed) } else { "PLAYER".to_string() };
                    (p.car_number, format!("{:12}", n), b, st, COL_YELLOW)
                }
                Entrant::Ai(idx) => {
                    let ai = &sim.ai_cars[idx];
                    let n: String = ai.name.chars().take(12).collect();
                    let b = if ai.best_lap_time < 500.0 { ai.best_lap_time } else { ai.qualifying_best };
                    let st = if is_race { format!("LAP {}", ai.laps_completed) } else { format!("{:3}MPH", ai.speed_mph as i32) };
                    let c = if (pos + 1) % 2 == 1 { COL_WHITE } else { COL_GREEN };
                    (ai.car_number, format!("{:12}", n), b, st, c)
                }
            };

            let line = format!("{:2}. #{:02} {}  {}  {}", pos + 1, num, name, format_lap_time(best), status);
            self.draw_text_dual(painter, game_rect, &line, 8, y, col, false);
            y += 10;
        }

        self.draw_text_dual(painter, game_rect, "PRESS ENTER / ESC / B TO RETURN", 128, 236, COL_RED, true);
    }

    pub fn render_lab_screen(
        &mut self,
        painter: &egui::Painter,
        game_rect: Rect,
        sim: &RaceSimulation,
        lab_section_idx: usize,
        adc_a: u8,
        adc_b: u8,
    ) {
        if !self.hires_mode {
            self.fb.clear(COL_BLACK);
        } else {
            painter.rect_filled(game_rect, 0.0, Color32::BLACK);
        }

        let p = &sim.player;
        let track = &sim.track;

        self.stroke_rect_dual(painter, game_rect, 2, 2, 252, 244, COL_MAGENTA, 1.0);
        self.draw_text_dual(painter, game_rect, "MARK MOXON DISASSEMBLY & 6502 LAB", 128, 8, COL_YELLOW, true);

        let (res_u8, carry, overflow) = adc8(adc_a as i64, adc_b as i64, 0);
        let (sub_u8, sub_c, _) = sbc8(adc_a as i64, adc_b as i64, 1);
        let prod_s16 = multiply_8x8_signed(adc_a as i64, adc_b as i64);

        self.draw_box_dual(painter, game_rect, 8, 20, 240, 54, COL_BLACK, COL_CYAN);
        self.draw_text_dual(painter, game_rect, "1. 6502 8-BIT WRAP (ARROWS ADJUST):", 12, 24, COL_CYAN, false);
        self.draw_text_dual(painter, game_rect, &format!("A={:3} (&{:02X}, s8={:+4}) B={:3} (&{:02X}, s8={:+4})", adc_a, adc_a, s8(adc_a as i64), adc_b, adc_b, s8(adc_b as i64)), 12, 35, COL_WHITE, false);
        self.draw_text_dual(painter, game_rect, &format!("ADC: {}+{} = {:3} (&{:02X}) CARRY={} V={}", adc_a, adc_b, res_u8, res_u8, carry, overflow), 12, 46, COL_YELLOW, false);
        self.draw_text_dual(painter, game_rect, &format!("SBC: {}-{} = {:3} C={} | Mul8x8S={:+6}", adc_a, adc_b, sub_u8, sub_c, prod_s16), 12, 57, COL_GREEN, false);

        self.draw_box_dual(painter, game_rect, 8, 78, 240, 56, COL_BLACK, COL_YELLOW);
        self.draw_text_dual(painter, game_rect, "2. LIVE REVS 6502 MEMORY REGISTERS:", 12, 82, COL_YELLOW, false);
        self.draw_text_dual(painter, game_rect, &format!("revsOnDial : &{:02X} ({:3}) -> {:4} RPM", p.reg_revs_u8, p.reg_revs_u8, p.rpm as i32), 12, 93, COL_WHITE, false);
        self.draw_text_dual(painter, game_rect, &format!("playerSpeed: Hi=&{:02X} Lo=&{:02X} ({:5.1}MPH)", p.reg_speed_hi, p.reg_speed_lo, p.speed_mph), 12, 103, COL_WHITE, false);
        self.draw_text_dual(painter, game_rect, &format!("steeringHi : &{:02X} (s8={:+4}) spin={:+3}", u8w(p.reg_steer_s8), p.reg_steer_s8, p.reg_spin_s8), 12, 113, COL_CYAN, false);
        self.draw_text_dual(painter, game_rect, &format!("heading16  : &{:04X} wings=&{:02X}/&{:02X}", p.reg_yaw_u16, p.reg_wing_front_u8, p.reg_wing_rear_u8), 12, 123, COL_GREEN, false);

        let sec = &track.sections[lab_section_idx % track.sections.len()];
        let seg0 = &track.segments[track.section_start_segment[sec.index]];
        self.draw_box_dual(painter, game_rect, 8, 138, 240, 88, COL_BLACK, COL_GREEN);
        self.draw_text_dual(painter, game_rect, &format!("3. SILVERSTONE SEC [{:02}/23] ('[' / ']'):", sec.index), 12, 142, COL_GREEN, false);
        self.draw_text_dual(painter, game_rect, &format!("NAME: {}", sec.name.to_uppercase()), 12, 153, COL_YELLOW, false);
        self.draw_text_dual(painter, game_rect, &format!("SEGS: {:2}  AI TARGET: {:5.1} MPH", sec.num_segments, sec.optimum_speed_mph), 12, 164, COL_WHITE, false);
        self.draw_text_dual(painter, game_rect, &format!("xTrackSecI: Hi=&{:02X} Lo=&{:02X} ({:+6.1}m)", seg0.x_hi, seg0.x_lo, seg0.x), 12, 175, COL_CYAN, false);
        self.draw_text_dual(painter, game_rect, &format!("yTrackSecI: Hi=&{:02X} Lo=&{:02X} ({:+6.1}m)", seg0.y_hi, seg0.y_lo, seg0.y), 12, 185, COL_CYAN, false);
        self.draw_text_dual(painter, game_rect, &format!("zTrackSecI: Hi=&{:02X} Lo=&{:02X} ({:+6.1}m)", seg0.z_hi, seg0.z_lo, seg0.z), 12, 195, COL_CYAN, false);
        let kerb_info = format!("L={} R={}", if sec.kerb_left { "KERB" } else { "VERGE" }, if sec.kerb_right { "KERB" } else { "VERGE" });
        self.draw_text_dual(painter, game_rect, &format!("VERGES: {}  SIGN: {}", kerb_info, sec.sign_type), 12, 206, COL_WHITE, false);

        self.draw_text_dual(painter, game_rect, "P: PHOSPHOR | F11: 15/60 FPS | ESC: BACK", 128, 234, COL_YELLOW, true);
    }

    /// Uploads and displays the 256x248 software framebuffer with CRT scanlines and phosphor tint.
    pub fn present_bbc_framebuffer(
        &mut self,
        ctx: &egui::Context,
        painter: &egui::Painter,
        game_rect: Rect,
    ) {
        if self.hires_mode {
            return;
        }
        let w = (Self::LOGICAL_W * 4) as usize;
        let h = (Self::LOGICAL_H * 4) as usize;
        let mut pixels = vec![Color32::BLACK; w * h];

        let scanline_col = Color32::from_rgb(12, 12, 12);
        for ly in 0..Self::LOGICAL_H as usize {
            for lx in 0..Self::LOGICAL_W as usize {
                let raw = self.fb.pixels[ly * Self::LOGICAL_W as usize + lx];
                let c32 = self.tint_rgb(raw);
                let base_y = ly * 4;
                let base_x = lx * 4;
                for dy in 0..4 {
                    let row_col = if self.scanlines_enabled && dy == 0 {
                        scanline_col
                    } else {
                        c32
                    };
                    let row_off = (base_y + dy) * w + base_x;
                    pixels[row_off] = row_col;
                    pixels[row_off + 1] = row_col;
                    pixels[row_off + 2] = row_col;
                    pixels[row_off + 3] = row_col;
                }
            }
        }

        let img = ColorImage {
            size: [w, h],
            source_size: egui::vec2(w as f32, h as f32),
            pixels,
        };

        if let Some(tex) = &mut self.bbc_texture {
            tex.set(img, TextureOptions::LINEAR);
        } else {
            self.bbc_texture = Some(ctx.load_texture("bbc_revs_fb", img, TextureOptions::LINEAR));
        }

        if let Some(tex) = &self.bbc_texture {
            painter.image(
                tex.id(),
                game_rect,
                Rect::from_min_max(Pos2::ZERO, Pos2::new(1.0, 1.0)),
                Color32::WHITE,
            );
        }
    }
}
