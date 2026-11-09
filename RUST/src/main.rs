//! Native Rust Implementation of Acornsoft REVS (1985 BBC Model B Edition - Silverstone).

pub mod controller;
pub mod cpu6502_math;
pub mod font;
pub mod game;
pub mod key_strip;
pub mod physics;
pub mod renderer;
pub mod silverstone;
pub mod sound;

use eframe::egui;
use game::RevsGame;
use std::path::PathBuf;

#[cfg(target_os = "macos")]
fn use_srgb_colour_space(cc: &eframe::CreationContext<'_>) {
    use objc2_app_kit::{NSColorSpace, NSView};
    use raw_window_handle::{HasWindowHandle, RawWindowHandle};

    let Ok(handle) = cc.window_handle() else { return };
    let RawWindowHandle::AppKit(appkit) = handle.as_raw() else { return };
    let view: &NSView = unsafe { appkit.ns_view.cast().as_ref() };
    if let Some(window) = view.window() {
        window.setColorSpace(Some(&NSColorSpace::sRGBColorSpace()));
    }
}

fn resolve_base_dir() -> PathBuf {
    if let Ok(exe) = std::env::current_exe() {
        // If running inside Acornsoft REVS.app/Contents/MacOS/acornsoft_revs,
        // base_dir is the parent of Acornsoft REVS.app
        if let Some(macos_dir) = exe.parent() {
            if macos_dir.ends_with("Contents/MacOS") {
                if let Some(app_dir) = macos_dir.parent().and_then(|p| p.parent()) {
                    if let Some(project_dir) = app_dir.parent() {
                        return project_dir.to_path_buf();
                    }
                }
            }
            // If running from target/release/acornsoft_revs, check if Cargo.toml is 2 levels up
            if let Some(root) = macos_dir.parent().and_then(|p| p.parent()) {
                if root.join("Cargo.toml").exists() {
                    return root.to_path_buf();
                }
            }
        }
    }
    std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."))
}

fn setup_custom_fonts(ctx: &egui::Context) {
    let mut fonts = egui::FontDefinitions::default();
    let candidates: &[(&str, u32)] = &[
        ("/System/Library/Fonts/Menlo.ttc", 1), // Index 1 is Menlo Bold on macOS (0=Regular, 1=Bold, 2=Italic, 3=Bold Italic)
        ("/System/Library/Fonts/Monaco.ttf", 0),
        ("/System/Library/Fonts/SFNSMono.ttf", 0),
        ("/Library/Fonts/SFNSMono.ttf", 0),
    ];
    for (path, font_index) in candidates {
        if let Ok(bytes) = std::fs::read(path) {
            let mut data = egui::FontData::from_owned(bytes);
            data.index = *font_index;
            fonts.font_data.insert(
                "mac_hires_mono".to_owned(),
                data.into(),
            );
            fonts
                .families
                .entry(egui::FontFamily::Monospace)
                .or_default()
                .insert(0, "mac_hires_mono".to_owned());
            break;
        }
    }
    ctx.set_fonts(fonts);
}

fn main() -> eframe::Result {
    let base_dir = resolve_base_dir();
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_title("Acornsoft REVS (1985 BBC Model B - Silverstone)")
            .with_inner_size([1024.0, 1056.0])
            .with_min_inner_size([512.0, 528.0])
            .with_icon(egui::IconData::default()),
        ..Default::default()
    };

    eframe::run_native(
        "Acornsoft REVS (1985 BBC Model B - Silverstone)",
        options,
        Box::new(move |cc| {
            #[cfg(target_os = "macos")]
            use_srgb_colour_space(cc);

            setup_custom_fonts(&cc.egui_ctx);

            cc.egui_ctx.all_styles_mut(|style| {
                style.spacing.window_margin = egui::Margin::ZERO;
            });

            Ok(Box::new(RevsGame::new(base_dir)))
        }),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::cpu6502_math::adc8;
    use crate::physics::SessionMode;
    use crate::silverstone::SilverstoneTrack;

    #[test]
    fn test_6502_math_prompt_example() {
        // From prompt: 250 + 10 gives 4 + Carry flag (not 260)
        let (res, carry, overflow) = adc8(250, 10, 0);
        assert_eq!(res, 4);
        assert_eq!(carry, 1);
        assert_eq!(overflow, 0);
    }

    #[test]
    fn test_silverstone_circuit_and_signs() {
        let track = SilverstoneTrack::new();
        assert_eq!(track.sections.len(), 24);
        assert_eq!(track.segments.len(), 960);
        assert_eq!(track.signs.len(), 16);
        assert!(track.total_length_m > 4600.0 && track.total_length_m < 4800.0);
    }

    #[test]
    fn test_game_init_and_state_transitions() {
        let base_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
        let mut game = RevsGame::new(base_dir);
        assert_eq!(game.screen_mode, "MENU");

        // F2 -> Practice Session
        game.trigger_function_strip_button(1);
        assert_eq!(game.screen_mode, "DRIVING");
        assert_eq!(game.sim.session_mode, SessionMode::Practice);
        assert!(!game.sim.player.engine_running);

        // Start engine with 'T'
        assert!(game.sim.start_engine());
        assert!(game.sim.player.engine_running);
        assert_eq!(game.sim.player.gear, 0);

        // Shift to 1st gear
        assert!(game.sim.shift_gear_up());
        assert_eq!(game.sim.player.gear, 1);

        // Step physics
        let events = game.sim.update(0.016, 0.0, 1.0, 0.0, false);
        assert!(game.sim.player.rpm > 1400.0);
        assert!(game.sim.player.speed_mph >= 0.0);
        let _ = events;
    }

    #[test]
    fn test_font_definitions() {
        let ctx = egui::Context::default();
        setup_custom_fonts(&ctx);
        let mut output = ctx.run_ui(Default::default(), |_| {});
        output.textures_delta.clear();
        let font_id_20 = egui::FontId::new(20.0, egui::FontFamily::Monospace);
        let gal_20 = ctx.fonts_mut(|f| f.layout_no_wrap("LAP 2:30.69".to_string(), font_id_20, egui::Color32::WHITE));
        assert!(gal_20.size().x > 120.0 && gal_20.size().x < 140.0);
    }
}
