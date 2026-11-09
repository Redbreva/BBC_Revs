//! Xbox Bluetooth & Sony PS5 DualSense Controller + BBC Model B Keyboard Input Manager.

use eframe::egui::{self, Key};
use std::ffi::CStr;

#[repr(C)]
#[derive(Clone, Copy)]
pub struct RevsGamepadRaw {
    pub connected: i32,
    pub name: [u8; 64],
    pub lx: f32,
    pub ly: f32,
    pub rx: f32,
    pub ry: f32,
    pub l2: f32,
    pub r2: f32,
    pub buttons: u32,
}

impl Default for RevsGamepadRaw {
    fn default() -> Self {
        Self {
            connected: 0,
            name: [0; 64],
            lx: 0.0,
            ly: 0.0,
            rx: 0.0,
            ry: 0.0,
            l2: 0.0,
            r2: 0.0,
            buttons: 0,
        }
    }
}

#[cfg(target_os = "macos")]
extern "C" {
    fn revs_poll_gamepad(out_state: *mut RevsGamepadRaw);
    fn revs_rumble(low_freq: f32, high_freq: f32, duration_ms: i32);
}

#[derive(Clone, Debug, Default)]
pub struct DrivingControlState {
    pub steer: f64,
    pub throttle: f64,
    pub brake: f64,
    pub steer_amplifier: bool,
    pub controller_name: String,
    pub controller_connected: bool,
}

pub struct InputController {
    pub rumble_enabled: bool,
    prev_connected: bool,
    prev_buttons: u32,
    last_raw: RevsGamepadRaw,
    pub connected_name: String,
}

impl InputController {
    const DEADZONE: f64 = 0.12;

    pub fn new() -> Self {
        let mut ctrl = Self {
            rumble_enabled: true,
            prev_connected: false,
            prev_buttons: 0,
            last_raw: RevsGamepadRaw::default(),
            connected_name: String::new(),
        };
        let _ = ctrl.poll_gamepad_events();
        ctrl
    }

    fn apply_deadzone(&self, val: f64) -> f64 {
        if val.abs() < Self::DEADZONE {
            return 0.0;
        }
        let sign = if val > 0.0 { 1.0 } else { -1.0 };
        let norm = (val.abs() - Self::DEADZONE) / (1.0 - Self::DEADZONE);
        sign * norm.powf(1.35)
    }

    pub fn rumble(&self, low_freq: f32, high_freq: f32, duration_ms: i32) {
        if !self.rumble_enabled {
            return;
        }
        #[cfg(target_os = "macos")]
        unsafe {
            revs_rumble(low_freq, high_freq, duration_ms);
        }
    }

    /// Polls the gamepad for hotplug messages and newly pressed buttons (0..15).
    pub fn poll_gamepad_events(&mut self) -> (Option<String>, Vec<usize>) {
        let mut raw = RevsGamepadRaw::default();
        #[cfg(target_os = "macos")]
        unsafe {
            revs_poll_gamepad(&mut raw);
        }

        let is_conn = raw.connected != 0;
        let mut hotplug_msg = None;

        if is_conn {
            let cstr = CStr::from_bytes_until_nul(&raw.name).unwrap_or_default();
            self.connected_name = cstr.to_string_lossy().into_owned();
        } else {
            self.connected_name.clear();
        }

        if is_conn && !self.prev_connected {
            hotplug_msg = Some(format!("CONTROLLER READY: {}", self.connected_name.to_uppercase()));
        } else if !is_conn && self.prev_connected {
            hotplug_msg = Some("CONTROLLER DISCONNECTED".to_string());
        }

        let mut pressed_buttons = Vec::new();
        if is_conn {
            let newly_pressed = raw.buttons & !self.prev_buttons;
            for b in 0..16 {
                if (newly_pressed & (1u32 << b)) != 0 {
                    pressed_buttons.push(b);
                }
            }
        }

        self.prev_connected = is_conn;
        self.prev_buttons = raw.buttons;
        self.last_raw = raw;

        (hotplug_msg, pressed_buttons)
    }

    /// Polls driving controls combining keyboard and controller.
    pub fn poll_driving_controls(&self, ctx: &egui::Context) -> DrivingControlState {
        let mut state = DrivingControlState {
            controller_name: self.connected_name.clone(),
            controller_connected: self.prev_connected,
            ..Default::default()
        };

        // --- Authentic 1985 BBC Model B Keyboard Controls ---
        ctx.input(|i| {
            // Steer Left: 'L', ',' or Left Arrow
            if i.key_down(Key::L) || i.key_down(Key::Comma) || i.key_down(Key::ArrowLeft) {
                state.steer -= 1.0;
            }
            // Steer Right: ';' / ':', '.' or Right Arrow
            if i.key_down(Key::Semicolon) || i.key_down(Key::Quote) || i.key_down(Key::Period) || i.key_down(Key::ArrowRight) {
                state.steer += 1.0;
            }

            // Steering Amplifier: SPACEBAR
            if i.key_down(Key::Space) {
                state.steer_amplifier = true;
            }

            // Throttle: 'S' or Up Arrow
            if i.key_down(Key::S) || i.key_down(Key::ArrowUp) {
                state.throttle = 1.0;
            }

            // Brake: 'A' or Down Arrow
            if i.key_down(Key::A) || i.key_down(Key::ArrowDown) {
                state.brake = 1.0;
            }
        });

        // --- Gamepad Controls (Xbox & PS5 DualSense) ---
        if self.prev_connected {
            let lx = self.apply_deadzone(self.last_raw.lx as f64);
            if lx.abs() > state.steer.abs() {
                state.steer = lx;
            }

            let b = self.last_raw.buttons;
            // D-Pad Left / Right
            if (b & (1 << 13)) != 0 {
                state.steer = -1.0;
            } else if (b & (1 << 14)) != 0 {
                state.steer = 1.0;
            }

            // Right stick Y: push up = throttle, pull down = brake
            let ry = self.apply_deadzone(self.last_raw.ry as f64);
            if ry < -0.15 {
                state.throttle = state.throttle.max(-ry);
            } else if ry > 0.15 {
                state.brake = state.brake.max(ry);
            }

            // Analog Triggers: RT/R2 (Throttle) and LT/L2 (Brake)
            let l2 = self.last_raw.l2 as f64;
            let r2 = self.last_raw.r2 as f64;
            if r2 > 0.05 {
                state.throttle = state.throttle.max(r2);
            }
            if l2 > 0.05 {
                state.brake = state.brake.max(l2);
            }

            // Digital buttons: A/Cross = Throttle, X/Square = Brake
            if (b & (1 << 0)) != 0 {
                state.throttle = 1.0;
            }
            if (b & (1 << 2)) != 0 {
                state.brake = 1.0;
            }

            // LS / L3 = Steering Amplifier
            if (b & (1 << 7)) != 0 {
                state.steer_amplifier = true;
            }
        }

        state.steer = state.steer.clamp(-1.0, 1.0);
        state.throttle = state.throttle.clamp(0.0, 1.0);
        state.brake = state.brake.clamp(0.0, 1.0);
        state
    }
}
