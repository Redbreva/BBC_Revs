//! Categories: Maths (Arithmetic) and Maths (Geometry).
//! Transliterated from `PYTHON/revs/game/maths.py`.

#![allow(non_snake_case)]

use crate::state::GameState;
use crate::symbols::{
    self as S, xPlayerSpeedHi, xPlayerSpeedTop, G, H, MM, NN, PP, QQ, RR, SS, T, U, V, W,
};

/// Calculate `(A T) = A * U`, two unsigned 8-bit numbers. `X` is preserved.
pub fn Multiply8x8(g: &mut GameState) {
    g.m[T] = g.a;
    Multiply8x8_plus2(g);
}

/// Calculate `(A T) = T * U`.
pub fn Multiply8x8_plus2(g: &mut GameState) {
    let t = g.m[T] as u16;
    let u = g.m[U] as u16;
    let result = t * u;
    g.m[T] = (result & 0xFF) as u8;
    g.a = (result >> 8) as u8;
    g.c = false;
    let lo = g.m[T];
    g.nz(lo);
    if t != 0 {
        let k = 7 - (t as u8).leading_zeros();
        let partial = ((t & ((1u16 << k) - 1)) * u) >> k;
        let total = partial + u;
        g.v = ((!(partial ^ u) & (partial ^ total)) & 0x80) != 0;
    }
}

/// Calculate `(U T) = U * (V T) / 256`, unsigned. Also returned in `(U A)`.
pub fn Multiply8x16(g: &mut GameState) {
    Multiply8x8_plus2(g);
    g.m[W] = g.a;
    g.a = g.m[V];
    Multiply8x8(g);
    g.m[U] = g.a;
    g.c = false;
    let w = g.m[W];
    let t = g.m[T];
    let res = g.adc(w, t);
    g.m[T] = res;
    g.a = res;
    if g.c {
        let u = g.m[U];
        g.m[U] = g.inc(u);
    }
}

/// Convert the yaw angle `(A T)` into radians, reduced to a quarter circle
/// and halved, returned in `(U A)`.
pub fn GetAngleInRadians(g: &mut GameState) {
    for _ in 0..2 {
        let t = g.m[T];
        g.m[T] = g.asl(t);
        g.a = g.rol(g.a);
    }
    g.m[V] = g.a;
    g.m[U] = 201; // 201 / 256 = PI / 4
    Multiply8x16(g);
}

/// Calculate `(A T) = (QQ PP) * (SS RR) / 256^2`.
///
/// `(QQ PP)` is a signed 16-bit number, `(SS RR)` is sign-magnitude with its sign
/// in bit 0 of `RR`, and bit 7 of `H` gives a further sign to apply.
pub fn Multiply16x16(g: &mut GameState) {
    if (g.m[QQ] & 0x80) != 0 {
        g.c = true;
        let pp = g.m[PP];
        g.m[PP] = g.sbc(0, pp);
        let qq = g.m[QQ];
        g.m[QQ] = g.sbc(0, qq);
        g.m[H] ^= 0x80;
    }
    if (g.m[RR] & 1) != 0 {
        g.m[H] ^= 0x80;
    }

    g.m[U] = g.m[QQ];
    g.a = g.m[RR];
    Multiply8x8(g);
    g.m[W] = g.a;
    g.c = false;
    let t = g.m[T];
    g.m[V] = g.adc(t, 128);
    if g.c {
        let w = g.m[W];
        g.m[W] = g.inc(w);
    }

    g.a = g.m[SS];
    Multiply8x8(g);
    g.m[G] = g.a;
    g.c = false;
    let t = g.m[T];
    let w = g.m[W];
    g.m[W] = g.adc(t, w);
    if g.c {
        let g_val = g.m[G];
        g.m[G] = g.inc(g_val);
    }

    g.m[U] = g.m[PP];
    g.a = g.m[SS];
    Multiply8x8(g);
    g.m[U] = g.a;
    g.c = false;
    let t = g.m[T];
    let v = g.m[V];
    g.adc(t, v); // only carry is kept
    let u = g.m[U];
    let w = g.m[W];
    g.m[T] = g.adc(u, w);
    if g.c {
        let g_val = g.m[G];
        g.m[G] = g.inc(g_val);
    }

    g.a = g.m[G];
    let h = g.m[H];
    g.bit(g.a, h);
    Absolute16Bit(g);
}

/// Set `(A T) = |A T|` if the `N` flag is set on entry.
pub fn Absolute16Bit(g: &mut GameState) {
    if g.n {
        Negate16Bit(g);
    }
}

/// Set `(A T) = -(A T)`.
pub fn Negate16Bit(g: &mut GameState) {
    g.m[U] = g.a;
    Negate16Bit_plus2(g);
}

/// Set `(A T) = -(U T)`.
pub fn Negate16Bit_plus2(g: &mut GameState) {
    g.c = true;
    let t = g.m[T];
    g.m[T] = g.sbc(0, t);
    let u = g.m[U];
    g.a = g.sbc(0, u);
}

/// Set `A = |A|` if the `N` flag is set on entry.
pub fn Absolute8Bit(g: &mut GameState) {
    if g.n {
        g.c = false;
        let a = g.a ^ 0xFF;
        g.a = g.adc(a, 1);
    }
}

/// Calculate `(A T) = (U T) * 1.5`, for a signed 16-bit number.
pub fn MultiplyBy1Point5(g: &mut GameState) {
    g.c = (g.m[U] >> 7) != 0;
    let u = g.m[U];
    let half_hi = g.ror(u);
    let t = g.m[T];
    let half_lo = g.ror(t);
    g.c = false;
    let t = g.m[T];
    g.m[T] = g.adc(half_lo, t);
    let u = g.m[U];
    g.a = g.adc(half_hi, u);
}

/// Set `(NN MM) = |speed| * 2^5`, capped at `&7Fxx`, where the speed is
/// `(xPlayerSpeedTop xPlayerSpeedHi)` for axis offset `Y` (`8 = x`, `9 = z`).
pub fn Scale16Bit(g: &mut GameState) {
    let mut y = g.y;
    g.m[MM] = g.m[xPlayerSpeedHi + y as usize];
    let mut a = g.nz(g.m[xPlayerSpeedTop + y as usize]);
    if (a & 0x80) != 0 {
        g.c = true;
        let mm = g.m[MM];
        g.m[MM] = g.sbc(0, mm);
        let top = g.m[xPlayerSpeedTop + y as usize];
        a = g.sbc(0, top);
    }
    y = 5;
    loop {
        let mm = g.m[MM];
        g.m[MM] = g.asl(mm);
        a = g.rol(a);
        if g.n {
            a = g.nz(0x7F);
            break;
        }
        y = g.dec(y);
        if y == 0 {
            break;
        }
    }
    g.m[NN] = a;
    g.a = a;
    g.y = y;
}

/// Convert `A` (0 to 19) into the BCD number 1 to 20, for printing.
pub fn ConvertNumberToBCD(g: &mut GameState) {
    let mut a = g.a;
    g.cmp(a, 10);
    if g.c {
        a = g.adc(a, 5); // C is set, so this adds 6
    }
    g.a = g.adc_decimal(a, 1);
}

/// Calculate `(A T) = (A T) * Y / 256`, negated if the `N` flag is set on entry.
/// `(A T)` is signed and `Y` is unsigned.
pub fn Multiply8x16Signed(g: &mut GameState) {
    let saved = g.php();
    Absolute16Bit(g);
    g.m[V] = g.a;
    g.m[U] = g.y;
    Multiply8x16(g);
    g.a = g.m[U];
    g.plp(saved);
    Absolute16Bit(g);
}

/// Calculate `T = (A T) / (V 0)` by shift-and-subtract: the top eight bits
/// of the quotient of two unsigned numbers.
pub fn Divide16x16(g: &mut GameState) {
    let mut a = g.a;
    let v = g.m[V];
    let t = g.m[T];
    g.m[T] = g.asl(t);
    for _ in 0..7 {
        a = g.rol(a);
        if !g.c {
            g.cmp(a, v);
        }
        if g.c {
            a = g.sbc(a, v);
            g.c = true;
        }
        let t = g.m[T];
        g.m[T] = g.rol(t);
    }
    a = g.rol(a);
    if !g.c {
        g.cmp(a, v);
    }
    let t = g.m[T];
    g.m[T] = g.rol(t);
    g.a = a;
}

/// Set `sinYawAngle` and `cosYawAngle` for the yaw angle `(A X)`, as
/// sign-magnitude numbers with the sign in bit 0 of the low byte.
pub fn GetRotationMatrix(g: &mut GameState) {
    g.m[S::J] = g.a;
    g.m[T] = g.x;
    GetAngleInRadians(g);
    g.m[G] = g.a;
    let mut a = g.m[U];
    g.m[H] = a;
    let mut x: usize = 0;
    g.m[S::secondAxis] = 1;
    let j = g.m[S::J];
    g.bit(a, j);
    if g.v {
        x = 1;
        g.m[S::secondAxis] = 0;
    }
    loop {
        g.x = x as u8;
        g.cmp(a, 122);
        if !g.c {
            // (H G) < PI/4: sin = x - x^3 / 6
            g.a = 171;
            Multiply8x8(g);
            Multiply8x8(g);
            g.m[V] = g.a;
            Multiply8x16(g);
            g.c = true;
            let gv = g.m[G];
            let tv = g.m[T];
            g.m[T] = g.sbc(gv, tv);
            let hv = g.m[H];
            let uv = g.m[U];
            a = g.sbc(hv, uv);
            let tv = g.m[T];
            g.m[T] = g.asl(tv);
            a = g.rol(a);
            g.m[S::sinYawAngleHi + x] = a;
            a = g.nz(g.m[T] & 0xFE);
            g.m[S::sinYawAngleLo + x] = a;
        } else {
            // otherwise use the complementary angle: 1 - x^2 / 2
            g.c = true;
            let gv = g.m[G];
            g.m[T] = g.sbc(0, gv);
            let hv = g.m[H];
            a = g.sbc(201, hv);
            g.m[V] = a;
            g.m[U] = a;
            Multiply8x16(g);
            let tv = g.m[T];
            g.m[T] = g.asl(tv);
            let uv = g.m[U];
            g.m[U] = g.rol(uv);
            g.c = true;
            let tv = g.m[T];
            a = g.sbc(0, tv) & 0xFE;
            g.m[S::sinYawAngleLo + x] = a;
            let uv = g.m[U];
            a = g.sbc(0, uv);
            if g.c {
                g.m[S::sinYawAngleLo + x] = 0xFE;
                a = g.nz(0xFF);
            }
            g.m[S::sinYawAngleHi + x] = a;
        }
        let sec = g.m[S::secondAxis];
        g.cmp(x as u8, sec);
        if g.z {
            break;
        }
        x = g.m[S::secondAxis] as usize;
        g.c = true;
        let gv = g.m[G];
        g.m[G] = g.sbc(0, gv);
        let hv = g.m[H];
        a = g.sbc(201, hv);
        g.m[U] = a;
        g.m[H] = a;
    }

    g.nz(g.m[S::J]);
    if g.n {
        let v = g.m[S::sinYawAngleLo] | 1;
        g.nz(v);
        g.m[S::sinYawAngleLo] = v;
    }
    let j = g.m[S::J];
    a = g.asl(j);
    let j = g.m[S::J];
    a = g.nz(a ^ j);
    if g.n {
        let v = g.m[S::sinYawAngleLo + 1] | 1;
        a = g.nz(v);
        g.m[S::sinYawAngleLo + 1] = a;
    }
    g.a = a;
}

/// Approximate the distance to an object from its larger axis delta `(J I)`
/// and smaller one `(H G)`, by "alpha max plus beta min".
/// Result is in `(L K)`, with the high byte also in `A`.
pub fn GetObjectDistance(g: &mut GameState) {
    let m_val = g.m[S::M];
    g.cmp(m_val, 103);
    if !g.c {
        let mut a = g.m[G];
        for _ in 0..3 {
            let h = g.m[H];
            g.m[H] = g.lsr(h);
            a = g.ror(a);
        }
        g.c = false;
        let i = g.m[S::I];
        g.m[S::K] = g.adc(a, i);
        let h = g.m[H];
        let j = g.m[S::J];
        let res = g.adc(h, j);
        g.m[S::L] = res;
        g.a = res;
        return;
    }
    let h = g.m[H];
    g.m[H] = g.lsr(h);
    let gv = g.m[G];
    g.m[G] = g.ror(gv);
    g.m[T] = g.m[S::J];
    let mut a = g.m[S::I];
    for _ in 0..3 {
        let t = g.m[T];
        g.m[T] = g.lsr(t);
        a = g.ror(a);
    }
    g.m[U] = a;
    g.c = false;
    let gv = g.m[G];
    let i = g.m[S::I];
    g.m[S::K] = g.adc(gv, i);
    let h = g.m[H];
    let j = g.m[S::J];
    g.m[S::L] = g.adc(h, j);
    g.c = true;
    let k = g.m[S::K];
    let u = g.m[U];
    g.m[S::K] = g.sbc(k, u);
    let l = g.m[S::L];
    let t = g.m[T];
    let res = g.sbc(l, t);
    g.m[S::L] = res;
    g.a = res;
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_multiply_8x8_and_8x16() {
        let mut g = GameState::new();
        g.a = 17;
        g.m[U] = 19;
        Multiply8x8(&mut g);
        assert_eq!(((g.a as u16) << 8) | (g.m[T] as u16), 17 * 19);
        assert!(!g.c);

        g.m[U] = 0x80;
        g.m[V] = 0x40;
        g.m[T] = 0x02;
        Multiply8x16(&mut g);
        // 0x80 * 0x4002 / 256 = 0x2001
        assert_eq!(g.m[U], 0x20);
        assert_eq!(g.m[T], 0x01);
        assert_eq!(g.a, 0x01);
    }

    #[test]
    fn test_multiply_16x16() {
        let mut g = GameState::new();
        // 0x0200 * 0x0300 / 65536 = 0x0006
        g.m[QQ] = 0x02;
        g.m[PP] = 0x00;
        g.m[SS] = 0x03;
        g.m[RR] = 0x00;
        g.m[H] = 0x00;
        Multiply16x16(&mut g);
        assert_eq!(g.a, 0x00);
        assert_eq!(g.m[T], 0x06);

        // Negative (QQ PP) = -0x0200 = 0xFE00
        g.m[QQ] = 0xFE;
        g.m[PP] = 0x00;
        g.m[SS] = 0x03;
        g.m[RR] = 0x00;
        g.m[H] = 0x00;
        Multiply16x16(&mut g);
        // -0x0006 = 0xFFFA
        assert_eq!(g.a, 0xFF);
        assert_eq!(g.m[T], 0xFA);
    }

    #[test]
    fn test_convert_number_to_bcd() {
        let mut g = GameState::new();
        g.a = 0;
        ConvertNumberToBCD(&mut g);
        assert_eq!(g.a, 0x01);

        g.a = 9;
        ConvertNumberToBCD(&mut g);
        assert_eq!(g.a, 0x10);

        g.a = 19;
        ConvertNumberToBCD(&mut g);
        assert_eq!(g.a, 0x20);
    }

    #[test]
    fn test_divide_16x16() {
        let mut g = GameState::new();
        // (0x0100 / 0x0400) * 256 = 64 (0x40)
        g.a = 0x01;
        g.m[T] = 0x00;
        g.m[V] = 0x04;
        Divide16x16(&mut g);
        assert_eq!(g.m[T], 0x40);
    }

    #[test]
    fn test_rotation_matrix_zero() {
        let mut g = GameState::new();
        g.a = 0;
        g.x = 0;
        GetRotationMatrix(&mut g);
        assert_eq!(g.m[S::sinYawAngleHi], 0);
        assert_eq!(g.m[S::sinYawAngleLo], 0);
        assert_eq!(g.m[S::cosYawAngleHi], 0xFF);
        assert_eq!(g.m[S::cosYawAngleLo], 0xFE);
    }
}
