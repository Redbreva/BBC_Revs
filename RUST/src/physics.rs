//! Geoff Crammond's Formula 3 Driving Model & AI Race Simulation (`ApplyDrivingModel`).
//!
//! A line-for-line port of the Python version's `physics.py`:
//! - `ScaleWingSettings`, `ApplyEngine`, `SetRevsNoTorque`, `ThrobRevsNoTorque`
//! - `ApplyTyresAndSkids`, `ApplySpinYaw`, `ApplyGrassOrTrack`, `ApplyElevation`
//! - `MoveCars`: the 19 original AI drivers with section target speeds & racing lines.

#![allow(dead_code)]

use crate::cpu6502_math::{adc8, py_mod, py_round, radians_to_angle16, saturate_s8, saturate_u8, split_u16, u8w};
use crate::silverstone::{CarColour, SilverstoneTrack, ORIGINAL_AI_DRIVERS, SEGMENT_LENGTH_M, TRACK_WIDTH_M};
use std::sync::OnceLock;
use std::time::Instant;

pub fn gear_name(gear: i32) -> &'static str {
    match gear {
        -1 => "R",
        0 => "N",
        1 => "1",
        2 => "2",
        3 => "3",
        4 => "4",
        5 => "5",
        _ => "N",
    }
}

/// MPH at 8,000 RPM in each gear for a Ralt RT3 Formula 3 car at Silverstone.
fn gear_max_mph_at_8000(gear: i32) -> f64 {
    match gear {
        -1 => 42.0,
        1 => 58.0,
        2 => 84.0,
        3 => 106.0,
        4 => 126.0,
        _ => 146.0,
    }
}

fn gear_torque_mult(gear: i32) -> f64 {
    match gear {
        -1 => 1.45,
        1 => 1.55,
        2 => 1.18,
        3 => 0.92,
        4 => 0.74,
        _ => 0.60,
    }
}

/// Milliseconds since program start (equivalent of `pygame.time.get_ticks()`).
pub fn ticks_ms() -> u64 {
    static START: OnceLock<Instant> = OnceLock::new();
    START.get_or_init(Instant::now).elapsed().as_millis() as u64
}

#[inline]
fn copysign(mag: f64, sign: f64) -> f64 {
    mag.abs().copysign(sign)
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SessionMode {
    Practice,
    Qualifying,
    GridCountdown,
    Race,
    Finished,
}

impl SessionMode {
    pub fn is_race_like(self) -> bool {
        matches!(self, SessionMode::Race | SessionMode::GridCountdown | SessionMode::Finished)
    }
}

/// One of the 19 computer-controlled Formula 3 cars.
#[derive(Clone, Debug)]
pub struct AICar {
    pub driver_idx: usize,
    pub name: &'static str,
    pub car_number: i32,
    pub skill: f64,
    pub body_color: CarColour,
    pub wing_color: CarColour,
    pub lap_distance_m: f64,
    pub total_distance_m: f64,
    pub lateral_offset_m: f64,
    pub target_lateral_m: f64,
    pub speed_mph: f64,
    pub heading_rad: f64,
    pub world_x: f64,
    pub world_y: f64,
    pub world_z: f64,
    pub laps_completed: i32,
    pub current_lap_time: f64,
    pub best_lap_time: f64,
    pub last_lap_time: f64,
    pub qualifying_best: f64,
    pub championship_points: i32,
}

/// The player's Formula 3 car and its mirrored 6502 physics registers.
#[derive(Clone, Debug)]
pub struct PlayerCar {
    pub driver_name: String,
    pub car_number: i32,
    pub front_wing: i32,
    pub rear_wing: i32,
    pub assisted_steering: bool,

    pub lap_distance_m: f64,
    pub total_distance_m: f64,
    pub lateral_offset_m: f64,
    pub heading_offset_rad: f64,
    pub world_x: f64,
    pub world_y: f64,
    pub world_z: f64,
    pub world_heading_rad: f64,
    pub vertical_vel: f64,
    pub height_above_track: f64,
    pub pitch_angle_rad: f64,

    pub engine_running: bool,
    pub gear: i32,
    pub rpm: f64,
    pub speed_mph: f64,
    pub throttle: f64,
    pub brake: f64,
    pub steering_wheel: f64,

    pub skidding: bool,
    pub skid_intensity: f64,
    pub on_kerb: bool,
    pub on_grass_left: bool,
    pub on_grass_right: bool,
    pub spin_yaw_rate: f64,
    pub bump_phase: f64,
    pub collision_flash: f64,

    pub laps_completed: i32,
    pub current_lap_time: f64,
    pub last_lap_time: f64,
    pub best_lap_time: f64,
    pub qualifying_best: f64,
    pub race_position: usize,
    pub championship_points: i32,
    pub passed_halfway: bool,

    pub reg_revs_u8: i64,
    pub reg_speed_hi: i64,
    pub reg_speed_lo: i64,
    pub reg_steer_s8: i64,
    pub reg_yaw_u16: i64,
    pub reg_spin_s8: i64,
    pub reg_wing_front_u8: i64,
    pub reg_wing_rear_u8: i64,
    pub reg_carry_flag: i64,
    pub reg_overflow_flag: i64,
}

impl Default for PlayerCar {
    fn default() -> Self {
        Self {
            driver_name: "G. Crammond ".to_string(),
            car_number: 13,
            front_wing: 20,
            rear_wing: 20,
            assisted_steering: true,
            lap_distance_m: 0.0,
            total_distance_m: 0.0,
            lateral_offset_m: 0.0,
            heading_offset_rad: 0.0,
            world_x: 0.0,
            world_y: 0.0,
            world_z: 0.0,
            world_heading_rad: 0.0,
            vertical_vel: 0.0,
            height_above_track: 0.0,
            pitch_angle_rad: 0.0,
            engine_running: false,
            gear: 0,
            rpm: 0.0,
            speed_mph: 0.0,
            throttle: 0.0,
            brake: 0.0,
            steering_wheel: 0.0,
            skidding: false,
            skid_intensity: 0.0,
            on_kerb: false,
            on_grass_left: false,
            on_grass_right: false,
            spin_yaw_rate: 0.0,
            bump_phase: 0.0,
            collision_flash: 0.0,
            laps_completed: 0,
            current_lap_time: 0.0,
            last_lap_time: 0.0,
            best_lap_time: 999.9,
            qualifying_best: 999.9,
            race_position: 1,
            championship_points: 0,
            passed_halfway: false,
            reg_revs_u8: 0,
            reg_speed_hi: 0,
            reg_speed_lo: 0,
            reg_steer_s8: 0,
            reg_yaw_u16: 0,
            reg_spin_s8: 0,
            reg_wing_front_u8: 0,
            reg_wing_rear_u8: 0,
            reg_carry_flag: 0,
            reg_overflow_flag: 0,
        }
    }
}

impl PlayerCar {
    /// Revs `ScaleWingSettings`: scaled = u8(wing * 4 + 56) using 6502 ADC.
    pub fn scale_wing_settings_6502(&mut self) -> (i64, i64) {
        let fw = self.front_wing.clamp(0, 40) as i64;
        let rw = self.rear_wing.clamp(0, 40) as i64;
        let (fw_byte, c1, v1) = adc8(u8w(fw * 4), 56, 0);
        let (rw_byte, c2, v2) = adc8(u8w(rw * 4), 56, 0);
        self.reg_wing_front_u8 = fw_byte;
        self.reg_wing_rear_u8 = rw_byte;
        self.reg_carry_flag = c1 | c2;
        self.reg_overflow_flag = v1 | v2;
        (fw_byte, rw_byte)
    }
}

/// Audio / haptic event triggers for the current frame.
#[derive(Clone, Copy, Debug, Default)]
pub struct FrameEvents {
    pub skid: bool,
    pub kerb: bool,
    pub grass: bool,
    pub collision: bool,
    pub start_beep: bool,
    pub start_go: bool,
    pub lap_completed: bool,
}

/// Entry in a sorted standings list.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Entrant {
    Player,
    Ai(usize),
}

/// Coordinates the Silverstone circuit, the player's car and all 19 AI cars.
pub struct RaceSimulation {
    pub track: SilverstoneTrack,
    pub player: PlayerCar,
    pub ai_cars: Vec<AICar>,
    pub session_mode: SessionMode,
    pub race_laps: i32,
    /// 0=off, 1=red, 2=red+amber, 3=GREEN
    pub start_lights_stage: i32,
    pub start_lights_timer: f64,
    pub false_start_penalty: f64,
}

impl RaceSimulation {
    pub fn new(track: SilverstoneTrack) -> Self {
        let mut sim = Self {
            track,
            player: PlayerCar::default(),
            ai_cars: Vec::new(),
            session_mode: SessionMode::Practice,
            race_laps: 5,
            start_lights_stage: 0,
            start_lights_timer: 0.0,
            false_start_penalty: 0.0,
        };
        sim.init_ai_cars();
        sim.reset_session(SessionMode::Practice);
        sim
    }

    fn init_ai_cars(&mut self) {
        self.ai_cars.clear();
        for (idx, (name, num, skill, (bcol, wcol))) in ORIGINAL_AI_DRIVERS.iter().enumerate() {
            let base_q = 84.4 / skill;
            let q = (base_q * 100.0).round() / 100.0;
            self.ai_cars.push(AICar {
                driver_idx: idx,
                name,
                car_number: *num,
                skill: *skill,
                body_color: *bcol,
                wing_color: *wcol,
                lap_distance_m: 0.0,
                total_distance_m: 0.0,
                lateral_offset_m: 0.0,
                target_lateral_m: 0.0,
                speed_mph: 0.0,
                heading_rad: 0.0,
                world_x: 0.0,
                world_y: 0.0,
                world_z: 0.0,
                laps_completed: 0,
                current_lap_time: 0.0,
                best_lap_time: q,
                last_lap_time: 0.0,
                qualifying_best: q,
                championship_points: 0,
            });
        }
    }

    /// Place the player and AI cars in the pits/practice or on the 20-car grid.
    pub fn reset_session(&mut self, mode: SessionMode) {
        self.session_mode = mode;
        {
            let p = &mut self.player;
            p.scale_wing_settings_6502();
            p.speed_mph = 0.0;
            p.rpm = 0.0;
            p.engine_running = false;
            p.gear = 0;
            p.throttle = 0.0;
            p.brake = 0.0;
            p.steering_wheel = 0.0;
            p.skidding = false;
            p.skid_intensity = 0.0;
            p.on_kerb = false;
            p.on_grass_left = false;
            p.on_grass_right = false;
            p.spin_yaw_rate = 0.0;
            p.heading_offset_rad = 0.0;
            p.height_above_track = 0.0;
            p.vertical_vel = 0.0;
            p.laps_completed = 0;
            p.current_lap_time = 0.0;
            p.last_lap_time = 0.0;
            p.passed_halfway = false;
            p.collision_flash = 0.0;
        }
        let lap_len = self.track.total_length_m;

        match mode {
            SessionMode::Practice | SessionMode::Qualifying => {
                let (base, divisor, spd) = if mode == SessionMode::Practice {
                    (90.0, 20.0, 95.0)
                } else {
                    (110.0, 19.0, 105.0)
                };
                self.player.lap_distance_m = 12.0;
                self.player.total_distance_m = 12.0;
                self.player.lateral_offset_m = 0.0;
                self.start_lights_stage = 3;
                for (i, ai) in self.ai_cars.iter_mut().enumerate() {
                    ai.lap_distance_m = py_mod(base + i as f64 * (lap_len / divisor), lap_len);
                    ai.total_distance_m = ai.lap_distance_m;
                    ai.lateral_offset_m = if i % 2 == 0 { -2.2 } else { 2.2 };
                    ai.speed_mph = spd * ai.skill;
                    ai.laps_completed = 0;
                    ai.current_lap_time = 0.0;
                    sync_ai_world_pos(&self.track, ai);
                }
            }
            SessionMode::GridCountdown | SessionMode::Race | SessionMode::Finished => {
                let standings = self.get_qualifying_order();
                for (grid_pos, entrant) in standings.iter().enumerate() {
                    let lap_dist = (185.0 - grid_pos as f64 * 8.5).max(8.0);
                    let lat = if grid_pos % 2 == 0 { -2.6 } else { 2.6 };
                    match *entrant {
                        Entrant::Player => {
                            let p = &mut self.player;
                            p.lap_distance_m = lap_dist;
                            p.total_distance_m = lap_dist;
                            p.lateral_offset_m = lat;
                            p.race_position = grid_pos + 1;
                        }
                        Entrant::Ai(idx) => {
                            let ai = &mut self.ai_cars[idx];
                            ai.lap_distance_m = lap_dist;
                            ai.total_distance_m = lap_dist;
                            ai.lateral_offset_m = lat;
                            ai.target_lateral_m = lat;
                            ai.speed_mph = 0.0;
                            ai.laps_completed = 0;
                            ai.current_lap_time = 0.0;
                            sync_ai_world_pos(&self.track, ai);
                        }
                    }
                }
                self.start_lights_stage = 0;
                self.start_lights_timer = 0.0;
                self.false_start_penalty = 0.0;
                self.session_mode = SessionMode::GridCountdown;
            }
        }

        self.sync_player_world_pos();
        self.update_6502_registers();
    }

    /// Entrants sorted by best qualifying lap time (stable, player first on ties).
    pub fn get_qualifying_order(&self) -> Vec<Entrant> {
        let mut entries: Vec<(f64, Entrant)> = vec![(self.player.qualifying_best, Entrant::Player)];
        for (i, ai) in self.ai_cars.iter().enumerate() {
            entries.push((ai.qualifying_best, Entrant::Ai(i)));
        }
        entries.sort_by(|a, b| a.0.partial_cmp(&b.0).unwrap_or(std::cmp::Ordering::Equal));
        entries.into_iter().map(|(_, e)| e).collect()
    }

    /// Entrants sorted by total race distance covered (descending, stable).
    pub fn get_race_order(&self) -> Vec<Entrant> {
        let mut entries: Vec<(f64, Entrant)> = vec![(self.player.total_distance_m, Entrant::Player)];
        for (i, ai) in self.ai_cars.iter().enumerate() {
            entries.push((ai.total_distance_m, Entrant::Ai(i)));
        }
        entries.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap_or(std::cmp::Ordering::Equal));
        entries.into_iter().map(|(_, e)| e).collect()
    }

    /// Revs `'T'` key starter motor.
    pub fn start_engine(&mut self) -> bool {
        let p = &mut self.player;
        if !p.engine_running {
            p.engine_running = true;
            p.rpm = 1450.0;
            return true;
        }
        false
    }

    /// R (-1) -> N (0) -> 1 -> 2 -> 3 -> 4 -> 5.
    pub fn shift_gear_up(&mut self) -> bool {
        if self.player.gear < 5 {
            self.player.gear += 1;
            return true;
        }
        false
    }

    /// 5 -> 4 -> 3 -> 2 -> 1 -> N (0) -> R (-1).
    pub fn shift_gear_down(&mut self) -> bool {
        if self.player.gear > -1 {
            if self.player.gear == 0 && self.player.speed_mph > 15.0 {
                return false;
            }
            self.player.gear -= 1;
            return true;
        }
        false
    }

    /// Step the Revs driving model and AI race simulation by `dt` seconds.
    pub fn update(
        &mut self,
        dt: f64,
        steer_input: f64,
        throttle_input: f64,
        brake_input: f64,
        steer_amplifier: bool,
    ) -> FrameEvents {
        let mut events = FrameEvents::default();

        // 1. Standing start grid countdown
        if self.session_mode == SessionMode::GridCountdown {
            let prev_stage = self.start_lights_stage;
            self.start_lights_timer += dt;
            if self.start_lights_timer < 1.2 {
                self.start_lights_stage = 0;
            } else if self.start_lights_timer < 2.6 {
                self.start_lights_stage = 1;
            } else if self.start_lights_timer < 4.0 {
                self.start_lights_stage = 2;
            } else {
                self.start_lights_stage = 3;
                self.session_mode = SessionMode::Race;
                events.start_go = true;
            }
            if self.start_lights_stage != prev_stage && (self.start_lights_stage == 1 || self.start_lights_stage == 2) {
                events.start_beep = true;
            }
        }

        // 2. Player physics
        self.update_player_physics(dt, steer_input, throttle_input, brake_input, steer_amplifier, &mut events);

        // 3. AI opponents
        if self.session_mode != SessionMode::GridCountdown {
            self.update_ai_cars(dt, &mut events);
        }

        // 4. Race position
        let order = if self.session_mode.is_race_like() {
            self.get_race_order()
        } else {
            self.get_qualifying_order()
        };
        if let Some(pos) = order.iter().position(|e| *e == Entrant::Player) {
            self.player.race_position = pos + 1;
        }

        // 5. 6502 registers
        self.update_6502_registers();
        events
    }

    fn update_player_physics(
        &mut self,
        dt: f64,
        steer_input: f64,
        throttle_input: f64,
        brake_input: f64,
        steer_amplifier: bool,
        events: &mut FrameEvents,
    ) {
        let lap_len = self.track.total_length_m;
        let (seg_idx, _, _, _, _track_hdg) = self.track.sample_at_distance(self.player.lap_distance_m);
        let seg = self.track.segments[seg_idx].clone();
        let session_mode = self.session_mode;
        let start_lights_stage = self.start_lights_stage;
        let p = &mut self.player;

        p.throttle = throttle_input.clamp(0.0, 1.0);
        p.brake = brake_input.clamp(0.0, 1.0);

        // --- Steering response (`ProcessDrivingKeys` + `assistedSteering`) ---
        let steer_rate = if steer_amplifier { 3.8 } else { 2.5 };
        if steer_input.abs() > 0.01 {
            let mut target_steer = steer_input.clamp(-1.0, 1.0);
            if p.assisted_steering && p.speed_mph.abs() > 65.0 {
                let speed_limit = (1.0 - ((p.speed_mph.abs() - 65.0) / 145.0)).max(0.42);
                target_steer = target_steer.clamp(-speed_limit, speed_limit);
            }
            let diff = target_steer - p.steering_wheel;
            p.steering_wheel += diff.clamp(-steer_rate * dt, steer_rate * dt);
        } else {
            let centre_rate = 3.4 * dt;
            if p.steering_wheel.abs() <= centre_rate {
                p.steering_wheel = 0.0;
            } else if p.steering_wheel > 0.0 {
                p.steering_wheel -= centre_rate;
            } else {
                p.steering_wheel += centre_rate;
            }
        }

        // --- Wing settings (`ScaleWingSettings`) ---
        p.scale_wing_settings_6502();
        let total_wing_norm = (p.front_wing + p.rear_wing) as f64 / 80.0;
        let aero_downforce = 0.78 + 0.48 * total_wing_norm;
        let aero_drag = 0.84 + 0.34 * total_wing_norm;
        let wing_balance = (p.front_wing - p.rear_wing) as f64 / 40.0;

        // --- Engine & gearbox ---
        let mut drive_force_mph_s = 0.0;
        if !p.engine_running {
            p.rpm = (p.rpm - 3200.0 * dt).max(0.0);
        } else {
            let idle_throb = 1300.0 + (ticks_ms() as f64 * 0.025).sin() * 85.0;
            if p.gear == 0 {
                let target_rpm = idle_throb + p.throttle * 7350.0;
                let rpm_rate = if target_rpm > p.rpm { 14000.0 } else { 9500.0 };
                if (target_rpm - p.rpm).abs() <= rpm_rate * dt {
                    p.rpm = target_rpm;
                } else if target_rpm > p.rpm {
                    p.rpm += rpm_rate * dt;
                } else {
                    p.rpm -= rpm_rate * dt;
                }
                if p.rpm > 8550.0 {
                    p.rpm = 8350.0;
                }
            } else {
                let max_mph_at_8k = gear_max_mph_at_8000(p.gear);
                let dir_sign = if p.gear == -1 { -1.0 } else { 1.0 };
                let signed_gear_speed = p.speed_mph * dir_sign;
                let wheel_rpm = ((signed_gear_speed / max_mph_at_8k) * 8000.0).max(0.0);

                if wheel_rpm < 1850.0 {
                    let clutch_rpm = idle_throb + p.throttle * 4200.0;
                    p.rpm = wheel_rpm.max(clutch_rpm);
                } else {
                    p.rpm = wheel_rpm;
                }

                if p.gear >= 3 && p.speed_mph.abs() < 4.0 && p.throttle < 0.05 && p.brake > 0.6 {
                    p.engine_running = false;
                    p.rpm = 0.0;
                } else {
                    let torque_factor = if p.rpm >= 8550.0 {
                        p.rpm = 8500.0;
                        -0.15
                    } else if p.rpm < 3000.0 {
                        0.52 + 0.30 * (p.rpm / 3000.0)
                    } else if p.rpm <= 7600.0 {
                        0.82 + 0.26 * (((p.rpm - 3000.0) / 4600.0) * std::f64::consts::PI).sin()
                    } else {
                        (0.90 - ((p.rpm - 7600.0) / 950.0) * 0.75).max(0.15)
                    };
                    let gear_mult = gear_torque_mult(p.gear);
                    if p.throttle > 0.02 {
                        drive_force_mph_s = dir_sign * p.throttle * torque_factor * gear_mult * 31.5;
                    } else {
                        let engine_brake = gear_mult * 6.8;
                        if p.speed_mph.abs() > 0.5 {
                            drive_force_mph_s = -copysign(engine_brake, p.speed_mph);
                        }
                    }
                }
            }
        }

        // Prevent jumping the start before GREEN light
        if session_mode == SessionMode::GridCountdown && start_lights_stage < 3 {
            p.speed_mph = 0.0;
            return;
        }

        // --- Drag, rolling resistance, grass & slope ---
        let speed_norm = p.speed_mph / 146.0;
        let drag_decel = (speed_norm * speed_norm.abs()) * 18.2 * aero_drag;
        let rolling_decel = if p.speed_mph.abs() > 0.2 { copysign(1.85, p.speed_mph) } else { 0.0 };
        let slope_decel = seg.slope * 28.0;

        // `ApplyGrassOrTrack`
        let half_track = TRACK_WIDTH_M * 0.5;
        let car_half_w = 0.95;
        let left_wheel_lat = p.lateral_offset_m - car_half_w;
        let right_wheel_lat = p.lateral_offset_m + car_half_w;
        p.on_kerb = (seg.kerb_left && (-half_track - 1.1..=-half_track + 0.65).contains(&left_wheel_lat))
            || (seg.kerb_right && (half_track - 0.65..=half_track + 1.1).contains(&right_wheel_lat));
        p.on_grass_left = left_wheel_lat < -half_track - 0.55;
        p.on_grass_right = right_wheel_lat > half_track + 0.55;
        let on_grass = p.on_grass_left || p.on_grass_right;

        let mut grass_decel = 0.0;
        if on_grass && p.speed_mph.abs() > 5.0 {
            grass_decel = copysign(24.0 + p.speed_mph.abs() * 0.22, p.speed_mph);
            events.grass = true;
        }
        if p.on_kerb && p.speed_mph.abs() > 8.0 {
            events.kerb = true;
        }

        // Service brakes
        let brake_grip = if on_grass { 0.62 } else { 1.0 };
        let mut brake_decel = 0.0;
        if p.brake > 0.01 && p.speed_mph.abs() > 0.1 {
            brake_decel = copysign(p.brake * 54.0 * brake_grip, p.speed_mph);
        }

        let net_accel = drive_force_mph_s - drag_decel - rolling_decel - slope_decel - grass_decel - brake_decel;
        let mut new_speed = p.speed_mph + net_accel * dt;
        if p.speed_mph.abs() < 0.35 && p.throttle < 0.05 {
            if !p.engine_running || p.brake > 0.05 || drive_force_mph_s.abs() < 0.1 {
                new_speed = 0.0;
            }
        } else if p.throttle < 0.05 && p.brake > 0.1 && new_speed.abs() < 1.2 {
            new_speed = 0.0;
        }
        p.speed_mph = new_speed.clamp(-44.0, 156.0);

        // --- Cornering, downforce, grip & skids ---
        let speed_ms = p.speed_mph * 0.44704;
        let ds_m = speed_ms * dt;

        let turn_authority = (p.speed_mph.abs() / 18.0).min(1.0);
        let mut steer_curvature = p.steering_wheel * 0.058 * turn_authority;
        if p.assisted_steering && !on_grass {
            steer_curvature += (seg.curvature / SEGMENT_LENGTH_M) * 0.16 * (p.speed_mph.abs() / 60.0).min(1.0);
        }

        let lateral_demand = (steer_curvature * speed_ms * speed_ms).abs();
        let aero_grip_bonus = (p.speed_mph.abs() / 120.0).powi(2) * 0.42 * aero_downforce;
        let surface_grip = if on_grass {
            0.54
        } else if p.on_kerb {
            0.92
        } else {
            1.0
        };
        let max_lat_accel = (15.5 + aero_grip_bonus * 14.0) * surface_grip;

        let effective_curvature;
        if lateral_demand > max_lat_accel && p.speed_mph.abs() > 25.0 {
            p.skidding = true;
            p.skid_intensity = ((lateral_demand - max_lat_accel) / 14.0).min(1.0);
            events.skid = true;
            p.speed_mph *= (1.0 - p.skid_intensity * 0.35 * dt).max(0.92);
            let grip_ratio = max_lat_accel / lateral_demand.max(0.1);
            effective_curvature = steer_curvature * grip_ratio;
            if (on_grass || p.brake > 0.65 || wing_balance > 0.35) && p.skid_intensity > 0.45 {
                let spin_trigger = (p.skid_intensity - 0.40) * if on_grass { 1.8 } else { 0.9 };
                p.spin_yaw_rate += (spin_trigger * dt * 2.2).abs().copysign(p.steering_wheel);
                p.spin_yaw_rate = p.spin_yaw_rate.clamp(-2.6, 2.6);
            }
        } else {
            p.skidding = false;
            p.skid_intensity = (p.skid_intensity - 3.5 * dt).max(0.0);
            effective_curvature = steer_curvature;
        }

        // `ApplySpinYaw`
        if p.spin_yaw_rate.abs() > 0.01 {
            events.skid = true;
            p.skidding = true;
            p.heading_offset_rad += p.spin_yaw_rate * dt;
            let damp = 2.4 * dt;
            if p.spin_yaw_rate.abs() <= damp {
                p.spin_yaw_rate = 0.0;
            } else if p.spin_yaw_rate > 0.0 {
                p.spin_yaw_rate -= damp;
            } else {
                p.spin_yaw_rate += damp;
            }
        }

        // Advance car along track
        let track_curv_per_m = seg.curvature / SEGMENT_LENGTH_M;
        p.heading_offset_rad += (effective_curvature - track_curv_per_m) * ds_m;
        p.heading_offset_rad *= (1.0 - 1.65 * dt).max(0.0);
        p.heading_offset_rad = p.heading_offset_rad.clamp(-1.35, 1.35);

        let forward_ds = ds_m * p.heading_offset_rad.cos();
        let mut lateral_ds = ds_m * p.heading_offset_rad.sin();
        if p.skidding {
            let sign_src = if seg.curvature.abs() > 1e-4 { seg.curvature } else { p.steering_wheel };
            lateral_ds -= (p.skid_intensity * 3.8 * dt).abs().copysign(sign_src);
        }

        p.lateral_offset_m += lateral_ds;
        let max_lat = half_track + 4.8;
        if seg.pit_wall_right && p.lateral_offset_m > half_track + 1.2 {
            p.lateral_offset_m = half_track + 1.2;
            p.heading_offset_rad = p.heading_offset_rad.min(0.0);
            if p.speed_mph.abs() > 20.0 {
                p.speed_mph *= 0.65;
                p.collision_flash = 0.25;
                events.collision = true;
            }
        } else if p.lateral_offset_m.abs() > max_lat {
            p.lateral_offset_m = max_lat.copysign(p.lateral_offset_m);
            p.heading_offset_rad *= 0.4;
            p.speed_mph *= 0.80;
        }

        // `ApplyElevation`
        if (p.on_kerb || on_grass) && p.speed_mph.abs() > 8.0 {
            p.bump_phase += speed_ms.abs() * dt * if p.on_kerb { 3.2 } else { 2.1 };
            p.height_above_track = p.bump_phase.sin().abs() * if p.on_kerb { 0.06 } else { 0.11 };
        } else {
            p.height_above_track *= (1.0 - 10.0 * dt).max(0.0);
        }
        p.pitch_angle_rad = -seg.slope * 0.35 + (p.brake * 0.025) - (p.throttle * 0.015);

        // Lap distance & timing
        let prev_lap_dist = p.lap_distance_m;
        p.lap_distance_m = py_mod(p.lap_distance_m + forward_ds, lap_len);
        p.total_distance_m += forward_ds;
        p.current_lap_time += dt;
        if p.collision_flash > 0.0 {
            p.collision_flash = (p.collision_flash - dt).max(0.0);
        }

        let half_len = lap_len * 0.5;
        if (p.lap_distance_m - half_len).abs() < 120.0 {
            p.passed_halfway = true;
        }

        if forward_ds > 0.0 && prev_lap_dist > lap_len * 0.85 && p.lap_distance_m < lap_len * 0.15 {
            if p.passed_halfway {
                p.laps_completed += 1;
                p.last_lap_time = p.current_lap_time;
                if p.last_lap_time < p.best_lap_time && p.laps_completed >= 1 {
                    p.best_lap_time = p.last_lap_time;
                }
                if p.last_lap_time < p.qualifying_best && p.laps_completed >= 1 {
                    p.qualifying_best = p.last_lap_time;
                }
                p.current_lap_time = 0.0;
                p.passed_halfway = false;
                events.lap_completed = true;
                if session_mode == SessionMode::Race && p.laps_completed >= self.race_laps {
                    self.session_mode = SessionMode::Finished;
                }
            } else {
                p.current_lap_time = 0.0;
            }
        }

        self.sync_player_world_pos();
    }

    /// Revs `MoveCars` & `MoveCar`, plus player-to-AI collisions (`CheckForCrash`).
    fn update_ai_cars(&mut self, dt: f64, events: &mut FrameEvents) {
        let track = &self.track;
        let p = &mut self.player;
        let lap_len = track.total_length_m;

        for ai in self.ai_cars.iter_mut() {
            let (seg_idx, _, _, _, _) = track.sample_at_distance(ai.lap_distance_m);
            let seg = &track.segments[seg_idx];
            let sec = &track.sections[seg.section_idx];
            let look_seg = track.get_segment(seg.index as i64 + 10);
            let look_sec = &track.sections[look_seg.section_idx];

            let target_mph = sec.optimum_speed_mph.min(look_sec.optimum_speed_mph) * ai.skill;
            if ai.speed_mph < target_mph {
                ai.speed_mph = target_mph.min(ai.speed_mph + 24.5 * ai.skill * dt);
            } else {
                ai.speed_mph = target_mph.max(ai.speed_mph - 42.0 * dt);
            }

            let ideal_lat = sec.racing_line_bias * (TRACK_WIDTH_M * 0.36);
            let lat_diff = ideal_lat - ai.lateral_offset_m;
            ai.lateral_offset_m += lat_diff.clamp(-3.2 * dt, 3.2 * dt);

            let ds = (ai.speed_mph * 0.44704) * dt;
            let prev_dist = ai.lap_distance_m;
            ai.lap_distance_m = py_mod(ai.lap_distance_m + ds, lap_len);
            ai.total_distance_m += ds;
            ai.current_lap_time += dt;

            if prev_dist > lap_len * 0.85 && ai.lap_distance_m < lap_len * 0.15 && ai.total_distance_m > lap_len * 0.5 {
                ai.laps_completed += 1;
                ai.last_lap_time = ai.current_lap_time;
                if 65.0 < ai.last_lap_time && ai.last_lap_time < ai.best_lap_time {
                    ai.best_lap_time = ai.last_lap_time;
                }
                ai.current_lap_time = 0.0;
            }

            sync_ai_world_pos(track, ai);

            let long_diff = py_mod(ai.lap_distance_m - p.lap_distance_m + lap_len * 0.5, lap_len) - lap_len * 0.5;
            let lat_diff_p = ai.lateral_offset_m - p.lateral_offset_m;

            // Avoid hitting a stationary or parked player car ahead
            if -45.0 < long_diff && long_diff < -2.0 && lat_diff_p.abs() < 2.6 && p.speed_mph.abs() < 5.0 {
                let avoid_dir = if lat_diff_p >= 0.0 { 1.0 } else { -1.0 };
                ai.lateral_offset_m += avoid_dir * 3.8 * dt;
                ai.lateral_offset_m = ai.lateral_offset_m.clamp(-TRACK_WIDTH_M * 0.42, TRACK_WIDTH_M * 0.42);
            }

            // Slipstream tow
            if 4.0 < long_diff && long_diff < 22.0 && lat_diff_p.abs() < 1.8 && p.speed_mph > 90.0 {
                p.speed_mph = (p.speed_mph + 3.2 * dt).min(156.0);
            }

            // Wheel-to-wheel contact box
            if long_diff.abs() < 3.6 && lat_diff_p.abs() < 1.72 {
                events.collision = true;
                p.collision_flash = 0.25;
                let push_dir = if lat_diff_p >= 0.0 { -1.0 } else { 1.0 };
                if p.engine_running {
                    p.lateral_offset_m += push_dir * 0.45;
                }
                ai.lateral_offset_m -= push_dir * 0.45;
                if long_diff > 0.0 && p.speed_mph > ai.speed_mph {
                    let avg_spd = (p.speed_mph + ai.speed_mph) * 0.5;
                    p.speed_mph = avg_spd * 0.88;
                    ai.speed_mph = avg_spd * 1.05;
                    p.spin_yaw_rate += push_dir * 0.55;
                }
            }
        }
    }

    fn sync_player_world_pos(&mut self) {
        let (_, cx, cy, cz, hdg) = self.track.sample_at_distance(self.player.lap_distance_m);
        let p = &mut self.player;
        let nx = hdg.cos();
        let nz = -hdg.sin();
        p.world_x = cx + nx * p.lateral_offset_m;
        p.world_y = cy + p.height_above_track;
        p.world_z = cz + nz * p.lateral_offset_m;
        p.world_heading_rad = hdg + p.heading_offset_rad;
    }

    /// Mirror the player's state into the authentic 6502 memory locations.
    fn update_6502_registers(&mut self) {
        let p = &mut self.player;
        p.reg_revs_u8 = saturate_u8(py_round((p.rpm / 9000.0) * 255.0));
        let spd_u16 = py_round((p.speed_mph.abs() / 160.0) * 65535.0).clamp(0, 65535);
        let (hi, lo) = split_u16(spd_u16);
        p.reg_speed_hi = hi;
        p.reg_speed_lo = lo;
        p.reg_steer_s8 = saturate_s8(py_round(p.steering_wheel * 127.0));
        p.reg_yaw_u16 = radians_to_angle16(p.world_heading_rad);
        p.reg_spin_s8 = saturate_s8(py_round(p.spin_yaw_rate * 40.0));
    }
}

fn sync_ai_world_pos(track: &SilverstoneTrack, ai: &mut AICar) {
    let (_, cx, cy, cz, hdg) = track.sample_at_distance(ai.lap_distance_m);
    let nx = hdg.cos();
    let nz = -hdg.sin();
    ai.world_x = cx + nx * ai.lateral_offset_m;
    ai.world_y = cy;
    ai.world_z = cz + nz * ai.lateral_offset_m;
    ai.heading_rad = hdg;
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_physics_accelerates() {
        let mut sim = RaceSimulation::new(SilverstoneTrack::new());
        assert!(sim.start_engine());
        assert!(sim.shift_gear_up());
        assert_eq!(sim.player.gear, 1);
        for _ in 0..60 {
            sim.update(1.0 / 60.0, 0.05, 1.0, 0.0, false);
        }
        assert!(sim.player.speed_mph > 25.0, "speed {}", sim.player.speed_mph);
        assert!(sim.player.reg_revs_u8 > 0);
    }

    #[test]
    fn test_grid_countdown_goes_green() {
        let mut sim = RaceSimulation::new(SilverstoneTrack::new());
        sim.reset_session(SessionMode::GridCountdown);
        assert_eq!(sim.session_mode, SessionMode::GridCountdown);
        for _ in 0..300 {
            sim.update(1.0 / 60.0, 0.0, 0.0, 0.0, false);
        }
        assert_eq!(sim.session_mode, SessionMode::Race);
        assert_eq!(sim.start_lights_stage, 3);
    }

    #[test]
    fn test_wing_scaling() {
        let mut p = PlayerCar::default();
        assert_eq!(p.scale_wing_settings_6502(), (136, 136));
        p.front_wing = 40;
        p.rear_wing = 0;
        assert_eq!(p.scale_wing_settings_6502(), (216, 56));
    }
}
