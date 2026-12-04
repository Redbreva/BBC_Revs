import Foundation

// Categories: Maths (Arithmetic) and Maths (Geometry).
// Transliterated from `PYTHON/revs/game/maths.py`.



/// Calculate `(A T) = A * U`, two unsigned 8-bit numbers. `X` is preserved.
func Multiply8x8(_ g: GameState) throws {
    g.m[S.T] = g.a;
    try Multiply8x8_plus2(g);
}

/// Calculate `(A T) = T * U`.
func Multiply8x8_plus2(_ g: GameState) throws {
    let t = as_u16(g.m[S.T]);
    let u = as_u16(g.m[S.U]);
    let result = t &* u;
    g.m[S.T] = as_u8((result & 0xFF));
    g.a = as_u8((result >> 8));
    g.c = false;
    let lo = g.m[S.T];
    g.nz(lo);
    if t != 0 {
        let k = 7 &- (as_u8(t)).leading_zeros();
        let partial = ((t & ((UInt16(1) << k) &- 1)) &* u) >> k;
        let total = partial &+ u;
        g.v = ((~(partial ^ u) & (partial ^ total)) & 0x80) != 0;
    }
}

/// Calculate `(U T) = U * (V T) / 256`, unsigned. Also returned in `(U A)`.
func Multiply8x16(_ g: GameState) throws {
    try Multiply8x8_plus2(g);
    g.m[S.W] = g.a;
    g.a = g.m[S.V];
    try Multiply8x8(g);
    g.m[S.U] = g.a;
    g.c = false;
    let w = g.m[S.W];
    let t = g.m[S.T];
    let res = g.adc(w, t);
    g.m[S.T] = res;
    g.a = res;
    if g.c {
        let u = g.m[S.U];
        g.m[S.U] = g.inc(u);
    }
}

/// Convert the yaw angle `(A T)` into radians, reduced to a quarter circle
/// and halved, returned in `(U A)`.
func GetAngleInRadians(_ g: GameState) throws {
    for _ in 0..<2 {
        let t = g.m[S.T];
        g.m[S.T] = g.asl(t);
        g.a = g.rol(g.a);
    }
    g.m[S.V] = g.a;
    g.m[S.U] = 201; // 201 / 256 = PI / 4
    try Multiply8x16(g);
}

/// Calculate `(A T) = (QQ PP) * (SS RR) / 256^2`.
///
/// `(QQ PP)` is a signed 16-bit number, `(SS RR)` is sign-magnitude with its sign
/// in bit 0 of `RR`, and bit 7 of `H` gives a further sign to apply.
func Multiply16x16(_ g: GameState) throws {
    if (g.m[S.QQ] & 0x80) != 0 {
        g.c = true;
        let pp = g.m[S.PP];
        g.m[S.PP] = g.sbc(0, pp);
        let qq = g.m[S.QQ];
        g.m[S.QQ] = g.sbc(0, qq);
        g.m[S.H] ^= 0x80;
    }
    if (g.m[S.RR] & 1) != 0 {
        g.m[S.H] ^= 0x80;
    }

    g.m[S.U] = g.m[S.QQ];
    g.a = g.m[S.RR];
    try Multiply8x8(g);
    g.m[S.W] = g.a;
    g.c = false;
    let t = g.m[S.T];
    g.m[S.V] = g.adc(t, 128);
    if g.c {
        let w = g.m[S.W];
        g.m[S.W] = g.inc(w);
    }

    g.a = g.m[S.SS];
    try Multiply8x8(g);
    g.m[S.G] = g.a;
    g.c = false;
    let t_5 = g.m[S.T];
    let w = g.m[S.W];
    g.m[S.W] = g.adc(t_5, w);
    if g.c {
        let g_val = g.m[S.G];
        g.m[S.G] = g.inc(g_val);
    }

    g.m[S.U] = g.m[S.PP];
    g.a = g.m[S.SS];
    try Multiply8x8(g);
    g.m[S.U] = g.a;
    g.c = false;
    let t_4 = g.m[S.T];
    let v = g.m[S.V];
    g.adc(t_4, v); // only carry is kept
    let u = g.m[S.U];
    let w_2 = g.m[S.W];
    g.m[S.T] = g.adc(u, w_2);
    if g.c {
        let g_val = g.m[S.G];
        g.m[S.G] = g.inc(g_val);
    }

    g.a = g.m[S.G];
    let h = g.m[S.H];
    g.bit(g.a, h);
    try Absolute16Bit(g);
}

/// Set `(A T) = |A T|` if the `N` flag is set on entry.
func Absolute16Bit(_ g: GameState) throws {
    if g.n {
        try Negate16Bit(g);
    }
}

/// Set `(A T) = -(A T)`.
func Negate16Bit(_ g: GameState) throws {
    g.m[S.U] = g.a;
    try Negate16Bit_plus2(g);
}

/// Set `(A T) = -(U T)`.
func Negate16Bit_plus2(_ g: GameState) throws {
    g.c = true;
    let t = g.m[S.T];
    g.m[S.T] = g.sbc(0, t);
    let u = g.m[S.U];
    g.a = g.sbc(0, u);
}

/// Set `A = |A|` if the `N` flag is set on entry.
func Absolute8Bit(_ g: GameState) throws {
    if g.n {
        g.c = false;
        let a = g.a ^ 0xFF;
        g.a = g.adc(a, 1);
    }
}

/// Calculate `(A T) = (U T) * 1.5`, for a signed 16-bit number.
func MultiplyBy1Point5(_ g: GameState) throws {
    g.c = (g.m[S.U] >> 7) != 0;
    let u = g.m[S.U];
    let half_hi = g.ror(u);
    let t = g.m[S.T];
    let half_lo = g.ror(t);
    g.c = false;
    let t_3 = g.m[S.T];
    g.m[S.T] = g.adc(half_lo, t_3);
    let u_2 = g.m[S.U];
    g.a = g.adc(half_hi, u_2);
}

/// Set `(NN MM) = |speed| * 2^5`, capped at `&7Fxx`, where the speed is
/// `(xPlayerSpeedTop xPlayerSpeedHi)` for axis offset `Y` (`8 = x`, `9 = z`).
func Scale16Bit(_ g: GameState) throws {
    var y = g.y;
    g.m[S.MM] = g.m[S.xPlayerSpeedHi &+ as_usize(y)];
    var a = g.nz(g.m[S.xPlayerSpeedTop &+ as_usize(y)]);
    if (a & 0x80) != 0 {
        g.c = true;
        let mm = g.m[S.MM];
        g.m[S.MM] = g.sbc(0, mm);
        let top = g.m[S.xPlayerSpeedTop &+ as_usize(y)];
        a = g.sbc(0, top);
    }
    y = 5;
    while true {
        let mm = g.m[S.MM];
        g.m[S.MM] = g.asl(mm);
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
    g.m[S.NN] = a;
    g.a = a;
    g.y = y;
}

/// Convert `A` (0 to 19) into the BCD number 1 to 20, for printing.
func ConvertNumberToBCD(_ g: GameState) throws {
    var a = g.a;
    g.cmp(a, 10);
    if g.c {
        a = g.adc(a, 5); // C is set, so this adds 6
    }
    g.a = g.adc_decimal(a, 1);
}

/// Calculate `(A T) = (A T) * Y / 256`, negated if the `N` flag is set on entry.
/// `(A T)` is signed and `Y` is unsigned.
func Multiply8x16Signed(_ g: GameState) throws {
    let saved = g.php();
    try Absolute16Bit(g);
    g.m[S.V] = g.a;
    g.m[S.U] = g.y;
    try Multiply8x16(g);
    g.a = g.m[S.U];
    g.plp(saved);
    try Absolute16Bit(g);
}

/// Calculate `T = (A T) / (V 0)` by shift-and-subtract: the top eight bits
/// of the quotient of two unsigned numbers.
func Divide16x16(_ g: GameState) throws {
    var a = g.a;
    let v = g.m[S.V];
    let t = g.m[S.T];
    g.m[S.T] = g.asl(t);
    for _ in 0..<7 {
        a = g.rol(a);
        if !g.c {
            g.cmp(a, v);
        }
        if g.c {
            a = g.sbc(a, v);
            g.c = true;
        }
        let t = g.m[S.T];
        g.m[S.T] = g.rol(t);
    }
    a = g.rol(a);
    if !g.c {
        g.cmp(a, v);
    }
    let t_2 = g.m[S.T];
    g.m[S.T] = g.rol(t_2);
    g.a = a;
}

/// Set `sinYawAngle` and `cosYawAngle` for the yaw angle `(A X)`, as
/// sign-magnitude numbers with the sign in bit 0 of the low byte.
func GetRotationMatrix(_ g: GameState) throws {
    g.m[S.J] = g.a;
    g.m[S.T] = g.x;
    try GetAngleInRadians(g);
    g.m[S.G] = g.a;
    var a = g.m[S.U];
    g.m[S.H] = a;
    var x: usize = 0;
    g.m[S.secondAxis] = 1;
    let j = g.m[S.J];
    g.bit(a, j);
    if g.v {
        x = 1;
        g.m[S.secondAxis] = 0;
    }
    while true {
        g.x = as_u8(x);
        g.cmp(a, 122);
        if !g.c {
            // (H G) < PI/4: sin = x - x^3 / 6
            g.a = 171;
            try Multiply8x8(g);
            try Multiply8x8(g);
            g.m[S.V] = g.a;
            try Multiply8x16(g);
            g.c = true;
            let gv = g.m[S.G];
            let tv = g.m[S.T];
            g.m[S.T] = g.sbc(gv, tv);
            let hv = g.m[S.H];
            let uv = g.m[S.U];
            a = g.sbc(hv, uv);
            let tv_3 = g.m[S.T];
            g.m[S.T] = g.asl(tv_3);
            a = g.rol(a);
            g.m[S.sinYawAngleHi &+ x] = a;
            a = g.nz(g.m[S.T] & 0xFE);
            g.m[S.sinYawAngleLo &+ x] = a;
        } else {
            // otherwise use the complementary angle: 1 - x^2 / 2
            g.c = true;
            let gv = g.m[S.G];
            g.m[S.T] = g.sbc(0, gv);
            let hv = g.m[S.H];
            a = g.sbc(201, hv);
            g.m[S.V] = a;
            g.m[S.U] = a;
            try Multiply8x16(g);
            let tv = g.m[S.T];
            g.m[S.T] = g.asl(tv);
            let uv = g.m[S.U];
            g.m[S.U] = g.rol(uv);
            g.c = true;
            let tv_2 = g.m[S.T];
            a = g.sbc(0, tv_2) & 0xFE;
            g.m[S.sinYawAngleLo &+ x] = a;
            let uv_2 = g.m[S.U];
            a = g.sbc(0, uv_2);
            if g.c {
                g.m[S.sinYawAngleLo &+ x] = 0xFE;
                a = g.nz(0xFF);
            }
            g.m[S.sinYawAngleHi &+ x] = a;
        }
        let sec = g.m[S.secondAxis];
        g.cmp(as_u8(x), sec);
        if g.z {
            break;
        }
        x = as_usize(g.m[S.secondAxis]);
        g.c = true;
        let gv = g.m[S.G];
        g.m[S.G] = g.sbc(0, gv);
        let hv = g.m[S.H];
        a = g.sbc(201, hv);
        g.m[S.U] = a;
        g.m[S.H] = a;
    }

    g.nz(g.m[S.J]);
    if g.n {
        let v = g.m[S.sinYawAngleLo] | 1;
        g.nz(v);
        g.m[S.sinYawAngleLo] = v;
    }
    let j_3 = g.m[S.J];
    a = g.asl(j_3);
    let j_2 = g.m[S.J];
    a = g.nz(a ^ j_2);
    if g.n {
        let v = g.m[S.sinYawAngleLo &+ 1] | 1;
        a = g.nz(v);
        g.m[S.sinYawAngleLo &+ 1] = a;
    }
    g.a = a;
}

/// Approximate the distance to an object from its larger axis delta `(J I)`
/// and smaller one `(H G)`, by "alpha max plus beta min".
/// Result is in `(L K)`, with the high byte also in `A`.
func GetObjectDistance(_ g: GameState) throws {
    let m_val = g.m[S.M];
    g.cmp(m_val, 103);
    if !g.c {
        var a = g.m[S.G];
        for _ in 0..<3 {
            let h = g.m[S.H];
            g.m[S.H] = g.lsr(h);
            a = g.ror(a);
        }
        g.c = false;
        let i = g.m[S.I];
        g.m[S.K] = g.adc(a, i);
        let h = g.m[S.H];
        let j = g.m[S.J];
        let res = g.adc(h, j);
        g.m[S.L] = res;
        g.a = res;
        return;
    }
    let h = g.m[S.H];
    g.m[S.H] = g.lsr(h);
    let gv = g.m[S.G];
    g.m[S.G] = g.ror(gv);
    g.m[S.T] = g.m[S.J];
    var a = g.m[S.I];
    for _ in 0..<3 {
        let t = g.m[S.T];
        g.m[S.T] = g.lsr(t);
        a = g.ror(a);
    }
    g.m[S.U] = a;
    g.c = false;
    let gv_2 = g.m[S.G];
    let i = g.m[S.I];
    g.m[S.K] = g.adc(gv_2, i);
    let h_2 = g.m[S.H];
    let j = g.m[S.J];
    g.m[S.L] = g.adc(h_2, j);
    g.c = true;
    let k = g.m[S.K];
    let u = g.m[S.U];
    g.m[S.K] = g.sbc(k, u);
    let l = g.m[S.L];
    let t = g.m[S.T];
    let res = g.sbc(l, t);
    g.m[S.L] = res;
    g.a = res;
}


