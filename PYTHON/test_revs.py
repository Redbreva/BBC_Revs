#!/usr/bin/env python3
"""
Verification suite for Acornsoft REVS (1985 BBC Model B Edition - Silverstone).
Tests 6502 8-bit/16-bit wrap-around arithmetic, Silverstone closed-loop geometry,
Formula 3 physics & wing scaling, and all renderer screens.
"""

import os
import math

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame
from revs.cpu6502_math import (
    abs_16bit,
    abs_8bit,
    adc8,
    add16_split,
    angle_diff_s16,
    divide_16x8_unsigned,
    multiply_8x16_signed,
    multiply_8x8_signed,
    multiply_8x8_unsigned,
    s8,
    s16,
    sbc8,
    sub16_split,
    u8,
    u16,
    wrap_angle_16,
)
from revs.silverstone import ORIGINAL_AI_DRIVERS, SilverstoneTrack
from revs.physics import RaceSimulation
from revs.renderer import BBCRenderer
from revs.key_strip import FunctionKeyStrip


def test_6502_math() -> None:
    # 1. Exact prompt example: 250 + 10 gives 4 + Carry flag, not 260
    res, carry, overflow = adc8(250, 10, 0)
    assert res == 4 and carry == 1 and overflow == 0, f"Expected (4, 1, 0), got {(res, carry, overflow)}"
    assert u8(250 + 10) == 4

    # 2. Signed overflow check: 120 + 20 = 140 (which is -116 in s8 -> V=1, C=0)
    res2, c2, v2 = adc8(120, 20, 0)
    assert res2 == 140 and s8(res2) == -116 and c2 == 0 and v2 == 1

    # 3. 6502 SBC wrap-around: 5 - 10 with C=1 -> 251 (-5 in s8), C=0 (borrow occurred)
    sub_res, sub_c, _ = sbc8(5, 10, 1)
    assert sub_res == 251 and s8(sub_res) == -5 and sub_c == 0

    # 4. 16-bit split addition & subtraction across page boundary
    hi, lo, c16 = add16_split(0x01, 0xFA, 0x00, 0x0A)  # 0x01FA + 0x000A = 0x0204
    assert (hi, lo, c16) == (0x02, 0x04, 0)

    hi_s, lo_s, _ = sub16_split(0x02, 0x04, 0x00, 0x0A)
    assert (hi_s, lo_s) == (0x01, 0xFA)

    # 5. Crammond's Multiply8x8Unsigned, Multiply8x8Signed, Multiply8x16, Divide16x8
    assert multiply_8x8_unsigned(16, 16) == (1, 0)
    assert multiply_8x8_signed(-10, 12) == -120
    assert multiply_8x16_signed(128, 1000) == 500
    assert divide_16x8_unsigned(0x01, 0x00, 2) == 128
    assert abs_8bit(-45) == 45
    assert abs_16bit(0xFF, 0xCE) == (0x00, 50, 1)  # -50 -> +50, sign=1
    assert wrap_angle_16(0xFFF0, 0x0020) == 0x0010
    assert angle_diff_s16(0x0010, 0xFFF0) == 0x0020
    print("[PASS] 6502 8-bit/16-bit wrap-around math verified (250 + 10 == 4, Carry=1)")


def test_silverstone_track() -> None:
    track = SilverstoneTrack()
    assert len(track.sections) == 24
    assert track.num_segments == 960
    assert 4700.0 <= track.total_length_m <= 4740.0
    assert len(track.signs) == 16
    assert len(ORIGINAL_AI_DRIVERS) == 19

    # Check closed-loop continuity between Segment 959 and Segment 0
    s_first = track.get_segment(0)
    s_last = track.get_segment(track.num_segments - 1)
    dist_gap = math.hypot(s_first.x - s_last.x, s_first.z - s_last.z)
    assert dist_gap < 8.0, f"Loop closure gap too large: {dist_gap:.2f}m"
    print(f"[PASS] Silverstone circuit verified: {len(track.sections)} sections, {track.num_segments} segments, {track.total_length_m:.1f}m closed loop")


def test_physics_and_renderer() -> None:
    pygame.init()
    window = pygame.display.set_mode((1024, 1056))
    track = SilverstoneTrack()
    sim = RaceSimulation(track)
    renderer = BBCRenderer()
    strip = FunctionKeyStrip()
    strip_surf = pygame.Surface((1024, FunctionKeyStrip.STRIP_HEIGHT))

    # Start engine, shift to 1st, accelerate for 60 frames
    assert sim.start_engine() is True
    assert sim.shift_gear_up() is True
    assert sim.player.gear == 1
    for _ in range(60):
        sim.update(1.0 / 60.0, steer_input=0.05, throttle_input=1.0, brake_input=0.0)
    assert sim.player.speed_mph > 25.0
    assert sim.player.reg_revs_u8 > 0

    # Render every screen in both BBC Mode 5 and Hi-Res Mode
    for hires in (False, True):
        renderer.hires_mode = hires
        renderer.render_main_menu(sim, 0, False, "Xbox Wireless Controller")
        renderer.render_wing_setup(sim, 0)
        renderer.render_standings(sim)
        renderer.render_lab_screen(sim, 0, 250, 10)
        renderer.render_driving_view(sim, banner_msg="SILVERSTONE TEST", paused=False)
        strip.render(strip_surf, pygame.Rect(0, 0, 1024, 64), "DRIVING", "PRACTICE", True, True, False, hires)
        renderer.present_to_window(window, strip_surf)

    pygame.quit()
    print(f"[PASS] Physics & 5-zone BBC Mode 5 / Hi-Res Renderer verified (Player speed reached {sim.player.speed_mph:.1f} MPH)")


if __name__ == "__main__":
    test_6502_math()
    test_silverstone_track()
    test_physics_and_renderer()
    print("ALL ACORNSOFT REVS VERIFICATION TESTS PASSED!")
