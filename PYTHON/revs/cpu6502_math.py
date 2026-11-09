"""
6502 8-Bit & 16-Bit Fixed-Point Arithmetic Engine for Acornsoft REVS (1985).

Implements the exact 8-bit and 16-bit wrap-around semantics of the 2 MHz MOS 6502
CPU in the BBC Model B, together with Geoff Crammond's core mathematical routines
as documented in Mark Moxon's disassembly (https://revs.bbcelite.com/):

- u8(val): Wrap integer to unsigned 8-bit byte (0..255). E.g. u8(250 + 10) == 4.
- s8(val): Interpret 8-bit byte as two's-complement signed (-128..+127).
- u16(val): Wrap integer to unsigned 16-bit word (0..65535).
- s16(val): Interpret 16-bit word as two's-complement signed (-32768..+32767).
- adc8(a, b, carry_in): 6502 ADC instruction returning (result_u8, carry_out, overflow_out).
  Example: adc8(250, 10, 0) -> (4, 1, 0).
- sbc8(a, b, carry_in): 6502 SBC instruction returning (result_u8, carry_out, overflow_out).
- add16_carry(hi_a, lo_a, hi_b, lo_b): 16-bit split (Hi, Lo) addition with 8-bit low-byte carry.
- sub16_borrow(hi_a, lo_a, hi_b, lo_b): 16-bit split (Hi, Lo) subtraction with 8-bit borrow.
- multiply_8x8_unsigned(a, b): Crammond's `Multiply8x8` -> (hi, lo) where (hi<<8)|lo = (a * b).
- multiply_8x8_signed(a, b): Crammond's `Multiply8x8Signed` -> signed 16-bit product of two s8 bytes.
- multiply_8x16_signed(u8_scale, s16_val): Crammond's `Multiply8x16` used in physics & wing scaling.
- divide_16x8_unsigned(hi, lo, divisor): Crammond's `Divide16x8` shift-and-subtract division.
- abs_8bit(a): Crammond's `Absolute8Bit`.
- abs_16bit(hi, lo): Crammond's `Absolute16Bit`.
- sin_cos_16bit(angle_u16): 256-entry 16-bit trig lookup matching BBC Revs yaw/pitch rotations.
"""

from __future__ import annotations
import math
from typing import Tuple


def u8(val: int) -> int:
    """Wrap any integer to an unsigned 8-bit value (0..255), matching a 6502 register."""
    return int(val) & 0xFF


def s8(val: int) -> int:
    """Interpret an integer's low 8 bits as a 6502 signed two's-complement byte (-128..+127)."""
    b = int(val) & 0xFF
    return b - 0x100 if (b & 0x80) else b


def u16(val: int) -> int:
    """Wrap any integer to an unsigned 16-bit value (0..65535)."""
    return int(val) & 0xFFFF


def s16(val: int) -> int:
    """Interpret an integer's low 16 bits as a signed two's-complement 16-bit word (-32768..+32767)."""
    w = int(val) & 0xFFFF
    return w - 0x10000 if (w & 0x8000) else w


def split_u16(val: int) -> Tuple[int, int]:
    """Split a 16-bit integer into (hi_u8, lo_u8) matching 6502 Hi/Lo byte tables."""
    w = int(val) & 0xFFFF
    return (w >> 8) & 0xFF, w & 0xFF


def join_u16(hi: int, lo: int) -> int:
    """Combine (hi_u8, lo_u8) into an unsigned 16-bit integer."""
    return ((int(hi) & 0xFF) << 8) | (int(lo) & 0xFF)


def join_s16(hi: int, lo: int) -> int:
    """Combine (hi_u8, lo_u8) into a signed 16-bit integer (-32768..+32767)."""
    return s16(join_u16(hi, lo))


def adc8(a: int, b: int, carry_in: int = 0) -> Tuple[int, int, int]:
    """
    Exact 6502 ADC (Add with Carry) on 8-bit values.
    For example: adc8(250, 10, 0) -> (4, 1, 0) (result = 4, Carry = 1, Overflow = 0).

    Returns:
        (result_u8, carry_out, overflow_out)
    """
    a8 = a & 0xFF
    b8 = b & 0xFF
    c = 1 if carry_in else 0
    raw = a8 + b8 + c
    res = raw & 0xFF
    carry_out = 1 if raw > 0xFF else 0
    # Signed overflow V occurs when both inputs have the same sign bit,
    # and the result has a different sign bit.
    overflow_out = 1 if ((~(a8 ^ b8) & (a8 ^ res) & 0x80) != 0) else 0
    return res, carry_out, overflow_out


def sbc8(a: int, b: int, carry_in: int = 1) -> Tuple[int, int, int]:
    """
    Exact 6502 SBC (Subtract with Carry / Borrow) on 8-bit values.
    On 6502, SBC computes A + (~B & 0xFF) + C, where C=1 means NO borrow.

    Returns:
        (result_u8, carry_out, overflow_out)
    """
    return adc8(a, (~b) & 0xFF, carry_in)


def add16_split(hi_a: int, lo_a: int, hi_b: int, lo_b: int) -> Tuple[int, int, int]:
    """
    Revs `Add16Bit`: Add two 16-bit values stored as (Hi, Lo) byte pairs using 6502
    CLC / ADC lo / ADC hi semantics.

    Returns:
        (hi_res, lo_res, carry_out)
    """
    lo_res, carry, _ = adc8(lo_a, lo_b, 0)
    hi_res, carry_out, _ = adc8(hi_a, hi_b, carry)
    return hi_res, lo_res, carry_out


def sub16_split(hi_a: int, lo_a: int, hi_b: int, lo_b: int) -> Tuple[int, int, int]:
    """
    Revs `Sub16Bit`: Subtract (hi_b, lo_b) from (hi_a, lo_a) using 6502
    SEC / SBC lo / SBC hi semantics.

    Returns:
        (hi_res, lo_res, carry_out)
    """
    lo_res, carry, _ = sbc8(lo_a, lo_b, 1)
    hi_res, carry_out, _ = sbc8(hi_a, hi_b, carry)
    return hi_res, lo_res, carry_out


def abs_8bit(a: int) -> int:
    """
    Revs `Absolute8Bit`: Return the unsigned magnitude (0..128) of a signed 8-bit byte.
    """
    val = s8(a)
    return u8(-val if val < 0 else val)


def abs_16bit(hi: int, lo: int) -> Tuple[int, int, int]:
    """
    Revs `Absolute16Bit`: Return (abs_hi, abs_lo, sign_bit) for a signed 16-bit (Hi, Lo) value.
    """
    val = join_s16(hi, lo)
    sign = 1 if val < 0 else 0
    mag = (-val) & 0xFFFF if val < 0 else val & 0xFFFF
    return (mag >> 8) & 0xFF, mag & 0xFF, sign


def multiply_8x8_unsigned(a: int, b: int) -> Tuple[int, int]:
    """
    Revs `Multiply8x8`: Multiply two unsigned 8-bit numbers `a` and `b`,
    returning (hi_u8, lo_u8) of the 16-bit product.
    """
    prod = (a & 0xFF) * (b & 0xFF)
    return (prod >> 8) & 0xFF, prod & 0xFF


def multiply_8x8_signed(a_s8: int, b_s8: int) -> int:
    """
    Revs `Multiply8x8Signed`: Multiply two signed 8-bit values (-128..+127)
    and return a signed 16-bit product (-16384..+16384).
    Used extensively in `CalcSegmentVector` and `ApplyDrivingModel`.
    """
    sa = s8(a_s8)
    sb = s8(b_s8)
    return s16(sa * sb)


def multiply_8x16_signed(scale_u8: int, val_s16: int) -> int:
    """
    Revs `Multiply8x16`: Multiply an unsigned 8-bit scale factor (0..255, representing
    scale / 256) by a signed 16-bit value, returning the top 16 bits as a signed 16-bit integer.
    """
    u = scale_u8 & 0xFF
    v = s16(val_s16)
    return s16((u * v) >> 8)


def divide_16x8_unsigned(hi: int, lo: int, divisor: int) -> int:
    """
    Revs `Divide16x8`: Shift-and-subtract division used for perspective projection
    of track verges, road signs, and opponent cars onto the BBC Mode 5 screen.
     saturates at 255 on overflow/zero divisor just like the 6502 routine.
    """
    d = divisor & 0xFF
    if d == 0:
        return 0xFF
    num = join_u16(hi, lo)
    q = num // d
    return 0xFF if q > 0xFF else (q & 0xFF)


def wrap_angle_16(angle: int, delta: int) -> int:
    """
    Update a 16-bit yaw/heading angle (0..65535 represents 0..360 degrees,
    where 0x0000 = North, 0x4000 = East, 0x8000 = South, 0xC000 = West)
    with natural 16-bit wrap-around.
    """
    return (int(angle) + int(delta)) & 0xFFFF


def angle_diff_s16(target_angle: int, current_angle: int) -> int:
    """
    Compute the shortest signed 16-bit angular difference (target - current)
    in the range -32768..+32767 (-180 deg .. +180 deg) using 16-bit two's-complement wrap.
    """
    return s16((int(target_angle) - int(current_angle)) & 0xFFFF)


def angle16_to_radians(angle_u16: int) -> float:
    """Convert a 16-bit BBC Revs angle (0..65535) to radians (0..2*pi)."""
    return ((angle_u16 & 0xFFFF) / 65536.0) * (2.0 * math.pi)


def radians_to_angle16(rad: float) -> int:
    """Convert radians to a 16-bit BBC Revs angle (0..65535)."""
    return int(round((rad / (2.0 * math.pi)) * 65536.0)) & 0xFFFF


def saturate_s8(val: int) -> int:
    """Clamp an integer to the signed 8-bit range (-128..+127) to prevent unintended sign-flip."""
    return max(-128, min(127, int(val)))


def saturate_u8(val: int) -> int:
    """Clamp an integer to the unsigned 8-bit range (0..255)."""
    return max(0, min(255, int(val)))
