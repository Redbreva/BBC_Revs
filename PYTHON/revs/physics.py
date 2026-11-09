"""
Geoff Crammond's Formula 3 Driving Model & AI Race Simulation (`ApplyDrivingModel`).

Implements the core vehicle dynamics documented in Mark Moxon's Revs disassembly:
- `ScaleWingSettings`: Scales front and rear wing settings (0..40) into 8-bit aerodynamic
  downforce and drag constants using 6502 arithmetic (`Multiply8x16`).
- `ApplyEngine` / `SetRevsNoTorque` / `ThrobRevsNoTorque`: Models the 2.0-litre Formula 3
  engine (0..9,000 RPM), starter motor ('T' key), idle throb around 1,300 RPM, 5-speed +
  Reverse + Neutral gearbox (`gearRatio`), torque curve peaking at 5,200..7,400 RPM,
  and rev-limiter cut at 8,500 RPM.
- `ApplyTyresAndSkids` & `ApplySpinYaw`: Computes lateral cornering demand vs tyre grip
  (including front/rear wing aerodynamic downforce and wing balance), triggers tyre squeal
  and skidding when cornering force exceeds tyre limit, and induces oversteer/spin yaw.
- `ApplyGrassOrTrack`: Detects when left or right wheels cross onto the Silverstone kerbs
  or grass verges (`trackWidth`), applying suspension bumpiness and off-track drag.
- `ApplyElevation`: Computes vertical suspension height and airborne jumps over crests.
- `MoveCars`: Updates all 19 AI Formula 3 cars (`ORIGINAL_AI_DRIVERS`) around Silverstone
  with section target speeds (`trackDriverSpeed`), racing-line offsets, overtaking,
  slipstreaming, and wheel-to-wheel collision response.
"""

from __future__ import annotations
from dataclasses import dataclass, field
import math
import random
from typing import List, Optional, Tuple

from .cpu6502_math import (
    adc8,
    angle_diff_s16,
    multiply_8x8_signed,
    multiply_8x16_signed,
    radians_to_angle16,
    s8,
    s16,
    saturate_s8,
    saturate_u8,
    sbc8,
    split_u16,
    u8,
    u16,
    wrap_angle_16,
)
from .silverstone import (
    ORIGINAL_AI_DRIVERS,
    SEGMENT_LENGTH_M,
    SilverstoneTrack,
    TRACK_WIDTH_M,
    TrackSegment,
)


# Gear ratios matching BBC Model B Revs (`gearRatio` table):
# Index: -1 = Reverse, 0 = Neutral, 1..5 = 1st..5th Gear
GEAR_NAMES = {-1: "R", 0: "N", 1: "1", 2: "2", 3: "3", 4: "4", 5: "5"}

# MPH at 8,000 RPM in each gear for a Ralt RT3 Formula 3 car at Silverstone:
# 1st: ~58 mph, 2nd: ~84 mph, 3rd: ~106 mph, 4th: ~126 mph, 5th: ~146 mph
GEAR_MAX_MPH_AT_8000 = {
    -1: 42.0,
    1: 58.0,
    2: 84.0,
    3: 106.0,
    4: 126.0,
    5: 146.0,
}


@dataclass
class AICar:
    """Represents one of the 19 computer-controlled Formula 3 cars."""
    driver_idx: int
    name: str
    car_number: int
    skill: float
    body_color: str
    wing_color: str

    # Track coordinates
    lap_distance_m: float = 0.0
    total_distance_m: float = 0.0
    lateral_offset_m: float = 0.0      # - = left of centre, + = right of centre
    target_lateral_m: float = 0.0
    speed_mph: float = 0.0
    heading_rad: float = 0.0
    world_x: float = 0.0
    world_y: float = 0.0
    world_z: float = 0.0

    # Timing & race state
    laps_completed: int = 0
    current_lap_time: float = 0.0
    best_lap_time: float = 999.9
    last_lap_time: float = 0.0
    qualifying_best: float = 999.9
    championship_points: int = 0


@dataclass
class PlayerCar:
    """
    Represents the player's Formula 3 car and its 6502 physics registers.
    """
    driver_name: str = "G. Crammond "
    car_number: int = 13

    # Wing setup (0..40, default 20/20 matching Acornsoft Revs)
    front_wing: int = 20
    rear_wing: int = 20
    assisted_steering: bool = True

    # Position along Silverstone
    lap_distance_m: float = 0.0
    total_distance_m: float = 0.0
    lateral_offset_m: float = 0.0      # - = left of track centreline, + = right
    heading_offset_rad: float = 0.0    # Yaw angle relative to track tangent (-pi..+pi)
    world_x: float = 0.0
    world_y: float = 0.0
    world_z: float = 0.0
    world_heading_rad: float = 0.0
    vertical_vel: float = 0.0
    height_above_track: float = 0.0
    pitch_angle_rad: float = 0.0

    # Drivetrain & Speed
    engine_running: bool = False
    gear: int = 0                      # -1=R, 0=N, 1..5=1st..5th
    rpm: float = 0.0                   # 0..9000 RPM
    speed_mph: float = 0.0             # Signed MPH (-42..+152)
    throttle: float = 0.0             # 0.0..1.0
    brake: float = 0.0                # 0.0..1.0
    steering_wheel: float = 0.0        # -1.0 (full left) .. +1.0 (full right)

    # Dynamic states (Skids, Kerbs, Grass, Spins)
    skidding: bool = False
    skid_intensity: float = 0.0        # 0.0..1.0
    on_kerb: bool = False
    on_grass_left: bool = False
    on_grass_right: bool = False
    spin_yaw_rate: float = 0.0         # Radians/sec induced during a spin
    bump_phase: float = 0.0
    collision_flash: float = 0.0

    # Lap timing & race telemetry
    laps_completed: int = 0
    current_lap_time: float = 0.0
    last_lap_time: float = 0.0
    best_lap_time: float = 999.9
    qualifying_best: float = 999.9
    race_position: int = 1
    championship_points: int = 0
    passed_halfway: bool = False

    # Authentic 6502 8-bit / 16-bit mirrored registers for hardware accuracy & inspection
    reg_revs_u8: int = 0               # `revsOnDial` (0..255 mapped to 0..9000 RPM)
    reg_speed_hi: int = 0              # `playerSpeedHi` (0..255)
    reg_speed_lo: int = 0              # `playerSpeedLo` (0..255)
    reg_steer_s8: int = 0              # `steeringHi` signed 8-bit (-128..+127)
    reg_yaw_u16: int = 0               # 16-bit world heading angle (0..65535)
    reg_spin_s8: int = 0               # `spinYawAngle` signed 8-bit
    reg_wing_front_u8: int = 0         # Scaled front wing byte (`ScaleWingSettings`)
    reg_wing_rear_u8: int = 0          # Scaled rear wing byte (`ScaleWingSettings`)
    reg_carry_flag: int = 0            # Last 6502 ADC/SBC Carry flag
    reg_overflow_flag: int = 0         # Last 6502 ADC/SBC Overflow flag

    def scale_wing_settings_6502(self) -> Tuple[int, int]:
        """
        Revs `ScaleWingSettings`:
        Scales front_wing (0..40) and rear_wing (0..40) into 8-bit aerodynamic registers
        using 6502 8-bit addition with carry check:
            scaled = u8(wing * 4 + 56)
        """
        fw = max(0, min(40, self.front_wing))
        rw = max(0, min(40, self.rear_wing))
        fw_byte, c1, v1 = adc8(u8(fw * 4), 56, 0)
        rw_byte, c2, v2 = adc8(u8(rw * 4), 56, 0)
        self.reg_wing_front_u8 = fw_byte
        self.reg_wing_rear_u8 = rw_byte
        self.reg_carry_flag = c1 | c2
        self.reg_overflow_flag = v1 | v2
        return fw_byte, rw_byte


class RaceSimulation:
    """
    Coordinates the Silverstone circuit, the Player's Formula 3 car, and all 19 AI cars.
    """

    def __init__(self, track: SilverstoneTrack) -> None:
        self.track = track
        self.player = PlayerCar()
        self.ai_cars: List[AICar] = []
        self.rng = random.Random(1985)

        # Session state: "PRACTICE", "QUALIFYING", "GRID_COUNTDOWN", "RACE", "FINISHED"
        self.session_mode: str = "PRACTICE"
        self.race_laps: int = 5
        # Starter lights: 0=off, 1=red, 2=red+amber, 3=GREEN (Go!)
        self.start_lights_stage: int = 0
        self.start_lights_timer: float = 0.0
        self.false_start_penalty: float = 0.0

        self._init_ai_cars()
        self.reset_session("PRACTICE")

    def _init_ai_cars(self) -> None:
        self.ai_cars.clear()
        for idx, (name, num, skill, (bcol, wcol)) in enumerate(ORIGINAL_AI_DRIVERS):
            # Base qualifying lap time around Silverstone (~1m 24.5s for pole down to ~1m 35.0s)
            base_q = 84.4 / skill
            self.ai_cars.append(
                AICar(
                    driver_idx=idx,
                    name=name,
                    car_number=num,
                    skill=skill,
                    body_color=bcol,
                    wing_color=wcol,
                    qualifying_best=round(base_q, 2),
                    best_lap_time=round(base_q, 2),
                )
            )

    def reset_session(self, mode: str) -> None:
        """
        Place the player and AI cars in pits/practice or on the 20-car Silverstone grid.
        """
        self.session_mode = mode
        p = self.player
        p.scale_wing_settings_6502()
        p.speed_mph = 0.0
        p.rpm = 0.0
        p.engine_running = False
        p.gear = 0
        p.throttle = 0.0
        p.brake = 0.0
        p.steering_wheel = 0.0
        p.skidding = False
        p.skid_intensity = 0.0
        p.on_kerb = False
        p.on_grass_left = False
        p.on_grass_right = False
        p.spin_yaw_rate = 0.0
        p.heading_offset_rad = 0.0
        p.height_above_track = 0.0
        p.vertical_vel = 0.0
        p.laps_completed = 0
        p.current_lap_time = 0.0
        p.last_lap_time = 0.0
        p.passed_halfway = False
        p.collision_flash = 0.0

        if mode == "PRACTICE":
            # Start on Section 0 (Pit Straight) looking dead straight ahead toward Copse
            p.lap_distance_m = 12.0
            p.total_distance_m = 12.0
            p.lateral_offset_m = 0.0
            self.start_lights_stage = 3
            for i, ai in enumerate(self.ai_cars):
                ai.lap_distance_m = (90.0 + i * (self.track.total_length_m / 20.0)) % self.track.total_length_m
                ai.total_distance_m = ai.lap_distance_m
                ai.lateral_offset_m = -2.2 if (i % 2 == 0) else 2.2
                ai.speed_mph = 95.0 * ai.skill
                ai.laps_completed = 0
                ai.current_lap_time = 0.0
                self._sync_ai_world_pos(ai)

        elif mode == "QUALIFYING":
            # Start on Section 0 (Pit Straight) with clear track ahead
            p.lap_distance_m = 12.0
            p.total_distance_m = 12.0
            p.lateral_offset_m = 0.0
            self.start_lights_stage = 3
            for i, ai in enumerate(self.ai_cars):
                ai.lap_distance_m = (110.0 + i * (self.track.total_length_m / 19.0)) % self.track.total_length_m
                ai.total_distance_m = ai.lap_distance_m
                ai.lateral_offset_m = -2.2 if (i % 2 == 0) else 2.2
                ai.speed_mph = 105.0 * ai.skill
                ai.laps_completed = 0
                ai.current_lap_time = 0.0
                self._sync_ai_world_pos(ai)

        elif mode in ("GRID_COUNTDOWN", "RACE"):
            # Build 20-car starting grid along the straight Pit Straight (Section 0)
            standings = self.get_qualifying_order()
            for grid_pos, (is_player, obj) in enumerate(standings):
                # Pole is at 185m on Pit Straight, P20 is at 23.5m on Pit Straight (all dead straight!)
                lap_dist = max(8.0, 185.0 - grid_pos * 8.5)
                lat = -2.6 if (grid_pos % 2 == 0) else +2.6
                if is_player:
                    p.lap_distance_m = lap_dist
                    p.total_distance_m = lap_dist
                    p.lateral_offset_m = lat
                    p.race_position = grid_pos + 1
                else:
                    ai: AICar = obj
                    ai.lap_distance_m = lap_dist
                    ai.total_distance_m = lap_dist
                    ai.lateral_offset_m = lat
                    ai.target_lateral_m = lat
                    ai.speed_mph = 0.0
                    ai.laps_completed = 0
                    ai.current_lap_time = 0.0
                    self._sync_ai_world_pos(ai)

            self.start_lights_stage = 0
            self.start_lights_timer = 0.0
            self.false_start_penalty = 0.0
            self.session_mode = "GRID_COUNTDOWN"

        self._sync_player_world_pos()
        self._update_6502_registers()

    def get_qualifying_order(self) -> List[Tuple[bool, object]]:
        """Return list of (is_player, PlayerCar|AICar) sorted by best qualifying lap time."""
        entries: List[Tuple[float, bool, object]] = [
            (self.player.qualifying_best, True, self.player)
        ]
        for ai in self.ai_cars:
            entries.append((ai.qualifying_best, False, ai))
        entries.sort(key=lambda item: item[0])
        return [(is_p, obj) for _, is_p, obj in entries]

    def get_race_order(self) -> List[Tuple[bool, object]]:
        """Return list of (is_player, PlayerCar|AICar) sorted by total race distance covered."""
        entries: List[Tuple[float, bool, object]] = [
            (self.player.total_distance_m, True, self.player)
        ]
        for ai in self.ai_cars:
            entries.append((ai.total_distance_m, False, ai))
        entries.sort(key=lambda item: item[0], reverse=True)
        return [(is_p, obj) for _, is_p, obj in entries]

    def start_engine(self) -> bool:
        """
        Revs `'T'` key starter motor: starts the Formula 3 engine if in Neutral (or slow speed).
        Returns True if engine started or was restarted.
        """
        p = self.player
        if not p.engine_running:
            p.engine_running = True
            p.rpm = 1450.0
            return True
        return False

    def shift_gear_up(self) -> bool:
        """Shift gear up: R (-1) -> N (0) -> 1 -> 2 -> 3 -> 4 -> 5."""
        if self.player.gear < 5:
            self.player.gear += 1
            return True
        return False

    def shift_gear_down(self) -> bool:
        """Shift gear down: 5 -> 4 -> 3 -> 2 -> 1 -> N (0) -> R (-1)."""
        if self.player.gear > -1:
            # Prevent shifting straight into Reverse while moving forward > 15 mph
            if self.player.gear == 0 and self.player.speed_mph > 15.0:
                return False
            self.player.gear -= 1
            return True
        return False

    def update(
        self,
        dt: float,
        steer_input: float,
        throttle_input: float,
        brake_input: float,
        steer_amplifier: bool = False,
    ) -> dict:
        """
        Step the Revs driving model and AI race simulation by `dt` seconds.
        Returns a dictionary of audio/haptic event triggers for the current frame.
        """
        events = {
            "skid": False,
            "kerb": False,
            "grass": False,
            "collision": False,
            "start_beep": False,
            "start_go": False,
            "lap_completed": False,
        }

        # 1. Handle Standing Start Grid Countdown (`GRID_COUNTDOWN`)
        if self.session_mode == "GRID_COUNTDOWN":
            prev_stage = self.start_lights_stage
            self.start_lights_timer += dt
            if self.start_lights_timer < 1.2:
                self.start_lights_stage = 0
            elif self.start_lights_timer < 2.6:
                self.start_lights_stage = 1  # RED
            elif self.start_lights_timer < 4.0:
                self.start_lights_stage = 2  # RED + YELLOW (Get Ready)
            else:
                self.start_lights_stage = 3  # GREEN!
                self.session_mode = "RACE"
                events["start_go"] = True
            if self.start_lights_stage != prev_stage and self.start_lights_stage in (1, 2):
                events["start_beep"] = True

        # 2. Update Player Formula 3 Physics (`ApplyDrivingModel`)
        self._update_player_physics(dt, steer_input, throttle_input, brake_input, steer_amplifier, events)

        # 3. Update AI Opponents (`MoveCars`)
        if self.session_mode != "GRID_COUNTDOWN":
            self._update_ai_cars(dt, events)

        # 4. Update Race Position (`race_position` 1..20)
        if self.session_mode in ("RACE", "GRID_COUNTDOWN", "FINISHED"):
            order = self.get_race_order()
            for pos, (is_p, _) in enumerate(order, start=1):
                if is_p:
                    self.player.race_position = pos
                    break
        else:
            order = self.get_qualifying_order()
            for pos, (is_p, _) in enumerate(order, start=1):
                if is_p:
                    self.player.race_position = pos
                    break

        # 5. Update 6502 8-bit/16-bit mirrored registers
        self._update_6502_registers()
        return events

    def _update_player_physics(
        self,
        dt: float,
        steer_input: float,
        throttle_input: float,
        brake_input: float,
        steer_amplifier: bool,
        events: dict,
    ) -> None:
        p = self.player
        p.throttle = max(0.0, min(1.0, throttle_input))
        p.brake = max(0.0, min(1.0, brake_input))

        # --- Steering Response (`ProcessDrivingKeys` + `assistedSteering`) ---
        seg, _, _, _, track_hdg = self.track.sample_at_distance(p.lap_distance_m)
        steer_rate = 3.8 if steer_amplifier else 2.5
        if abs(steer_input) > 0.01:
            target_steer = max(-1.0, min(1.0, steer_input))
            # Assisted steering gently limits excessive lock at very high speed so the car
            # tracks smoothly through fast corners like Copse, Maggotts, and Abbey
            if p.assisted_steering and abs(p.speed_mph) > 65.0:
                speed_limit = max(0.42, 1.0 - ((abs(p.speed_mph) - 65.0) / 145.0))
                target_steer = max(-speed_limit, min(speed_limit, target_steer))
            diff = target_steer - p.steering_wheel
            p.steering_wheel += max(-steer_rate * dt, min(steer_rate * dt, diff))
        else:
            # Self-centring castor torque returns the wheel toward centre
            centre_rate = 3.4 * dt
            if abs(p.steering_wheel) <= centre_rate:
                p.steering_wheel = 0.0
            elif p.steering_wheel > 0:
                p.steering_wheel -= centre_rate
            else:
                p.steering_wheel += centre_rate

        # --- Wing Settings Scaling (`ScaleWingSettings` using 6502 8-bit math) ---
        fw_u8, rw_u8 = p.scale_wing_settings_6502()
        # Total aerodynamic downforce factor (0.75 .. 1.30) and drag factor (0.82 .. 1.24)
        total_wing_norm = (p.front_wing + p.rear_wing) / 80.0  # 0.0..1.0 (default 0.5 at 20/20)
        aero_downforce = 0.78 + 0.48 * total_wing_norm
        aero_drag = 0.84 + 0.34 * total_wing_norm
        # Wing balance: if front wing >> rear wing, car is more oversteery at high speed
        wing_balance = (p.front_wing - p.rear_wing) / 40.0  # -1.0..+1.0

        # --- Engine & Gearbox (`ApplyEngine`, `SetRevsNoTorque`, `ThrobRevsNoTorque`) ---
        drive_force_mph_s = 0.0
        if not p.engine_running:
            p.rpm = max(0.0, p.rpm - 3200.0 * dt)
        else:
            # Idle throb around 1,300 RPM (`ThrobRevsNoTorque`)
            idle_throb = 1300.0 + math.sin(pygame_time_ms() * 0.025) * 85.0
            if p.gear == 0:
                # Neutral: free-revving (`SetRevsNoTorque`)
                target_rpm = idle_throb + p.throttle * 7350.0
                rpm_rate = 14000.0 if target_rpm > p.rpm else 9500.0
                if abs(target_rpm - p.rpm) <= rpm_rate * dt:
                    p.rpm = target_rpm
                elif target_rpm > p.rpm:
                    p.rpm += rpm_rate * dt
                else:
                    p.rpm -= rpm_rate * dt
                if p.rpm > 8550.0:
                    p.rpm = 8350.0  # Rev limiter bounce
            else:
                max_mph_at_8k = GEAR_MAX_MPH_AT_8000[p.gear]
                dir_sign = -1.0 if p.gear == -1 else 1.0
                signed_gear_speed = p.speed_mph * dir_sign
                wheel_rpm = max(0.0, (signed_gear_speed / max_mph_at_8k) * 8000.0)

                # Clutch slip at low speed (< 1,800 wheel RPM) so standing starts work cleanly
                if wheel_rpm < 1850.0:
                    clutch_rpm = idle_throb + p.throttle * 4200.0
                    p.rpm = max(wheel_rpm, clutch_rpm)
                else:
                    p.rpm = wheel_rpm

                # Engine stall check if braking to a dead stop in a high gear with zero throttle
                if p.gear >= 3 and abs(p.speed_mph) < 4.0 and p.throttle < 0.05 and p.brake > 0.6:
                    p.engine_running = False
                    p.rpm = 0.0
                else:
                    # Torque curve of the 2.0L Toyota Novamotor F3 engine:
                    # Strong pull from 4,000 to 7,800 RPM, hard rev limiter at 8,500 RPM
                    if p.rpm >= 8550.0:
                        torque_factor = -0.15  # Rev limiter cut
                        p.rpm = 8500.0
                    elif p.rpm < 3000.0:
                        torque_factor = 0.52 + 0.30 * (p.rpm / 3000.0)
                    elif p.rpm <= 7600.0:
                        torque_factor = 0.82 + 0.26 * math.sin(((p.rpm - 3000.0) / 4600.0) * math.pi)
                    else:
                        torque_factor = max(0.15, 0.90 - ((p.rpm - 7600.0) / 950.0) * 0.75)

                    # Lower gears multiply torque at the rear wheels (`gearRatio`)
                    gear_mult = {
                        -1: 1.45,
                        1: 1.55,
                        2: 1.18,
                        3: 0.92,
                        4: 0.74,
                        5: 0.60,
                    }[p.gear]

                    if p.throttle > 0.02:
                        drive_force_mph_s = dir_sign * p.throttle * torque_factor * gear_mult * 31.5
                    else:
                        # Engine braking when off-throttle in gear
                        engine_brake = gear_mult * 6.8
                        if abs(p.speed_mph) > 0.5:
                            drive_force_mph_s = -math.copysign(engine_brake, p.speed_mph)

        # Prevent jumping the start before GREEN light
        if self.session_mode == "GRID_COUNTDOWN" and self.start_lights_stage < 3:
            p.speed_mph = 0.0
            return

        # --- Aerodynamic Drag, Rolling Resistance, Grass & Elevation Slope ---
        speed_norm = p.speed_mph / 146.0
        drag_decel = (speed_norm * abs(speed_norm)) * 18.2 * aero_drag
        rolling_decel = math.copysign(1.85, p.speed_mph) if abs(p.speed_mph) > 0.2 else 0.0
        slope_decel = seg.slope * 28.0  # Uphill slows car slightly, downhill aids top speed

        # Check track verges & grass (`ApplyGrassOrTrack`)
        half_track = TRACK_WIDTH_M * 0.5
        car_half_w = 0.95
        left_wheel_lat = p.lateral_offset_m - car_half_w
        right_wheel_lat = p.lateral_offset_m + car_half_w

        p.on_kerb = (
            (seg.kerb_left and -half_track - 1.1 <= left_wheel_lat <= -half_track + 0.65)
            or (seg.kerb_right and half_track - 0.65 <= right_wheel_lat <= half_track + 1.1)
        )
        p.on_grass_left = left_wheel_lat < -half_track - 0.55
        p.on_grass_right = right_wheel_lat > half_track + 0.55
        on_grass = p.on_grass_left or p.on_grass_right

        grass_decel = 0.0
        if on_grass and abs(p.speed_mph) > 5.0:
            grass_decel = math.copysign(24.0 + abs(p.speed_mph) * 0.22, p.speed_mph)
            events["grass"] = True
        if p.on_kerb and abs(p.speed_mph) > 8.0:
            events["kerb"] = True

        # Service brakes (`ApplyDrivingModel`)
        brake_grip = 0.62 if on_grass else 1.0
        brake_decel = 0.0
        if p.brake > 0.01 and abs(p.speed_mph) > 0.1:
            brake_decel = math.copysign(p.brake * 54.0 * brake_grip, p.speed_mph)

        # Integrate longitudinal speed
        net_accel = drive_force_mph_s - drag_decel - rolling_decel - slope_decel - grass_decel - brake_decel
        new_speed = p.speed_mph + net_accel * dt
        # Clamp stop when braking near zero or stationary without drive
        if abs(p.speed_mph) < 0.35 and p.throttle < 0.05:
            if not p.engine_running or p.brake > 0.05 or abs(drive_force_mph_s) < 0.1:
                new_speed = 0.0
        elif p.throttle < 0.05 and p.brake > 0.1 and abs(new_speed) < 1.2:
            new_speed = 0.0
        p.speed_mph = max(-44.0, min(156.0, new_speed))

        # --- Cornering, Downforce, Tyre Grip & Skidding (`ApplyTyresAndSkids`, `ApplySpinYaw`) ---
        speed_ms = p.speed_mph * 0.44704
        ds_m = speed_ms * dt

        # Steering angular velocity
        # At very low speeds steering turns proportionally to distance moved; at speed it scales smoothly
        turn_authority = min(1.0, abs(p.speed_mph) / 18.0)
        steer_curvature = p.steering_wheel * 0.058 * turn_authority
        if p.assisted_steering and not on_grass:
            # Subtle apex-seeking stability help when assisted steering is enabled
            steer_curvature += (seg.curvature / SEGMENT_LENGTH_M) * 0.16 * min(1.0, abs(p.speed_mph) / 60.0)

        # Calculate lateral G-demand vs available tyre + wing grip
        lateral_demand = abs(steer_curvature * speed_ms * speed_ms)
        # Downforce increases tyre grip with speed squared!
        aero_grip_bonus = (abs(p.speed_mph) / 120.0) ** 2 * 0.42 * aero_downforce
        surface_grip = 0.54 if on_grass else (0.92 if p.on_kerb else 1.0)
        max_lat_accel = (15.5 + aero_grip_bonus * 14.0) * surface_grip

        if lateral_demand > max_lat_accel and abs(p.speed_mph) > 25.0:
            p.skidding = True
            p.skid_intensity = min(1.0, (lateral_demand - max_lat_accel) / 14.0)
            events["skid"] = True
            # Scrub speed when sliding sideways (`ApplyTyresAndSkids`)
            p.speed_mph *= max(0.92, 1.0 - p.skid_intensity * 0.35 * dt)
            # Effective curvature saturates at tyre limit (understeer/drift)
            grip_ratio = max_lat_accel / max(0.1, lateral_demand)
            effective_curvature = steer_curvature * grip_ratio
            # Induce oversteer spin yaw if on grass, braking hard mid-corner, or high front/rear wing imbalance
            if (on_grass or p.brake > 0.65 or wing_balance > 0.35) and p.skid_intensity > 0.45:
                spin_trigger = (p.skid_intensity - 0.40) * (1.8 if on_grass else 0.9)
                p.spin_yaw_rate += math.copysign(spin_trigger * dt * 2.2, p.steering_wheel)
                p.spin_yaw_rate = max(-2.6, min(2.6, p.spin_yaw_rate))
        else:
            p.skidding = False
            p.skid_intensity = max(0.0, p.skid_intensity - 3.5 * dt)
            effective_curvature = steer_curvature

        # Dampen spin yaw rate (`ApplySpinYaw`)
        if abs(p.spin_yaw_rate) > 0.01:
            events["skid"] = True
            p.skidding = True
            p.heading_offset_rad += p.spin_yaw_rate * dt
            damp = 2.4 * dt
            if abs(p.spin_yaw_rate) <= damp:
                p.spin_yaw_rate = 0.0
            elif p.spin_yaw_rate > 0:
                p.spin_yaw_rate -= damp
            else:
                p.spin_yaw_rate += damp

        # Advance car along track and update heading offset & lateral offset
        track_curv_per_m = seg.curvature / SEGMENT_LENGTH_M
        p.heading_offset_rad += (effective_curvature - track_curv_per_m) * ds_m
        # Natural directional stability pulls car heading toward its velocity vector
        p.heading_offset_rad *= max(0.0, 1.0 - 1.65 * dt)
        p.heading_offset_rad = max(-1.35, min(1.35, p.heading_offset_rad))

        forward_ds = ds_m * math.cos(p.heading_offset_rad)
        lateral_ds = ds_m * math.sin(p.heading_offset_rad)
        if p.skidding:
            # Centrifugal drift toward the outside of the corner when skidding
            lateral_ds -= math.copysign(p.skid_intensity * 3.8 * dt, seg.curvature if abs(seg.curvature) > 1e-4 else p.steering_wheel)

        p.lateral_offset_m += lateral_ds
        # Pit wall / outer barrier boundary at +/- 11.5m from track centreline
        max_lat = half_track + 4.8
        if seg.pit_wall_right and p.lateral_offset_m > half_track + 1.2:
            p.lateral_offset_m = half_track + 1.2
            p.heading_offset_rad = min(0.0, p.heading_offset_rad)
            if abs(p.speed_mph) > 20.0:
                p.speed_mph *= 0.65
                p.collision_flash = 0.25
                events["collision"] = True
        elif abs(p.lateral_offset_m) > max_lat:
            p.lateral_offset_m = math.copysign(max_lat, p.lateral_offset_m)
            p.heading_offset_rad *= 0.4
            p.speed_mph *= 0.80

        # --- Suspension & Elevation (`ApplyElevation`) ---
        if (p.on_kerb or on_grass) and abs(p.speed_mph) > 8.0:
            p.bump_phase += abs(speed_ms) * dt * (3.2 if p.on_kerb else 2.1)
            p.height_above_track = abs(math.sin(p.bump_phase)) * (0.06 if p.on_kerb else 0.11)
        else:
            p.height_above_track *= max(0.0, 1.0 - 10.0 * dt)
        p.pitch_angle_rad = -seg.slope * 0.35 + (p.brake * 0.025) - (p.throttle * 0.015)

        # --- Advance Lap Distance & Lap Timing ---
        prev_lap_dist = p.lap_distance_m
        p.lap_distance_m = (p.lap_distance_m + forward_ds) % self.track.total_length_m
        p.total_distance_m += forward_ds
        p.current_lap_time += dt
        if p.collision_flash > 0.0:
            p.collision_flash = max(0.0, p.collision_flash - dt)

        # Track halfway checkpoint so reversing over the line cannot trigger a false lap
        half_len = self.track.total_length_m * 0.5
        if abs(p.lap_distance_m - half_len) < 120.0:
            p.passed_halfway = True

        # Check Start/Finish line crossing going forward
        if forward_ds > 0 and prev_lap_dist > self.track.total_length_m * 0.85 and p.lap_distance_m < self.track.total_length_m * 0.15:
            if p.passed_halfway:
                p.laps_completed += 1
                p.last_lap_time = p.current_lap_time
                if p.last_lap_time < p.best_lap_time and p.laps_completed >= 1:
                    p.best_lap_time = p.last_lap_time
                if p.last_lap_time < p.qualifying_best and p.laps_completed >= 1:
                    p.qualifying_best = p.last_lap_time
                p.current_lap_time = 0.0
                p.passed_halfway = False
                events["lap_completed"] = True
                if self.session_mode == "RACE" and p.laps_completed >= self.race_laps:
                    self.session_mode = "FINISHED"
            else:
                # First crossing from grid / pit exit starts Lap 1 timer cleanly
                p.current_lap_time = 0.0

        self._sync_player_world_pos()

    def _update_ai_cars(self, dt: float, events: dict) -> None:
        """
        Revs `MoveCars` & `MoveCar`:
        Advances all 19 AI cars around Silverstone following section optimum speeds
        (`trackDriverSpeed`) and racing lines, plus checking player-to-AI collisions.
        """
        p = self.player
        lap_len = self.track.total_length_m

        for ai in self.ai_cars:
            seg, _, _, _, _ = self.track.sample_at_distance(ai.lap_distance_m)
            sec = self.track.sections[seg.section_idx]
            # Look ahead 8 segments so AI brakes smoothly before corners
            look_seg = self.track.get_segment(seg.index + 10)
            look_sec = self.track.sections[look_seg.section_idx]

            target_mph = min(sec.optimum_speed_mph, look_sec.optimum_speed_mph) * ai.skill
            if ai.speed_mph < target_mph:
                ai.speed_mph = min(target_mph, ai.speed_mph + 24.5 * ai.skill * dt)
            else:
                ai.speed_mph = max(target_mph, ai.speed_mph - 42.0 * dt)

            # Smoothly steer toward the section's optimum racing line (`racing_line_bias`)
            ideal_lat = sec.racing_line_bias * (TRACK_WIDTH_M * 0.36)
            lat_diff = ideal_lat - ai.lateral_offset_m
            ai.lateral_offset_m += max(-3.2 * dt, min(3.2 * dt, lat_diff))

            ds = (ai.speed_mph * 0.44704) * dt
            prev_dist = ai.lap_distance_m
            ai.lap_distance_m = (ai.lap_distance_m + ds) % lap_len
            ai.total_distance_m += ds
            ai.current_lap_time += dt

            if prev_dist > lap_len * 0.85 and ai.lap_distance_m < lap_len * 0.15 and ai.total_distance_m > lap_len * 0.5:
                ai.laps_completed += 1
                ai.last_lap_time = ai.current_lap_time
                if 65.0 < ai.last_lap_time < ai.best_lap_time:
                    ai.best_lap_time = ai.last_lap_time
                ai.current_lap_time = 0.0

            self._sync_ai_world_pos(ai)

            # Check wheel-to-wheel proximity / collision with the Player car (`CheckForCrash`)
            long_diff = (ai.lap_distance_m - p.lap_distance_m + lap_len * 0.5) % lap_len - lap_len * 0.5
            lat_diff_p = ai.lateral_offset_m - p.lateral_offset_m

            # Avoid hitting a stationary or parked player car ahead
            if -45.0 < long_diff < -2.0 and abs(lat_diff_p) < 2.6 and abs(p.speed_mph) < 5.0:
                avoid_dir = 1.0 if lat_diff_p >= 0.0 else -1.0
                ai.lateral_offset_m += avoid_dir * 3.8 * dt
                ai.lateral_offset_m = max(-TRACK_WIDTH_M * 0.42, min(TRACK_WIDTH_M * 0.42, ai.lateral_offset_m))

            # Slipstream tow when tucked in 4m..22m directly behind an AI car at > 90 mph
            if 4.0 < long_diff < 22.0 and abs(lat_diff_p) < 1.8 and p.speed_mph > 90.0:
                p.speed_mph = min(156.0, p.speed_mph + 3.2 * dt)

            # Wheel-to-wheel contact box (length ~3.8m, width ~1.75m)
            if abs(long_diff) < 3.6 and abs(lat_diff_p) < 1.72:
                events["collision"] = True
                p.collision_flash = 0.25
                # Separate laterally and exchange momentum
                push_dir = -1.0 if lat_diff_p >= 0 else 1.0
                if p.engine_running:
                    p.lateral_offset_m += push_dir * 0.45
                ai.lateral_offset_m -= push_dir * 0.45
                if long_diff > 0 and p.speed_mph > ai.speed_mph:
                    avg_spd = (p.speed_mph + ai.speed_mph) * 0.5
                    p.speed_mph = avg_spd * 0.88
                    ai.speed_mph = avg_spd * 1.05
                    p.spin_yaw_rate += push_dir * 0.55

    def _sync_player_world_pos(self) -> None:
        p = self.player
        seg, cx, cy, cz, hdg = self.track.sample_at_distance(p.lap_distance_m)
        nx = math.cos(hdg)
        nz = -math.sin(hdg)
        p.world_x = cx + nx * p.lateral_offset_m
        p.world_y = cy + p.height_above_track
        p.world_z = cz + nz * p.lateral_offset_m
        p.world_heading_rad = hdg + p.heading_offset_rad

    def _sync_ai_world_pos(self, ai: AICar) -> None:
        _, cx, cy, cz, hdg = self.track.sample_at_distance(ai.lap_distance_m)
        nx = math.cos(hdg)
        nz = -math.sin(hdg)
        ai.world_x = cx + nx * ai.lateral_offset_m
        ai.world_y = cy
        ai.world_z = cz + nz * ai.lateral_offset_m
        ai.heading_rad = hdg

    def _update_6502_registers(self) -> None:
        """
        Mirror the player's physical state into the authentic 6502 8-bit and 16-bit
        memory locations used by BBC Model B Revs (`revsOnDial`, `playerSpeedHi/Lo`,
        `steeringHi`, `playerHeading`, `spinYawAngle`).
        """
        p = self.player
        # `revsOnDial`: 0..255 represents 0..9000 RPM
        p.reg_revs_u8 = saturate_u8(int(round((p.rpm / 9000.0) * 255.0)))
        # `playerSpeedHi:Lo`: 16-bit fixed-point unsigned speed
        spd_u16 = max(0, min(65535, int(round((abs(p.speed_mph) / 160.0) * 65535.0))))
        p.reg_speed_hi, p.reg_speed_lo = split_u16(spd_u16)
        # `steeringHi`: signed 8-bit steering wheel angle (-128..+127)
        p.reg_steer_s8 = saturate_s8(int(round(p.steering_wheel * 127.0)))
        # 16-bit heading angle with 6502 wrap-around
        p.reg_yaw_u16 = radians_to_angle16(p.world_heading_rad)
        # `spinYawAngle`: signed 8-bit spin yaw rate
        p.reg_spin_s8 = saturate_s8(int(round(p.spin_yaw_rate * 40.0)))


def pygame_time_ms() -> int:
    try:
        import pygame
        return pygame.time.get_ticks()
    except Exception:
        return 0
