"""
Main Game Loop & State Controller for Acornsoft REVS (1985 BBC Model B Edition).
"""

from __future__ import annotations
import json
import os
from typing import Optional, Tuple
import pygame

from .controller import InputController
from .cpu6502_math import u8
from .key_strip import FunctionKeyStrip
from .physics import GEAR_NAMES, RaceSimulation
from .renderer import BBCRenderer, format_lap_time
from .silverstone import SilverstoneTrack
from .sound import BBCSoundSystem


class RevsGame:
    """Top-level controller for Acornsoft BBC Model B REVS (Silverstone)."""

    def __init__(self, base_dir: str) -> None:
        pygame.init()
        pygame.display.set_caption("Acornsoft REVS (1985 BBC Model B - Silverstone)")

        self.base_dir = os.path.abspath(base_dir)
        self.project_root = os.path.dirname(self.base_dir)
        self.saves_dir = os.path.join(self.project_root, "SAVES")
        os.makedirs(self.saves_dir, exist_ok=True)
        self.records_file = os.path.join(self.saves_dir, "silverstone_records.json")

        # Function Key Label Strip
        self.show_key_strip: bool = True
        self.key_strip = FunctionKeyStrip()
        self.strip_surf = pygame.Surface((1024, FunctionKeyStrip.STRIP_HEIGHT))
        self.hover_strip_btn: Optional[int] = None
        self.last_viewport_rect: Tuple[int, int, int, int] = (0, 0, 1024, 1056)

        init_h = 1056 if self.show_key_strip else 992
        self.window = pygame.display.set_mode((1024, init_h), pygame.RESIZABLE)
        self.clock = pygame.time.Clock()

        self.track = SilverstoneTrack()
        self.sim = RaceSimulation(self.track)
        self.renderer = BBCRenderer()
        self.sound = BBCSoundSystem(enabled=True)
        self.input = InputController()

        self._load_records()

        # Screen modes: "MENU", "DRIVING", "WINGS", "STANDINGS", "LAB"
        self.screen_mode: str = "MENU"
        self.prev_screen_mode: str = "MENU"
        self.menu_cursor: int = 0
        self.wing_cursor: int = 0
        self.editing_name: bool = False
        self.paused: bool = False
        self.authentic_bbc_fps: bool = False  # False = 60 FPS, True = 15 FPS (2MHz 6502)

        # 6502 Math & Track Lab state (starts at 250 + 10 -> 4 + Carry=1 from user prompt!)
        self.lab_section_idx: int = 0
        self.lab_adc_a: int = 250
        self.lab_adc_b: int = 10

        self.banner_message: str = ""
        self.banner_timer: float = 0.0

    def _load_records(self) -> None:
        if not os.path.exists(self.records_file):
            return
        try:
            with open(self.records_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            p = self.sim.player
            p.driver_name = str(data.get("driver_name", p.driver_name))[:12]
            p.front_wing = int(data.get("front_wing", 20))
            p.rear_wing = int(data.get("rear_wing", 20))
            p.assisted_steering = bool(data.get("assisted_steering", True))
            p.best_lap_time = float(data.get("best_lap_time", 999.9))
            p.qualifying_best = float(data.get("qualifying_best", 999.9))
            self.sim.race_laps = int(data.get("race_laps", 5))
            p.scale_wing_settings_6502()
        except Exception:
            pass

    def _save_records(self) -> None:
        p = self.sim.player
        data = {
            "driver_name": p.driver_name,
            "front_wing": p.front_wing,
            "rear_wing": p.rear_wing,
            "assisted_steering": p.assisted_steering,
            "best_lap_time": round(p.best_lap_time, 3),
            "qualifying_best": round(p.qualifying_best, 3),
            "race_laps": self.sim.race_laps,
        }
        try:
            with open(self.records_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    def show_message(self, text: str, duration: float = 2.5) -> None:
        self.banner_message = text
        self.banner_timer = duration

    def run(self) -> None:
        running = True
        while running:
            target_fps = 15 if self.authentic_bbc_fps else 60
            dt = min(0.06, self.clock.tick(target_fps) / 1000.0)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                    break

                hotplug_msg = self.input.handle_joy_hotplug(event)
                if hotplug_msg:
                    self.show_message(hotplug_msg, 3.0)
                    self.sound.play("beep")

                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_q and (event.mod & pygame.KMOD_META):
                        running = False
                        break
                    self._handle_keydown(event)
                elif event.type == pygame.MOUSEMOTION:
                    self._handle_mouse_motion(event.pos)
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:
                        self._handle_mouse_click(event.pos)
                elif event.type == getattr(pygame, "CONTROLLERBUTTONDOWN", -1):
                    self._handle_joybutton(event.button)
                elif event.type == pygame.JOYBUTTONDOWN and not self.input.has_sdl_controller:
                    mapped = self.input.map_raw_joybutton(event.button)
                    if mapped is not None:
                        self._handle_joybutton(mapped)
                elif event.type == pygame.JOYHATMOTION and not self.input.has_sdl_controller:
                    hx, hy = event.value
                    if hy == 1:
                        self._handle_joybutton(11)  # DPAD_UP
                    elif hy == -1:
                        self._handle_joybutton(12)  # DPAD_DOWN
                    if hx == -1:
                        self._handle_joybutton(13)  # DPAD_LEFT
                    elif hx == 1:
                        self._handle_joybutton(14)  # DPAD_RIGHT

            if self.banner_timer > 0.0:
                self.banner_timer = max(0.0, self.banner_timer - dt)
                if self.banner_timer == 0.0:
                    self.banner_message = ""

            # Step physics when on track and not paused
            if self.screen_mode == "DRIVING" and not self.paused:
                keys = pygame.key.get_pressed()
                ctrl = self.input.poll_driving_controls(keys)
                events = self.sim.update(
                    dt=dt,
                    steer_input=ctrl.steer,
                    throttle_input=ctrl.throttle,
                    brake_input=ctrl.brake,
                    steer_amplifier=ctrl.steer_amplifier,
                )
                self.sound.update_engine_sound(
                    self.sim.player.engine_running,
                    self.sim.player.rpm,
                    self.sim.player.throttle,
                    dt,
                )
                self._process_frame_events(events)
            else:
                self.sound.stop_engine()

            self._render_frame()

        self._save_records()
        pygame.quit()

    def _process_frame_events(self, events: dict) -> None:
        p = self.sim.player
        if events.get("start_beep"):
            self.sound.play("start_red")
            self.input.rumble(0.25, 0.35, 90)
        if events.get("start_go"):
            self.sound.play("start_go")
            self.show_message("GREEN FLAG - GO! GO! GO!", 2.2)
            self.input.rumble(0.5, 0.7, 160)
        if events.get("collision"):
            self.sound.play("collision")
            self.input.rumble(0.85, 1.0, 220)
            self.show_message("CONTACT! WATCH YOUR NOSECONE!", 1.8)
        elif events.get("skid"):
            self.sound.play("skid")
            self.input.rumble(0.35, 0.65, 65)
        elif events.get("kerb"):
            self.sound.play("kerb")
            self.input.rumble(0.45, 0.50, 50)
        elif events.get("grass"):
            self.sound.play("grass")
            self.input.rumble(0.55, 0.30, 65)

        if events.get("lap_completed"):
            self.sound.play("lap_chime")
            self._save_records()
            lap_str = format_lap_time(p.last_lap_time)
            if p.last_lap_time <= p.best_lap_time + 0.001:
                self.show_message(f"FASTEST LAP! {lap_str}", 3.5)
            else:
                self.show_message(f"LAP {p.laps_completed} TIME: {lap_str}", 3.0)

    # ------------------------------------------------------------------
    # KEYBOARD, CONTROLLER & FUNCTION STRIP INPUT HANDLERS
    # ------------------------------------------------------------------
    def _trigger_function_strip_button(self, idx: int) -> None:
        self.sound.play("beep")
        if idx == 0:  # F1: Main Menu / Pits
            self.screen_mode = "MENU"
            self.paused = False
        elif idx == 1:  # F2: Practice Session
            self.sim.reset_session("PRACTICE")
            self.screen_mode = "DRIVING"
            self.paused = False
            self.show_message("SILVERSTONE PRACTICE - PRESS 'T' TO START ENGINE", 3.0)
        elif idx == 2:  # F3: Qualifying Session
            self.sim.reset_session("QUALIFYING")
            self.screen_mode = "DRIVING"
            self.paused = False
            self.show_message("QUALIFYING SESSION - SET FASTEST LAP!", 3.0)
        elif idx == 3:  # F4: Start Race
            self.sim.reset_session("GRID_COUNTDOWN")
            self.screen_mode = "DRIVING"
            self.paused = False
            self.show_message("ON THE GRID - START ENGINE ('T') & SELECT 1ST!", 3.5)
        elif idx == 4:  # F5: Wing Setup
            self.prev_screen_mode = self.screen_mode
            self.screen_mode = "WINGS"
        elif idx == 5:  # F6: Toggle Assisted Steering
            self.sim.player.assisted_steering = not self.sim.player.assisted_steering
            state = "ON" if self.sim.player.assisted_steering else "OFF"
            self.show_message(f"ASSISTED STEERING: {state}", 2.2)
            self._save_records()
        elif idx == 6:  # F7: Toggle Track Map Overlay
            self.renderer.show_minimap = not self.renderer.show_minimap
            state = "ON" if self.renderer.show_minimap else "OFF"
            self.show_message(f"SILVERSTONE TRACK MAP: {state}", 2.0)
        elif idx == 7:  # F8: Standings / Lap Times
            self.prev_screen_mode = self.screen_mode
            self.screen_mode = "STANDINGS"
        elif idx == 8:  # F9: Restart Current Session
            self.sim.reset_session(self.sim.session_mode if self.sim.session_mode != "FINISHED" else "RACE")
            self.screen_mode = "DRIVING"
            self.paused = False
            self.show_message("SESSION RESTARTED", 2.0)
        elif idx == 9:  # F10: 6502 & Silverstone Track Lab
            if self.screen_mode == "LAB":
                self.screen_mode = self.prev_screen_mode if self.prev_screen_mode != "LAB" else "DRIVING"
            else:
                self.prev_screen_mode = self.screen_mode
                seg, _, _, _, _ = self.track.sample_at_distance(self.sim.player.lap_distance_m)
                self.lab_section_idx = seg.section_idx
                self.screen_mode = "LAB"
        elif idx == 10:  # F11: 15 FPS / 60 FPS Timing
            self.authentic_bbc_fps = not self.authentic_bbc_fps
            fps_txt = "AUTHENTIC 1985 BBC 15 FPS" if self.authentic_bbc_fps else "MODERN SMOOTH 60 FPS"
            self.show_message(f"TIMING MODE: {fps_txt}", 2.4)
        elif idx == 11:  # F12: BBC Mode 5 / Hi-Res Vector Mode
            self.renderer.hires_mode = not self.renderer.hires_mode
            self.sound.set_hires_mode(self.renderer.hires_mode)
            gfx_txt = "HI-RES VECTOR & ACOUSTIC AUDIO (1024x992)" if self.renderer.hires_mode else "AUTHENTIC BBC MODE 5 & SN76489 (256x248)"
            self.show_message(gfx_txt, 2.4)

    def _handle_keydown(self, event: pygame.event.Event) -> None:
        key = event.key
        mod = event.mod
        shift = bool(mod & pygame.KMOD_SHIFT)

        # Global Function Keys F1..F12
        f_key_map = {
            pygame.K_F1: 0,
            pygame.K_F2: 1,
            pygame.K_F3: 2,
            pygame.K_F4: 3,
            pygame.K_F5: 4,
            pygame.K_F6: 5,
            pygame.K_F7: 6,
            pygame.K_F8: 7,
            pygame.K_F9: 8,
            pygame.K_F10: 9,
            pygame.K_F11: 10,
            pygame.K_F12: 11,
        }
        if key in f_key_map:
            self._trigger_function_strip_button(f_key_map[key])
            return

        # Editing Driver Name in Main Menu
        if self.editing_name and self.screen_mode == "MENU":
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE):
                self.editing_name = False
                if not self.sim.player.driver_name.strip():
                    self.sim.player.driver_name = "G. Crammond "
                self._save_records()
                self.sound.play("beep")
            elif key == pygame.K_BACKSPACE:
                cur = self.sim.player.driver_name.rstrip()
                self.sim.player.driver_name = cur[:-1]
            else:
                ch = event.unicode
                if ch and 32 <= ord(ch) <= 126 and len(self.sim.player.driver_name.rstrip()) < 12:
                    self.sim.player.driver_name = (self.sim.player.driver_name.rstrip() + ch)
            return

        # Screen-specific Keyboard Handling
        if self.screen_mode == "MENU":
            self._handle_menu_keydown(key)
        elif self.screen_mode == "WINGS":
            self._handle_wings_keydown(key)
        elif self.screen_mode == "STANDINGS":
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE, pygame.K_SPACE, pygame.K_b):
                self.screen_mode = self.prev_screen_mode if self.prev_screen_mode != "STANDINGS" else "MENU"
                self.sound.play("beep")
        elif self.screen_mode == "LAB":
            self._handle_lab_keydown(key)
        elif self.screen_mode == "DRIVING":
            self._handle_driving_keydown(key, shift)

    def _handle_menu_keydown(self, key: int) -> None:
        if key in (pygame.K_UP, pygame.K_w):
            self.menu_cursor = (self.menu_cursor - 1) % 9
            self.sound.play("beep")
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.menu_cursor = (self.menu_cursor + 1) % 9
            self.sound.play("beep")
        elif key in (pygame.K_LEFT, pygame.K_COMMA):
            if self.menu_cursor == 4:
                self.sim.race_laps = max(1, self.sim.race_laps - 1)
                self._save_records()
                self.sound.play("beep")
            elif self.menu_cursor == 5:
                self._trigger_function_strip_button(5)
        elif key in (pygame.K_RIGHT, pygame.K_PERIOD):
            if self.menu_cursor == 4:
                self.sim.race_laps = min(50, self.sim.race_laps + 1)
                self._save_records()
                self.sound.play("beep")
            elif self.menu_cursor == 5:
                self._trigger_function_strip_button(5)
        elif key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6, pygame.K_7, pygame.K_8, pygame.K_9):
            idx = key - pygame.K_1
            self.menu_cursor = idx
            self._activate_menu_item(idx)
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            self._activate_menu_item(self.menu_cursor)

    def _activate_menu_item(self, idx: int) -> None:
        self.sound.play("beep")
        if idx == 0:
            self._trigger_function_strip_button(1)  # Practice
        elif idx == 1:
            self._trigger_function_strip_button(2)  # Qualifying
        elif idx == 2:
            self._trigger_function_strip_button(3)  # Start GP Race
        elif idx == 3:
            self._trigger_function_strip_button(4)  # Wing Setup
        elif idx == 4:
            self.sim.race_laps = 3 if self.sim.race_laps >= 20 else (self.sim.race_laps + 2)
            self._save_records()
        elif idx == 5:
            self._trigger_function_strip_button(5)  # Toggle Assisted Steering
        elif idx == 6:
            self.editing_name = True
            self.sim.player.driver_name = self.sim.player.driver_name.strip()
        elif idx == 7:
            self._trigger_function_strip_button(7)  # Standings
        elif idx == 8:
            self._trigger_function_strip_button(9)  # 6502 Lab

    def _handle_wings_keydown(self, key: int) -> None:
        p = self.sim.player
        if key in (pygame.K_UP, pygame.K_w):
            self.wing_cursor = (self.wing_cursor - 1) % 3
            self.sound.play("beep")
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.wing_cursor = (self.wing_cursor + 1) % 3
            self.sound.play("beep")
        elif key in (pygame.K_LEFT, pygame.K_COMMA, pygame.K_l):
            if self.wing_cursor == 0:
                p.front_wing = max(0, p.front_wing - 1)
            elif self.wing_cursor == 1:
                p.rear_wing = max(0, p.rear_wing - 1)
            else:
                p.front_wing, p.rear_wing = 12, 14
            p.scale_wing_settings_6502()
            self._save_records()
            self.sound.play("beep")
        elif key in (pygame.K_RIGHT, pygame.K_PERIOD, pygame.K_SEMICOLON):
            if self.wing_cursor == 0:
                p.front_wing = min(40, p.front_wing + 1)
            elif self.wing_cursor == 1:
                p.rear_wing = min(40, p.rear_wing + 1)
            else:
                if (p.front_wing, p.rear_wing) == (12, 14):
                    p.front_wing, p.rear_wing = 20, 20
                else:
                    p.front_wing, p.rear_wing = 34, 36
            p.scale_wing_settings_6502()
            self._save_records()
            self.sound.play("beep")
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE, pygame.K_SPACE):
            self.screen_mode = self.prev_screen_mode if self.prev_screen_mode != "WINGS" else "DRIVING"
            self.sound.play("beep")

    def _handle_lab_keydown(self, key: int) -> None:
        if key == pygame.K_LEFT:
            self.lab_adc_a = u8(self.lab_adc_a - 1)
            self.sound.play("beep")
        elif key == pygame.K_RIGHT:
            self.lab_adc_a = u8(self.lab_adc_a + 1)
            self.sound.play("beep")
        elif key == pygame.K_DOWN:
            self.lab_adc_b = u8(self.lab_adc_b - 1)
            self.sound.play("beep")
        elif key == pygame.K_UP:
            self.lab_adc_b = u8(self.lab_adc_b + 1)
            self.sound.play("beep")
        elif key == pygame.K_LEFTBRACKET:
            self.lab_section_idx = (self.lab_section_idx - 1) % len(self.track.sections)
            self.sound.play("beep")
        elif key == pygame.K_RIGHTBRACKET:
            self.lab_section_idx = (self.lab_section_idx + 1) % len(self.track.sections)
            self.sound.play("beep")
        elif key == pygame.K_p:
            modes = ["CLASSIC", "GREEN", "AMBER"]
            idx = (modes.index(self.renderer.phosphor_mode) + 1) % len(modes)
            self.renderer.phosphor_mode = modes[idx]
            self.sound.play("beep")
        elif key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER):
            self.screen_mode = self.prev_screen_mode if self.prev_screen_mode != "LAB" else "DRIVING"
            self.sound.play("beep")

    def _handle_driving_keydown(self, key: int, shift: bool) -> None:
        p = self.sim.player

        # BBC Revs `ProcessShiftedKeys`:
        if shift and key == pygame.K_p:
            self._trigger_function_strip_button(0)  # Return to Pits / Menu
            return
        if shift and key == pygame.K_r:
            self._trigger_function_strip_button(8)  # Restart Session
            return
        if shift and key == pygame.K_a:
            self._trigger_function_strip_button(5)  # Assisted Steering
            return
        if shift and key == pygame.K_s:
            self.sound.enabled = not self.sound.enabled
            self.show_message(f"SOUND: {'ON' if self.sound.enabled else 'OFF'}", 2.0)
            return

        # Engine Starter ('T' key in BBC Revs)
        if key == pygame.K_t:
            self.sound.play("starter")
            if self.sim.start_engine():
                self.show_message("ENGINE RUNNING - SHIFT UP ('Q') FOR 1ST GEAR", 2.5)
            return

        # Gear Shift Up: 'Q' (authentic BBC), 'W', or PageUp
        if key in (pygame.K_q, pygame.K_w, pygame.K_PAGEUP):
            if self.sim.shift_gear_up():
                self.sound.play("shift")
            return

        # Gear Shift Down: 'TAB' (authentic BBC), 'Z', 'LCTRL', or PageDown
        if key in (pygame.K_TAB, pygame.K_z, pygame.K_LCTRL, pygame.K_RCTRL, pygame.K_PAGEDOWN):
            if self.sim.shift_gear_down():
                self.sound.play("shift")
            return

        # Direct Gear Selection (1..5, N/0, R)
        direct_gears = {
            pygame.K_1: 1,
            pygame.K_2: 2,
            pygame.K_3: 3,
            pygame.K_4: 4,
            pygame.K_5: 5,
            pygame.K_n: 0,
            pygame.K_0: 0,
        }
        if key in direct_gears:
            p.gear = direct_gears[key]
            self.sound.play("shift")
            return
        if key == pygame.K_r and not shift:
            if p.speed_mph < 15.0:
                p.gear = -1
                self.sound.play("shift")
            return

        # Pause / Freeze ('P' or 'F')
        if key in (pygame.K_p, pygame.K_f):
            self.paused = not self.paused
            self.sound.play("beep")
            return

        # Toggle Minimap ('M')
        if key == pygame.K_m:
            self._trigger_function_strip_button(6)
            return

        # Escape -> Main Menu / Pits
        if key == pygame.K_ESCAPE:
            self._trigger_function_strip_button(0)
            return

        # Enter on FINISHED screen -> Standings
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self.sim.session_mode == "FINISHED":
            self._trigger_function_strip_button(7)

    def _handle_joybutton(self, button: int) -> None:
        """
        Handle canonical SDL2 GameController button presses across Xbox & PS5 DualSense:
        0: A / Cross
        1: B / Circle
        2: X / Square
        3: Y / Triangle
        4: View (Xbox) / Create (PS5)
        6: Menu (Xbox) / Options (PS5)
        7: LS / L3
        8: RS / R3
        9: LB / L1
        10: RB / R1
        11: DPAD_UP
        12: DPAD_DOWN
        13: DPAD_LEFT
        14: DPAD_RIGHT
        15: Share / Touchpad
        """
        # Menu / Options (6) -> Toggle 6502 & Silverstone Track Lab
        if button == 6:
            self._trigger_function_strip_button(9)
            return

        # View / Create / Touchpad (4, 15) -> Main Menu / Pits
        if button in (4, 15):
            if self.screen_mode == "MENU":
                self._trigger_function_strip_button(7)  # Standings
            else:
                self._trigger_function_strip_button(0)  # Main Menu
            return

        if self.screen_mode == "MENU":
            if button == 11:  # DPAD_UP
                self.menu_cursor = (self.menu_cursor - 1) % 9
                self.sound.play("beep")
            elif button == 12:  # DPAD_DOWN
                self.menu_cursor = (self.menu_cursor + 1) % 9
                self.sound.play("beep")
            elif button == 13:  # DPAD_LEFT
                self._handle_menu_keydown(pygame.K_LEFT)
            elif button == 14:  # DPAD_RIGHT
                self._handle_menu_keydown(pygame.K_RIGHT)
            elif button in (0, 3):  # A/Cross or Y/Triangle
                self._activate_menu_item(self.menu_cursor)
            return

        if self.screen_mode == "WINGS":
            if button == 11:
                self._handle_wings_keydown(pygame.K_UP)
            elif button == 12:
                self._handle_wings_keydown(pygame.K_DOWN)
            elif button == 13:
                self._handle_wings_keydown(pygame.K_LEFT)
            elif button == 14:
                self._handle_wings_keydown(pygame.K_RIGHT)
            elif button in (0, 1):
                self._handle_wings_keydown(pygame.K_RETURN)
            return

        if self.screen_mode == "STANDINGS":
            if button in (0, 1, 2, 3):
                self.screen_mode = "MENU"
                self.sound.play("beep")
            return

        if self.screen_mode == "LAB":
            if button == 13:
                self._handle_lab_keydown(pygame.K_LEFT)
            elif button == 14:
                self._handle_lab_keydown(pygame.K_RIGHT)
            elif button == 11:
                self._handle_lab_keydown(pygame.K_UP)
            elif button == 12:
                self._handle_lab_keydown(pygame.K_DOWN)
            elif button == 9:  # L1 / LB -> Prev Silverstone section
                self._handle_lab_keydown(pygame.K_LEFTBRACKET)
            elif button == 10:  # R1 / RB -> Next Silverstone section
                self._handle_lab_keydown(pygame.K_RIGHTBRACKET)
            elif button == 1:  # B / Circle -> Back
                self._handle_lab_keydown(pygame.K_ESCAPE)
            return

        # DRIVING Mode Controller Buttons:
        if button == 3:  # Y (Xbox) / Triangle (PS5): Start Engine ('T')
            self.sound.play("starter")
            if self.sim.start_engine():
                self.show_message("ENGINE RUNNING - PRESS R1/RB FOR 1ST GEAR", 2.5)
            elif self.sim.player.gear == 0 and abs(self.sim.player.speed_mph) < 2.0:
                self.sim.shift_gear_up()
                self.sound.play("shift")
        elif button in (10, 1):  # RB / R1 or B / Circle: Shift Gear Up ('Q')
            if self.sim.shift_gear_up():
                self.sound.play("shift")
        elif button == 9:  # LB / L1: Shift Gear Down ('TAB')
            if self.sim.shift_gear_down():
                self.sound.play("shift")
        elif button == 8:  # RS / R3: Toggle Silverstone Minimap
            self._trigger_function_strip_button(6)

    # ------------------------------------------------------------------
    # MOUSE CLICK / HOVER ON FUNCTION KEY STRIP
    # ------------------------------------------------------------------
    def _window_to_strip_coords(self, pos: Tuple[int, int]) -> Optional[Tuple[float, float]]:
        dx, dy, dw, dh = self.last_viewport_rect
        if dw <= 0 or dh <= 0:
            return None
        total_h = self.renderer.HI_H + FunctionKeyStrip.STRIP_HEIGHT
        rx = (pos[0] - dx) * (self.renderer.HI_W / dw)
        ry = (pos[1] - dy) * (total_h / dh)
        return rx, ry - self.renderer.HI_H

    def _handle_mouse_motion(self, pos: Tuple[int, int]) -> None:
        if not self.show_key_strip:
            return
        coords = self._window_to_strip_coords(pos)
        if coords is None:
            self.hover_strip_btn = None
            return
        sx, sy = coords
        rect = pygame.Rect(0, 0, 1024, FunctionKeyStrip.STRIP_HEIGHT)
        self.hover_strip_btn = self.key_strip.get_button_at(sx, sy, rect)

    def _handle_mouse_click(self, pos: Tuple[int, int]) -> None:
        if not self.show_key_strip:
            return
        coords = self._window_to_strip_coords(pos)
        if coords is None:
            return
        sx, sy = coords
        rect = pygame.Rect(0, 0, 1024, FunctionKeyStrip.STRIP_HEIGHT)
        idx = self.key_strip.get_button_at(sx, sy, rect)
        if idx is not None:
            self._trigger_function_strip_button(idx)

    # ------------------------------------------------------------------
    # FRAME RENDERING
    # ------------------------------------------------------------------
    def _render_frame(self) -> None:
        if self.screen_mode == "MENU":
            self.renderer.render_main_menu(
                self.sim,
                self.menu_cursor,
                self.editing_name,
                self.input.connected_name,
            )
        elif self.screen_mode == "WINGS":
            self.renderer.render_wing_setup(self.sim, self.wing_cursor)
        elif self.screen_mode == "STANDINGS":
            self.renderer.render_standings(self.sim)
        elif self.screen_mode == "LAB":
            self.renderer.render_lab_screen(
                self.sim,
                self.lab_section_idx,
                self.lab_adc_a,
                self.lab_adc_b,
            )
        else:
            self.renderer.render_driving_view(
                self.sim,
                banner_msg=self.banner_message,
                paused=self.paused,
            )

        strip = None
        if self.show_key_strip:
            rect = pygame.Rect(0, 0, 1024, FunctionKeyStrip.STRIP_HEIGHT)
            self.key_strip.render(
                self.strip_surf,
                rect,
                self.screen_mode,
                self.sim.session_mode,
                self.sim.player.assisted_steering,
                self.renderer.show_minimap,
                self.authentic_bbc_fps,
                self.renderer.hires_mode,
                self.hover_strip_btn,
            )
            strip = self.strip_surf

        self.last_viewport_rect = self.renderer.present_to_window(self.window, strip)
