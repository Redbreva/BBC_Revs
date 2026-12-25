// The track map overlay: a plan view of the circuit with the player's car and
// (in qualifying and races) the other 19 drivers, drawn over the finished
// picture (RUST/src/track_map.rs).

import Foundation

private let PLAYER = 23
private let PIC_H = GAME_H

/// The core's resource bundle: inside the app (Contents/Resources), else
/// SwiftPM's own (the build folder, for the tests and command-line runs).
/// Looked for in the app first, so the app never quietly reads the build folder.
let resourceBundle: Bundle = {
    if let r = Bundle.main.resourceURL?.appendingPathComponent("Revs_RevsCore.bundle"), let b = Bundle(url: r) { return b }
    return Bundle.module
}()

func resourceData(_ name: String, _ ext: String) -> Data {
    guard let url = resourceBundle.url(forResource: name, withExtension: ext, subdirectory: "Resources"),
          let d = try? Data(contentsOf: url) else { fatalError("missing resource \(name).\(ext)") }
    return d
}

private func track_name_by_length(_ len: UInt16) -> String? {
    switch len {
    case 914: return "BrandsHatch"
    case 719: return "DoningtonPark"
    case 982: return "Nurburgring"
    case 819: return "OultonPark"
    case 1024: return "Silverstone"
    case 686: return "Snetterton"
    default: return nil
    }
}

let circuits: [String: [(Double, Double)]] = {
    let obj = try! JSONSerialization.jsonObject(with: resourceData("track_circuits", "json")) as! [String: [[NSNumber]]]
    var out: [String: [(Double, Double)]] = [:]
    for (k, v) in obj { out[k] = v.map { (Double($0[0].int64Value), Double($0[1].int64Value)) } }
    return out
}()

@inline(__always) private func s16(_ lo: UInt8, _ hi: UInt8) -> Int32 {
    Int32(Int16(bitPattern: UInt16(lo) | (UInt16(hi) << 8)))
}

private func circuit_fallback(_ m: Mem) -> [(Double, Double)] {
    let count = Int(m[S.trackSectionCount] >> 3)
    var out: [(Double, Double)] = []
    for s in 0 ..< count {
        let off = 8 * s
        let xi = Double(s16(m[S.xTrackSectionILo + off], m[S.xTrackSectionIHi + off]))
        let zi = Double(s16(m[S.zTrackSectionILo + off], m[S.zTrackSectionIHi + off]))
        let xo = Double(s16(m[S.xTrackSectionOLo + off], m[S.xTrackSectionOHi + off]))
        let zo = Double(s16(m[S.zTrackSectionOLo + off], m[S.zTrackSectionOHi + off]))
        out.append(((xi + xo) * 0.5, (zi + zo) * 0.5))
    }
    return out
}

@inline(__always) private func unwrap_near(_ v: Double, _ ref_v: Double) -> Double {
    v + ((ref_v - v) / 65536.0).rounded() * 65536.0
}

public final class TrackMap {
    var track_len: UInt16 = 0
    var points: [(Double, Double)] = []
    var is_segment_map = false
    var box_rect = (0, 0, 0, 0)
    var screen_pts: [(Int, Int)] = []
    var params: (Double, Double, Double, Double, Double) = (0, 0, 0, 0, 1)
    var start_tick: ((Int, Int), (Int, Int))? = nil

    /// The start line in its true place. Off, the tick is drawn where the Rust version drew it, which the
    /// trace's pinned pictures have: at trackStartLine, but that is the distance from the start line to section 0.
    let true_start: Bool

    public init(true_start: Bool = false) { self.true_start = true_start }

    private func load_and_layout(_ m: Mem) {
        let len = UInt16(m[S.trackLength]) | (UInt16(m[S.trackLength + 1]) << 8)
        if !points.isEmpty && len == track_len { return }
        track_len = len
        if let name = track_name_by_length(len), let raw = circuits[name], raw.count == Int(len) {
            points = raw
            is_segment_map = true
        } else {
            points = circuit_fallback(m)
            is_segment_map = false
        }
        if points.count < 3 { points.removeAll(); return }

        var (min_x, max_x) = (Double.infinity, -Double.infinity)
        var (min_z, max_z) = (Double.infinity, -Double.infinity)
        for (x, z) in points {
            min_x = min_x.min(x); max_x = max_x.max(x)
            min_z = min_z.min(z); max_z = max_z.max(z)
        }
        let dx = (max_x - min_x).max(1.0)
        let dz = (max_z - min_z).max(1.0)
        let aspect = dx / dz

        let pw = WIN_W, ph = PIC_H
        let margin = Swift.max(pw / 48, 8)
        let top = ph * 26 / 208
        let pad = Swift.max(pw / 64, 10)
        let max_w = Swift.max(ri(Double(pw) * 0.27) - 2 * pad, 60)
        let max_h = Swift.max(ri(Double(ph) * 0.42) - 2 * pad, 60)
        let tw: Int, th: Int
        if aspect >= Double(max_w) / Double(max_h) {
            tw = max_w
            th = Int(as_i32((Double(tw) / aspect).rounded().max(24.0)))
        } else {
            th = max_h
            tw = Int(as_i32((Double(th) * aspect).rounded().max(24.0)))
        }
        let bw = tw + 2 * pad, bh = th + 2 * pad
        let bx = pw - bw - margin, by = top
        box_rect = (bx, by, bw, bh)

        let k = (Double(tw) / dx).min(Double(th) / dz)
        let cx = (max_x + min_x) * 0.5, cz = (max_z + min_z) * 0.5
        let bcx = Double(bx) + Double(bw) * 0.5, bcy = Double(by) + Double(bh) * 0.5
        params = (bcx, bcy, cx, cz, k)
        screen_pts = points.map { (ri(bcx + ($0.0 - cx) * k), ri(bcy - ($0.1 - cz) * k)) }

        start_tick = nil
        if is_segment_map && !screen_pts.isEmpty {
            // A car on the line has objectSegment 0, and the table is 32 further on (see show_ai below)
            let start_seg = (true_start ? 32 : Int(m[S.trackStartLine]) | (Int(m[S.trackStartLine + 1]) << 8)) % screen_pts.count
            let p0 = screen_pts[start_seg]
            // The track's direction there: neighbouring points can share a pixel, so look a little to each side
            let n = screen_pts.count, away = Swift.max(n / 60, 1)
            let p1 = screen_pts[(start_seg + (true_start ? away : 1)) % n]
            let pb = true_start ? screen_pts[(start_seg + n - away) % n] : p0
            let vx = Double(p1.0 - pb.0), vy = Double(p1.1 - pb.1)
            let vlen = (vx * vx + vy * vy).squareRoot().max(1.0)
            let nx = -vy / vlen, ny = vx / vlen
            let tick = Double(Swift.max(Swift.min(bw, bh) / 22, 4))
            start_tick = ((ri(Double(p0.0) - nx * tick), ri(Double(p0.1) - ny * tick)),
                          (ri(Double(p0.0) + nx * tick), ri(Double(p0.1) + ny * tick)))
        }
    }

    private func to_screen(_ px: Double, _ pz: Double) -> (Int, Int) {
        let (bcx, bcy, cx, cz, k) = params
        return (ri(bcx + (px - cx) * k), ri(bcy - (pz - cz) * k))
    }

    /// `others`: with the other cars, if there are any on the track
    public func draw(_ buf: inout [UInt32], _ m: Mem, others: Bool = true) {
        load_and_layout(m)
        if points.isEmpty { return }
        let (bx, by, bw, bh) = box_rect

        // Translucent card background and a 1px border
        for y in Swift.max(by, 0) ..< Swift.min(by + bh, PIC_H) {
            let row = y * WIN_W
            for x in Swift.max(bx, 0) ..< Swift.min(bx + bw, WIN_W) {
                let border = x == bx || x == bx + bw - 1 || y == by || y == by + bh - 1
                let dst = buf[row + x]
                buf[row + x] = border ? tm_blend(dst, 255, 255, 255, 50) : tm_blend(dst, 12, 16, 22, 150)
            }
        }

        let width = Swift.max(Swift.min(bw, bh) / 45, 2)
        let n = screen_pts.count
        for i in 0 ..< n {
            let a = screen_pts[i], b = screen_pts[(i + 1) % n]
            thick_line(&buf, a.0, a.1, b.0, b.1, width + 2, 0x0012_1418)
        }
        for i in 0 ..< n {
            let a = screen_pts[i], b = screen_pts[(i + 1) % n]
            thick_line(&buf, a.0, a.1, b.0, b.1, width, 0x00E1_E4E8)
        }
        if let (t0, t1) = start_tick {
            thick_line(&buf, t0.0, t0.1, t1.0, t1.1, Swift.max(width, 2), 0x00F5_D246)
        }

        let show_ai = others && is_segment_map && (m[S.raceStarted] & 0x80 != 0 || m[S.qualifyingTime] & 0x80 == 0)
        let r_ai = Swift.max(Swift.min(bw, bh) / 36, 2)
        if show_ai {
            let cur_player = Int(m[S.currentPlayer])
            for i in 0 ..< 20 {
                if i == cur_player || m[S.carStatus + i] & 0x80 != 0 { continue }
                // The circuit table is keyed by the player's objectSegment, the front of
                // the segment buffer, 32 segments ahead of the car; another car's
                // objectSegment is its own position, so it is 32 further on
                let seg = ((Int(m[S.objectSegmentLo + i]) | (Int(m[S.objectSegmentHi + i]) << 8)) + 32) % n
                let (ax, ay) = screen_pts[seg]
                tm_circle(&buf, ax, ay, r_ai + 1, 0x0012_1418)
                tm_circle(&buf, ax, ay, r_ai, 0x005A_C8FA)
            }
        }

        var px = Double(s16(m[S.xPlayerCoordHi], m[S.xPlayerCoordTop]))
        var pz = Double(s16(m[S.zPlayerCoordHi], m[S.zPlayerCoordTop]))
        if is_segment_map {
            let p_seg = (Int(m[S.objectSegmentLo + PLAYER]) | (Int(m[S.objectSegmentHi + PLAYER]) << 8)) % points.count
            let (rx, rz) = points[p_seg]
            px = unwrap_near(px, rx)
            pz = unwrap_near(pz, rz)
        }
        let (sx, sy) = to_screen(px, pz)
        let r = Swift.max(Swift.min(bw, bh) / 26, 3)
        tm_circle(&buf, sx, sy, r + 2, 0x0012_1418)
        tm_circle(&buf, sx, sy, r + 1, 0x00FF_FFFF)
        tm_circle(&buf, sx, sy, r, 0x00EB_2D2D)
    }
}

@inline(__always) private func tm_blend(_ dst: UInt32, _ sr: UInt32, _ sg: UInt32, _ sb: UInt32, _ alpha: UInt32) -> UInt32 {
    let inv = 255 - alpha
    let dr = (dst >> 16) & 0xFF, dg = (dst >> 8) & 0xFF, db = dst & 0xFF
    let r = (sr * alpha + dr * inv) / 255
    let g = (sg * alpha + dg * inv) / 255
    let b = (sb * alpha + db * inv) / 255
    return (r << 16) | (g << 8) | b
}

private func tm_circle(_ buf: inout [UInt32], _ cx: Int, _ cy: Int, _ r: Int, _ col: UInt32) {
    if r < 0 { return }
    let r2 = r * r
    for dy in -r ... r {
        let y = cy + dy
        if y < 0 || y >= PIC_H { continue }
        let row = y * WIN_W
        for dx in -r ... r where dx * dx + dy * dy <= r2 {
            let x = cx + dx
            if x >= 0 && x < WIN_W { buf[row + x] = col }
        }
    }
}

private func thick_line(_ buf: inout [UInt32], _ x0: Int, _ y0: Int, _ x1: Int, _ y1: Int, _ width: Int, _ col: UInt32) {
    let dx = Double(x1 - x0), dy = Double(y1 - y0)
    let steps = Int(as_i32(Swift.max(abs(dx), abs(dy)).rounded(.up).max(1.0)))
    let r = Swift.max(width / 2, 0)
    for s in 0 ... steps {
        let t = Double(s) / Double(steps)
        let x = ri(Double(x0) + dx * t), y = ri(Double(y0) + dy * t)
        if r == 0 {
            if x >= 0 && x < WIN_W && y >= 0 && y < PIC_H { buf[y * WIN_W + x] = col }
        } else {
            tm_circle(&buf, x, y, r, col)
        }
    }
}
