//! Game controller support (PS5 DualSense, Xbox and other controllers), as
//! the Python game's revs/pad.py.
//!
//! Revs has its own analogue joystick mode (SHIFT+f2 on the BBC): the
//! joystick's x-axis steers, its y-axis is throttle (up) and brake (down),
//! and the fire button changes gear, up if the throttle is nearly flat out,
//! otherwise down. The controller is presented to the game as exactly that
//! BBC joystick, so the steering feel is the original's own joystick code:
//!
//!     Left stick left/right   joystick x-axis (steering)
//!     R2 / L2 triggers        joystick y-axis (throttle / brake)
//!     R1 / L1                 gear up / gear down
//!     Circle / Square (B / X) gear up / gear down, as R1 / L1
//!     Cross (A)               the fire button, as on the BBC; SPACE in the menus
//!     Triangle (Y)            T, the starter
//!     Options (Start)         SPACE
//!
//! The game only changes up on the fire button at full throttle, and down
//! otherwise. R1 and L1 do what a BBC player did by hand: press fire while
//! holding the throttle flat (R1) or lifted (L1) for a moment.

use gilrs::{Axis, Button, GamepadId, Gilrs};

use crate::machine::BbcHost;
use crate::state::GameState;
use crate::symbols as S;

const SHIFT: u8 = 1;
const F1: u8 = 114;
const F2: u8 = 115;
const SPACE: u8 = 99;
const KEY_T: u8 = 36;
/// How long a gear-change press is held (50 Hz frames)
const GEAR_FRAMES: u32 = 12;

/// The controller's state in plain terms.
struct Reading {
    steer: f32,
    throttle: f32,
    brake: f32,
    fire: bool,
    starter: bool,
    start: bool,
    r1: bool,
    l1: bool,
}

pub struct Pad {
    gilrs: Option<Gilrs>,
    id: Option<GamepadId>,
    gear: i8,
    gear_frames: u32,
    prev_r1: bool,
    prev_l1: bool,
    /// A controller is in use
    pub connected: bool,
    /// Select joystick mode on the track (just connected)
    to_joystick: bool,
}

impl Pad {
    pub fn new() -> Self {
        Self {
            gilrs: Gilrs::new().ok(),
            id: None,
            gear: 0,
            gear_frames: 0,
            prev_r1: false,
            prev_l1: false,
            connected: false,
            to_joystick: false,
        }
    }

    fn read(&mut self) -> Option<Reading> {
        // The Mac's own controller support first (it has Bluetooth
        // controllers that gilrs cannot read), then gilrs
        #[cfg(target_os = "macos")]
        if let Some(r) = crate::gc_pad::read() {
            return Some(Reading {
                steer: r.steer,
                throttle: r.throttle,
                brake: r.brake,
                fire: r.fire,
                starter: r.starter,
                start: r.start,
                r1: r.r1,
                l1: r.l1,
            });
        }
        let gilrs = self.gilrs.as_mut()?;
        // Keep gilrs's state current (connections come and go as events)
        while gilrs.next_event().is_some() {}
        let usable = |g: &Gilrs, id: GamepadId| g.connected_gamepad(id).is_some();
        if !self.id.is_some_and(|id| usable(gilrs, id)) {
            self.id = gilrs.gamepads().map(|(id, _)| id).next();
        }
        let pad = gilrs.connected_gamepad(self.id?)?;
        let trigger = |b: Button| pad.button_data(b).map_or(0.0, |d| d.value());
        Some(Reading {
            steer: pad.value(Axis::LeftStickX),
            throttle: trigger(Button::RightTrigger2),
            brake: trigger(Button::LeftTrigger2),
            fire: pad.is_pressed(Button::South),
            starter: pad.is_pressed(Button::North),
            start: pad.is_pressed(Button::Start),
            // Circle and Square change gear too, as R1 and L1
            r1: pad.is_pressed(Button::RightTrigger) || pad.is_pressed(Button::East),
            l1: pad.is_pressed(Button::LeftTrigger) || pad.is_pressed(Button::West),
        })
    }

    /// Look for a controller without feeding the game (the track menu,
    /// where no game is running): keeps `connected` current, so the key
    /// strip's Use Joystick button is live before a track is chosen.
    pub fn poll_connected(&mut self) -> bool {
        let now = self.read().is_some();
        if now != self.connected {
            self.connected = now;
            self.to_joystick = now;
        }
        now
    }

    /// Feed the controller to the BBC's joystick port for this frame.
    /// Returns the BBC keys (INKEY numbers) the controller is holding down.
    pub fn update(&mut self, g: &GameState, h: &mut BbcHost, on_track: bool) -> Vec<u8> {
        let s = self.read();
        let mut keys = Vec::new();
        let joystick_mode = g.m[S::configJoystick] & 0x80 != 0;

        if s.is_some() != self.connected {
            // a controller came or went
            self.connected = s.is_some();
            self.to_joystick = self.connected;
        }

        let Some(s) = s else {
            // no controller: back to the keyboard
            h.adc[1] = 0x8000;
            h.adc[2] = 0x8000;
            h.fire_buttons = 0;
            if on_track && joystick_mode {
                keys.extend([SHIFT, F1]);
            }
            return keys;
        };

        // Switch the game to joystick mode once, when a controller is
        // connected; after that, SHIFT+f1 / SHIFT+f2 (or the key strip) choose
        if on_track && self.to_joystick {
            if joystick_mode {
                self.to_joystick = false;
            } else {
                keys.extend([SHIFT, F2]);
            }
        }

        let steer = s.steer.clamp(-1.0, 1.0);
        let mut power = s.throttle.max(0.0) - s.brake.max(0.0);

        // R1 / L1: press fire with the throttle held where the game wants it
        if s.r1 && !self.prev_r1 && self.gear_frames == 0 {
            self.gear = 1;
            self.gear_frames = GEAR_FRAMES;
        } else if s.l1 && !self.prev_l1 && self.gear_frames == 0 {
            self.gear = -1;
            self.gear_frames = GEAR_FRAMES;
        }
        self.prev_r1 = s.r1;
        self.prev_l1 = s.l1;
        let mut fire = s.fire && on_track;
        if self.gear_frames > 0 {
            self.gear_frames -= 1;
            fire = true;
            power = if self.gear > 0 { 1.0 } else { power.min(0.0) };
        }

        // The BBC's ADC reads high for left and for up, low for right and down
        h.adc[1] = (0x8000 as f32 - steer * 0x7FFF as f32) as u16;
        h.adc[2] = (0x8000 as f32 + power * 0x7FFF as f32) as u16;
        h.fire_buttons = u8::from(fire);

        if s.starter {
            keys.push(KEY_T);
        }
        if s.start || (s.fire && !on_track) {
            keys.push(SPACE);
        }
        keys
    }
}

impl Default for Pad {
    fn default() -> Self {
        Self::new()
    }
}
