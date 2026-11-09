//! 6502 8-Bit & 16-Bit Fixed-Point Arithmetic Engine for Acornsoft REVS (1985).
//!
//! Implements the exact 8-bit and 16-bit wrap-around semantics of the 2 MHz MOS 6502
//! CPU in the BBC Model B, together with Geoff Crammond's core mathematical routines
//! as documented in Mark Moxon's disassembly (https://revs.bbcelite.com/):
//!
//! - `u8w(val)`: wrap to unsigned 8-bit (0..255). E.g. `u8w(250 + 10) == 4`.
//! - `s8(val)`: interpret 8-bit byte as two's-complement signed (-128..+127).
//! - `u16w(val)` / `s16(val)`: 16-bit equivalents.
//! - `adc8(a, b, carry_in)`: 6502 ADC returning (result, carry_out, overflow_out).
//!   Example: `adc8(250, 10, 0) == (4, 1, 0)`.
//! - `sbc8(a, b, carry_in)`: 6502 SBC returning (result, carry_out, overflow_out).
//! - `add16_split` / `sub16_split`: 16-bit (Hi, Lo) arithmetic with 8-bit carries.
//! - `multiply_8x8_unsigned`, `multiply_8x8_signed`, `multiply_8x16_signed`,
//!   `divide_16x8_unsigned`, `abs_8bit`, `abs_16bit`: Crammond's maths routines.
//!
//! All values are carried in `i64` so that, exactly like Python's arbitrary precision
//! integers in the Python version, nothing wraps unless one of these functions wraps it.

#![allow(dead_code)]

use std::f64::consts::PI;

/// Wrap any integer to an unsigned 8-bit value (0..255), matching a 6502 register.
#[inline]
pub fn u8w(val: i64) -> i64 {
    val & 0xFF
}

/// Interpret an integer's low 8 bits as a 6502 signed two's-complement byte (-128..+127).
#[inline]
pub fn s8(val: i64) -> i64 {
    let b = val & 0xFF;
    if b & 0x80 != 0 {
        b - 0x100
    } else {
        b
    }
}

/// Wrap any integer to an unsigned 16-bit value (0..65535).
#[inline]
pub fn u16w(val: i64) -> i64 {
    val & 0xFFFF
}

/// Interpret an integer's low 16 bits as a signed two's-complement 16-bit word.
#[inline]
pub fn s16(val: i64) -> i64 {
    let w = val & 0xFFFF;
    if w & 0x8000 != 0 {
        w - 0x10000
    } else {
        w
    }
}

/// Split a 16-bit integer into (hi_u8, lo_u8) matching 6502 Hi/Lo byte tables.
#[inline]
pub fn split_u16(val: i64) -> (i64, i64) {
    let w = val & 0xFFFF;
    ((w >> 8) & 0xFF, w & 0xFF)
}

/// Combine (hi_u8, lo_u8) into an unsigned 16-bit integer.
#[inline]
pub fn join_u16(hi: i64, lo: i64) -> i64 {
    ((hi & 0xFF) << 8) | (lo & 0xFF)
}

/// Combine (hi_u8, lo_u8) into a signed 16-bit integer.
#[inline]
pub fn join_s16(hi: i64, lo: i64) -> i64 {
    s16(join_u16(hi, lo))
}

/// Exact 6502 ADC (Add with Carry) on 8-bit values.
/// For example: `adc8(250, 10, 0) == (4, 1, 0)` (result = 4, Carry = 1, Overflow = 0).
pub fn adc8(a: i64, b: i64, carry_in: i64) -> (i64, i64, i64) {
    let a8 = a & 0xFF;
    let b8 = b & 0xFF;
    let c = if carry_in != 0 { 1 } else { 0 };
    let raw = a8 + b8 + c;
    let res = raw & 0xFF;
    let carry_out = if raw > 0xFF { 1 } else { 0 };
    // Signed overflow V: both inputs share a sign bit and the result's sign differs.
    let overflow_out = if (!(a8 ^ b8) & (a8 ^ res) & 0x80) != 0 { 1 } else { 0 };
    (res, carry_out, overflow_out)
}

/// Exact 6502 SBC (Subtract with Carry / Borrow): A + (~B & 0xFF) + C, C=1 means NO borrow.
pub fn sbc8(a: i64, b: i64, carry_in: i64) -> (i64, i64, i64) {
    adc8(a, (!b) & 0xFF, carry_in)
}

/// Revs `Add16Bit`: CLC / ADC lo / ADC hi. Returns (hi_res, lo_res, carry_out).
pub fn add16_split(hi_a: i64, lo_a: i64, hi_b: i64, lo_b: i64) -> (i64, i64, i64) {
    let (lo_res, carry, _) = adc8(lo_a, lo_b, 0);
    let (hi_res, carry_out, _) = adc8(hi_a, hi_b, carry);
    (hi_res, lo_res, carry_out)
}

/// Revs `Sub16Bit`: SEC / SBC lo / SBC hi. Returns (hi_res, lo_res, carry_out).
pub fn sub16_split(hi_a: i64, lo_a: i64, hi_b: i64, lo_b: i64) -> (i64, i64, i64) {
    let (lo_res, carry, _) = sbc8(lo_a, lo_b, 1);
    let (hi_res, carry_out, _) = sbc8(hi_a, hi_b, carry);
    (hi_res, lo_res, carry_out)
}

/// Revs `Absolute8Bit`: unsigned magnitude (0..128) of a signed 8-bit byte.
pub fn abs_8bit(a: i64) -> i64 {
    let v = s8(a);
    u8w(if v < 0 { -v } else { v })
}

/// Revs `Absolute16Bit`: (abs_hi, abs_lo, sign_bit) for a signed 16-bit (Hi, Lo) value.
pub fn abs_16bit(hi: i64, lo: i64) -> (i64, i64, i64) {
    let v = join_s16(hi, lo);
    let sign = if v < 0 { 1 } else { 0 };
    let mag = if v < 0 { (-v) & 0xFFFF } else { v & 0xFFFF };
    ((mag >> 8) & 0xFF, mag & 0xFF, sign)
}

/// Revs `Multiply8x8`: unsigned 8x8 multiply returning (hi_u8, lo_u8).
pub fn multiply_8x8_unsigned(a: i64, b: i64) -> (i64, i64) {
    let prod = (a & 0xFF) * (b & 0xFF);
    ((prod >> 8) & 0xFF, prod & 0xFF)
}

/// Revs `Multiply8x8Signed`: signed 8x8 multiply returning a signed 16-bit product.
pub fn multiply_8x8_signed(a_s8: i64, b_s8: i64) -> i64 {
    s16(s8(a_s8) * s8(b_s8))
}

/// Revs `Multiply8x16`: (scale/256) * signed 16-bit value, top 16 bits as signed.
pub fn multiply_8x16_signed(scale_u8: i64, val_s16: i64) -> i64 {
    let u = scale_u8 & 0xFF;
    let v = s16(val_s16);
    // Python's >> on negative ints is an arithmetic (floor) shift, as is Rust's on i64.
    s16((u * v) >> 8)
}

/// Revs `Divide16x8`: shift-and-subtract division, saturating at 255.
pub fn divide_16x8_unsigned(hi: i64, lo: i64, divisor: i64) -> i64 {
    let d = divisor & 0xFF;
    if d == 0 {
        return 0xFF;
    }
    let q = join_u16(hi, lo) / d;
    if q > 0xFF {
        0xFF
    } else {
        q & 0xFF
    }
}

/// Update a 16-bit yaw/heading angle with natural 16-bit wrap-around.
pub fn wrap_angle_16(angle: i64, delta: i64) -> i64 {
    (angle + delta) & 0xFFFF
}

/// Shortest signed 16-bit angular difference (target - current), -32768..+32767.
pub fn angle_diff_s16(target_angle: i64, current_angle: i64) -> i64 {
    s16((target_angle - current_angle) & 0xFFFF)
}

/// Convert a 16-bit BBC Revs angle (0..65535) to radians (0..2*pi).
pub fn angle16_to_radians(angle_u16: i64) -> f64 {
    ((angle_u16 & 0xFFFF) as f64 / 65536.0) * (2.0 * PI)
}

/// Convert radians to a 16-bit BBC Revs angle (0..65535).
pub fn radians_to_angle16(rad: f64) -> i64 {
    py_round((rad / (2.0 * PI)) * 65536.0) & 0xFFFF
}

/// Clamp an integer to the signed 8-bit range (-128..+127).
pub fn saturate_s8(val: i64) -> i64 {
    val.clamp(-128, 127)
}

/// Clamp an integer to the unsigned 8-bit range (0..255).
pub fn saturate_u8(val: i64) -> i64 {
    val.clamp(0, 255)
}

/// Python 3 `round()` (round-half-to-even) returning an integer.
pub fn py_round(x: f64) -> i64 {
    let r = x.round();
    if (x - x.trunc()).abs() == 0.5 {
        // Tie: round to even
        let f = x.floor();
        if (f as i64) % 2 == 0 {
            f as i64
        } else {
            (f + 1.0) as i64
        }
    } else {
        r as i64
    }
}

/// Python's floor-modulo for floats (result has the sign of the divisor).
#[inline]
pub fn py_mod(a: f64, b: f64) -> f64 {
    let r = a % b;
    if r != 0.0 && ((r < 0.0) != (b < 0.0)) {
        r + b
    } else {
        r
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_6502_math() {
        // Exact prompt example: 250 + 10 gives 4 + Carry flag, not 260
        assert_eq!(adc8(250, 10, 0), (4, 1, 0));
        assert_eq!(u8w(250 + 10), 4);
        // Signed overflow: 120 + 20 = 140 (-116 as s8) -> V=1, C=0
        let (r2, c2, v2) = adc8(120, 20, 0);
        assert!(r2 == 140 && s8(r2) == -116 && c2 == 0 && v2 == 1);
        // SBC wrap-around: 5 - 10 with C=1 -> 251 (-5), C=0 (borrow)
        let (sr, sc, _) = sbc8(5, 10, 1);
        assert!(sr == 251 && s8(sr) == -5 && sc == 0);
        // 16-bit split add/sub across page boundary
        assert_eq!(add16_split(0x01, 0xFA, 0x00, 0x0A), (0x02, 0x04, 0));
        let (hi, lo, _) = sub16_split(0x02, 0x04, 0x00, 0x0A);
        assert_eq!((hi, lo), (0x01, 0xFA));
        // Crammond's routines
        assert_eq!(multiply_8x8_unsigned(16, 16), (1, 0));
        assert_eq!(multiply_8x8_signed(-10, 12), -120);
        assert_eq!(multiply_8x16_signed(128, 1000), 500);
        assert_eq!(divide_16x8_unsigned(0x01, 0x00, 2), 128);
        assert_eq!(abs_8bit(-45), 45);
        assert_eq!(abs_16bit(0xFF, 0xCE), (0x00, 50, 1));
        assert_eq!(wrap_angle_16(0xFFF0, 0x0020), 0x0010);
        assert_eq!(angle_diff_s16(0x0010, 0xFFF0), 0x0020);
    }

    #[test]
    fn test_python_helpers() {
        assert_eq!(py_round(2.5), 2);
        assert_eq!(py_round(3.5), 4);
        assert_eq!(py_round(-2.5), -2);
        assert_eq!(py_round(1.4), 1);
        assert!((py_mod(-1.0, 10.0) - 9.0).abs() < 1e-12);
    }
}
