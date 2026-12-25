// The 6502 machine state and the flag helpers every converted routine uses
// (RUST/src/state.rs). The routines are transliterations of the original
// 6502 code, so these must reproduce the 6502's register and flag results
// exactly.

import Foundation

/// 64K of BBC memory. A class over raw storage, so `g.m[i] = g.lsr(g.m[i])`
/// works without Swift's exclusivity rules or copy-on-write getting in the way.
public final class Mem {
    let p: UnsafeMutablePointer<UInt8>
    let count: Int

    public init(_ n: Int = 65536) {
        count = n
        p = .allocate(capacity: n)
        p.initialize(repeating: 0, count: n)
    }

    deinit { p.deallocate() }

    @inline(__always) public subscript(i: Int) -> UInt8 {
        get { assert(i >= 0 && i < count, "memory index \(i)"); return p[i] }
        set { assert(i >= 0 && i < count, "memory index \(i)"); p[i] = newValue }
    }

    public subscript(r: Range<Int>) -> [UInt8] {
        get { Array(UnsafeBufferPointer(start: p + r.lowerBound, count: r.count)) }
        set {
            precondition(newValue.count == r.count)
            for (k, b) in newValue.enumerated() { p[r.lowerBound + k] = b }
        }
    }

    subscript(r: ClosedRange<Int>) -> [UInt8] {
        get { self[r.lowerBound ..< r.upperBound + 1] }
        set { self[r.lowerBound ..< r.upperBound + 1] = newValue }
    }

    func copy(from o: Mem) { p.update(from: o.p, count: Swift.min(count, o.count)) }
    func fill(_ v: UInt8) { p.update(repeating: v, count: count) }
    func len() -> Int { count }
    var bytes: UnsafeBufferPointer<UInt8> { UnsafeBufferPointer(start: p, count: count) }
}

enum MosEvent: Equatable {
    case Osbyte(a: UInt8, x: UInt8, y: UInt8)
    case Osword(a: UInt8, x: UInt8, y: UInt8, block: [UInt8])
    case Oswrch(a: UInt8)
    case SheilaRead(reg: UInt8)
    case SheilaWrite(reg: UInt8, val: UInt8)
}

/// Thrown by `GameState.jump` (`JMP MainLoop` from `RestartGame` and the
/// like): it unwinds every routine in between, as the 6502 stack reset does.
struct JumpTarget: Error, Equatable {
    let addr: Int
    let s: UInt8
}

typealias Routine = (GameState) throws -> Void

public final class GameState {
    public let m = Mem()
    /// The picture's own buffer (Python's `g.scr`).
    public let scr = Mem()
    var cv = CodeVars()

    var a: UInt8 = 0
    var x: UInt8 = 0
    var y: UInt8 = 0
    var s: UInt8 = 0xFF

    var c = false
    var z = false
    var n = false
    var v = false
    var i = false
    var d = false

    var up: UInt8 = 0
    var track: Track = .Silverstone

    var mos_log: [MosEvent] = []
    var record_mos = false

    var wait_hook: ((GameState, Int) throws -> Void)?
    var osrdch_hook: ((GameState) throws -> Void)?

    var host: BbcHost?

    /// The question a menu is asking (Menu.swift), and a count of the questions so far
    public internal(set) var menu: MenuPrompt? { didSet { menuSerial += 1 } }
    public private(set) var menuSerial = 0

    var scene = Scene()
    var scene_shown = Scene()
    /// The player has stopped, and the others' laps are being run through out of sight, many times faster than they are driven
    /// ("PLEASE WAIT"): nothing should show or sound them
    public internal(set) var finishing = false
    /// Keeps the cars out of each other in Hi-Res (nothing until Extras.solid_cars is on)
    let solid = SolidCars()

    init() {}

    @inline(__always) @discardableResult func nz(_ value: UInt8) -> UInt8 {
        z = value == 0
        n = value & 0x80 != 0
        return value
    }

    @inline(__always) func cmp(_ reg: UInt8, _ value: UInt8) {
        let t = Int16(reg) - Int16(value)
        c = t >= 0
        nz(UInt8(truncatingIfNeeded: t))
    }

    @inline(__always) @discardableResult func adc(_ a: UInt8, _ value: UInt8) -> UInt8 {
        let t = UInt16(a) + UInt16(value) + (c ? 1 : 0)
        let r = UInt8(truncatingIfNeeded: t)
        v = (~(a ^ value) & (a ^ r)) & 0x80 != 0
        c = t >> 8 != 0
        return nz(r)
    }

    @inline(__always) @discardableResult func sbc(_ a: UInt8, _ value: UInt8) -> UInt8 {
        adc(a, value ^ 0xFF)
    }

    @discardableResult func adc_decimal(_ a: UInt8, _ value: UInt8) -> UInt8 {
        let cIn: UInt16 = c ? 1 : 0
        let a16 = UInt16(a), v16 = UInt16(value)
        var lo = (a16 & 0x0F) + (v16 & 0x0F) + cIn
        if lo > 9 { lo += 6 }
        var t = (a16 & 0xF0) + (v16 & 0xF0) + (lo > 15 ? 0x10 : 0) + (lo & 0x0F)
        z = (a16 + v16 + cIn) & 0xFF == 0
        n = (t >> 7) & 1 != 0
        v = (~(a16 ^ v16) & (a16 ^ t)) & 0x80 != 0
        if t > 0x9F { t += 0x60 }
        c = t > 0xFF
        return UInt8(truncatingIfNeeded: t)
    }

    @discardableResult func sbc_decimal(_ a: UInt8, _ value: UInt8) -> UInt8 {
        let carry: Int16 = c ? 1 : 0
        sbc(a, value)
        var lo = (Int16(a) & 0x0F) - (Int16(value) & 0x0F) - 1 + carry
        var hi = (Int16(a) >> 4) - (Int16(value) >> 4)
        if lo < 0 { lo -= 6; hi -= 1 }
        if hi < 0 { hi -= 6 }
        return UInt8(truncatingIfNeeded: ((hi << 4) | (lo & 0x0F)) & 0xFF)
    }

    @inline(__always) @discardableResult func asl(_ value: UInt8) -> UInt8 {
        c = value >> 7 != 0
        return nz(value << 1)
    }

    @inline(__always) @discardableResult func lsr(_ value: UInt8) -> UInt8 {
        c = value & 1 != 0
        return nz(value >> 1)
    }

    @inline(__always) @discardableResult func rol(_ value: UInt8) -> UInt8 {
        let t = (UInt16(value) << 1) | (c ? 1 : 0)
        c = t >> 8 != 0
        return nz(UInt8(truncatingIfNeeded: t))
    }

    @inline(__always) @discardableResult func ror(_ value: UInt8) -> UInt8 {
        let t = UInt16(value) | (c ? 0x100 : 0)
        c = t & 1 != 0
        return nz(UInt8(truncatingIfNeeded: t >> 1))
    }

    @inline(__always) func bit(_ a: UInt8, _ value: UInt8) {
        n = value >> 7 != 0
        v = (value >> 6) & 1 != 0
        z = a & value == 0
    }

    @inline(__always) @discardableResult func inc(_ value: UInt8) -> UInt8 { nz(value &+ 1) }
    @inline(__always) @discardableResult func dec(_ value: UInt8) -> UInt8 { nz(value &- 1) }

    @inline(__always) func php() -> (Bool, Bool, Bool, Bool) { (c, z, n, v) }
    @inline(__always) func plp(_ saved: (Bool, Bool, Bool, Bool)) { (c, z, n, v) = saved }

    /// A byte of the game's code as the loaded track has it (the track's
    /// changes to the main code live in `cv.track_code`).
    @inline(__always) func code(_ addr: Int) -> UInt8 { cv.track_code[addr] ?? m[addr] }
    @inline(__always) func code16(_ addr: Int) -> UInt16 { UInt16(code(addr)) | (UInt16(code(addr + 1)) << 8) }
    @inline(__always) func patch(_ addr: Int, _ byte: UInt8) { cv.track_code[addr] = byte }

    /// Call `f` as a JSR does: the stack pointer two lower while it runs.
    @inline(__always) func jsr(_ f: Routine) throws {
        s = s &- 2
        try f(self)
        s = s &+ 2
    }

    /// A JSR at `site_addr`, which the loaded track may have re-pointed at one of its hooks.
    func jsr_site(_ site_addr: Int, _ default_fn: Routine) throws {
        if track != .Silverstone && code(site_addr) == 0x20 {
            let target = Int(code16(site_addr + 1))
            if let track_fn = routine_at(track, target) {
                try jsr(track_fn)
                return
            }
        }
        try jsr(default_fn)
    }

    func osbyte() {
        if record_mos { mos_log.append(.Osbyte(a: a, x: x, y: y)) }
        host?.osbyte(self)
    }

    func osword() {
        if record_mos {
            let addr = (Int(y) << 8) | Int(x)
            mos_log.append(.Osword(a: a, x: x, y: y, block: (0 ..< 16).map { m[(addr + $0) & 0xFFFF] }))
        }
        host?.osword(self)
    }

    func oswrch() {
        if record_mos { mos_log.append(.Oswrch(a: a)) }
        host?.oswrch(self)
    }

    func sheila(_ reg: UInt8) -> UInt8 {
        if record_mos { mos_log.append(.SheilaRead(reg: reg)) }
        return host?.sheila_read(self, reg) ?? 0
    }

    func sheila_write(_ reg: UInt8, _ val: UInt8) {
        if record_mos { mos_log.append(.SheilaWrite(reg: reg, val: val)) }
        host?.sheila_write(self, reg, val)
    }

    /// A place where the original waits (Python's `yield addr`).
    @inline(__always) func wait(_ addr: Int) throws {
        if let f = wait_hook {
            try f(self, addr)
        } else if host != nil {
            try host_wait(self, addr)
        }
    }

    /// OSRDCH: wait for a key; the character in A, Escape in C.
    func osrdch() throws {
        if let f = osrdch_hook {
            try f(self)
        } else if host != nil {
            try host_osrdch(self)
        } else {
            c = false
            a = 0
        }
    }

    /// A jump that never returns (`JMP MainLoop`): unwinds to the runner.
    func jump(_ addr: Int, _ s: UInt8) throws -> Never {
        self.s = s
        throw JumpTarget(addr: addr, s: s)
    }
}
