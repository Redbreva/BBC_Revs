// Rust's numeric names and cast rules, so the routines read as they did in
// the Rust version (RUST/src) and behave exactly as it did: `x as u8` is
// as_u8(x) (truncating integer casts, saturating float-to-integer casts),
// and the arithmetic in the routines uses the wrapping operators.

import Foundation

typealias u8 = UInt8
typealias u16 = UInt16
typealias u32 = UInt32
typealias u64 = UInt64
typealias i8 = Int8
typealias i16 = Int16
typealias i32 = Int32
typealias i64 = Int64
typealias usize = Int
typealias isize = Int
typealias f32 = Float
typealias f64 = Double

// MARK: Casts (Rust `as`)

@inline(__always) func as_u8<X: BinaryInteger>(_ x: X) -> UInt8 { UInt8(truncatingIfNeeded: x) }
@inline(__always) func as_u16<X: BinaryInteger>(_ x: X) -> UInt16 { UInt16(truncatingIfNeeded: x) }
@inline(__always) func as_u32<X: BinaryInteger>(_ x: X) -> UInt32 { UInt32(truncatingIfNeeded: x) }
@inline(__always) func as_u64<X: BinaryInteger>(_ x: X) -> UInt64 { UInt64(truncatingIfNeeded: x) }
@inline(__always) func as_i8<X: BinaryInteger>(_ x: X) -> Int8 { Int8(truncatingIfNeeded: x) }
@inline(__always) func as_i16<X: BinaryInteger>(_ x: X) -> Int16 { Int16(truncatingIfNeeded: x) }
@inline(__always) func as_i32<X: BinaryInteger>(_ x: X) -> Int32 { Int32(truncatingIfNeeded: x) }
@inline(__always) func as_i64<X: BinaryInteger>(_ x: X) -> Int64 { Int64(truncatingIfNeeded: x) }
@inline(__always) func as_usize<X: BinaryInteger>(_ x: X) -> Int { Int(truncatingIfNeeded: x) }
@inline(__always) func as_isize<X: BinaryInteger>(_ x: X) -> Int { Int(truncatingIfNeeded: x) }
@inline(__always) func as_f64<X: BinaryInteger>(_ x: X) -> Double { Double(x) }
@inline(__always) func as_f32<X: BinaryInteger>(_ x: X) -> Float { Float(x) }

@inline(__always) func as_u8(_ b: Bool) -> UInt8 { b ? 1 : 0 }
@inline(__always) func as_u16(_ b: Bool) -> UInt16 { b ? 1 : 0 }
@inline(__always) func as_u32(_ b: Bool) -> UInt32 { b ? 1 : 0 }
@inline(__always) func as_i16(_ b: Bool) -> Int16 { b ? 1 : 0 }
@inline(__always) func as_i32(_ b: Bool) -> Int32 { b ? 1 : 0 }
@inline(__always) func as_usize(_ b: Bool) -> Int { b ? 1 : 0 }

@inline(__always) func as_f64(_ x: Double) -> Double { x }
@inline(__always) func as_f64(_ x: Float) -> Double { Double(x) }
@inline(__always) func as_f32(_ x: Double) -> Float { Float(x) }
@inline(__always) func as_f32(_ x: Float) -> Float { x }

/// Rust's float-to-integer `as`: towards zero, saturating, NaN to 0.
@inline(__always) func satInt<I: FixedWidthInteger, F: BinaryFloatingPoint>(_ f: F, _: I.Type) -> I {
    if f.isNaN { return 0 }
    if f <= F(I.min) { return I.min }
    if f >= F(I.max) { return I.max }
    return I(f.rounded(.towardZero))
}
@inline(__always) func as_u8<F: BinaryFloatingPoint>(_ f: F) -> UInt8 { satInt(f, UInt8.self) }
@inline(__always) func as_u16<F: BinaryFloatingPoint>(_ f: F) -> UInt16 { satInt(f, UInt16.self) }
@inline(__always) func as_u32<F: BinaryFloatingPoint>(_ f: F) -> UInt32 { satInt(f, UInt32.self) }
@inline(__always) func as_u64<F: BinaryFloatingPoint>(_ f: F) -> UInt64 { satInt(f, UInt64.self) }
@inline(__always) func as_i8<F: BinaryFloatingPoint>(_ f: F) -> Int8 { satInt(f, Int8.self) }
@inline(__always) func as_i16<F: BinaryFloatingPoint>(_ f: F) -> Int16 { satInt(f, Int16.self) }
@inline(__always) func as_i32<F: BinaryFloatingPoint>(_ f: F) -> Int32 { satInt(f, Int32.self) }
@inline(__always) func as_i64<F: BinaryFloatingPoint>(_ f: F) -> Int64 { satInt(f, Int64.self) }
@inline(__always) func as_usize<F: BinaryFloatingPoint>(_ f: F) -> Int { f < 0 || f.isNaN ? 0 : satInt(f, Int.self) }
@inline(__always) func as_isize<F: BinaryFloatingPoint>(_ f: F) -> Int { satInt(f, Int.self) }

// MARK: Integer methods with Rust's names

extension FixedWidthInteger {
    @inline(__always) func wrapping_add(_ o: Self) -> Self { self &+ o }
    @inline(__always) func wrapping_sub(_ o: Self) -> Self { self &- o }
    @inline(__always) func wrapping_mul(_ o: Self) -> Self { self &* o }
    @inline(__always) func wrapping_neg() -> Self { 0 &- self }
    @inline(__always) func leading_zeros() -> UInt32 { UInt32(leadingZeroBitCount) }
    @inline(__always) func trailing_zeros() -> UInt32 { UInt32(trailingZeroBitCount) }
    @inline(__always) func count_ones() -> UInt32 { UInt32(nonzeroBitCount) }
    @inline(__always) func saturating_sub(_ o: Self) -> Self {
        let (r, o2) = subtractingReportingOverflow(o)
        return o2 ? (o > 0 ? Self.min : Self.max) : r
    }
    @inline(__always) func saturating_add(_ o: Self) -> Self {
        let (r, o2) = addingReportingOverflow(o)
        return o2 ? (o > 0 ? Self.max : Self.min) : r
    }
    @inline(__always) func checked_sub(_ o: Self) -> Self? {
        let (r, o2) = subtractingReportingOverflow(o)
        return o2 ? nil : r
    }
    @inline(__always) func rotate_left(_ n: UInt32) -> Self {
        let b = Self(Self.bitWidth), k = Self(n) % b
        return k == 0 ? self : (self << k) | (self >> (b - k))
    }
    @inline(__always) func rem_euclid(_ o: Self) -> Self {
        let r = self % o
        return r < 0 ? r + (o < 0 ? 0 &- o : o) : r
    }
    @inline(__always) func pow(_ e: UInt32) -> Self {
        var r: Self = 1
        for _ in 0 ..< e { r = r &* self }
        return r
    }
}

extension SignedInteger where Self: FixedWidthInteger {
    @inline(__always) func abs() -> Self { self < 0 ? 0 &- self : self }
    @inline(__always) func signum() -> Self { self > 0 ? 1 : self < 0 ? -1 : 0 }
    @inline(__always) func unsigned_abs() -> Self.Magnitude { magnitude }
}

extension Comparable {
    @inline(__always) func min(_ o: Self) -> Self { Swift.min(self, o) }
    @inline(__always) func max(_ o: Self) -> Self { Swift.max(self, o) }
    @inline(__always) func clamp(_ lo: Self, _ hi: Self) -> Self { Swift.max(lo, Swift.min(hi, self)) }
}

// MARK: Float methods with Rust's names (the same libm as the Rust version)

extension Double {
    @inline(__always) func abs() -> Double { Swift.abs(self) }
    @inline(__always) func sqrt() -> Double { self.squareRoot() }
    @inline(__always) func sin() -> Double { Foundation.sin(self) }
    @inline(__always) func cos() -> Double { Foundation.cos(self) }
    @inline(__always) func tan() -> Double { Foundation.tan(self) }
    @inline(__always) func atan() -> Double { Foundation.atan(self) }
    @inline(__always) func atan2(_ x: Double) -> Double { Foundation.atan2(self, x) }
    @inline(__always) func exp() -> Double { Foundation.exp(self) }
    @inline(__always) func ln() -> Double { Foundation.log(self) }
    @inline(__always) func log10() -> Double { Foundation.log10(self) }
    @inline(__always) func log2() -> Double { Foundation.log2(self) }
    @inline(__always) func powf(_ e: Double) -> Double { Foundation.pow(self, e) }
    @inline(__always) func powi(_ e: Int32) -> Double { rustPowi(self, e) }
    @inline(__always) func floor() -> Double { Foundation.floor(self) }
    @inline(__always) func ceil() -> Double { Foundation.ceil(self) }
    @inline(__always) func round() -> Double { Foundation.round(self) }
    @inline(__always) func trunc() -> Double { Foundation.trunc(self) }
    @inline(__always) func fract() -> Double { self - Foundation.trunc(self) }
    @inline(__always) func signum() -> Double { isNaN ? .nan : (sign == .minus ? -1 : 1) }
    @inline(__always) func hypot(_ o: Double) -> Double { Foundation.hypot(self, o) }
    @inline(__always) func to_radians() -> Double { self * (Double.pi / 180) }
    @inline(__always) func rem_euclid(_ o: Double) -> Double {
        let r = self.truncatingRemainder(dividingBy: o)
        return r < 0 ? r + Swift.abs(o) : r
    }
    @inline(__always) func mul_add(_ a: Double, _ b: Double) -> Double { (self * a).addingProduct(0, 0) + b }
    /// Rust's f64::min/max: a NaN operand gives the other one.
    @inline(__always) func min(_ o: Double) -> Double { isNaN ? o : o.isNaN ? self : Swift.min(self, o) }
    @inline(__always) func max(_ o: Double) -> Double { isNaN ? o : o.isNaN ? self : Swift.max(self, o) }
    @inline(__always) func clamp(_ lo: Double, _ hi: Double) -> Double { self < lo ? lo : self > hi ? hi : self }
    @inline(__always) func to_bits() -> UInt64 { bitPattern }
}

extension Float {
    @inline(__always) func abs() -> Float { Swift.abs(self) }
    @inline(__always) func sqrt() -> Float { self.squareRoot() }
    @inline(__always) func sin() -> Float { Foundation.sinf(self) }
    @inline(__always) func cos() -> Float { Foundation.cosf(self) }
    @inline(__always) func atan2(_ x: Float) -> Float { Foundation.atan2f(self, x) }
    @inline(__always) func powf(_ e: Float) -> Float { Foundation.powf(self, e) }
    @inline(__always) func powi(_ e: Int32) -> Float { rustPowiF(self, e) }
    @inline(__always) func floor() -> Float { Foundation.floorf(self) }
    @inline(__always) func ceil() -> Float { Foundation.ceilf(self) }
    @inline(__always) func round() -> Float { Foundation.roundf(self) }
    @inline(__always) func trunc() -> Float { Foundation.truncf(self) }
    @inline(__always) func fract() -> Float { self - Foundation.truncf(self) }
    @inline(__always) func min(_ o: Float) -> Float { isNaN ? o : o.isNaN ? self : Swift.min(self, o) }
    @inline(__always) func max(_ o: Float) -> Float { isNaN ? o : o.isNaN ? self : Swift.max(self, o) }
    @inline(__always) func clamp(_ lo: Float, _ hi: Float) -> Float { self < lo ? lo : self > hi ? hi : self }
    @inline(__always) func to_bits() -> UInt32 { bitPattern }
}

/// LLVM's powi (what Rust's powi compiles to): repeated squaring.
@inline(__always) func rustPowi(_ x: Double, _ n: Int32) -> Double {
    var e = n.magnitude, b = x, r = 1.0
    while true {
        if e & 1 != 0 { r *= b }
        e >>= 1
        if e == 0 { break }
        b *= b
    }
    return n < 0 ? 1 / r : r
}

@inline(__always) func rustPowiF(_ x: Float, _ n: Int32) -> Float {
    var e = n.magnitude, b = x, r: Float = 1
    while true {
        if e & 1 != 0 { r *= b }
        e >>= 1
        if e == 0 { break }
        b *= b
    }
    return n < 0 ? 1 / r : r
}

// MARK: Collections with Rust's names

extension Array {
    @inline(__always) func len() -> Int { count }
    @inline(__always) func is_empty() -> Bool { isEmpty }
    @inline(__always) mutating func push(_ x: Element) { append(x) }
    @inline(__always) mutating func push_back(_ x: Element) { append(x) }
    @inline(__always) mutating func push_front(_ x: Element) { insert(x, at: 0) }
    @inline(__always) mutating func pop_front() -> Element? { isEmpty ? nil : removeFirst() }
    @inline(__always) mutating func pop() -> Element? { popLast() }
    @inline(__always) mutating func clear() { removeAll(keepingCapacity: true) }
}

extension Optional {
    @inline(__always) func is_some() -> Bool { self != nil }
    @inline(__always) func is_none() -> Bool { self == nil }
    @inline(__always) func unwrap_or(_ d: Wrapped) -> Wrapped { self ?? d }
}
