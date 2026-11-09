//! Function key label strip for Acornsoft REVS (1985 BBC Model B Edition).
//! Emulates the authentic BBC Micro keyboard template strip with modern clickability.

use eframe::egui::{self, Align2, Color32, CornerRadius, FontFamily, FontId, Pos2, Rect, Stroke, StrokeKind};

pub struct FunctionKeyStrip;

impl FunctionKeyStrip {
    pub const STRIP_HEIGHT: f32 = 64.0;
    pub const NUM_BUTTONS: usize = 12;

    pub fn get_button_specs(
        assisted_steering: bool,
        show_minimap: bool,
        authentic_fps: bool,
        hires_mode: bool,
    ) -> Vec<(&'static str, &'static str, Vec<String>)> {
        let assist_lbl = if assisted_steering { "ON" } else { "OFF" };
        let map_lbl = if show_minimap { "ON" } else { "OFF" };
        let fps_lbl = if authentic_fps { "15 FPS" } else { "60 FPS" };
        let gfx_lbl = if hires_mode { "BBC Mode" } else { "Hi-Res" };

        vec![
            ("F1", "P", vec!["Main Menu".to_string(), "/ Pits".to_string()]),
            ("F2", "", vec!["Practice".to_string(), "Session".to_string()]),
            ("F3", "", vec!["Qualify".to_string(), "Session".to_string()]),
            ("F4", "", vec!["Start".to_string(), "Race".to_string()]),
            ("F5", "W", vec!["Wing".to_string(), "Setup".to_string()]),
            ("F6", "", vec!["Steer Ast".to_string(), assist_lbl.to_string()]),
            ("F7", "M", vec!["Track Map".to_string(), map_lbl.to_string()]),
            ("F8", "L", vec!["Lap Times".to_string(), "/ Grid".to_string()]),
            ("F9", "R", vec!["Restart".to_string(), "Session".to_string()]),
            ("F10", "", vec!["6502 &".to_string(), "Track Lab".to_string()]),
            ("F11", "", vec!["Timing".to_string(), fps_lbl.to_string()]),
            ("F12", "", vec!["Display".to_string(), gfx_lbl.to_string()]),
        ]
    }

    pub fn get_active_button_idx(screen_mode: &str, session_mode: &str) -> Option<usize> {
        match screen_mode {
            "MENU" => Some(0),
            "WINGS" => Some(4),
            "STANDINGS" => Some(7),
            "LAB" => Some(9),
            "DRIVING" => match session_mode {
                "PRACTICE" => Some(1),
                "QUALIFYING" => Some(2),
                "GRID_COUNTDOWN" | "RACE" | "FINISHED" => Some(3),
                _ => None,
            },
            _ => None,
        }
    }

    pub fn get_button_at(lx: f32, ly: f32) -> Option<usize> {
        if !(0.0..=1024.0).contains(&lx) || !(992.0..=(992.0 + Self::STRIP_HEIGHT)).contains(&ly) {
            return None;
        }
        let btn_w = 1024.0 / Self::NUM_BUTTONS as f32;
        let idx = (lx / btn_w).floor() as usize;
        if idx < Self::NUM_BUTTONS {
            Some(idx)
        } else {
            None
        }
    }

    pub fn render(
        painter: &egui::Painter,
        strip_rect: Rect,
        scale: f32,
        screen_mode: &str,
        session_mode: &str,
        assisted_steering: bool,
        show_minimap: bool,
        authentic_fps: bool,
        hires_mode: bool,
        hover_idx: Option<usize>,
    ) {
        // Dark charcoal background
        painter.rect_filled(strip_rect, 0.0, Color32::from_rgb(16, 17, 22));
        // Top accent line separating game view from key strip
        painter.line_segment(
            [strip_rect.left_top(), strip_rect.right_top()],
            Stroke::new(1.0 * scale, Color32::from_rgb(70, 75, 95)),
        );

        let specs = Self::get_button_specs(assisted_steering, show_minimap, authentic_fps, hires_mode);
        let active_idx = Self::get_active_button_idx(screen_mode, session_mode);
        let btn_w = strip_rect.width() / Self::NUM_BUTTONS as f32;

        for (i, (f_k, n_k, lines)) in specs.iter().enumerate() {
            let bx = strip_rect.left() + i as f32 * btn_w;
            let bw = (strip_rect.left() + (i + 1) as f32 * btn_w) - bx;
            let btn_r = Rect::from_min_size(
                Pos2::new(bx + 1.0 * scale, strip_rect.top() + 3.0 * scale),
                egui::vec2(bw - 2.0 * scale, strip_rect.height() - 6.0 * scale),
            );

            let is_active = Some(i) == active_idx;
            let is_hover = Some(i) == hover_idx;

            let (bg_col, border_col) = if is_active {
                (Color32::from_rgb(38, 34, 48), Color32::from_rgb(245, 200, 55))
            } else if is_hover {
                (Color32::from_rgb(28, 30, 42), Color32::from_rgb(130, 140, 170))
            } else {
                (Color32::from_rgb(21, 22, 29), Color32::from_rgb(46, 49, 62))
            };

            let cr = CornerRadius::same((3.0 * scale).round() as u8);
            painter.rect_filled(btn_r, cr, bg_col);
            painter.rect_stroke(btn_r, cr, Stroke::new(1.0 * scale, border_col), StrokeKind::Inside);

            // Header: Faint Fx in Red + Normal letter in Yellow/White
            let f_col = if f_k.starts_with('F') {
                Color32::from_rgb(215, 75, 75)
            } else {
                Color32::from_rgb(110, 130, 170)
            };
            let f_font = FontId::new(12.0 * scale, FontFamily::Monospace);
            let header_pos = Pos2::new(btn_r.left() + 5.0 * scale, btn_r.top() + 4.0 * scale);
            let f_rect = painter.text(header_pos, Align2::LEFT_TOP, *f_k, f_font.clone(), f_col);

            if !n_k.is_empty() {
                let sep_pos = Pos2::new(f_rect.right() + 2.0 * scale, btn_r.top() + 4.0 * scale);
                let sep_rect = painter.text(
                    sep_pos,
                    Align2::LEFT_TOP,
                    "/",
                    f_font.clone(),
                    Color32::from_rgb(80, 85, 105),
                );
                let n_col = if is_active {
                    Color32::from_rgb(255, 235, 100)
                } else {
                    Color32::from_rgb(230, 230, 240)
                };
                let n_pos = Pos2::new(sep_rect.right() + 2.0 * scale, btn_r.top() + 4.0 * scale);
                painter.text(n_pos, Align2::LEFT_TOP, *n_k, f_font, n_col);
            }

            // Action labels
            let lbl_col = if is_active {
                Color32::from_rgb(255, 235, 120)
            } else if is_hover {
                Color32::WHITE
            } else {
                Color32::from_rgb(220, 220, 230)
            };
            let lbl_font = FontId::new(11.0 * scale, FontFamily::Monospace);
            let line_spacing = 13.0 * scale;
            let total_h = lines.len() as f32 * line_spacing;
            let start_y = btn_r.top() + 20.0 * scale + ((btn_r.height() - 20.0 * scale) - total_h) * 0.5;

            for (j, line) in lines.iter().enumerate() {
                let cy = start_y + (j as f32 + 0.5) * line_spacing;
                painter.text(
                    Pos2::new(btn_r.center().x, cy),
                    Align2::CENTER_CENTER,
                    line,
                    lbl_font.clone(),
                    lbl_col,
                );
            }
        }
    }
}
