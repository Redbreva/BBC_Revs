"""
Game controller support (PS5 DualSense, Xbox and other SDL controllers).

Revs has its own analogue joystick mode (SHIFT+f2 on the BBC): the joystick's
x-axis steers, its y-axis is throttle (up) and brake (down), and the fire
button changes gear - up if the throttle is nearly flat out, otherwise down.

The controller is presented to the game as exactly that BBC joystick, so the
steering feel is the original's own joystick code:

    Left stick left/right   joystick x-axis (steering)
    R2 / L2 triggers        joystick y-axis (throttle / brake)
    R1 / L1                 gear up / gear down
    Circle / Square (B / X) gear up / gear down, as R1 / L1
    Cross (A)               the fire button, as on the BBC; SPACE in the menus
    Triangle (Y)            T, the starter
    Options (Start)         SPACE

The game only changes up on the fire button at full throttle, and down
otherwise. R1 and L1 do what a BBC player did by hand: press fire while
holding the throttle flat (R1) or lifted (L1) for a moment.
"""

from __future__ import annotations

import pygame
import pygame._sdl2.controller as sdl_controller

from . import symbols

SHIFT, F1, F2, SPACE, KEY_T = 1, 114, 115, 99, 36
GEAR_FRAMES = 12                    # how long a gear-change press is held (50 Hz frames)
RETRY_FRAMES = 25                   # how soon to look again for a controller (half a second)


class Pad:
    def __init__(self):
        sdl_controller.init()
        self.ctrl = None
        self.retry = 0
        self.name = ""
        self.gear = 0               # +1 or -1 while a gear change is being pressed
        self.gear_frames = 0
        self.prev_r1 = self.prev_l1 = False
        self.mode_frames = 0        # frames left of holding SHIFT+f1/f2
        self.mode_key = F2
        self.connected = False      # a controller is in use
        self.to_joystick = False    # select joystick mode on the track (just connected)
        self.find()

    def find(self):
        """Use the first connected controller, if any. A controller that has
        only just been plugged in or paired can be announced before it is
        ready to open (and can drop out again while opening), so a failure
        here is not an error: we simply look again shortly."""
        if self._attached():
            return
        self.ctrl = None
        self.retry = 0
        try:
            for i in range(pygame.joystick.get_count()):
                if sdl_controller.is_controller(i):
                    self.ctrl = sdl_controller.Controller(i)
                    self.name = self.ctrl.name or "controller"
                    break
        except pygame.error:
            self.ctrl = None
            self.retry = RETRY_FRAMES

    def _attached(self) -> bool:
        try:
            return self.ctrl is not None and self.ctrl.attached()
        except pygame.error:
            return False

    def handle_event(self, e):
        if e.type in (pygame.CONTROLLERDEVICEADDED, pygame.CONTROLLERDEVICEREMOVED,
                      pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED):
            self.retry = 1                  # look on the next frame, not mid-event

    def read(self) -> dict:
        """The controller's state in plain terms (overridden in tests)."""
        if self.retry:
            self.retry -= 1
            if self.retry == 0:
                self.find()
        if not self._attached():
            if self.ctrl is not None:       # it has gone: forget it and keep looking
                self.ctrl = None
                self.retry = RETRY_FRAMES
            return {}
        try:
            return self._read_controller()
        except pygame.error:                # dropped out mid-read
            self.ctrl = None
            self.retry = RETRY_FRAMES
            return {}

    def _read_controller(self) -> dict:
        c = self.ctrl
        B = pygame
        return dict(
            steer=c.get_axis(B.CONTROLLER_AXIS_LEFTX) / 32767,
            throttle=c.get_axis(B.CONTROLLER_AXIS_TRIGGERRIGHT) / 32767,
            brake=c.get_axis(B.CONTROLLER_AXIS_TRIGGERLEFT) / 32767,
            fire=bool(c.get_button(B.CONTROLLER_BUTTON_A)),
            starter=bool(c.get_button(B.CONTROLLER_BUTTON_Y)),
            start=bool(c.get_button(B.CONTROLLER_BUTTON_START)),
            # Circle (B) and Square (X) change gear too, as R1 and L1, so a
            # thumb can change gear while a finger stays on each trigger
            r1=bool(c.get_button(B.CONTROLLER_BUTTON_RIGHTSHOULDER)
                    or c.get_button(B.CONTROLLER_BUTTON_B)),
            l1=bool(c.get_button(B.CONTROLLER_BUTTON_LEFTSHOULDER)
                    or c.get_button(B.CONTROLLER_BUTTON_X)),
        )

    def update(self, mc) -> set[int]:
        """Feed the controller to the BBC's joystick port for this frame.
        Returns the BBC keys (INKEY numbers) the controller is holding down."""
        s = self.read()
        keys: set[int] = set()
        on_track = not mc.ula_ctrl & 2
        joystick_mode = bool(mc.mem[symbols.configJoystick] & 0x80)

        if bool(s) != self.connected:               # a controller came or went
            self.connected = bool(s)
            self.to_joystick = self.connected

        if not s:                                   # no controller: back to keyboard
            mc.adc[1] = mc.adc[2] = 0x8000
            mc.fire_buttons = 0
            if on_track and joystick_mode:
                keys |= {SHIFT, F1}
            return keys

        # Switch the game to joystick mode once, when a controller is connected;
        # after that, SHIFT+f1 / SHIFT+f2 (or the key strip) choose
        if on_track and self.to_joystick:
            if joystick_mode:
                self.to_joystick = False
            else:
                keys |= {SHIFT, F2}

        steer = max(-1.0, min(1.0, s["steer"]))
        power = max(0.0, s["throttle"]) - max(0.0, s["brake"])

        # R1 / L1: press fire with the throttle held where the game wants it
        if s["r1"] and not self.prev_r1 and not self.gear_frames:
            self.gear, self.gear_frames = 1, GEAR_FRAMES
        elif s["l1"] and not self.prev_l1 and not self.gear_frames:
            self.gear, self.gear_frames = -1, GEAR_FRAMES
        self.prev_r1, self.prev_l1 = s["r1"], s["l1"]
        fire = s["fire"] and on_track
        if self.gear_frames:
            self.gear_frames -= 1
            fire = True
            power = 1.0 if self.gear > 0 else min(power, 0.0)

        # The BBC's ADC reads high for left and for up, low for right and down
        mc.adc[1] = int(0x8000 - steer * 0x7FFF)
        mc.adc[2] = int(0x8000 + power * 0x7FFF)
        mc.fire_buttons = 1 if fire else 0

        if s["starter"]:
            keys.add(KEY_T)
        if s["start"] or (s["fire"] and not on_track):
            keys.add(SPACE)
        return keys
