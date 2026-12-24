// Running into the fence, in Hi-Res. The BBC shows a wire-mesh fence across the view for two seconds, still. Here it is
// a catch fence of that time (chain-link on wooden posts) that the car runs into and drags with it, in front of what
// the game last saw. Only a picture: when it happens, and for how long, are the game's own (its interrupt counter).

import Foundation

final class CrashArt {
    private typealias Px = UnsafeMutableBufferPointer<UInt32>
    /// The game's count when it has hit the fence, and how many of them there are to a second
    private static let FROM = 156, RATE = 50.0, LASTS = 2.0
    private static let FOCAL = 65536 / (2 * Double.pi) / 32   // BBC pixels to a radian
    // Metres
    private static let EYE = 0.80, HIGH = 1.35, NOSE = 1.90, WIDE = 3.3, MESH = 0.075

    struct Noise {
        var s: UInt64
        init(_ seed: Int) { s = UInt64(truncatingIfNeeded: seed) &* 0x9E3779B97F4A7C15 | 1 }
        mutating func next() -> Double {
            s ^= s << 13; s ^= s >> 7; s ^= s << 17
            return Double(s >> 11) / Double(1 << 53)
        }
        mutating func within(_ a: Double, _ b: Double) -> Double { a + (b - a) * next() }
    }

    /// Seconds since the car hit the fence
    static func time(_ m: Mem) -> Double { Swift.min(Double(Swift.max(Int(m[S.irqCounter]) - FROM, 0)) / RATE, LASTS) }

    /// How hard it was, 0.35 to 1
    static func force(_ m: Mem) -> Double { Swift.min(0.35 + Double(m[S.playerSpeedHi]) / 45, 1) }

    private var small = [Float](repeating: 0, count: 0)
    private var copy = [UInt32]()

    private struct Fence {
        let push: Double, hard: Double, slant: Double, t: Double
        /// Where a point of the net is now, from the eye: right, up, ahead
        func at(_ x: Double, _ y: Double) -> (Double, Double, Double) {
            // The nose and the cockpit hold the middle; the rest is dragged back past the driver
            let dx = Swift.max(abs(x) - 0.30, 0), dy = Swift.max(y - 0.85, 0)
            let r = (dx * dx + dy * dy * 1.3).squareRoot()
            let k = 1 - exp(-r * r / 0.42)
            let pull = push / 1.4 * exp(-r * 0.9)
            // Pulled tight, it creases towards the nose, and shivers as it settles
            let a = atan2(y - 0.7, x)
            let crease = 0.055 * push * sin(a * 13 + 0.6) * exp(-r * 0.9) * Swift.min(r * 3, 1)
            let shiver = 0.05 * hard * exp(-t * 3.2) * sin(t * 46 + x * 4 + y * 3)
            let z = CrashArt.NOSE + slant * x * (1 - 0.5 * pull) - push * k + crease + shiver
            return (x * (1 - 0.24 * pull), y * (1 - 0.24 * pull) - 0.04 * push - CrashArt.EYE, z)
        }
    }

    /// The fence and the dust, over what is outside the car. Below `UNSEEN` there is only cockpit
    private static let UNSEEN = 470, STRIPS = 6
    func draw(_ buf: inout [UInt32], _ m: Mem, _ seed: Int, _ horizon: Double, _ ux: Double, _ uy: Double, _ clip: Clip) {
        let t = CrashArt.time(m), hard = CrashArt.force(m), f = CrashArt.FOCAL * ux
        var n = Noise(seed &+ 77)
        for _ in 0 ..< 4 { _ = n.next() }
        let side = n.next() < 0.5 ? -1.0 : 1.0
        let stop = 1 - exp(-t / 0.17), spring = exp(-t * 3.5) * sin(t * 15) * 0.16
        let fence = Fence(push: 1.5 * hard * (stop - spring), hard: hard, slant: 0.16 * side, t: t)
        let mid = Double(WIN_W) / 2
        func see(_ p: (Double, Double, Double)) -> (Double, Double)? { p.2 < 0.25 ? nil : (mid + p.0 / p.2 * f, horizon - p.1 / p.2 * f) }

        let step = CrashArt.MESH / 2, nx = Int((CrashArt.WIDE * 2 / step).rounded()), ny = Int((CrashArt.HIGH / step).rounded())
        var net = [(Double, Double, Double)?](repeating: nil, count: (nx + 1) * (ny + 1))
        for j in 0 ... ny { for i in 0 ... nx where (i + j) & 1 == 0 {
            let p = fence.at(Double(i) * step - CrashArt.WIDE, Double(j) * step)
            if let q = see(p) { net[j * (nx + 1) + i] = (q.0, q.1, p.2) }
        } }
        let pts = net
        billow(t, hard, seed, horizon, clip)

        let whole = (clip.0, clip.1, clip.2, Swift.min(clip.3, CrashArt.UNSEEN))
        buf.withUnsafeMutableBufferPointer { px in
        nonisolated(unsafe) let buf = px
        DispatchQueue.concurrentPerform(iterations: CrashArt.STRIPS) { [self] strip in
        let clip: Clip = (whole.0, whole.1 + (whole.3 - whole.1) * strip / CrashArt.STRIPS, whole.2, whole.1 + (whole.3 - whole.1) * (strip + 1) / CrashArt.STRIPS)
        // The next row, still standing, a few metres on
        let far = 5.2 - 1.0 * hard * stop
        for k in -4 ... 4 {
            let x = Double(k) * 2.2 + 0.7 * side
            post(buf, (mid + x / far * f, horizon + CrashArt.EYE / far * f), (mid + x / far * f, horizon - 0.72 / far * f), 0.045 / far * f, 0.35, clip)
        }
        let gap = 0.15 / far * f, top = horizon - 0.62 / far * f, foot = horizon + CrashArt.EYE / far * f
        var c = -(foot - top)
        while c < Double(WIN_W) {
            wire(buf, c, foot, c + foot - top, top, 0.9, (150, 156, 158), 0.5, clip)
            wire(buf, c, top, c + foot - top, foot, 0.9, (122, 128, 130), 0.5, clip)
            c += gap
        }
        wire(buf, 0, top, Double(WIN_W), top, 1.6, (120, 124, 126), 0.8, clip)

        // The row that was hit: its posts, then the net in front of them
        for x in [0.78 * side, -1.42 * side, 2.98 * side] {
            let snapped = x == 0.78 * side, over = stop * hard
            let foot = fence.at(x, 0.0), head = fence.at(x, CrashArt.HIGH)
            var a = (foot.0, -CrashArt.EYE, foot.2 + 0.05), b = (head.0, head.1 + 0.06, head.2 + 0.05)
            if snapped {   // broken off at the ground, and held up by the net
                a.0 += x * 0.30 * over; a.1 += 0.22 * over; a.2 += 0.10 * over
                b.0 -= x * 0.95 * over; b.1 -= 0.24 * over; b.2 += 0.30 * over
            } else { b.0 -= x * 0.14 * over }
            if let p = see(a), let q = see(b) { post(buf, p, q, 0.045 / ((a.2 + b.2) / 2) * f, 1, clip) }
        }
        let W = Double(WIN_W), T = Double(clip.1), H = Double(clip.3)
        for up in [true, false] {
            for j in 0 ..< ny { for i in 0 ... nx where (i + j) & 1 == 0 {
                let i2 = up ? i + 1 : i - 1
                guard i2 >= 0, i2 <= nx, let p = pts[j * (nx + 1) + i], let q = pts[(j + 1) * (nx + 1) + i2] else { continue }
                if p.0 < -20 && q.0 < -20 || p.0 > W + 20 && q.0 > W + 20 || p.1 < T - 20 && q.1 < T - 20 || p.1 > H + 8 && q.1 > H + 8 { continue }
                let w = Swift.min(Swift.max(0.0036 / p.2 * f, 1.1), 7)
                // Galvanised wire: the light is up on the left, and each wire goes over one and under the next
                let over = (j & 1 == 0) == up
                // and brighter where the net turns to the light
                let v = Swift.min(Swift.max((up ? 160.0 : 192.0) + (over ? 20 : -20) + (q.2 - p.2) * (up ? 2600 : -1500), 84), 246)
                wire(buf, p.0 + w * 0.45, p.1 + w * 0.5, q.0 + w * 0.45, q.1 + w * 0.5, w, (38, 42, 44), 0.55, clip)
                wire(buf, p.0, p.1, q.0, q.1, w, (v * 0.97, v, v), 1, clip)
            } }
        }
        // The cable along the top
        var last: (Double, Double)? = nil, i = -CrashArt.WIDE
        while i <= CrashArt.WIDE {
            let p = fence.at(i, CrashArt.HIGH), q = see(p)
            if let a = last, let b = q {
                let w = Swift.min(0.009 / p.2 * f, 14)
                wire(buf, a.0, a.1 + w * 0.3, b.0, b.1 + w * 0.3, w, (44, 47, 50), 1, clip)
                wire(buf, a.0, a.1 - w * 0.12, b.0, b.1 - w * 0.12, w * 0.45, (188, 192, 194), 1, clip)
            }
            last = q; i += 0.05
        }
        dirt(buf, t, hard, seed, horizon, clip)
        } }
    }

    /// The dust, at a quarter of the size
    private func billow(_ t: Double, _ hard: Double, _ seed: Int, _ horizon: Double, _ clip: Clip) {
        let w = WIN_W / 4 + 2, h = clip.3 / 4 + 2
        small = [Float](repeating: 0, count: w * h * 2)   // how thick, and how light
        var n = Noise(seed &+ 991)
        for _ in 0 ..< Int(26 + 34 * hard) {
            let born = n.within(0, 0.28), x0 = n.within(-0.05, 1.05), vx = n.within(-0.10, 0.10), rise = n.within(0.12, 0.50) * hard
            let big = n.within(26, 58), thick = n.within(0.16, 0.42) * (0.55 + 0.45 * hard), pale = n.next()
            let a = t - born
            if a <= 0 { continue }
            let grown = 1 - exp(-a * 3.2)
            let x = (x0 + vx * grown * 2) * Double(w), y = horizon / 4 + 34 - rise * grown * Double(h) * 0.85
            let r = big * (0.35 + grown), d = Float(thick * Swift.min(a * 9, 1) * exp(-a * 1.15))
            let x1 = Swift.max(Int(x - r), 0), x2 = Swift.min(Int(x + r), w - 1), y1 = Swift.max(Int(y - r), 0), y2 = Swift.min(Int(y + r), h - 1)
            if x1 > x2 || y1 > y2 { continue }
            for yy in y1 ... y2 { for xx in x1 ... x2 {
                let ex = (Double(xx) - x) / r, ey = (Double(yy) - y) / r, q = 1 - ex * ex - ey * ey
                if q <= 0 { continue }
                let k = d * Float(q * q), i = (yy * w + xx) * 2
                small[i] += k * (1 - small[i])
                small[i + 1] += k * Float(0.35 + 0.65 * pale - ey * 0.35)
            } }
        }
    }

    /// Earth, turf and dust thrown up by the wheels
    private func dirt(_ buf: Px, _ t: Double, _ hard: Double, _ seed: Int, _ horizon: Double, _ clip: Clip) {
        let w = WIN_W / 4 + 2, out = buf
        var n = Noise(seed &+ 4242)
        small.withUnsafeBufferPointer { s in
            for y in clip.1 ..< clip.3 {
                let j = y >> 2, fy = Float(y & 3) / 4
                for x in 0 ..< WIN_W {
                    let k = (j * w + (x >> 2)) * 2, fx = Float(x & 3) / 4
                    let a = (s[k] * (1 - fx) + s[k + 2] * fx) * (1 - fy) + (s[k + w * 2] * (1 - fx) + s[k + w * 2 + 2] * fx) * fy
                    if a < 0.004 { continue }
                    let l = Swift.min(((s[k + 1] * (1 - fx) + s[k + 3] * fx) * (1 - fy) + (s[k + w * 2 + 1] * (1 - fx) + s[k + w * 2 + 3] * fx) * fy) / a, 1.3)
                    let o = y * WIN_W + x, d = out[o], q = 1 - a
                    let r = Float(d >> 16 & 255) * q + (112 + 82 * l) * a, g = Float(d >> 8 & 255) * q + (92 + 78 * l) * a, b = Float(d & 255) * q + (64 + 72 * l) * a
                    out[o] = UInt32(Swift.min(r, 255)) << 16 | UInt32(Swift.min(g, 255)) << 8 | UInt32(Swift.min(b, 255))
                }
            }
        }
        // Clods and grass
        for _ in 0 ..< Int(40 + 90 * hard) {
            let born = n.within(0, 0.14), x0 = n.within(0.05, 0.95), vx = n.within(-0.35, 0.35), vy = n.within(0.5, 1.75) * (0.5 + 0.5 * hard)
            let size = n.within(1.5, 7.5), turf = n.next() < 0.45, spin = n.within(-14, 14), a0 = n.within(0, 6), dark = n.within(0.6, 1.1)
            let a = t - born
            if a <= 0 { continue }
            let x = (x0 + vx * a) * Double(WIN_W), y = horizon + 70 - (vy * a - 1.25 * a * a) * 585
            if y > horizon + 90 { continue }
            let ang = a0 + spin * a, l = turf ? size * 2.4 : size, c = Foundation.cos(ang) * l, s = Foundation.sin(ang) * l
            let col = turf ? (70.0 * dark, 112.0 * dark, 44.0 * dark) : (92.0 * dark, 68.0 * dark, 44.0 * dark)
            wire(buf, x - c / 2, y - s / 2, x + c / 2, y + s / 2, turf ? Swift.max(size * 0.32, 1.2) : size, col, 1, clip)
        }
    }

    /// A round wooden post
    private func post(_ buf: Px, _ p: (Double, Double), _ q: (Double, Double), _ r: Double, _ near: Double, _ clip: Clip) {
        let dx = q.0 - p.0, dy = q.1 - p.1, l = (dx * dx + dy * dy).squareRoot()
        if l < 1 { return }
        let nx = -dy / l, ny = dx / l, tx = dx / l, ty = dy / l
        let x0 = Swift.max(Int(Swift.min(p.0, q.0) - r) - 1, clip.0), x1 = Swift.min(Int(Swift.max(p.0, q.0) + r) + 2, clip.2)
        let y0 = Swift.max(Int(Swift.min(p.1, q.1) - r) - 1, clip.1), y1 = Swift.min(Int(Swift.max(p.1, q.1) + r) + 2, clip.3)
        if x0 >= x1 || y0 >= y1 { return }
        for y in y0 ..< y1 { for x in x0 ..< x1 {
            let ex = Double(x) + 0.5 - p.0, ey = Double(y) + 0.5 - p.1
            let across = ex * nx + ey * ny, along = ex * tx + ey * ty
            let cover = Swift.min(Swift.max(r + 0.5 - abs(across), 0), 1) * Swift.min(Swift.max(along + 0.5, 0), 1) * Swift.min(Swift.max(l - along + 0.5, 0), 1)
            if cover <= 0 { continue }
            let u = Swift.min(Swift.max(across / r, -1), 1), lit = 0.42 + 0.62 * Swift.max(0, (1 - u * u).squareRoot() * 0.72 + (nx < 0 ? u : -u) * 0.55)
            let grain = near < 1 ? 1 : 0.93 + 0.07 * sin(u * 17 + sin(along * 0.021) * 2.2) + 0.04 * sin(u * 41 + along * 0.05)
            let k = lit * grain, i = y * WIN_W + x, d = buf[i], q = 1 - cover
            let R = Double(d >> 16 & 255) * q + Swift.min(158 * k, 255) * cover, G = Double(d >> 8 & 255) * q + Swift.min(128 * k, 255) * cover, B = Double(d & 255) * q + Swift.min(92 * k, 255) * cover
            buf[i] = UInt32(R) << 16 | UInt32(G) << 8 | UInt32(B)
        } }
    }

    /// A smooth line
    private func wire(_ buf: Px, _ x0: Double, _ y0: Double, _ x1: Double, _ y1: Double, _ width: Double, _ c: (Double, Double, Double), _ strength: Double, _ clip: Clip) {
        let dx = x1 - x0, dy = y1 - y0, steep = abs(dy) > abs(dx)
        let long = steep ? dy : dx
        if abs(long) < 0.01 { return }
        let slope = (steep ? dx : dy) / long, half = width / 2 * (1 + slope * slope).squareRoot()
        let (a, b, m) = steep ? (y0, y1, x0) : (x0, x1, y0)
        let lo = Swift.min(a, b), hi = Swift.max(a, b)
        let from = Swift.max(Int(lo.rounded(.down)), steep ? clip.1 : clip.0), to = Swift.min(Int(hi.rounded(.up)), steep ? clip.3 : clip.2)
        if from >= to { return }
        let most = steep ? clip.2 : clip.3, least = steep ? clip.0 : clip.1
        let out = buf
        do {
            for k in from ..< to {
                let end = Swift.min(Double(k + 1), hi) - Swift.max(Double(k), lo)
                let mid = m + (Double(k) + 0.5 - a) * slope
                let s = Swift.max(Int((mid - half).rounded(.down)), least), e = Swift.min(Int((mid + half).rounded(.up)), most)
                if s >= e { continue }
                for j in s ..< e {
                    let cover = (Swift.min(Double(j + 1), mid + half) - Swift.max(Double(j), mid - half)) * end * strength
                    if cover <= 0 { continue }
                    let i = steep ? k * WIN_W + j : j * WIN_W + k, d = out[i], q = 1 - cover
                    out[i] = UInt32(Double(d >> 16 & 255) * q + c.0 * cover) << 16 | UInt32(Double(d >> 8 & 255) * q + c.1 * cover) << 8 | UInt32(Double(d & 255) * q + c.2 * cover)
                }
            }
        }
    }

    /// The driver's head thrown about, and dark at the end
    func shake(_ buf: inout [UInt32], _ m: Mem, _ seed: Int, _ height: Int) {
        let t = CrashArt.time(m), k = CrashArt.force(m) * exp(-t * 5.5)
        let dark = Swift.min(Swift.max((CrashArt.LASTS - t) / 0.22, 0), 1)
        if k < 0.01 && dark >= 1 { return }
        let W = WIN_W, side = seed & 1 == 0 ? 1.0 : -1.0
        let dx = 26 * k * sin(t * 61) * side, dy = 22 * k * Foundation.cos(t * 47), roll = 0.030 * k * sin(t * 38 + 0.8) * side
        let near = 1 / (1 + 0.075 * k + 0.05 * (k > 0.02 ? k.squareRoot() : 0)), ca = Foundation.cos(roll) * near, sa = Foundation.sin(roll) * near
        copy = Array(buf[0 ..< W * height])
        let cx = Double(W) / 2, cy = Double(height) / 2, light = Int(dark * 256)
        copy.withUnsafeBufferPointer { from in buf.withUnsafeMutableBufferPointer { to in
            nonisolated(unsafe) let p = from, out = to
            DispatchQueue.concurrentPerform(iterations: CrashArt.STRIPS) { strip in
            for y in height * strip / CrashArt.STRIPS ..< height * (strip + 1) / CrashArt.STRIPS {
                var sx = Int(((-cx) * ca - (Double(y) - cy) * sa + cx + dx) * 256), sy = Int(((-cx) * sa + (Double(y) - cy) * ca + cy + dy) * 256)
                let ax = Int((ca * 65536).rounded()), ay = Int((sa * 65536).rounded())
                var fine = sy << 8, wide = sx << 8
                for x in 0 ..< W {
                    sy = fine >> 8; sx = wide >> 8
                    let qx = Swift.min(Swift.max(sx, 0), (W - 2) << 8), qy = Swift.min(Swift.max(sy, 0), (height - 2) << 8)
                    let j = (qy >> 8) * W + (qx >> 8), fx = UInt32(qx & 255), fy = UInt32(qy & 255)
                    var o: UInt32 = 0
                    for c in [UInt32(16), 8, 0] {
                        let a = (p[j] >> c & 255) * (256 - fx) + (p[j + 1] >> c & 255) * fx, b = (p[j + W] >> c & 255) * (256 - fx) + (p[j + W + 1] >> c & 255) * fx
                        o |= (((a * (256 - fy) + b * fy) >> 16) * UInt32(light) >> 8) << c
                    }
                    out[y * W + x] = o
                    wide += ax
                    fine += ay
                }
            }
            }
        } }
    }
}
