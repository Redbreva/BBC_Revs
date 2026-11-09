//! Main Game Loop & State Controller for Acornsoft REVS (1985 BBC Model B Edition).

use crate::controller::InputController;
use crate::key_strip::FunctionKeyStrip;
use crate::physics::{FrameEvents, RaceSimulation, SessionMode};
use crate::renderer::{format_lap_time, BBCRenderer};
use crate::silverstone::SilverstoneTrack;
use crate::sound::BBCSoundSystem;
use eframe::egui::{self, Color32, CursorIcon, Event, Key, Pos2, Rect, Ui};
use serde::{Deserialize, Serialize};
use std::fs;
use std::path::PathBuf;
use std::time::Instant;

fn default_driver_name() -> String {
    "G. Crammond ".to_string()
}
fn default_wing() -> i32 {
    20
}
fn default_true() -> bool {
    true
}
fn default_time() -> f64 {
    999.9
}
fn default_laps() -> i32 {
    5
}

#[derive(Serialize, Deserialize)]
struct SavedRecords {
    #[serde(default = "default_driver_name")]
    driver_name: String,
    #[serde(default = "default_wing")]
    front_wing: i32,
    #[serde(default = "default_wing")]
    rear_wing: i32,
    #[serde(default = "default_true")]
    assisted_steering: bool,
    #[serde(default = "default_time")]
    best_lap_time: f64,
    #[serde(default = "default_time")]
    qualifying_best: f64,
    #[serde(default = "default_laps")]
    race_laps: i32,
}

impl Default for SavedRecords {
    fn default() -> Self {
        Self {
            driver_name: default_driver_name(),
            front_wing: 20,
            rear_wing: 20,
            assisted_steering: true,
            best_lap_time: 999.9,
            qualifying_best: 999.9,
            race_laps: 5,
        }
    }
}

pub struct RevsGame {
    pub saves_dir: PathBuf,
    pub records_file: PathBuf,

    pub show_key_strip: bool,
    pub hover_strip_btn: Option<usize>,

    pub renderer: BBCRenderer,
    pub sound: BBCSoundSystem,
    pub input: InputController,

    pub track: SilverstoneTrack,
    pub sim: RaceSimulation,

    pub screen_mode: String,
    pub prev_screen_mode: String,
    pub menu_cursor: usize,
    pub wing_cursor: usize,
    pub editing_name: bool,
    pub paused: bool,
    pub authentic_bbc_fps: bool,

    pub lab_section_idx: usize,
    pub lab_adc_a: u8,
    pub lab_adc_b: u8,

    pub banner_message: String,
    pub banner_timer: f64,

    last_frame_instant: Instant,
    last_physics_instant: Instant,
}

impl RevsGame {
    pub fn new(base_dir: PathBuf) -> Self {
        let saves_dir = if base_dir.join("SAVES").exists() || base_dir.join("CONTROLS.md").exists() {
            base_dir.join("SAVES")
        } else if let Some(parent) = base_dir.parent() {
            if parent.join("SAVES").exists() || parent.join("CONTROLS.md").exists() {
                parent.join("SAVES")
            } else {
                base_dir.join("SAVES")
            }
        } else {
            base_dir.join("SAVES")
        };
        let _ = fs::create_dir_all(&saves_dir);
        let records_file = saves_dir.join("silverstone_records.json");

        let track = SilverstoneTrack::new();
        let sim = RaceSimulation::new(track.clone());

        let mut game = Self {
            saves_dir,
            records_file,
            show_key_strip: true,
            hover_strip_btn: None,
            renderer: BBCRenderer::new(),
            sound: BBCSoundSystem::new(true),
            input: InputController::new(),
            track,
            sim,
            screen_mode: "MENU".to_string(),
            prev_screen_mode: "MENU".to_string(),
            menu_cursor: 0,
            wing_cursor: 0,
            editing_name: false,
            paused: false,
            authentic_bbc_fps: false,
            lab_section_idx: 0,
            lab_adc_a: 250,
            lab_adc_b: 10,
            banner_message: String::new(),
            banner_timer: 0.0,
            last_frame_instant: Instant::now(),
            last_physics_instant: Instant::now(),
        };

        game.load_records();
        game
    }

    fn load_records(&mut self) {
        if !self.records_file.exists() {
            return;
        }
        if let Ok(content) = fs::read_to_string(&self.records_file) {
            if let Ok(records) = serde_json::from_str::<SavedRecords>(&content) {
                let p = &mut self.sim.player;
                p.driver_name = records.driver_name;
                p.front_wing = records.front_wing;
                p.rear_wing = records.rear_wing;
                p.assisted_steering = records.assisted_steering;
                p.best_lap_time = records.best_lap_time;
                p.qualifying_best = records.qualifying_best;
                self.sim.race_laps = records.race_laps;
                p.scale_wing_settings_6502();
            }
        }
    }

    fn save_records(&self) {
        let p = &self.sim.player;
        let records = SavedRecords {
            driver_name: p.driver_name.clone(),
            front_wing: p.front_wing,
            rear_wing: p.rear_wing,
            assisted_steering: p.assisted_steering,
            best_lap_time: (p.best_lap_time * 1000.0).round() / 1000.0,
            qualifying_best: (p.qualifying_best * 1000.0).round() / 1000.0,
            race_laps: self.sim.race_laps,
        };
        if let Ok(json_str) = serde_json::to_string_pretty(&records) {
            let _ = fs::write(&self.records_file, json_str);
        }
    }

    pub fn show_message(&mut self, text: &str, duration: f64) {
        self.banner_message = text.to_string();
        self.banner_timer = duration;
    }

    pub fn trigger_function_strip_button(&mut self, idx: usize) {
        self.sound.play("beep");
        match idx {
            0 => {
                // F1: Main Menu / Pits
                self.screen_mode = "MENU".to_string();
                self.paused = false;
            }
            1 => {
                // F2: Practice Session
                self.sim.reset_session(SessionMode::Practice);
                self.screen_mode = "DRIVING".to_string();
                self.paused = false;
                self.show_message("SILVERSTONE PRACTICE - PRESS 'T' TO START ENGINE", 3.0);
            }
            2 => {
                // F3: Qualifying Session
                self.sim.reset_session(SessionMode::Qualifying);
                self.screen_mode = "DRIVING".to_string();
                self.paused = false;
                self.show_message("QUALIFYING SESSION - SET FASTEST LAP!", 3.0);
            }
            3 => {
                // F4: Start Race
                self.sim.reset_session(SessionMode::GridCountdown);
                self.screen_mode = "DRIVING".to_string();
                self.paused = false;
                self.show_message("ON THE GRID - START ENGINE ('T') & SELECT 1ST!", 3.5);
            }
            4 => {
                // F5: Wing Setup
                self.prev_screen_mode = self.screen_mode.clone();
                self.screen_mode = "WINGS".to_string();
            }
            5 => {
                // F6: Toggle Assisted Steering
                self.sim.player.assisted_steering = !self.sim.player.assisted_steering;
                let state = if self.sim.player.assisted_steering { "ON" } else { "OFF" };
                self.show_message(&format!("ASSISTED STEERING: {}", state), 2.2);
                self.save_records();
            }
            6 => {
                // F7: Toggle Track Map Overlay
                self.renderer.show_minimap = !self.renderer.show_minimap;
                let state = if self.renderer.show_minimap { "ON" } else { "OFF" };
                self.show_message(&format!("SILVERSTONE TRACK MAP: {}", state), 2.0);
            }
            7 => {
                // F8: Standings / Lap Times
                self.prev_screen_mode = self.screen_mode.clone();
                self.screen_mode = "STANDINGS".to_string();
            }
            8 => {
                // F9: Restart Session
                let m = if self.sim.session_mode != SessionMode::Finished {
                    self.sim.session_mode
                } else {
                    SessionMode::Race
                };
                self.sim.reset_session(m);
                self.screen_mode = "DRIVING".to_string();
                self.paused = false;
                self.show_message("SESSION RESTARTED", 2.0);
            }
            9 => {
                // F10: 6502 & Silverstone Track Lab
                if self.screen_mode == "LAB" {
                    self.screen_mode = if self.prev_screen_mode != "LAB" {
                        self.prev_screen_mode.clone()
                    } else {
                        "DRIVING".to_string()
                    };
                } else {
                    self.prev_screen_mode = self.screen_mode.clone();
                    let (seg_idx, _, _, _, _) = self.track.sample_at_distance(self.sim.player.lap_distance_m);
                    self.lab_section_idx = self.track.segments[seg_idx].section_idx;
                    self.screen_mode = "LAB".to_string();
                }
            }
            10 => {
                // F11: 15 FPS / 60 FPS Timing
                self.authentic_bbc_fps = !self.authentic_bbc_fps;
                let fps_txt = if self.authentic_bbc_fps {
                    "AUTHENTIC 1985 BBC 15 FPS"
                } else {
                    "MODERN SMOOTH 60 FPS"
                };
                self.show_message(&format!("TIMING MODE: {}", fps_txt), 2.4);
            }
            11 => {
                // F12: BBC Mode 5 / Hi-Res Vector Mode
                self.renderer.hires_mode = !self.renderer.hires_mode;
                self.sound.set_hires_mode(self.renderer.hires_mode);
                let gfx_txt = if self.renderer.hires_mode {
                    "HI-RES VECTOR & ACOUSTIC AUDIO (1024x992)"
                } else {
                    "AUTHENTIC BBC MODE 5 & SN76489 (256x248)"
                };
                self.show_message(gfx_txt, 2.4);
            }
            _ => {}
        }
    }

    fn process_frame_events(&mut self, events: &FrameEvents) {
        if events.start_beep {
            self.sound.play("start_red");
            self.input.rumble(0.25, 0.35, 90);
        }
        if events.start_go {
            self.sound.play("start_go");
            self.show_message("GREEN FLAG - GO! GO! GO!", 2.2);
            self.input.rumble(0.5, 0.7, 160);
        }
        if events.collision {
            self.sound.play("collision");
            self.input.rumble(0.85, 1.0, 220);
            self.show_message("CONTACT! WATCH YOUR NOSECONE!", 1.8);
        } else if events.skid {
            self.sound.play("skid");
            self.input.rumble(0.35, 0.65, 65);
        } else if events.kerb {
            self.sound.play("kerb");
            self.input.rumble(0.45, 0.50, 50);
        } else if events.grass {
            self.sound.play("grass");
            self.input.rumble(0.55, 0.30, 65);
        }

        if events.lap_completed {
            self.sound.play("lap_chime");
            self.save_records();
            let last_time = self.sim.player.last_lap_time;
            let best_time = self.sim.player.best_lap_time;
            let laps_done = self.sim.player.laps_completed;
            let lap_str = format_lap_time(last_time);
            if last_time <= best_time + 0.001 {
                self.show_message(&format!("FASTEST LAP! {}", lap_str), 3.5);
            } else {
                self.show_message(&format!("LAP {} TIME: {}", laps_done, lap_str), 3.0);
            }
        }
    }

    fn activate_menu_item(&mut self, idx: usize) {
        self.sound.play("beep");
        match idx {
            0 => self.trigger_function_strip_button(1), // Practice
            1 => self.trigger_function_strip_button(2), // Qualifying
            2 => self.trigger_function_strip_button(3), // Start GP Race
            3 => self.trigger_function_strip_button(4), // Wing Setup
            4 => {
                self.sim.race_laps = if self.sim.race_laps >= 20 { 3 } else { self.sim.race_laps + 2 };
                self.save_records();
            }
            5 => self.trigger_function_strip_button(5), // Toggle Assisted Steering
            6 => {
                self.editing_name = true;
                self.sim.player.driver_name = self.sim.player.driver_name.trim().to_string();
            }
            7 => self.trigger_function_strip_button(7), // Standings
            8 => self.trigger_function_strip_button(9), // 6502 Lab
            _ => {}
        }
    }

    fn handle_joybutton(&mut self, button: usize) {
        // Menu / Options (6) -> Toggle 6502 Lab
        if button == 6 {
            self.trigger_function_strip_button(9);
            return;
        }

        // View / Create / Touchpad (4, 15) -> Main Menu / Pits
        if button == 4 || button == 15 {
            if self.screen_mode == "MENU" {
                self.trigger_function_strip_button(7); // Standings
            } else {
                self.trigger_function_strip_button(0); // Main Menu
            }
            return;
        }

        match self.screen_mode.as_str() {
            "MENU" => {
                if button == 11 {
                    // DPAD_UP
                    self.menu_cursor = (self.menu_cursor + 8) % 9;
                    self.sound.play("beep");
                } else if button == 12 {
                    // DPAD_DOWN
                    self.menu_cursor = (self.menu_cursor + 1) % 9;
                    self.sound.play("beep");
                } else if button == 13 {
                    // DPAD_LEFT
                    if self.menu_cursor == 4 {
                        self.sim.race_laps = (self.sim.race_laps - 1).max(1);
                        self.save_records();
                        self.sound.play("beep");
                    } else if self.menu_cursor == 5 {
                        self.trigger_function_strip_button(5);
                    }
                } else if button == 14 {
                    // DPAD_RIGHT
                    if self.menu_cursor == 4 {
                        self.sim.race_laps = (self.sim.race_laps + 1).min(50);
                        self.save_records();
                        self.sound.play("beep");
                    } else if self.menu_cursor == 5 {
                        self.trigger_function_strip_button(5);
                    }
                } else if button == 0 || button == 3 {
                    // A / Cross or Y / Triangle
                    self.activate_menu_item(self.menu_cursor);
                }
            }
            "WINGS" => {
                let p = &mut self.sim.player;
                if button == 11 {
                    self.wing_cursor = (self.wing_cursor + 2) % 3;
                    self.sound.play("beep");
                } else if button == 12 {
                    self.wing_cursor = (self.wing_cursor + 1) % 3;
                    self.sound.play("beep");
                } else if button == 13 {
                    if self.wing_cursor == 0 {
                        p.front_wing = (p.front_wing - 1).max(0);
                    } else if self.wing_cursor == 1 {
                        p.rear_wing = (p.rear_wing - 1).max(0);
                    } else {
                        p.front_wing = 12;
                        p.rear_wing = 14;
                    }
                    p.scale_wing_settings_6502();
                    self.save_records();
                    self.sound.play("beep");
                } else if button == 14 {
                    if self.wing_cursor == 0 {
                        p.front_wing = (p.front_wing + 1).min(40);
                    } else if self.wing_cursor == 1 {
                        p.rear_wing = (p.rear_wing + 1).min(40);
                    } else if (p.front_wing, p.rear_wing) == (12, 14) {
                        p.front_wing = 20;
                        p.rear_wing = 20;
                    } else {
                        p.front_wing = 34;
                        p.rear_wing = 36;
                    }
                    p.scale_wing_settings_6502();
                    self.save_records();
                    self.sound.play("beep");
                } else if button == 0 || button == 1 {
                    self.screen_mode = if self.prev_screen_mode != "WINGS" {
                        self.prev_screen_mode.clone()
                    } else {
                        "DRIVING".to_string()
                    };
                    self.sound.play("beep");
                }
            }
            "STANDINGS" => {
                if button == 0 || button == 1 || button == 2 || button == 3 {
                    self.screen_mode = "MENU".to_string();
                    self.sound.play("beep");
                }
            }
            "LAB" => {
                if button == 13 {
                    self.lab_adc_a = self.lab_adc_a.wrapping_sub(1);
                    self.sound.play("beep");
                } else if button == 14 {
                    self.lab_adc_a = self.lab_adc_a.wrapping_add(1);
                    self.sound.play("beep");
                } else if button == 12 {
                    self.lab_adc_b = self.lab_adc_b.wrapping_sub(1);
                    self.sound.play("beep");
                } else if button == 11 {
                    self.lab_adc_b = self.lab_adc_b.wrapping_add(1);
                    self.sound.play("beep");
                } else if button == 9 {
                    // L1 / LB
                    self.lab_section_idx = (self.lab_section_idx + self.track.sections.len() - 1) % self.track.sections.len();
                    self.sound.play("beep");
                } else if button == 10 {
                    // R1 / RB
                    self.lab_section_idx = (self.lab_section_idx + 1) % self.track.sections.len();
                    self.sound.play("beep");
                } else if button == 1 {
                    self.screen_mode = if self.prev_screen_mode != "LAB" {
                        self.prev_screen_mode.clone()
                    } else {
                        "DRIVING".to_string()
                    };
                    self.sound.play("beep");
                }
            }
            _ => {
                // DRIVING Mode Buttons
                if button == 3 {
                    // Y / Triangle: Start engine ('T')
                    self.sound.play("starter");
                    if self.sim.start_engine() {
                        self.show_message("ENGINE RUNNING - PRESS R1/RB FOR 1ST GEAR", 2.5);
                    } else if self.sim.player.gear == 0 && self.sim.player.speed_mph.abs() < 2.0 {
                        self.sim.shift_gear_up();
                        self.sound.play("shift");
                    }
                } else if button == 10 || button == 1 {
                    // RB / R1 or B / Circle: Shift up ('Q')
                    if self.sim.shift_gear_up() {
                        self.sound.play("shift");
                    }
                } else if button == 9 {
                    // LB / L1: Shift down ('TAB')
                    if self.sim.shift_gear_down() {
                        self.sound.play("shift");
                    }
                } else if button == 8 {
                    // RS / R3: Toggle minimap
                    self.trigger_function_strip_button(6);
                }
            }
        }
    }

    fn handle_keydown(&mut self, key: Key, shift: bool) {
        // Global Function Keys F1..F12
        let f_keys = [
            Key::F1, Key::F2, Key::F3, Key::F4, Key::F5, Key::F6,
            Key::F7, Key::F8, Key::F9, Key::F10, Key::F11, Key::F12,
        ];
        for (i, &fk) in f_keys.iter().enumerate() {
            if key == fk {
                self.trigger_function_strip_button(i);
                return;
            }
        }

        // Driver Name editing
        if self.editing_name && self.screen_mode == "MENU" {
            if key == Key::Enter || key == Key::Escape {
                self.editing_name = false;
                if self.sim.player.driver_name.trim().is_empty() {
                    self.sim.player.driver_name = default_driver_name();
                }
                self.save_records();
                self.sound.play("beep");
            } else if key == Key::Backspace {
                let mut cur = self.sim.player.driver_name.trim_end().to_string();
                cur.pop();
                self.sim.player.driver_name = cur;
            }
            return;
        }

        match self.screen_mode.as_str() {
            "MENU" => {
                if key == Key::ArrowUp || key == Key::W {
                    self.menu_cursor = (self.menu_cursor + 8) % 9;
                    self.sound.play("beep");
                } else if key == Key::ArrowDown || key == Key::S {
                    self.menu_cursor = (self.menu_cursor + 1) % 9;
                    self.sound.play("beep");
                } else if key == Key::ArrowLeft || key == Key::Comma {
                    if self.menu_cursor == 4 {
                        self.sim.race_laps = (self.sim.race_laps - 1).max(1);
                        self.save_records();
                        self.sound.play("beep");
                    } else if self.menu_cursor == 5 {
                        self.trigger_function_strip_button(5);
                    }
                } else if key == Key::ArrowRight || key == Key::Period {
                    if self.menu_cursor == 4 {
                        self.sim.race_laps = (self.sim.race_laps + 1).min(50);
                        self.save_records();
                        self.sound.play("beep");
                    } else if self.menu_cursor == 5 {
                        self.trigger_function_strip_button(5);
                    }
                } else if key == Key::Enter || key == Key::Space {
                    self.activate_menu_item(self.menu_cursor);
                } else {
                    let num_keys = [Key::Num1, Key::Num2, Key::Num3, Key::Num4, Key::Num5, Key::Num6, Key::Num7, Key::Num8, Key::Num9];
                    for (i, &nk) in num_keys.iter().enumerate() {
                        if key == nk {
                            self.menu_cursor = i;
                            self.activate_menu_item(i);
                            break;
                        }
                    }
                }
            }
            "WINGS" => {
                let p = &mut self.sim.player;
                if key == Key::ArrowUp || key == Key::W {
                    self.wing_cursor = (self.wing_cursor + 2) % 3;
                    self.sound.play("beep");
                } else if key == Key::ArrowDown || key == Key::S {
                    self.wing_cursor = (self.wing_cursor + 1) % 3;
                    self.sound.play("beep");
                } else if key == Key::ArrowLeft || key == Key::Comma || key == Key::L {
                    if self.wing_cursor == 0 {
                        p.front_wing = (p.front_wing - 1).max(0);
                    } else if self.wing_cursor == 1 {
                        p.rear_wing = (p.rear_wing - 1).max(0);
                    } else {
                        p.front_wing = 12;
                        p.rear_wing = 14;
                    }
                    p.scale_wing_settings_6502();
                    self.save_records();
                    self.sound.play("beep");
                } else if key == Key::ArrowRight || key == Key::Period || key == Key::Semicolon {
                    if self.wing_cursor == 0 {
                        p.front_wing = (p.front_wing + 1).min(40);
                    } else if self.wing_cursor == 1 {
                        p.rear_wing = (p.rear_wing + 1).min(40);
                    } else if (p.front_wing, p.rear_wing) == (12, 14) {
                        p.front_wing = 20;
                        p.rear_wing = 20;
                    } else {
                        p.front_wing = 34;
                        p.rear_wing = 36;
                    }
                    p.scale_wing_settings_6502();
                    self.save_records();
                    self.sound.play("beep");
                } else if key == Key::Enter || key == Key::Escape || key == Key::Space {
                    self.screen_mode = if self.prev_screen_mode != "WINGS" {
                        self.prev_screen_mode.clone()
                    } else {
                        "DRIVING".to_string()
                    };
                    self.sound.play("beep");
                }
            }
            "STANDINGS" => {
                if key == Key::Enter || key == Key::Escape || key == Key::Space || key == Key::B {
                    self.screen_mode = if self.prev_screen_mode != "STANDINGS" {
                        self.prev_screen_mode.clone()
                    } else {
                        "MENU".to_string()
                    };
                    self.sound.play("beep");
                }
            }
            "LAB" => {
                if key == Key::ArrowLeft {
                    self.lab_adc_a = self.lab_adc_a.wrapping_sub(1);
                    self.sound.play("beep");
                } else if key == Key::ArrowRight {
                    self.lab_adc_a = self.lab_adc_a.wrapping_add(1);
                    self.sound.play("beep");
                } else if key == Key::ArrowDown {
                    self.lab_adc_b = self.lab_adc_b.wrapping_sub(1);
                    self.sound.play("beep");
                } else if key == Key::ArrowUp {
                    self.lab_adc_b = self.lab_adc_b.wrapping_add(1);
                    self.sound.play("beep");
                } else if key == Key::OpenBracket {
                    self.lab_section_idx = (self.lab_section_idx + self.track.sections.len() - 1) % self.track.sections.len();
                    self.sound.play("beep");
                } else if key == Key::CloseBracket {
                    self.lab_section_idx = (self.lab_section_idx + 1) % self.track.sections.len();
                    self.sound.play("beep");
                } else if key == Key::P {
                    let modes = ["CLASSIC", "GREEN", "AMBER"];
                    let cur = modes.iter().position(|&m| m == self.renderer.phosphor_mode).unwrap_or(0);
                    self.renderer.phosphor_mode = modes[(cur + 1) % modes.len()].to_string();
                    self.sound.play("beep");
                } else if key == Key::Escape || key == Key::Enter {
                    self.screen_mode = if self.prev_screen_mode != "LAB" {
                        self.prev_screen_mode.clone()
                    } else {
                        "DRIVING".to_string()
                    };
                    self.sound.play("beep");
                }
            }
            _ => {
                // DRIVING Mode Keyboard Controls
                if shift && key == Key::P {
                    self.trigger_function_strip_button(0); // Pits / Menu
                    return;
                }
                if shift && key == Key::R {
                    self.trigger_function_strip_button(8); // Restart
                    return;
                }
                if shift && key == Key::A {
                    self.trigger_function_strip_button(5); // Assisted steering
                    return;
                }
                if shift && key == Key::S {
                    self.sound.enabled = !self.sound.enabled;
                    let s_txt = if self.sound.enabled { "ON" } else { "OFF" };
                    self.show_message(&format!("SOUND: {}", s_txt), 2.0);
                    return;
                }

                // Starter ('T')
                if key == Key::T {
                    self.sound.play("starter");
                    if self.sim.start_engine() {
                        self.show_message("ENGINE RUNNING - SHIFT UP ('Q') FOR 1ST GEAR", 2.5);
                    }
                    return;
                }

                // Gear shift up ('Q', 'W', PageUp)
                if key == Key::Q || key == Key::W || key == Key::PageUp {
                    if self.sim.shift_gear_up() {
                        self.sound.play("shift");
                    }
                    return;
                }

                // Gear shift down ('Tab', 'Z', PageDown)
                if key == Key::Tab || key == Key::Z || key == Key::PageDown {
                    if self.sim.shift_gear_down() {
                        self.sound.play("shift");
                    }
                    return;
                }

                // Direct gears
                let p = &mut self.sim.player;
                if key == Key::Num1 { p.gear = 1; self.sound.play("shift"); return; }
                if key == Key::Num2 { p.gear = 2; self.sound.play("shift"); return; }
                if key == Key::Num3 { p.gear = 3; self.sound.play("shift"); return; }
                if key == Key::Num4 { p.gear = 4; self.sound.play("shift"); return; }
                if key == Key::Num5 { p.gear = 5; self.sound.play("shift"); return; }
                if key == Key::Num0 || key == Key::N { p.gear = 0; self.sound.play("shift"); return; }
                if key == Key::R && !shift {
                    if p.speed_mph < 15.0 {
                        p.gear = -1;
                        self.sound.play("shift");
                    }
                    return;
                }

                // Pause ('P' or 'F')
                if key == Key::P || key == Key::F {
                    self.paused = !self.paused;
                    self.sound.play("beep");
                    return;
                }

                // Minimap ('M')
                if key == Key::M {
                    self.trigger_function_strip_button(6);
                    return;
                }

                // Escape -> Menu
                if key == Key::Escape {
                    self.trigger_function_strip_button(0);
                    return;
                }

                // Enter on Finished -> Standings
                if key == Key::Enter && self.sim.session_mode == SessionMode::Finished {
                    self.trigger_function_strip_button(7);
                }
            }
        }
    }
}

impl eframe::App for RevsGame {
    fn ui(&mut self, ui: &mut Ui, _frame: &mut eframe::Frame) {
        let ctx = ui.ctx().clone();
        let now = Instant::now();
        let dt = now.duration_since(self.last_frame_instant).as_secs_f64().min(0.06);
        self.last_frame_instant = now;

        // Poll gamepad hotplug and button clicks
        let (hotplug_msg, joy_buttons) = self.input.poll_gamepad_events();
        if let Some(msg) = hotplug_msg {
            self.show_message(&msg, 3.0);
            self.sound.play("beep");
        }
        for b in joy_buttons {
            self.handle_joybutton(b);
        }

        // Layout calculation inside window (Letterbox)
        let win_rect = ui.max_rect();
        ui.painter().rect_filled(win_rect, 0.0, Color32::from_rgb(10, 11, 14));

        let strip_h = if self.show_key_strip { FunctionKeyStrip::STRIP_HEIGHT } else { 0.0 };
        let logical_w = 1024.0_f32;
        let logical_h = 992.0_f32 + strip_h;
        let scale = (win_rect.width() / logical_w).min(win_rect.height() / logical_h).max(0.1);

        let target_w = logical_w * scale;
        let target_h = logical_h * scale;
        let ox = win_rect.left() + (win_rect.width() - target_w) * 0.5;
        let oy = win_rect.top() + (win_rect.height() - target_h) * 0.5;

        let game_rect = Rect::from_min_size(Pos2::new(ox, oy), egui::vec2(1024.0 * scale, 992.0 * scale));
        let strip_rect = Rect::from_min_size(Pos2::new(ox, oy + 992.0 * scale), egui::vec2(1024.0 * scale, strip_h * scale));

        // Event handling
        let mut key_events = Vec::new();
        let mut text_events = Vec::new();
        let mut pointer_pos: Option<Pos2> = None;
        let mut primary_clicked = false;

        ctx.input(|i| {
            pointer_pos = i.pointer.hover_pos();
            primary_clicked = i.pointer.primary_clicked();
            for ev in &i.events {
                match ev {
                    Event::Key { key, pressed: true, repeat: false, modifiers, .. } => {
                        key_events.push((*key, modifiers.shift));
                    }
                    Event::Text(t) => {
                        text_events.push(t.clone());
                    }
                    _ => {}
                }
            }
        });

        // Function Key Strip Hover & Click
        if self.show_key_strip {
            if let Some(pos) = pointer_pos {
                if strip_rect.contains(pos) {
                    ui.output_mut(|o| o.cursor_icon = CursorIcon::PointingHand);
                    let lx = (pos.x - strip_rect.left()) / scale;
                    let ly = 992.0 + (pos.y - strip_rect.top()) / scale;
                    self.hover_strip_btn = FunctionKeyStrip::get_button_at(lx, ly);
                    if primary_clicked {
                        if let Some(idx) = self.hover_strip_btn {
                            self.trigger_function_strip_button(idx);
                        }
                    }
                } else {
                    self.hover_strip_btn = None;
                }
            }
        }

        // Handle Text Typing (Driver Name)
        if self.editing_name && self.screen_mode == "MENU" {
            for text in text_events {
                for ch in text.chars() {
                    if ch >= ' ' && ch <= '~' && self.sim.player.driver_name.trim_end().len() < 12 {
                        let mut cur = self.sim.player.driver_name.trim_end().to_string();
                        cur.push(ch);
                        self.sim.player.driver_name = cur;
                    }
                }
            }
        }

        // Handle Keyboard Events
        for (k, shift) in key_events {
            self.handle_keydown(k, shift);
        }

        // Banner timer
        if self.banner_timer > 0.0 {
            self.banner_timer = (self.banner_timer - dt).max(0.0);
            if self.banner_timer == 0.0 {
                self.banner_message.clear();
            }
        }

        // Physics update (15 FPS authentic BBC Model B or 60 FPS modern smooth)
        let target_physics_dt = if self.authentic_bbc_fps { 1.0 / 15.0 } else { 1.0 / 60.0 };
        let elapsed_phys = now.duration_since(self.last_physics_instant).as_secs_f64();

        if self.screen_mode == "DRIVING" && !self.paused {
            if elapsed_phys >= target_physics_dt * 0.85 {
                let step_dt = elapsed_phys.min(0.08);
                self.last_physics_instant = now;

                let ctrl = self.input.poll_driving_controls(&ctx);
                let events = self.sim.update(
                    step_dt,
                    ctrl.steer,
                    ctrl.throttle,
                    ctrl.brake,
                    ctrl.steer_amplifier,
                );
                self.sound.update_engine_sound(
                    self.sim.player.engine_running,
                    self.sim.player.rpm,
                    self.sim.player.throttle,
                    step_dt,
                );
                self.process_frame_events(&events);
            }
        } else {
            self.sound.stop_engine();
            self.last_physics_instant = now;
        }

        // Rendering
        let painter = ui.painter_at(win_rect);

        match self.screen_mode.as_str() {
            "MENU" => {
                let cname = self.input.connected_name.clone();
                self.renderer.render_main_menu(
                    &painter,
                    game_rect,
                    &self.sim,
                    self.menu_cursor,
                    self.editing_name,
                    &cname,
                );
            }
            "WINGS" => {
                self.renderer.render_wing_setup(
                    &painter,
                    game_rect,
                    &self.sim,
                    self.wing_cursor,
                );
            }
            "STANDINGS" => {
                self.renderer.render_standings(
                    &painter,
                    game_rect,
                    &self.sim,
                );
            }
            "LAB" => {
                self.renderer.render_lab_screen(
                    &painter,
                    game_rect,
                    &self.sim,
                    self.lab_section_idx,
                    self.lab_adc_a,
                    self.lab_adc_b,
                );
            }
            _ => {
                let msg = self.banner_message.clone();
                self.renderer.render_driving_view(
                    &painter,
                    game_rect,
                    &self.sim,
                    &msg,
                    self.paused,
                );
            }
        }

        // In BBC Mode, blit the 256x248 framebuffer
        self.renderer.present_bbc_framebuffer(&ctx, &painter, game_rect);

        // Render Function Key Strip
        if self.show_key_strip {
            let session_tag = match self.sim.session_mode {
                SessionMode::Practice => "PRACTICE",
                SessionMode::Qualifying => "QUALIFYING",
                SessionMode::GridCountdown => "GRID_COUNTDOWN",
                SessionMode::Race => "RACE",
                SessionMode::Finished => "FINISHED",
            };
            FunctionKeyStrip::render(
                &painter,
                strip_rect,
                scale,
                &self.screen_mode,
                session_tag,
                self.sim.player.assisted_steering,
                self.renderer.show_minimap,
                self.authentic_bbc_fps,
                self.renderer.hires_mode,
                self.hover_strip_btn,
            );
        }

        ctx.request_repaint();
    }
}
