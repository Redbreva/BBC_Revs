"""
Xbox Bluetooth & Sony PS5 DualSense Controller + BBC Model B Keyboard Input Manager.

Supports:
- Automatic discovery and hot-plugging of Xbox Wireless Controller (Series X|S, One, Elite)
  and Sony PS5 DualSense Wireless Controller (via Bluetooth or USB-C on macOS), plus any
  SDL2 GameController / Joystick.
- Unified canonical SDL2 GameController mapping across Xbox and PlayStation controllers:
  * Left Stick Left/Right (or D-Pad Left/Right): Progressive Steering
  * RT (Xbox) / R2 (PS5) Trigger (or A / Cross): Analog / Digital Throttle ('S')
  * LT (Xbox) / L2 (PS5) Trigger (or X / Square): Analog / Digital Brake ('A')
  * RB (Xbox) / R1 (PS5) (or B / Circle): Shift Gear Up ('Q')
  * LB (Xbox) / L1 (PS5): Shift Gear Down ('TAB')
  * Y (Xbox) / Triangle (PS5): Start Engine ('T')
  * LS (Xbox) / L3 (PS5): Steering Amplifier ('SPACE')
  * RS (Xbox) / R3 (PS5): Toggle Silverstone Track Map Overlay ('M')
  * View (Xbox) / Create or Touchpad (PS5): Return to Pits / Wing Setup ('F1')
  * Menu (Xbox) / Options (PS5): Toggle BBC Revs 6502 & Telemetry Lab ('F10')
- Haptic Rumble feedback on both Xbox and PS5 controllers (kerbs, grass, tyre skids, crashes).
- Full 1985 Acornsoft BBC Model B keyboard bindings ('S', 'A', 'L', ';', 'SPACE', 'Q', 'TAB', 'T').
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Optional
import pygame

try:
    from pygame._sdl2 import controller as sdl2_controller
    HAS_SDL2_CONTROLLER = True
except Exception:
    sdl2_controller = None
    HAS_SDL2_CONTROLLER = False


@dataclass
class DrivingControlState:
    """Unified per-frame driving input state from Xbox / PS5 Controller + BBC Keyboard."""
    steer: float = 0.0              # -1.0 (left) .. +1.0 (right)
    throttle: float = 0.0           # 0.0 .. 1.0
    brake: float = 0.0              # 0.0 .. 1.0
    steer_amplifier: bool = False   # BBC 'SPACE' / Controller L3
    controller_name: str = ""
    controller_connected: bool = False


class InputController:
    """Manages Xbox Bluetooth / PS5 DualSense gamepad and BBC Micro keyboard input."""

    DEADZONE = 0.12

    def __init__(self) -> None:
        pygame.joystick.init()
        if HAS_SDL2_CONTROLLER and sdl2_controller is not None:
            try:
                sdl2_controller.init()
            except Exception:
                pass
        self.joystick: Optional[pygame.joystick.JoystickType] = None
        self.sdl_ctrl: Optional[object] = None
        self.rumble_enabled: bool = True
        self._scan_controllers()

    def _scan_controllers(self) -> None:
        count = pygame.joystick.get_count()
        if count > 0 and self.joystick is None:
            try:
                js = pygame.joystick.Joystick(0)
                js.init()
                self.joystick = js
            except Exception:
                self.joystick = None

            if HAS_SDL2_CONTROLLER and sdl2_controller is not None:
                try:
                    if sdl2_controller.is_controller(0):
                        self.sdl_ctrl = sdl2_controller.Controller(0)
                    else:
                        self.sdl_ctrl = None
                except Exception:
                    self.sdl_ctrl = None
        elif count == 0:
            self.joystick = None
            self.sdl_ctrl = None

    @property
    def has_sdl_controller(self) -> bool:
        return self.sdl_ctrl is not None

    @property
    def is_xbox(self) -> bool:
        return "xbox" in self.connected_name.lower()

    @property
    def connected_name(self) -> str:
        if self.sdl_ctrl is not None:
            try:
                name = getattr(self.sdl_ctrl, "name", None)
                if callable(name):
                    name = name()
                if name:
                    return str(name)
            except Exception:
                pass
        if self.joystick is not None:
            try:
                return self.joystick.get_name()
            except Exception:
                return ""
        return ""

    def handle_joy_hotplug(self, event: pygame.event.Event) -> Optional[str]:
        """Handle JOYDEVICEADDED / JOYDEVICEREMOVED / CONTROLLERDEVICE* events."""
        if event.type in (pygame.JOYDEVICEADDED, getattr(pygame, "CONTROLLERDEVICEADDED", -1)):
            self.joystick = None
            self.sdl_ctrl = None
            self._scan_controllers()
            if self.joystick is not None:
                return f"CONTROLLER READY: {self.connected_name.upper()}"
        elif event.type in (pygame.JOYDEVICEREMOVED, getattr(pygame, "CONTROLLERDEVICEREMOVED", -2)):
            self.joystick = None
            self.sdl_ctrl = None
            self._scan_controllers()
            return "CONTROLLER DISCONNECTED"
        return None

    def map_raw_joybutton(self, raw_button: int) -> Optional[int]:
        """
        Translate a raw JOYBUTTONDOWN index to canonical SDL2 GameController indices (0..15)
        when SDL_GameController is not active.
        """
        if self.joystick is None:
            return raw_button
        # Raw Xbox Bluetooth HID layout when not mapped by SDL_GameController (<=12 buttons):
        # 0:A, 1:B, 2:X, 3:Y, 4:LB, 5:RB, 6:View(Back), 7:Menu(Start), 8:Guide, 9:LS, 10:RS, 11:Share
        if self.is_xbox and self.joystick.get_numbuttons() <= 12:
            xbox_raw_map = {
                0: 0,   # A
                1: 1,   # B
                2: 2,   # X
                3: 3,   # Y
                4: 9,   # LB -> L1 (9)
                5: 10,  # RB -> R1 (10)
                6: 4,   # View -> Share/Create (4)
                7: 6,   # Menu -> Options (6)
                9: 7,   # LS -> L3 (7)
                10: 8,  # RS -> R3 (8)
                11: 15, # Share -> Misc1 (15)
            }
            return xbox_raw_map.get(raw_button)
        return raw_button

    def rumble(self, low_freq: float = 0.35, high_freq: float = 0.55, duration_ms: int = 80) -> None:
        """Trigger Xbox / PS5 controller haptic rumble if connected."""
        if not self.rumble_enabled:
            return
        lo = max(0.0, min(1.0, low_freq))
        hi = max(0.0, min(1.0, high_freq))
        if self.joystick is not None:
            try:
                self.joystick.rumble(lo, hi, duration_ms)
                return
            except Exception:
                pass
        if self.sdl_ctrl is not None:
            try:
                self.sdl_ctrl.rumble(lo, hi, duration_ms)
            except Exception:
                pass

    def _apply_deadzone(self, val: float) -> float:
        if abs(val) < self.DEADZONE:
            return 0.0
        sign = 1.0 if val > 0 else -1.0
        norm = (abs(val) - self.DEADZONE) / (1.0 - self.DEADZONE)
        # Progressive curve so fine high-speed Silverstone apex placement is smooth
        return sign * (norm ** 1.35)

    def poll_driving_controls(self, keys: pygame.key.ScancodeWrapper) -> DrivingControlState:
        """Poll continuous driving inputs (steering, throttle, brake, steering amplifier)."""
        state = DrivingControlState(
            controller_name=self.connected_name,
            controller_connected=(self.joystick is not None or self.sdl_ctrl is not None),
        )

        # --- Authentic 1985 BBC Model B Keyboard Controls (`ProcessDrivingKeys`) ---
        # Steer Left: 'L' (authentic BBC), ',' or Left Arrow
        if keys[pygame.K_l] or keys[pygame.K_COMMA] or keys[pygame.K_LEFT]:
            state.steer -= 1.0
        # Steer Right: ';' / ':' (authentic BBC), '.' or Right Arrow
        if keys[pygame.K_SEMICOLON] or keys[pygame.K_QUOTE] or keys[pygame.K_PERIOD] or keys[pygame.K_RIGHT]:
            state.steer += 1.0

        # Steering Amplifier: SPACEBAR
        if keys[pygame.K_SPACE]:
            state.steer_amplifier = True

        # Throttle: 'S' (authentic BBC) or Up Arrow
        if keys[pygame.K_s] or keys[pygame.K_UP]:
            state.throttle = 1.0

        # Brake: 'A' (authentic BBC) or Down Arrow
        if keys[pygame.K_a] or keys[pygame.K_DOWN]:
            state.brake = 1.0

        # --- Path 1: Canonical SDL2 GameController (Xbox Bluetooth & PS5 DualSense) ---
        if self.sdl_ctrl is not None:
            try:
                lx = self._apply_deadzone(self.sdl_ctrl.get_axis(pygame.CONTROLLER_AXIS_LEFTX) / 32767.0)
                if abs(lx) > abs(state.steer):
                    state.steer = lx

                # D-Pad Left / Right steering support
                if self.sdl_ctrl.get_button(pygame.CONTROLLER_BUTTON_DPAD_LEFT):
                    state.steer = -1.0
                elif self.sdl_ctrl.get_button(pygame.CONTROLLER_BUTTON_DPAD_RIGHT):
                    state.steer = 1.0

                # Right Stick Y (Push Up = Throttle, Pull Down = Brake)
                ry = self._apply_deadzone(self.sdl_ctrl.get_axis(pygame.CONTROLLER_AXIS_RIGHTY) / 32767.0)
                if ry < -0.15:
                    state.throttle = max(state.throttle, -ry)
                elif ry > 0.15:
                    state.brake = max(state.brake, ry)

                # Analog Triggers: RT/R2 (Throttle) and LT/L2 (Brake)
                l2 = max(0.0, self.sdl_ctrl.get_axis(pygame.CONTROLLER_AXIS_TRIGGERLEFT) / 32767.0)
                r2 = max(0.0, self.sdl_ctrl.get_axis(pygame.CONTROLLER_AXIS_TRIGGERRIGHT) / 32767.0)
                if r2 > 0.05:
                    state.throttle = max(state.throttle, r2)
                if l2 > 0.05:
                    state.brake = max(state.brake, l2)

                # Digital face button alternatives: A/Cross = Throttle, X/Square = Brake
                if self.sdl_ctrl.get_button(pygame.CONTROLLER_BUTTON_A):
                    state.throttle = 1.0
                if self.sdl_ctrl.get_button(pygame.CONTROLLER_BUTTON_X):
                    state.brake = 1.0

                # LS / L3 = Steering Amplifier
                if self.sdl_ctrl.get_button(pygame.CONTROLLER_BUTTON_LEFTSTICK):
                    state.steer_amplifier = True
            except Exception:
                pass

        # --- Path 2: Fallback Raw pygame.joystick.Joystick ---
        elif self.joystick is not None:
            try:
                num_axes = self.joystick.get_numaxes()
                if num_axes >= 1:
                    lx = self._apply_deadzone(self.joystick.get_axis(0))
                    if abs(lx) > abs(state.steer):
                        state.steer = lx

                if num_axes >= 6:
                    l2 = max(0.0, (self.joystick.get_axis(4) + 1.0) * 0.5)
                    r2 = max(0.0, (self.joystick.get_axis(5) + 1.0) * 0.5)
                    if r2 > 0.08:
                        state.throttle = max(state.throttle, r2)
                    if l2 > 0.08:
                        state.brake = max(state.brake, l2)

                num_buttons = self.joystick.get_numbuttons()
                if num_buttons > 0 and self.joystick.get_button(0):  # A / Cross
                    state.throttle = 1.0
                if num_buttons > 2 and self.joystick.get_button(2):  # X / Square
                    state.brake = 1.0
            except Exception:
                pass

        state.steer = max(-1.0, min(1.0, state.steer))
        state.throttle = max(0.0, min(1.0, state.throttle))
        state.brake = max(0.0, min(1.0, state.brake))
        return state
