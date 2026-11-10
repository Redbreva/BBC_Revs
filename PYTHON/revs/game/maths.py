"""Categories: Maths (Arithmetic) and Maths (Geometry)."""

from ..harness import routine
from ..symbols import (G, H, MM, NN, PP, QQ, RR, SS, T, U, V, W, xPlayerSpeedHi,
                       xPlayerSpeedTop)


@routine()
def Multiply8x8(g):
    """Calculate (A T) = A * U, two unsigned 8-bit numbers. X is preserved."""
    g.m[T] = g.a
    Multiply8x8_plus2(g)


@routine("Multiply8x8", offset=2)
def Multiply8x8_plus2(g):
    """Calculate (A T) = T * U."""
    m = g.m
    t, u = m[T], m[U]
    result = t * u
    m[T] = result & 0xFF
    g.a = result >> 8
    # The 6502 code is an unrolled shift-and-add. Its flags on exit:
    #   C is always clear (the last bit rotated out of T is the zero that the
    #     opening LSR T put in)
    #   N and Z come from the final ROR T, i.e. from the low byte of the result
    #   V comes from the last ADC U performed, which is the one for the highest
    #     set bit of T (if T is zero there is no ADC and V is left alone)
    g.c = 0
    g.nz(m[T])
    if t:
        k = t.bit_length() - 1
        partial = ((t & ((1 << k) - 1)) * u) >> k       # A just before that ADC
        total = partial + u
        g.v = 1 if (~(partial ^ u) & (partial ^ total) & 0x80) else 0


@routine()
def Multiply8x16(g):
    """Calculate (U T) = U * (V T) / 256, unsigned. Also returned in (U A)."""
    m = g.m
    Multiply8x8_plus2(g)                    # (A T) = T * U
    m[W] = g.a
    g.a = m[V]
    Multiply8x8(g)                          # (A T) = V * U
    m[U] = g.a
    g.c = 0
    g.a = m[T] = g.adc(m[W], m[T])          # (U T) = (A T) + W
    if g.c:
        m[U] = g.inc(m[U])


@routine()
def GetAngleInRadians(g):
    """Convert the yaw angle (A T) into radians, reduced to a quarter circle
    and halved, returned in (U A)."""
    m = g.m
    for _ in range(2):                      # (V T) = (A T) << 2
        m[T] = g.asl(m[T])
        g.a = g.rol(g.a)
    m[V] = g.a
    m[U] = 201                              # 201 / 256 = PI / 4
    Multiply8x16(g)


@routine()
def Multiply16x16(g):
    """Calculate (A T) = (QQ PP) * (SS RR) / 256^2.

    (QQ PP) is a signed 16-bit number, (SS RR) is sign-magnitude with its sign
    in bit 0 of RR, and bit 7 of H gives a further sign to apply."""
    m = g.m
    if m[QQ] & 0x80:                        # negate (QQ PP), flip the sign in H
        g.c = 1
        m[PP] = g.sbc(0, m[PP])
        m[QQ] = g.sbc(0, m[QQ])
        m[H] ^= 0x80
    if m[RR] & 1:                           # (SS RR) is negative, flip H again
        m[H] ^= 0x80

    m[U] = m[QQ]
    g.a = m[RR]
    Multiply8x8(g)                          # (A T) = QQ * RR
    m[W] = g.a
    g.c = 0
    m[V] = g.adc(m[T], 128)                 # (W V) = QQ * RR + 128
    if g.c:
        m[W] = g.inc(m[W])

    g.a = m[SS]
    Multiply8x8(g)                          # (A T) = QQ * SS
    m[G] = g.a
    g.c = 0
    m[W] = g.adc(m[T], m[W])                # (G W V) = (QQ * SS) << 8 + (W V)
    if g.c:
        m[G] = g.inc(m[G])

    m[U] = m[PP]
    g.a = m[SS]
    Multiply8x8(g)                          # (A T) = PP * SS
    m[U] = g.a
    g.c = 0
    g.adc(m[T], m[V])                       # only the carry is kept
    m[T] = g.adc(m[U], m[W])                # (G T) = (G W V) + (PP * SS), top bytes
    if g.c:
        m[G] = g.inc(m[G])

    g.a = m[G]
    g.bit(g.a, m[H])                        # N = the sign to apply
    Absolute16Bit(g)                        # (the 6502 code falls through)


@routine()
def Absolute16Bit(g):
    """Set (A T) = |A T| if the N flag is set on entry, i.e. apply the sign
    in N to (A T)."""
    if g.n:
        Negate16Bit(g)


@routine()
def Negate16Bit(g):
    """Set (A T) = -(A T)."""
    g.m[U] = g.a
    Negate16Bit_plus2(g)


@routine("Negate16Bit", offset=2)
def Negate16Bit_plus2(g):
    """Set (A T) = -(U T)."""
    m = g.m
    g.c = 1
    m[T] = g.sbc(0, m[T])
    g.a = g.sbc(0, m[U])


@routine()
def Absolute8Bit(g):
    """Set A = |A| if the N flag is set on entry, i.e. apply the sign in N."""
    if g.n:
        g.c = 0
        g.a = g.adc(g.a ^ 0xFF, 1)


@routine()
def MultiplyBy1Point5(g):
    """Calculate (A T) = (U T) * 1.5, for a signed 16-bit number."""
    m = g.m
    g.c = m[U] >> 7                         # (half T) = (U T) / 2, keeping the sign
    half_hi = g.ror(m[U])
    half_lo = g.ror(m[T])
    g.c = 0
    m[T] = g.adc(half_lo, m[T])             # (A T) = (U T) + (U T) / 2
    g.a = g.adc(half_hi, m[U])


@routine()
def Scale16Bit(g):
    """Set (NN MM) = |speed| * 2^5, capped at &7Fxx, where the speed is
    (xPlayerSpeedTop xPlayerSpeedHi) for axis offset Y (8 = x, 9 = z)."""
    m = g.m
    y = g.y
    m[MM] = m[xPlayerSpeedHi + y]
    a = g.nz(m[xPlayerSpeedTop + y])
    if a & 0x80:                            # make it positive
        g.c = 1
        m[MM] = g.sbc(0, m[MM])
        a = g.sbc(0, m[xPlayerSpeedTop + y])
    y = 5
    while True:
        m[MM] = g.asl(m[MM])
        a = g.rol(a)
        if g.n:                             # overflowed into the sign bit: cap it
            a = g.nz(0x7F)
            break
        y = g.dec(y)
        if y == 0:
            break
    m[NN] = a
    g.a, g.y = a, y


@routine()
def ConvertNumberToBCD(g):
    """Convert A (0 to 19) into the BCD number 1 to 20, for printing."""
    a = g.a
    g.cmp(a, 10)
    if g.c:
        a = g.adc(a, 5)                     # C is set, so this adds 6
    g.a = g.adc_decimal(a, 1)


@routine()
def Multiply8x16Signed(g):
    """Calculate (A T) = (A T) * Y / 256, negated if the N flag is set on
    entry. (A T) is signed and Y is unsigned."""
    m = g.m
    saved = g.php()
    Absolute16Bit(g)                        # (A T) = |A T| if N was set
    m[V] = g.a
    m[U] = g.y
    Multiply8x16(g)                         # (U T) = U * (V T) / 256
    g.a = m[U]
    g.plp(saved)
    Absolute16Bit(g)                        # put the sign back


@routine()
def Divide16x16(g):
    """Calculate T = (A T) / (V 0) by shift-and-subtract: the top eight bits
    of the quotient of two unsigned numbers."""
    m = g.m
    a, v = g.a, m[V]
    m[T] = g.asl(m[T])
    for _ in range(7):
        a = g.rol(a)
        if not g.c:
            g.cmp(a, v)
        if g.c:                             # the divisor fits: subtract it
            a = g.sbc(a, v)
            g.c = 1
        m[T] = g.rol(m[T])                  # shift the result bit into T
    a = g.rol(a)
    if not g.c:
        g.cmp(a, v)
    m[T] = g.rol(m[T])
    g.a = a
