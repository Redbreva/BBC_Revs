// The BBC Micro Model B hardware and MOS model the game runs on
// (RUST/src/machine.rs, from PYTHON/revs/oracle/machine.py): the system and
// user VIAs, the 6845 CRTC and video ULA (with a cycle-stamped log of
// mid-frame changes), OSBYTE, OSWORD, OSWRCH (mode 7), OSRDCH and IRQ1V.

import Foundation

public let CYCLES_PER_LINE: UInt64 = 128
public let LINES_PER_FRAME: UInt64 = 312
public let CYCLES_PER_FRAME: UInt64 = CYCLES_PER_LINE * LINES_PER_FRAME

let MOS_IRQ = 0xFF00
let MOS_RESET = 0xFF10
let QUIT_TARGET = 0xFFFE

private let VDU_PARAMS: [UInt8] = [
    0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 5, 0, 0, 1, 9, 8, 5, 0, 0, 4, 4, 0, 2,
]
private let MODE7_CRTC: [UInt8] = [63, 40, 51, 0x24, 30, 2, 25, 27, 0x93, 18, 0x72, 0x13, 0x28, 0x00]

public enum SoundEvent: Equatable {
    case Sound([UInt16])     // 4 words
    case Envelope([UInt8])   // 14 bytes
    case Flush(UInt8)
    case Tick
}

public struct FrameSnapshot {
    public var frame_num: UInt64
    public var start_cycle: UInt64
    public var start_ula_ctrl: UInt8
    public var start_palette: [UInt8]
    public var end_ula_ctrl: UInt8
    public var crtc: [UInt8]
    public var video_log: [(UInt64, UInt8, UInt8)]
}

public typealias FrameCallback = (GameState, BbcHost, FrameSnapshot) -> Bool

/// 6522 VIA (timers 1 and 2, IFR, IER, ACR).
struct Via {
    var ifr: UInt8 = 0
    var ier: UInt8 = 0
    var acr: UInt8 = 0
    var t1_latch: UInt16 = 0xFFFF
    var t1_at: UInt64? = nil
    var t1_period_start: UInt64 = 0
    var t1_count: UInt16 = 0xFFFF
    var t2_latch_lo: UInt8 = 0
    var t2_value: UInt16 = 0xFFFF
    var t2_cycle: UInt64 = 0

    var irq: Bool { ifr & ier & 0x7F != 0 }

    private func t1_now(_ now: UInt64) -> UInt16 {
        let elapsed = now.saturating_sub(t1_period_start) / 2
        return t1_count &- UInt16(truncatingIfNeeded: elapsed)
    }

    private func t2_now(_ now: UInt64) -> UInt16 {
        let elapsed = now.saturating_sub(t2_cycle) / 2
        return t2_value &- UInt16(truncatingIfNeeded: elapsed)
    }

    mutating func start_t1(_ now: UInt64) {
        t1_count = t1_latch
        t1_period_start = now
        t1_at = now + (UInt64(t1_latch) + 2) * 2
    }

    mutating func expire_t1() {
        ifr |= 0x40
        if let when = t1_at {
            if acr & 0x40 != 0 {
                t1_count = t1_latch
                t1_period_start = when
                t1_at = when + (UInt64(t1_latch) + 2) * 2
            } else {
                t1_at = nil
            }
        }
    }

    mutating func read(_ reg: UInt8, _ now: UInt64) -> UInt8 {
        switch reg {
        case 4: ifr &= ~0x40; return UInt8(t1_now(now) & 0xFF)
        case 5: return UInt8(t1_now(now) >> 8)
        case 6: return UInt8(t1_latch & 0xFF)
        case 7: return UInt8(t1_latch >> 8)
        case 8: ifr &= ~0x20; return UInt8(t2_now(now) & 0xFF)
        case 9: return UInt8(t2_now(now) >> 8)
        case 11: return acr
        case 13: return ifr | (irq ? 0x80 : 0)
        case 14: return ier | 0x80
        default: return 0xFF
        }
    }

    mutating func write(_ reg: UInt8, _ v: UInt8, _ now: UInt64) {
        switch reg {
        case 4, 6: t1_latch = (t1_latch & 0xFF00) | UInt16(v)
        case 5:
            t1_latch = (t1_latch & 0x00FF) | (UInt16(v) << 8)
            ifr &= ~0x40
            start_t1(now)
        case 7:
            t1_latch = (t1_latch & 0x00FF) | (UInt16(v) << 8)
            ifr &= ~0x40
        case 8: t2_latch_lo = v
        case 9:
            t2_value = (UInt16(v) << 8) | UInt16(t2_latch_lo)
            t2_cycle = now
            ifr &= ~0x20
        case 11: acr = v
        case 13: ifr &= ~v & 0x7F
        case 14:
            if v & 0x80 != 0 { ier |= v & 0x7F } else { ier &= ~v & 0x7F }
        default: break
        }
    }
}

public final class BbcHost {
    var sysvia = Via()
    var uservia = Via()
    public var cyc: UInt64 = 0

    var crtc = [UInt8](repeating: 0, count: 18)
    var crtc_reg: UInt8 = 0
    var ula_ctrl: UInt8 = 0x4B
    var palette = [UInt8](repeating: 0, count: 16)
    var video_log: [(UInt64, UInt8, UInt8)] = []
    var frame_start_cycle: UInt64 = 0
    var frame_start_ula: UInt8 = 0x4B
    var frame_start_palette = [UInt8](repeating: 0, count: 16)
    var next_vsync: UInt64 = CYCLES_PER_FRAME
    public var frames: UInt64 = 0

    /// Keys held, as INKEY numbers.
    public var keys_down = Set<UInt8>()
    /// Typed characters waiting for OSRDCH / OSBYTE 129.
    public var key_buffer: [UInt8] = []
    var vdu_queue: [UInt8] = []
    var vdu_need = 0
    var cx = 0
    var cy = 0
    var screen_mode: UInt8 = 7
    /// The analogue joystick channels (1 steering, 2 throttle/brake).
    public var adc = [UInt16](repeating: 0x8000, count: 5)
    public var fire_buttons: UInt8 = 0
    var font: [UInt8]
    public var sound_log: [SoundEvent] = []
    public var waiting_for_key = false
    public var quit_requested = false
    var on_frame: FrameCallback?
    /// The screen interrupt handler's last wait (0: its start), for costing.
    var handler_prev = 0

    init(_ font: [UInt8]) {
        self.font = font
        sysvia.acr = 0x60
        sysvia.ier = 0x42
        sysvia.t1_latch = 9998
        sysvia.start_t1(0)
        crtc[0 ..< 14] = MODE7_CRTC[...]
    }

    func set_ula_ctrl(_ v: UInt8) {
        ula_ctrl = v
        video_log.append((cyc, 0, v))
    }

    func sheila_read(_ g: GameState, _ reg: UInt8) -> UInt8 {
        if (0x40 ..< 0x60).contains(reg) { return sysvia.read(reg & 15, cyc) }
        if (0x60 ..< 0x80).contains(reg) { return uservia.read(reg & 15, cyc) }
        if reg == 0x01 { return crtc_reg < 18 ? crtc[Int(crtc_reg)] : 0 }
        return 0xFF
    }

    func sheila_write(_ g: GameState, _ reg: UInt8, _ v: UInt8) {
        if (0x40 ..< 0x60).contains(reg) {
            sysvia.write(reg & 15, v, cyc)
        } else if (0x60 ..< 0x80).contains(reg) {
            uservia.write(reg & 15, v, cyc)
        } else if reg == 0x00 {
            crtc_reg = v & 31
        } else if reg == 0x01 {
            if crtc_reg < 18 { crtc[Int(crtc_reg)] = v }
        } else if reg == 0x20 {
            set_ula_ctrl(v)
        } else if reg == 0x21 {
            palette[Int(v >> 4)] = (v & 15) ^ 7
            video_log.append((cyc, 1, v))
        }
    }

    func osbyte(_ g: GameState) {
        switch g.a {
        case 129:
            if g.y == 0xFF {
                let key = UInt8(truncatingIfNeeded: 256 - Int(g.x))
                let held = keys_down.contains(key)
                g.x = held ? 0xFF : 0
                g.y = held ? 0xFF : 0
            } else if !key_buffer.isEmpty {
                g.x = key_buffer.removeFirst()
                g.y = 0
                g.c = false
            } else {
                g.x = 0xFF
                g.y = 0xFF
                g.c = true
            }
        case 128:
            if g.x == 0 {
                g.x = fire_buttons
                g.y = 1
            } else if g.x <= 4 {
                let v = adc[Int(g.x)]
                g.x = UInt8(v & 0xFF)
                g.y = UInt8(v >> 8)
            }
        case 154:
            set_ula_ctrl(g.x)
        case 21:
            if g.x == 0 {
                key_buffer.removeAll()
            } else if (4 ... 7).contains(g.x) {
                sound_log.append(.Flush(g.x - 4))
            }
        case 2, 4, 126, 140, 190, 200:
            break
        default:
            fatalError("unimplemented OSBYTE \(g.a) X=\(g.x) Y=\(g.y)")
        }
    }

    func osword(_ g: GameState) {
        let block = (Int(g.y) << 8) | Int(g.x)
        switch g.a {
        case 7:
            let data = (0 ..< 4).map { i -> UInt16 in
                let addr = (block + i * 2) & 0xFFFF
                return UInt16(g.m[addr]) | (UInt16(g.m[(addr + 1) & 0xFFFF]) << 8)
            }
            sound_log.append(.Sound(data))
        case 8:
            sound_log.append(.Envelope((0 ..< 14).map { g.m[(block + $0) & 0xFFFF] }))
        case 10:
            let ch = g.m[block]
            if ch >= 32 {
                let idx = Int(ch - 32) * 8
                if idx + 8 <= font.count {
                    for i in 0 ..< 8 { g.m[(block + 1 + i) & 0xFFFF] = font[idx + i] }
                }
            }
        default:
            fatalError("unimplemented OSWORD \(g.a)")
        }
    }

    func oswrch(_ g: GameState) { vdu(g, g.a) }

    private func mode7(_ g: GameState) {
        screen_mode = 7
        set_ula_ctrl(0x4B)
        crtc[0 ..< 14] = MODE7_CRTC[...]
        for i in 0x7C00 ..< 0x8000 { g.scr[i] = 32 }
        cx = 0
        cy = 0
    }

    func vdu(_ g: GameState, _ c: UInt8) {
        if vdu_need > 0 {
            vdu_queue.append(c)
            vdu_need -= 1
            if vdu_need == 0 {
                let cmd = vdu_queue[0]
                let params = Array(vdu_queue[1...])
                vdu_queue.removeAll()
                vdu_command(g, cmd, params)
            }
            return
        }
        if c < 32 {
            let n = Int(VDU_PARAMS[Int(c)])
            if n > 0 {
                vdu_queue.append(c)
                vdu_need = n
            } else {
                vdu_command(g, c, [])
            }
        } else if c == 127 {
            vdu_left()
            vdu_poke(g, 32)
        } else {
            let mapped: UInt8
            switch c {
            case 35: mapped = 95
            case 95: mapped = 96
            case 96: mapped = 35
            default: mapped = c
            }
            vdu_poke(g, mapped)
            cx += 1
            if cx > 39 {
                cx = 0
                vdu_down(g)
            }
        }
    }

    private func vdu_poke(_ g: GameState, _ c: UInt8) { g.scr[0x7C00 + cy * 40 + cx] = c }

    private func vdu_left() {
        if cx > 0 {
            cx -= 1
        } else {
            cx = 39
            if cy > 0 { cy -= 1 }
        }
    }

    private func vdu_down(_ g: GameState) {
        cy += 1
        if cy > 24 {
            cy = 24
            g.scr[0x7C00 ..< 0x7C00 + 24 * 40] = g.scr[0x7C28 ..< 0x7C28 + 24 * 40]
            for i in (0x7C00 + 24 * 40) ..< (0x7C00 + 25 * 40) { g.scr[i] = 32 }
        }
    }

    private func vdu_command(_ g: GameState, _ c: UInt8, _ p: [UInt8]) {
        switch c {
        case 8: vdu_left()
        case 9:
            cx += 1
            if cx > 39 {
                cx = 0
                vdu_down(g)
            }
        case 10: vdu_down(g)
        case 11: if cy > 0 { cy -= 1 }
        case 12:
            for i in 0x7C00 ..< 0x7C00 + 1000 { g.scr[i] = 32 }
            cx = 0
            cy = 0
        case 13: cx = 0
        case 22:
            if p[0] & 127 != 7 { fatalError("unexpected MODE \(p[0])") }
            mode7(g)
        case 30:
            cx = 0
            cy = 0
        case 31:
            cx = Swift.min(Int(p[0]), 39)
            cy = Swift.min(Int(p[1]), 24)
        default: break
        }
    }

    fileprivate func mos_irq(_ g: GameState) {
        if sysvia.ifr & 0x02 != 0 { sysvia.ifr &= ~0x02 }
        if sysvia.ifr & 0x40 != 0 {
            sysvia.ifr &= ~0x40
            sound_log.append(.Tick)
        }
        let sv_mask = sysvia.ifr & sysvia.ier
        sysvia.ifr &= ~sv_mask
        let uv_mask = uservia.ifr & uservia.ier
        uservia.ifr &= ~uv_mask
        g.a = g.m[0xFC]
        cyc += 60
    }

    /// Advance time by up to `max_step` cycles, stopping at the next timer or
    /// vsync event; a snapshot when a frame ends.
    fileprivate func step_cycles(_ max_step: UInt64) -> FrameSnapshot? {
        var target = cyc + max_step
        if next_vsync < target { target = next_vsync }
        if let t = sysvia.t1_at, t < target { target = t }
        if let t = uservia.t1_at, t < target { target = t }
        cyc = Swift.max(target, cyc)

        if let t = sysvia.t1_at, t <= cyc { sysvia.expire_t1() }
        if let t = uservia.t1_at, t <= cyc { uservia.expire_t1() }

        if cyc >= next_vsync {
            sysvia.ifr |= 0x02
            let log = video_log
            video_log = []
            let snap = FrameSnapshot(
                frame_num: frames, start_cycle: frame_start_cycle, start_ula_ctrl: frame_start_ula,
                start_palette: frame_start_palette, end_ula_ctrl: ula_ctrl, crtc: crtc, video_log: log)
            frame_start_cycle = next_vsync
            frame_start_ula = ula_ctrl
            frame_start_palette = palette
            next_vsync += crtc[8] & 1 != 0 ? 40000 : CYCLES_PER_FRAME
            frames += 1
            return snap
        }
        return nil
    }

    fileprivate func frame_done(_ g: GameState, _ snap: FrameSnapshot?) {
        if let snap, let cb = on_frame {
            if !cb(g, self, snap) { quit_requested = true }
        }
    }
}

// The screen interrupt handler's stretches, costed by path as the Python game
// costs them (measured against the original): (previous wait, this wait), 0 for
// the handler's start, END for its return and JUMP for its jump to the MOS handler.
private let HANDLER_END = 1
private let HANDLER_JUMP = 2

private func handler_cost(_ prev: Int, _ next: Int) -> UInt64 {
    switch (prev, next) {
    case (0x4E7E, 0x4E86): return 10
    case (0x4E86, 0x4E86): return 13
    case (0x4E86, 0x4F01): return 16
    case (0x4E9D, 0x4EA3): return 8
    case (0x4EA3, 0x4EA3): return 9
    case (0x4EA3, 0x4F01): return 42
    case (0x4EC8, 0x4EC8): return 13
    case (0x4EC8, 0x4F01): return 20
    case (0x4EDB, 0x4EDB): return 13
    case (0x4EDB, 0x4F01): return 16
    case (0x4EEC, 0x4EEC): return 13
    case (0x4EEC, 0x4EFA): return 79
    case (0x4EFA, 0x4F01): return 8
    case (0x4F01, HANDLER_END): return 29
    case (0, 0x4E7E): return 28
    case (0, 0x4E9D): return 34
    case (0, 0x4EC8): return 40
    case (0, 0x4EDB): return 44
    case (0, 0x4EEC): return 46
    case (0, 0x4F01): return 49
    case (0, HANDLER_END): return 49
    case (0, HANDLER_JUMP): return 14
    default: return 16
    }
}

private func dispatch_irq(_ g: GameState) throws {
    let irq_vec = Int(g.m[S.IRQ1V]) | (Int(g.m[S.IRQ1V + 1]) << 8)
    g.m[0xFC] = g.a
    let saved = (g.a, g.x, g.y, g.c, g.z, g.n, g.v, g.d, g.i)
    g.i = true

    if let h = g.host {
        h.cyc += 19
        h.handler_prev = 0
    }

    if irq_vec == S.ScreenHandler {
        do {
            try ScreenHandler(g)
            handler_last_stretch(g, HANDLER_END)
        } catch let jt as JumpTarget where jt.addr == MOS_IRQ {
            handler_last_stretch(g, HANDLER_JUMP)
            g.host?.mos_irq(g)
        }
    } else {
        g.host?.mos_irq(g)
    }

    (g.a, g.x, g.y, g.c, g.z, g.n, g.v, g.d, g.i) = saved
}

/// The handler's last stretch (to its return, or its jump to the MOS), spent
/// with interrupts held off.
private func handler_last_stretch(_ g: GameState, _ to: Int) {
    guard let h = g.host else { return }
    let cost = handler_cost(h.handler_prev, to)
    if let snap = h.step_cycles(cost) {
        if let cb = h.on_frame, !cb(g, h, snap) { h.quit_requested = true }
    }
}

func host_advance(_ g: GameState, _ cyclesIn: UInt64) throws {
    var cycles = cyclesIn
    while cycles > 0 {
        guard let h = g.host else { return }
        let prev_cyc = h.cyc
        let snap = h.step_cycles(cycles)
        let used = h.cyc.saturating_sub(prev_cyc)
        cycles = cycles.saturating_sub(Swift.max(used, 1))
        let irq_pending = (h.sysvia.irq || h.uservia.irq) && !g.i
        h.frame_done(g, snap)
        if h.quit_requested { try g.jump(QUIT_TARGET, g.s) }
        if irq_pending { try dispatch_irq(g) }
    }
}

func host_wait(_ g: GameState, _ addr: Int) throws {
    // The long loops' waits spend the BBC's measured pass time, so the driving
    // physics, the starter and the timers run at the BBC's speed.
    switch addr {
    case S.main5: try host_advance(g, 172_678); return
    case S.main7: try host_advance(g, 74_039); return
    case S.fini1: try host_advance(g, 10_141); return
    default: break
    }
    let inside_handler = addr >= S.ScreenHandler && addr < S.ScreenHandler + 0x200
    guard let h = g.host else { return }
    let step: UInt64
    if inside_handler {
        step = handler_cost(h.handler_prev, addr)
        h.handler_prev = addr
    } else {
        step = 400
    }
    let snap = h.step_cycles(step)
    let irq_pending = (h.sysvia.irq || h.uservia.irq) && !g.i
    h.frame_done(g, snap)
    if h.quit_requested { try g.jump(QUIT_TARGET, g.s) }
    if irq_pending { try dispatch_irq(g) }
}

func host_osrdch(_ g: GameState) throws {
    while true {
        guard let h = g.host else {
            g.a = 0
            g.c = false
            return
        }
        if !h.key_buffer.isEmpty {
            let ch = h.key_buffer.removeFirst()
            h.waiting_for_key = false
            g.a = ch
            g.c = ch == 27
            return
        }
        h.waiting_for_key = true
        let snap = h.step_cycles(400)
        let irq_pending = (h.sysvia.irq || h.uservia.irq) && !g.i
        h.frame_done(g, snap)
        if h.quit_requested { try g.jump(QUIT_TARGET, g.s) }
        if irq_pending { try dispatch_irq(g) }
    }
}

/// Load Acornsoft REVS and `track` into a fresh machine.
func boot_machine(_ track: Track, _ data: GameData, _ on_frame: FrameCallback?) -> GameState {
    let g = GameState()
    g.track = track
    g.m[0x1200 ..< 0x1200 + data.revs2.count] = data.revs2
    g.m[0x70DB ..< 0x70DB + data.track_bin.count] = data.track_bin
    extras_apply(g.m)
    g.m[0xFFFC] = UInt8(MOS_RESET & 0xFF)
    g.m[0xFFFD] = UInt8(MOS_RESET >> 8)
    g.m[S.IRQ1V] = UInt8(MOS_IRQ & 0xFF)
    g.m[S.IRQ1V + 1] = UInt8(MOS_IRQ >> 8)
    let host = BbcHost(data.mos_font)
    host.on_frame = on_frame
    g.host = host
    return g
}

/// Boot and run the game until `on_frame` returns false.
public func run_revs(_ track: Track, _ data: GameData, _ on_frame: FrameCallback?) {
    let g = boot_machine(track, data, on_frame)
    do {
        try Entry(g)
    } catch let jt as JumpTarget {
        if jt.addr == QUIT_TARGET { return }
        if jt.addr == MOS_RESET { fatalError("machine reset requested (checksum failure?)") }
        fatalError("unexpected jump to \(String(jt.addr, radix: 16))")
    } catch {
        fatalError("\(error)")
    }
}
