// A headless scripted run that logs hashes of everything (memory, the picture
// buffer, every renderer, the sound), in the same format as the Rust
// version's trace (kept in the scratch build), so the two can be compared
// line by line.

import Foundation

func fnv(_ b: UnsafeBufferPointer<UInt8>) -> UInt64 {
    var h: UInt64 = 0xcbf29ce484222325
    for x in b { h = (h ^ UInt64(x)) &* 0x100000001b3 }
    return h
}

func fnv32(_ b: [UInt32]) -> UInt64 {
    var h: UInt64 = 0xcbf29ce484222325
    for x in b {
        for k in 0 ..< 4 { h = (h ^ UInt64((x >> UInt32(8 * k)) & 0xFF)) &* 0x100000001b3 }
    }
    return h
}

private func hex(_ v: UInt64, _ w: Int) -> String {
    let s = String(v, radix: 16)
    return s.count >= w ? s : String(repeating: "0", count: w - s.count) + s
}

extension SoundEvent {
    /// As Rust's Debug format prints it
    var debugText: String {
        switch self {
        case .Sound(let d): return "Sound([\(d.map { String($0) }.joined(separator: ", "))])"
        case .Envelope(let p): return "Envelope([\(p.map { String($0) }.joined(separator: ", "))])"
        case .Flush(let n): return "Flush(\(n))"
        case .Tick: return "Tick"
        }
    }
}

private enum Act {
    case SpaceUntil(String, UInt8), WaitMode7(Bool), QualDown(UInt8), BestLap, Wait(UInt32), Down(UInt8), Up(UInt8)
    case TypeKey(UInt8), Strip(String), Auto(AutoLevel?), HiRes(Bool), Map(Bool), Keys([UInt8], UInt32)
}

private func script(_ competition: Bool) -> [Act] {
    var v: [Act] = [.Wait(100)]
    func press(_ k: UInt8) { v.append(.Down(k)); v.append(.Wait(8)); v.append(.Up(k)); v.append(.Wait(8)) }
    func typ(_ s: String) { for c in s.utf8 { v.append(.TypeKey(c)); v.append(.Wait(6)) }; v.append(.Wait(30)) }
    if !competition {
        press(49); v.append(.Wait(50)); press(99); v.append(.Wait(60))
        typ("20\r"); typ("20\r")
        press(99); v.append(.Wait(200))
        v.append(.Keys([36], 40))
        v.append(.Keys([99, 66], 60))
        v.append(.Auto(.Pro)); v.append(.Wait(500))
        v.append(.HiRes(true)); v.append(.Map(true)); v.append(.Wait(300))
        v.append(.Strip("C")); v.append(.Wait(300)); v.append(.Strip("C")); v.append(.Wait(100))
        v.append(.Strip("P")); v.append(.Wait(60)); v.append(.Strip("P")); v.append(.Wait(200))
        v.append(.HiRes(false)); v.append(.Auto(.Novice)); v.append(.Wait(400))
        v.append(.Auto(.Competent)); v.append(.Wait(400))
        v.append(.Auto(nil)); v.append(.Keys([99, 103], 80)); v.append(.Keys([105, 104], 80)); v.append(.Wait(100))
    } else {
        func choose(_ k: UInt8) { press(k); v.append(.Wait(50)); press(99); v.append(.Wait(60)) }
        choose(50); choose(49); choose(49)
        typ("MARK\r"); typ("12\r"); typ("30\r")
        press(99); v.append(.Wait(200))
        v.append(.Auto(.Pro)); v.append(.HiRes(true)); v.append(.Wait(900))
        v.append(.QualDown(0)); v.append(.Wait(100)); v.append(.QualDown(1)); v.append(.WaitMode7(true)); v.append(.Wait(50))
        v.append(.Auto(nil)); v.append(.HiRes(false)); v.append(.BestLap)
        v.append(.SpaceUntil("START RACE", 0)); choose(50)
        v.append(.SpaceUntil("NUMBER OF LAPS", 0)); choose(49)
        v.append(.SpaceUntil("WING SETTINGS", 0))
        typ("20\r"); typ("20\r")
        press(99); v.append(.WaitMode7(false)); v.append(.Wait(100))
        v.append(.Auto(.Pro)); v.append(.Wait(1200)); v.append(.HiRes(true)); v.append(.Map(true)); v.append(.Wait(1500))
    }
    return v
}

public enum Trace {
    /// Runs the qualifying clock out (`k` 0, then 1), as the scripts' QualDown
    public static func endQualifying(_ g: GameState, _ k: UInt8) { g.m[S.clockMinutes] = g.m[S.qualifyingTime] &+ k }

    public static let runs: [(Track, Bool)] = [
        (.Silverstone, false), (.BrandsHatch, false), (.DoningtonPark, false),
        (.OultonPark, false), (.Snetterton, false), (.Nurburgring, false), (.Silverstone, true),
    ]

    public static func run(_ out_dir: String, _ frames_per_track: UInt64) {
        for (track, comp) in runs {
            let log = trace(track, comp, frames_per_track, try! GameData.load(track))
            let name = "\(out_dir)/\(track)\(comp ? "_comp" : "").txt"
            try! log.write(toFile: name, atomically: true, encoding: .utf8)
            print("wrote \(name)")
        }
    }

    /// One scripted run's log (a practice session, or a competition when `comp`)
    /// What the window would show this frame: hires, map, the self-driver's level
    public typealias Shot = (_ frame: UInt64, _ g: GameState, _ snap: FrameSnapshot, _ hires: Bool, _ map: Bool, _ level: AutoLevel?) -> Void

    public static func trace(_ track: Track, _ comp: Bool, _ frames_per_track: UInt64, _ data: GameData, shot: Shot? = nil) -> String {
        Extras.set_all(true)
        do {
            var log = ""
            var acts = script(comp)
            var wait: UInt32 = 0
            var keys: [UInt8] = []
            var hold: ([UInt8], UInt32) = ([], 0)
            var inject: ([UInt8], UInt8)? = nil
            var driver: AutoDriver? = nil
            var (hires, map) = (false, false)
            let sound = BbcSoundState()
            let hr = HiResRenderer(first_art: true)
            let tm = TrackMap()
            let font = data.mos_font
            let tfont = data.teletext_font
            var bmp = [UInt32](repeating: 0, count: BBC_W * BBC_H)
            var tt = [UInt32](repeating: 0, count: TT_W * TT_H)
            var win = [UInt32](repeating: 0, count: WIN_W * WIN_H)
            let limit = comp ? frames_per_track * 2 : frames_per_track
            let cb: FrameCallback = { g, h, snap in
                let f = snap.frame_num
                let on_track = snap.end_ula_ctrl & 0x02 == 0
                let ev = h.sound_log
                h.sound_log.removeAll()
                log += "\(f) m\(hex(fnv(g.m.bytes), 16)) s\(hex(fnv(g.scr.bytes), 16)) a\(hex(UInt64(g.a), 2))x\(hex(UInt64(g.x), 2))y\(hex(UInt64(g.y), 2)) "
                log += "\(g.c ? 1 : 0)\(g.z ? 1 : 0)\(g.n ? 1 : 0)\(g.v ? 1 : 0) c\(h.cyc) u\(hex(UInt64(snap.end_ula_ctrl), 2)) n\(ev.count)"
                for e in ev { log += " " + e.debugText }
                for e in ev { sound.handle_event(e) }
                let running = g.m[S.engineStatus] & 0x80 != 0
                let paused = g.m[S.configPause] & 0x80 != 0
                let ha = hires && on_track
                sound.mute_mask = ha ? 0b0111 : 0
                sound.engine.active = ha && !paused
                sound.engine.starter_on = !running && h.keys_down.contains(36) && !paused
                sound.engine.target_rpm = running ? Double(g.m[S.revCount]) * 1000.0 / 16.89 : 0.0
                sound.engine.target_throttle = running && g.m[S.throttleBrakeState] == 1 ? Double(g.m[S.throttleBrake]) / 255.0 : 0.0
                var sb = [UInt32](repeating: 0, count: 960)
                for i in 0 ..< 960 { sb[i] = sound.next_sample(48000.0).bitPattern }
                log += " au\(hex(fnv32(sb), 16))"
                if f % 4 == 0 {
                    render_to_window(g, snap, tfont, &bmp, &tt, &win)
                    log += " bbc\(hex(fnv32(win), 16))"
                    if on_track {
                        hr.render(g, font, &win)
                        log += " hi\(hex(fnv32(win), 16))"
                        tm.draw(&win, g.m)
                        log += " map\(hex(fnv32(win), 16))"
                    }
                    KeyStrip.render_strip(&win, font, g.m, Int((f / 4) % 12), nil, map, driver?.level, hires, false, false)
                    log += " strip\(hex(fnv32(win), 16))"
                }
                log += "\n"
                shot?(f, g, snap, hires, map, driver?.level)
                if f >= limit { return false }
                // The script
                while true {
                    if wait > 0 { wait -= 1; break }
                    if acts.isEmpty { break }
                    let a = acts.removeFirst()
                    switch a {
                    case .Wait(let n): wait = n
                    case .QualDown(let k): g.m[S.clockMinutes] = g.m[S.qualifyingTime] &+ k
                    case .BestLap:
                        let p = Int(g.m[S.currentPlayer])
                        g.m[S.bestLapMinutes + p] = 0; g.m[S.bestLapSeconds + p] = 0x30; g.m[S.bestLapTenths + p] = 0
                    case .WaitMode7(let want):
                        if (snap.end_ula_ctrl & 2 != 0) != want { acts.insert(.WaitMode7(want), at: 0); wait = 1 }
                    case .SpaceUntil(let t, let n):
                        var txt = ""
                        for i in 0 ..< 1000 {
                            let b = g.scr[0x7C00 + i] & 0x7F
                            txt.append((32 ..< 127).contains(b) ? Character(Unicode.Scalar(b)) : " ")
                        }
                        if !txt.contains(t) && n < 12 {
                            acts.insert(contentsOf: [.Down(99), .Wait(8), .Up(99), .Wait(8), .Wait(100), .SpaceUntil(t, n + 1)], at: 0)
                        }
                    case .Down(let k): keys.append(k)
                    case .Up(let k): keys.removeAll { $0 == k }
                    case .TypeKey(let c):
                        if h.waiting_for_key { h.key_buffer.append(c) } else { acts.insert(.TypeKey(c), at: 0); wait = 1 }
                    case .Strip(let cap):
                        let b = KeyStrip.buttons(g.m, false, nil, false, false, false)
                        if let i = b.firstIndex(where: { $0.key_cap == cap }) { inject = (b[i].inkeys, 5) }
                    case .Auto(let lv): driver = lv.map { AutoDriver($0) }
                    case .HiRes(let on): hires = on
                    case .Map(let on): map = on
                    case .Keys(let k, let n): hold = (k, n)
                    }
                }
                h.keys_down.removeAll()
                for k in keys { h.keys_down.insert(k) }
                if hold.1 > 0 { for k in hold.0 { h.keys_down.insert(k) }; hold.1 -= 1 }
                if let (iks, rem) = inject {
                    for ik in iks { h.keys_down.insert(ik) }
                    inject = rem - 1 == 0 ? nil : (iks, rem - 1)
                }
                if let d = driver { for ik in d.update(g, h, on_track) { h.keys_down.insert(ik) } }
                return true
            }
            run_revs(track, data, cb)
            return log
        }
    }
}
