//! The self-driving tutorial: the game drives a lap via the joystick ADC
//! and fire button so you can learn the circuit, at Novice, Competent, or Pro.
//! Transliterated from `PYTHON/revs/autodrive.py` and `PYTHON/revs/pad.py`.

use std::collections::HashMap;
use std::f64::consts::PI;
use std::sync::OnceLock;

use crate::machine::BbcHost;
use crate::state::GameState;
use crate::symbols as S;

const PLAYER: usize = 23;
const RACING_LINES_JSON: &str = include_str!("../../PYTHON/revs/racing_lines.json");

const WHEEL_CURVE: f64 = 0.0565 / 1000.0;
const GRIP: f64 = 0.045;
const GRIP_CAP: f64 = 113.0;
const LOOK_MIN: f64 = 350.0;
const LOOK_PER_SPEED: f64 = 3.0;
const LOST: f64 = 100.0;
const TURN_SPEED: i32 = 25;
const LAUNCH_REVS: u8 = 60;
const UP_REVS: u8 = 110;
const DOWN_REVS: u8 = 60;
const TOP_GEAR: u8 = 6;
const SHIFT_GAP: u8 = 30;
const GEAR_FRAMES: u8 = 3;
const SHARP: f64 = 80.0;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum AutoLevel {
    Novice,
    Competent,
    Pro,
}

impl AutoLevel {
    pub fn label(self) -> &'static str {
        match self {
            Self::Novice => "Novice",
            Self::Competent => "Competent",
            Self::Pro => "Pro",
        }
    }

    pub fn next(cur: Option<Self>) -> Option<Self> {
        match cur {
            None => Some(Self::Novice),
            Some(Self::Novice) => Some(Self::Competent),
            Some(Self::Competent) => Some(Self::Pro),
            Some(Self::Pro) => None,
        }
    }

    fn style(self) -> (f64, f64, f64, bool, i32) {
        match self {
            Self::Pro => (1.0, 1.0, 6.5, false, 0),
            Self::Competent => (0.9, 0.9, 6.0, false, 0),
            Self::Novice => (0.75, 1.0, 5.0, true, 8),
        }
    }
}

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

fn parse_racing_lines() -> &'static HashMap<String, Vec<f64>> {
    static MAP: OnceLock<HashMap<String, Vec<f64>>> = OnceLock::new();
    MAP.get_or_init(|| {
        let mut out = HashMap::new();
        let bytes = RACING_LINES_JSON.as_bytes();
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
        let parse_f64 = |idx: &mut usize| -> Option<f64> {
            skip_ws(idx);
            let start = *idx;
            while *idx < n
                && (bytes[*idx].is_ascii_digit()
                    || matches!(bytes[*idx], b'-' | b'+' | b'.' | b'e' | b'E'))
            {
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
            let mut vals = Vec::new();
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
                if let Some(v) = parse_f64(&mut i) {
                    vals.push(v);
                } else {
                    i += 1;
                }
            }
            out.insert(name, vals);
        }
        out
    })
}

fn s16(lo: u8, hi: u8) -> i32 {
    ((lo as u16) | ((hi as u16) << 8)) as i16 as i32
}

fn player_xz(m: &[u8; 65536]) -> (f64, f64) {
    (
        s16(m[S::xPlayerCoordHi], m[S::xPlayerCoordTop]) as f64,
        s16(m[S::zPlayerCoordHi], m[S::zPlayerCoordTop]) as f64,
    )
}

fn stick_for(wheel: f64) -> (f64, bool) {
    let w = wheel.abs();
    let space = w > 15.0;
    let stick = (w / if space { 63.0 } else { 15.75 }).sqrt().min(1.0);
    (stick.copysign(wheel), space)
}

fn car_speed(m: &[u8; 65536]) -> i32 {
    let v = m[S::playerSpeedHi] as i32;
    ((v * 33) >> 8) + 2 * v
}

pub struct AutoDriver {
    pub level: AutoLevel,
    shift_wait: u8,
    slowing: bool,
    to_joystick: bool,
    prev_r1: bool,
    prev_l1: bool,
    gear_frames: u8,
    gear_dir: i8,
}

impl AutoDriver {
    pub fn new(level: AutoLevel) -> Self {
        Self {
            level,
            shift_wait: 0,
            slowing: false,
            to_joystick: true,
            prev_r1: false,
            prev_l1: false,
            gear_frames: 0,
            gear_dir: 0,
        }
    }

    fn point(m: &[u8; 65536], i: usize, inner: bool) -> (f64, f64) {
        if inner {
            (
                s16(m[S::xSegmentCoordILo + i], m[S::xSegmentCoordIHi + i]) as f64,
                s16(m[S::zSegmentCoordILo + i], m[S::zSegmentCoordIHi + i]) as f64,
            )
        } else {
            (
                s16(m[S::xSegmentCoordOLo + i], m[S::xSegmentCoordOHi + i]) as f64,
                s16(m[S::zSegmentCoordOLo + i], m[S::zSegmentCoordOHi + i]) as f64,
            )
        }
    }

    fn racing_line(m: &[u8; 65536]) -> Option<&'static [f64]> {
        let len = (m[S::trackLength] as u16) | ((m[S::trackLength + 1] as u16) << 8);
        let name = track_name_by_length(len)?;
        let line = parse_racing_lines().get(name)?;
        if line.len() == len as usize {
            Some(line.as_slice())
        } else {
            None
        }
    }

    fn path(m: &[u8; 65536]) -> Vec<(f64, f64)> {
        let line = Self::racing_line(m);
        let obj_seg = (m[S::objectSegmentLo + PLAYER] as usize)
            | ((m[S::objectSegmentHi + PLAYER] as usize) << 8);
        let here = m[S::playerSegmentIndex] as usize;
        let front = m[S::frontSegmentIndex] as usize;
        let ahead = ((front + 120 - here) % 120) / 3;
        let mut out = Vec::with_capacity(ahead + 1);
        for k in 0..=ahead {
            let i = (here + 3 * k) % 120;
            let (xi, zi) = Self::point(m, i, true);
            let (xo, zo) = Self::point(m, i, false);
            if let Some(l) = line {
                let dx = (xo - xi + 32768.0).rem_euclid(65536.0) - 32768.0;
                let dz = (zo - zi + 32768.0).rem_euclid(65536.0) - 32768.0;
                let u = l[(obj_seg + k) % l.len()];
                out.push((xi + u * dx, zi + u * dz));
            } else {
                out.push(((xi + xo) * 0.5, (zi + zo) * 0.5));
            }
        }
        out
    }

    fn aim(m: &[u8; 65536], pts: &[(f64, f64)], speed: i32) -> (f64, f64) {
        let (x, z) = player_xz(m);
        let reach = LOOK_MIN + (speed as f64) * LOOK_PER_SPEED;
        let mut target = *pts.last().unwrap_or(&(x, z));
        for &p in pts.iter().skip(1) {
            if (p.0 - x).hypot(p.1 - z) >= reach {
                target = p;
                break;
            }
        }
        let yaw = ((m[S::playerYawAngleHi] as u16) << 8) | (m[S::playerYawAngleLo] as u16);
        let heading = (yaw as f64) * 2.0 * PI / 65536.0;
        let bearing = (target.0 - x).atan2(target.1 - z);
        let alpha = (bearing - heading + PI).rem_euclid(2.0 * PI) - PI;
        (alpha, (target.0 - x).hypot(target.1 - z))
    }

    fn grip_curvature(m: &[u8; 65536], speed: f64) -> f64 {
        let wings = ((m[S::wingSetting] as f64) + (m[S::wingSetting + 1] as f64)) / 2.0 / 154.0;
        let v = speed.max(1.0);
        GRIP * wings * v.min(GRIP_CAP) / (v * v)
    }

    fn speed_for(m: &[u8; 65536], kappa: f64) -> f64 {
        let (mut lo, mut hi) = (1.0, 255.0);
        for _ in 0..20 {
            let mid = (lo + hi) * 0.5;
            if Self::grip_curvature(m, mid) >= kappa {
                lo = mid;
            } else {
                hi = mid;
            }
        }
        lo
    }

    fn target_speed(&self, m: &[u8; 65536], pts: &[(f64, f64)]) -> i32 {
        let (sharp_k, gentle_k, brake_rate, _, _) = self.level.style();
        let mut best = 255.0_f64;
        let mut travelled = 0.0_f64;
        for w in pts.windows(3) {
            let (a, b, c) = (w[0], w[1], w[2]);
            let d1 = (b.0 - a.0).hypot(b.1 - a.1);
            let d2 = (c.0 - b.0).hypot(c.1 - b.1);
            if d1 > 0.0 && d2 > 0.0 {
                let t1 = (b.0 - a.0).atan2(b.1 - a.1);
                let t2 = (c.0 - b.0).atan2(c.1 - b.1);
                let turn = ((t2 - t1 + PI).rem_euclid(2.0 * PI) - PI).abs();
                let kappa = turn / ((d1 + d2) * 0.5);
                if kappa > 1e-6 {
                    let mut v = Self::speed_for(m, kappa);
                    v *= if v < SHARP { sharp_k } else { gentle_k };
                    best = best.min((v * v + brake_rate * (travelled + d1)).sqrt());
                }
            }
            travelled += d1;
        }
        if best >= 255.0 { 255 } else { best as i32 }
    }

    /// Drive one frame via the BBC's joystick ADC and return any BBC INKEYs to hold.
    pub fn update(&mut self, g: &GameState, h: &mut BbcHost, on_track: bool) -> Vec<u8> {
        let m = &g.m;
        let mut keys = Vec::new();
        let joystick_mode = (m[S::configJoystick] & 0x80) != 0;

        if !on_track {
            h.adc[1] = 0x8000;
            h.adc[2] = 0x8000;
            h.fire_buttons = 0;
            return keys;
        }

        if self.to_joystick {
            if joystick_mode {
                self.to_joystick = false;
            } else {
                keys.push(1); // SHIFT
                keys.push(115); // f2
            }
        }

        let gear = m[S::gearNumber];
        let speed = car_speed(m);
        let revs = m[S::revCount];

        let mut steer = 0.0_f64;
        let mut throttle = 0.0_f64;
        let mut brake = 0.0_f64;
        let mut starter = false;
        let mut start_space = false;
        let mut r1 = false;
        let mut l1 = false;

        if (m[S::engineStatus] & 0x80) == 0 {
            if gear > 1 {
                l1 = true;
            } else {
                starter = true;
            }
        } else {
            let backwards = (m[S::directionFacing] & 0x80) != 0;
            let pts = Self::path(m);
            let (alpha, dist) = Self::aim(m, &pts, speed);
            let kappa = 2.0 * alpha.sin() / dist.max(1.0);
            let most = Self::grip_curvature(m, speed as f64) / WHEEL_CURVE;
            let mut wheel = (kappa / WHEEL_CURVE).min(63.0).min(most).max(-most).max(-63.0);
            if backwards {
                wheel = 63.0;
            }
            let (st, sp) = stick_for(wheel);
            steer = st;
            start_space = sp;

            let mut target = self.target_speed(m, &pts);
            if kappa.abs() > 1e-6 {
                target = target.min(Self::speed_for(m, kappa.abs()) as i32);
            }
            if backwards || alpha.to_degrees().abs() > LOST {
                target = target.min(TURN_SPEED);
            }

            let (_, _, _, full_brake, overslow) = self.level.style();
            if gear <= 1 {
                throttle = 1.0;
                if revs > LAUNCH_REVS && self.shift_wait == 0 {
                    r1 = true;
                    self.shift_wait = SHIFT_GAP;
                }
            } else if self.slowing || speed > target + 1 {
                self.slowing = overslow > 0 && speed > target - overslow;
                if full_brake || (speed > target + 12 && wheel.abs() <= 12.0) {
                    brake = 1.0;
                } else {
                    brake = 0.6;
                }
            } else if target == 255 || speed < target - 4 {
                throttle = 1.0;
            } else {
                throttle = 0.3;
            }

            if self.shift_wait > 0 {
                self.shift_wait -= 1;
            } else if gear >= 2 {
                if revs > UP_REVS && gear < TOP_GEAR && throttle >= 1.0 {
                    r1 = true;
                    self.shift_wait = SHIFT_GAP;
                } else if revs < DOWN_REVS && gear > 2 {
                    l1 = true;
                    self.shift_wait = SHIFT_GAP;
                }
            }
        }

        let mut power = throttle.clamp(0.0, 1.0) - brake.clamp(0.0, 1.0);
        if r1 && !self.prev_r1 && self.gear_frames == 0 {
            self.gear_dir = 1;
            self.gear_frames = GEAR_FRAMES;
        } else if l1 && !self.prev_l1 && self.gear_frames == 0 {
            self.gear_dir = -1;
            self.gear_frames = GEAR_FRAMES;
        }
        self.prev_r1 = r1;
        self.prev_l1 = l1;

        let mut fire = false;
        if self.gear_frames > 0 {
            self.gear_frames -= 1;
            fire = true;
            power = if self.gear_dir > 0 {
                1.0
            } else {
                power.min(0.0)
            };
        }

        h.adc[1] = (32768.0 - steer.clamp(-1.0, 1.0) * 32767.0) as u16;
        h.adc[2] = (32768.0 + power * 32767.0) as u16;
        h.fire_buttons = if fire { 1 } else { 0 };

        if starter {
            keys.push(36); // 'T'
        }
        if start_space {
            keys.push(99); // SPACE
        }
        keys
    }
}

