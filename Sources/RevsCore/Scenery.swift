// The trees, stands and pit buildings beside the road in Hi-Res: those of the track menu's models, at the same
// places on each circuit (Resources/scenery.json, made by tools/scenery_art). They are only pictures: the game does
// not know of them. They are seen from where the game drew the road from (Scene.eye), by its own rules: across,
// 32 of its yaw units to a BBC pixel; up, 32 lines for a slope of 1 in its height units.

import Foundation

/// Where the driver's eye was when the game worked out the view
struct Eye {
    var x = 0.0, y = 0.0, z = 0.0
    /// 65536 to a turn, clockwise from +z
    var yaw = 0.0
    var pitch = 0.0
    /// The segment at the front of the game's track buffer: the car is 32 segments behind it
    var front = 0
    var backwards = false

    init() {}
    init(_ m: Mem) {
        func at(_ lo: Int, _ hi: Int, _ top: Int) -> Double {
            Double(Int16(bitPattern: UInt16(m[hi]) | UInt16(m[top]) << 8)) + Double(m[lo]) / 256
        }
        x = at(S.xPlayerCoordLo, S.xPlayerCoordHi, S.xPlayerCoordTop)
        y = Double(Int16(bitPattern: UInt16(m[S.yPlayerCoordHi]) | UInt16(m[S.yPlayerCoordTop]) << 8))
        z = at(S.zPlayerCoordLo, S.zPlayerCoordHi, S.zPlayerCoordTop)
        yaw = Double(UInt16(m[S.playerYawAngleLo]) | UInt16(m[S.playerYawAngleHi]) << 8)
        pitch = Double(Int8(bitPattern: m[S.playerPitchAngle]))
        front = Int(m[S.objectSegmentLo + 23]) | Int(m[S.objectSegmentHi + 23]) << 8
        backwards = m[S.directionFacing] & 0x80 != 0
    }
}

@inline(__always) func wrapped(_ d: Double) -> Double { d - (d / 65536).rounded() * 65536 }

/// A circuit's line, heights and scenery
final class Circuit {
    /// The game's height unit, in the units it uses along the ground
    static let HEIGHT = 1 / 10.87
    static let METRE = 121 / 4.61
    static let SEGMENT = 121.0

    struct Tree { let x, z, y, tall: Double; let kind: Int }
    struct Stand { let x, z, y, along: Double; let kind: Int }

    let n: Int
    let half: Double
    /// +1 if the inner verge is on the left, going round the right way
    let inner: Double
    let height: [Double]
    let middle: [(x: Double, z: Double)]
    let trees: [Tree]
    let stands: [Stand]

    private init(_ d: [String: Any], _ line: [(Double, Double)]) {
        func num(_ v: Any?) -> Double { (v as! NSNumber).doubleValue }
        let h = (d["height"] as! [NSNumber]).map { $0.doubleValue }
        n = h.count
        height = h
        half = num(d["half"])
        inner = num(d["inner"])
        // The map's outline is numbered by the front of the track buffer, 32 segments on
        middle = (0 ..< h.count).map { let p = line[($0 + 32) % h.count]; return (p.0, p.1) }
        trees = (d["trees"] as! [[NSNumber]]).map {
            Tree(x: $0[0].doubleValue, z: $0[1].doubleValue, y: $0[2].doubleValue, tall: $0[4].doubleValue, kind: $0[3].intValue) }
        stands = (d["stands"] as! [[NSNumber]]).map {
            Stand(x: $0[0].doubleValue, z: $0[1].doubleValue, y: $0[2].doubleValue, along: $0[3].doubleValue, kind: $0[4].intValue) }
    }

    /// By the track's length in segments
    static let all: [Int: Circuit] = {
        let obj = try! JSONSerialization.jsonObject(with: resourceData("scenery", "json")) as! [String: [String: Any]]
        var out: [Int: Circuit] = [:]
        for (name, d) in obj { if let line = circuits[name] { let c = Circuit(d, line); out[c.n] = c } }
        return out
    }()

    static func of(_ m: Mem) -> Circuit? { all[Int(m[S.trackLength]) | Int(m[S.trackLength + 1]) << 8] }

    /// The way the road goes at segment i (a unit vector)
    func heading(_ i: Int) -> (x: Double, z: Double) {
        let a = middle[(i + n - 1) % n], b = middle[(i + 1) % n]
        let dx = b.x - a.x, dz = b.z - a.z, l = (dx * dx + dz * dz).squareRoot()
        return l == 0 ? (0, 1) : (dx / l, dz / l)
    }

    /// Where driver `car` is on the road
    func place(_ m: Mem, _ car: Int) -> (x: Double, z: Double, along: Double) {
        let seg = (Int(m[S.objectSegmentLo + car]) | Int(m[S.objectSegmentHi + car]) << 8) % n
        let on = Double(m[S.carProgress + car]) / 256
        let a = middle[seg], b = middle[(seg + 1) % n], t = heading(seg)
        // The racing line: 0 at the inner verge, 255 at the outer
        let off = inner * half * (1 - Double(m[S.carRacingLine + car]) / 128)
        return (a.x + (b.x - a.x) * on - t.z * off, a.z + (b.z - a.z) * on + t.x * off, Double(seg) + on)
    }
}

/// A picture for the scenery, with its halved sizes; 8 bits a colour, premultiplied
final class Texture {
    struct Level { let w: Int, h: Int, px: [UInt8] }
    private(set) var levels: [Level] = []

    init(_ im: RgbaImage) {
        var px = im.px
        for i in 0 ..< im.w * im.h {
            let a = Int(px[i * 4 + 3])
            if a < 255 { for c in 0 ..< 3 { px[i * 4 + c] = UInt8((Int(px[i * 4 + c]) * a + 127) / 255) } }
        }
        levels.append(Level(w: im.w, h: im.h, px: px))
        while let l = levels.last, l.w > 4, l.h > 4 {
            let w = l.w / 2, h = l.h / 2
            var q = [UInt8](repeating: 0, count: w * h * 4)
            for y in 0 ..< h { for x in 0 ..< w { for c in 0 ..< 4 {
                let i = (y * 2 * l.w + x * 2) * 4 + c, j = i + l.w * 4
                q[(y * w + x) * 4 + c] = UInt8((Int(l.px[i]) + Int(l.px[i + 4]) + Int(l.px[j]) + Int(l.px[j + 4]) + 2) / 4)
            } } }
            levels.append(Level(w: w, h: h, px: q))
        }
    }

    var aspect: Double { Double(levels[0].h) / Double(levels[0].w) }
}

/// Mixes a premultiplied colour, already hazed, over the picture
@inline(__always) private func over(_ d: UInt32, _ r: Int, _ g: Int, _ b: Int, _ a: Int, _ haze: Int, _ hr: Int, _ hg: Int, _ hb: Int) -> UInt32 {
    // haze: 0 to 256, how much of the far air's colour
    let k = 256 - haze, inv = 255 - a
    let rr = (r * k + hr * a / 255 * haze) >> 8, gg = (g * k + hg * a / 255 * haze) >> 8, bb = (b * k + hb * a / 255 * haze) >> 8
    if inv == 0 { return UInt32(rr) << 16 | UInt32(gg) << 8 | UInt32(bb) }
    let dr = Int(d >> 16 & 255), dg = Int(d >> 8 & 255), db = Int(d & 255)
    return UInt32(Swift.min(rr + dr * inv / 255, 255)) << 16 | UInt32(Swift.min(gg + dg * inv / 255, 255)) << 8 | UInt32(Swift.min(bb + db * inv / 255, 255))
}

final class SceneryArt {
    /// The far air: the sky at the horizon
    private static let AIR = (176, 206, 236)
    private static let FAR = 15000.0
    private static let PIXELS = 65536 / (2 * Double.pi) / 32   // BBC pixels to a radian

    private let trees: [Texture]
    private let faces: [String: Texture]

    init() {
        trees = (0 ..< 4).map { Texture(RgbaImage.resource("tree_\($0)")) }
        var f: [String: Texture] = [:]
        for name in ["stand_seats", "stand_front", "stand_side", "stand_back", "roof", "pits_front", "pits_side"] { f[name] = Texture(RgbaImage.resource(name)) }
        faces = f
    }

    /// One picture's view: the eye, and the ground in front of it
    struct View {
        let eye: Eye, ux: Double, uy: Double, clip: Clip
        let sinY: Double, cosY: Double
        /// The road ahead: how far off each segment is, its line, its place across, and the highest line up to there
        var road: [(dist: Double, line: Double, across: Double, top: Double)] = []
        let horizon: Double

        init(_ eye: Eye, _ horizon: Double, _ ux: Double, _ uy: Double, _ clip: Clip) {
            self.eye = eye
            self.ux = ux; self.uy = uy; self.clip = clip
            self.horizon = horizon
            let a = eye.yaw * Double.pi / 32768
            sinY = sin(a); cosY = cos(a)
        }

        init(_ s: Scene, _ c: Circuit, _ ux: Double, _ uy: Double, _ clip: Clip) {
            eye = s.eye
            self.ux = ux; self.uy = uy; self.clip = clip
            horizon = s.horizon != 0 ? Double(s.horizon) : 60
            let a = eye.yaw * Double.pi / 32768
            sinY = sin(a); cosY = cos(a)
            var top = -1000.0
            let way = eye.backwards ? -1 : 1
            let here = eye.front - 32 * way
            for k in 1 ... 110 {
                let i = ((here + k * way) % c.n + c.n) % c.n
                let p = polar(c.middle[i].x, c.middle[i].z)
                let l = Swift.min(line(c.height[i], p.dist), horizon)
                if abs(p.across - 160) < 200 { top = Swift.max(top, l) }
                road.append((p.dist, l, p.across, top))
            }
        }

        /// Distance, and place across in BBC pixels
        func polar(_ x: Double, _ z: Double) -> (dist: Double, across: Double) {
            let dx = wrapped(x - eye.x), dz = wrapped(z - eye.z)
            let turn = wrapped(atan2(dx, dz) * 32768 / Double.pi - eye.yaw)
            return ((dx * dx + dz * dz).squareRoot(), 160 + turn / 32)
        }

        /// The BBC line of something at height y (the game's height units)
        func line(_ y: Double, _ dist: Double) -> Double { 60 - eye.pitch + 32 * wrapped(y - eye.y) / Swift.max(dist, 1) }

        /// The highest the ground comes in front of something this far off
        func ground(_ dist: Double) -> Double {
            var top = -1000.0
            for r in road { if r.dist < dist * 0.94 { top = Swift.max(top, r.top) } else if r.dist > dist * 1.5 { break } }
            return top
        }
    }

    private struct Item { let dist: Double; let draw: (inout [UInt32]) -> Void }

    /// The scenery and the game's own cars and signs, the farthest first
    func draw(_ buf: inout [UInt32], _ s: Scene, _ m: Mem, _ c: Circuit, _ ux: Double, _ uy: Double, _ clip: Clip,
              objects: @escaping (inout [UInt32], Scene) -> Void) {
        let v = View(s, c, ux, uy, clip)
        var items: [Item] = []

        for t in c.trees {
            let dx = wrapped(t.x - v.eye.x), dz = wrapped(t.z - v.eye.z)
            // quickly: near enough, and not behind
            if abs(dx) > SceneryArt.FAR || abs(dz) > SceneryArt.FAR || dx * v.sinY + dz * v.cosY < -200 { continue }
            let p = v.polar(t.x, t.z)
            if p.dist > SceneryArt.FAR || p.dist < 60 { continue }
            let art = trees[t.kind & 3]
            let h = t.tall / p.dist * SceneryArt.PIXELS, w = h / art.aspect
            if p.across + w / 2 < 0 || p.across - w / 2 > 320 { continue }
            items.append(Item(dist: p.dist) { [self] buf in
                let base = Swift.min(v.line(t.y, p.dist), v.horizon), cut = v.ground(p.dist)
                if cut <= base { shadow(&buf, v, t.y, p.dist, p.across, 0.40 * h / SceneryArt.PIXELS * p.dist) }
                // square pixels: a BBC pixel is ux across, and as far up
                billboard(&buf, art, (p.across - w / 2) * ux, (159 - base) * uy - h * ux, w * ux, h * ux,
                          bottom: cut > base ? (159 - cut) * uy : .infinity, p.dist, clip)
            })
        }
        for t in c.stands {
            let p = v.polar(t.x, t.z)
            if p.dist > SceneryArt.FAR { continue }
            let reach = atan2(14 * Circuit.METRE, Swift.max(p.dist - 14 * Circuit.METRE, 1)) * SceneryArt.PIXELS
            if p.across + reach < 0 || p.across - reach > 320 { continue }
            items.append(Item(dist: p.dist) { [self] buf in stand(&buf, v, t, p.dist) })
        }

        // The game's own: it draws the farthest first, and a near car is its last four
        var groups: [[DrawnObject]] = [], near: [DrawnObject] = []
        for o in s.objects {
            if o.kind <= 3 {
                near.append(o)
                if o.kind == 3 { groups.append(near); near = [] }
            } else {
                if !near.isEmpty { groups.append(near); near = [] }
                groups.append([o])
            }
        }
        if !near.isEmpty { groups.append(near) }
        var after = 0.0
        var own: [Item] = []
        for g in groups.reversed() {
            let d = Swift.max(distance(g.last!, v, c, m), after)
            after = d + 0.001
            var part = s
            part.objects = g
            own.append(Item(dist: d) { buf in objects(&buf, part) })
        }
        items += own
        items.sort { $0.dist > $1.dist }
        for i in items { i.draw(&buf) }
    }

    /// Draws the circuit's trees, grandstands, pits and arbitrary extra depth-sorted items
    /// (such as chase-cam replay cars) from any camera View.
    func drawWithExtras(_ buf: inout [UInt32], _ v: View, _ c: Circuit, _ ux: Double, _ uy: Double, _ clip: Clip,
                        extras: [(dist: Double, draw: (inout [UInt32]) -> Void)]) {
        var items: [Item] = []
        items.reserveCapacity(extras.count + 80)
        for t in c.trees {
            let dx = wrapped(t.x - v.eye.x), dz = wrapped(t.z - v.eye.z)
            if abs(dx) > SceneryArt.FAR || abs(dz) > SceneryArt.FAR || dx * v.sinY + dz * v.cosY < -200 { continue }
            let p = v.polar(t.x, t.z)
            if p.dist > SceneryArt.FAR || p.dist < 80 { continue }
            let art = trees[t.kind & 3]
            let h = t.tall / p.dist * SceneryArt.PIXELS, w = h / art.aspect
            if p.across + w / 2 < 0 || p.across - w / 2 > 320 { continue }
            items.append(Item(dist: p.dist) { [self] buf in
                let base = v.line(t.y, p.dist)
                if base < -40 || base > 210 { return }
                shadow(&buf, v, t.y, p.dist, p.across, 0.40 * h / SceneryArt.PIXELS * p.dist)
                billboard(&buf, art, (p.across - w / 2) * ux, (159 - base) * uy - h * ux, w * ux, h * ux,
                          bottom: .infinity, p.dist, clip)
            })
        }
        for t in c.stands {
            let dx = wrapped(t.x - v.eye.x), dz = wrapped(t.z - v.eye.z)
            if abs(dx) > SceneryArt.FAR || abs(dz) > SceneryArt.FAR || dx * v.sinY + dz * v.cosY < -400 { continue }
            let p = v.polar(t.x, t.z)
            if p.dist > SceneryArt.FAR || p.dist < 100 { continue }
            let reach = atan2(14 * Circuit.METRE, Swift.max(p.dist - 14 * Circuit.METRE, 1)) * SceneryArt.PIXELS
            if p.across + reach < 0 || p.across - reach > 320 { continue }
            items.append(Item(dist: p.dist) { [self] buf in stand(&buf, v, t, p.dist) })
        }
        for e in extras { items.append(Item(dist: e.dist, draw: e.draw)) }
        items.sort { $0.dist > $1.dist }
        for i in items { i.draw(&buf) }
    }

    /// How far off one of the game's objects is
    private func distance(_ o: DrawnObject, _ v: View, _ c: Circuit, _ m: Mem) -> Double {
        if o.kind <= 5 {
            var n = Int(o.number)
            if (20 ... 22).contains(n) { n = Int(m[S.driversInOrder + Int(m[S.positionAhead])]) }
            if n < 20 { let p = c.place(m, n); return v.polar(p.x, p.z).dist }
        }
        // Markers and signs: beside the segment whose ground is on their line
        var best = (1e9, 1000.0)
        let across = 2 * Double(o.x >= 200 ? Int(o.x) - 256 : Int(o.x)), line = Double(Int8(bitPattern: o.y))
        for r in v.road {
            let miss = abs(r.line - line) * 12 + abs(r.across - across) * 0.25
            if miss < best.0 { best = (miss, r.dist) }
        }
        return best.1
    }

    private func haze(_ dist: Double) -> Int { Int(256 * 0.62 * (1 - exp(-dist / 7000))) }

    private func billboard(_ buf: inout [UInt32], _ t: Texture, _ x: Double, _ y: Double, _ w: Double, _ h: Double,
                           bottom: Double, _ dist: Double, _ clip: Clip) {
        let l = t.levels.last { Double($0.w) >= w } ?? t.levels[0]
        let x0 = Swift.max(Int(x.rounded(.down)), clip.0), x1 = Swift.min(Int((x + w).rounded(.up)), clip.2)
        let y0 = Swift.max(Int(y.rounded(.down)), clip.1), y1 = Swift.min(Int(Swift.min(y + h, bottom).rounded(.up)), clip.3)
        if x0 >= x1 || y0 >= y1 { return }
        // 16.16 steps through the picture
        let sx = Int(Double(l.w) / w * 65536), sy = Int(Double(l.h) / h * 65536)
        let fx = Int(((Double(x0) + 0.5 - x) * Double(l.w) / w - 0.5) * 65536), fy = Int(((Double(y0) + 0.5 - y) * Double(l.h) / h - 0.5) * 65536)
        let hz = haze(dist), (hr, hg, hb) = SceneryArt.AIR
        l.px.withUnsafeBufferPointer { p in
            buf.withUnsafeMutableBufferPointer { out in
                var v = fy
                for yy in y0 ..< y1 {
                    let iy = v >> 16, ty = (v >> 8) & 255
                    v += sy
                    let ra = Swift.min(Swift.max(iy, 0), l.h - 1) * l.w * 4, rb = Swift.min(Swift.max(iy + 1, 0), l.h - 1) * l.w * 4
                    var u = fx
                    for xx in x0 ..< x1 {
                        let ix = u >> 16, tx = (u >> 8) & 255
                        u += sx
                        if ix < 0 || ix >= l.w - 1 { continue }
                        let a = ra + ix * 4, b = rb + ix * 4
                        let a00 = Int(p[a + 3]), a01 = Int(p[a + 7]), a10 = Int(p[b + 3]), a11 = Int(p[b + 7])
                        if a00 | a01 | a10 | a11 == 0 { continue }
                        let k00 = (256 - tx) * (256 - ty), k01 = tx * (256 - ty), k10 = (256 - tx) * ty, k11 = tx * ty
                        @inline(__always) func mix(_ c: Int) -> Int {
                            (Int(p[a + c]) * k00 + Int(p[a + 4 + c]) * k01 + Int(p[b + c]) * k10 + Int(p[b + 4 + c]) * k11) >> 16
                        }
                        let al = (a00 * k00 + a01 * k01 + a10 * k10 + a11 * k11) >> 16
                        if al == 0 { continue }
                        let i = yy * WIN_W + xx
                        out[i] = over(out[i], mix(0), mix(1), mix(2), al, hz, hr, hg, hb)
                    }
                }
            }
        }
    }

    /// The shade on the grass under a tree, `round` units across the ground each way
    private func shadow(_ buf: inout [UInt32], _ v: View, _ y: Double, _ dist: Double, _ across: Double, _ round: Double) {
        if dist > 5000 || round >= dist { return }
        let far = Swift.min(v.line(y, dist + round), v.horizon), near = Swift.min(v.line(y, dist - round), v.horizon)
        let y0 = (159 - far) * v.uy, y1 = (159 - near) * v.uy
        guard y0.isFinite, y1.isFinite, y1 - y0 >= 1 else { return }
        let sy0 = Swift.max(Int(y0), v.clip.1), sy1 = Swift.min(Int(y1.rounded(.up)), v.clip.3)
        guard sy0 < sy1 else { return }
        let mid = (159 - Swift.min(v.line(y, dist), v.horizon)) * v.uy
        for yy in sy0 ..< sy1 {
            let c = Double(yy) + 0.5, t = c < mid ? (mid - c) / Swift.max(mid - y0, 0.5) : (c - mid) / Swift.max(y1 - mid, 0.5)
            if t >= 1 { continue }
            let half = round * (1 - t * t).squareRoot() / dist * SceneryArt.PIXELS * v.ux, x = across * v.ux
            let sx0 = Swift.max(Int(x - half), v.clip.0), sx1 = Swift.min(Int(x + half), v.clip.2)
            if sx0 >= sx1 { continue }
            for xx in sx0 ..< sx1 {
                let e = (Double(xx) + 0.5 - x) / Swift.max(half, 1), k = Int(256 - 92 * (1 - t * t) * (1 - e * e))
                let d = buf[yy * WIN_W + xx]
                buf[yy * WIN_W + xx] = UInt32((Int(d >> 16 & 255) * k) >> 8) << 16 | UInt32((Int(d >> 8 & 255) * k) >> 8) << 8 | UInt32((Int(d & 255) * k) >> 8)
            }
        }
    }

    private typealias V3 = SIMD3<Double>

    /// A flat rectangle standing in the world (x east, y up, z north, in units along the ground, the eye at 0): its
    /// picture's top left corner, and its edges along the picture and down it. Each pixel looks along its own line.
    private func face(_ buf: inout [UInt32], _ v: View, _ t: Texture, _ o: V3, _ e1: V3, _ e2: V3, _ light: Double, cut: Double) {
        let k = SceneryArt.PIXELS, k2 = 32 / Circuit.HEIGHT   // lines up for a slope of 1 along the ground's units
        let n = V3(e1.y * e2.z - e1.z * e2.y, e1.z * e2.x - e1.x * e2.z, e1.x * e2.y - e1.y * e2.x)
        let on = (n * o).sum()
        if abs(on) < 1e-6 { return }
        var (ax, bx, ay, by) = (1e9, -1e9, 1e9, -1e9)
        for i in 0 ... 12 {
            for j in [0.0, 1.0] {
                for q in [o + e1 * (Double(i) / 12) + e2 * j, o + e1 * j + e2 * (Double(i) / 12)] {
                    let d = Swift.max((q.x * q.x + q.z * q.z).squareRoot(), 1)
                    let px = 160 + wrapped(atan2(q.x, q.z) * 32768 / Double.pi - v.eye.yaw) / 32, py = 60 - v.eye.pitch + k2 * q.y / d
                    ax = Swift.min(ax, px); bx = Swift.max(bx, px); ay = Swift.min(ay, py); by = Swift.max(by, py)
                }
            }
        }
        if bx - ax > 1100 { return }   // it passes behind the eye
        let x0 = Swift.max(Int((ax * v.ux).rounded(.down)), v.clip.0), x1 = Swift.min(Int((bx * v.ux).rounded(.up)), v.clip.2)
        let y0 = Swift.max(Int(((159 - by) * v.uy).rounded(.down)), v.clip.1)
        let y1 = Swift.min(Int(Swift.min((159 - ay) * v.uy, cut).rounded(.up)), v.clip.3)
        if x0 >= x1 || y0 >= y1 { return }
        let l1 = (e1 * e1).sum(), l2 = (e2 * e2).sum()
        // Which halved size: the picture's dots to a pixel, face on
        let mid = o + e1 * 0.5 + e2 * 0.5, dist = Swift.max((mid.x * mid.x + mid.z * mid.z).squareRoot(), 1)
        var dots = Double(t.levels[0].w) / l1.squareRoot() * dist / (k * v.ux)
        // Seen at a slant its dots crowd together: a smaller one, or the crowd shimmers
        let across = Double(t.levels[0].w) / Swift.max((bx - ax) * v.ux, 1), down = Double(t.levels[0].h) / Swift.max((by - ay) * v.uy, 1)
        dots = Swift.max(dots, Swift.min(Swift.max(across, down) * 0.7, dots * 5))
        let l = t.levels[Swift.min(Swift.max(Int(log2(Swift.max(dots, 1)).rounded()), 0), t.levels.count - 1)]
        let hz = haze(dist), (hr, hg, hb) = SceneryArt.AIR, lit = Int(light * 256)
        l.px.withUnsafeBufferPointer { p in
            buf.withUnsafeMutableBufferPointer { out in
                for xx in x0 ..< x1 {
                    let a = v.eye.yaw * Double.pi / 32768 + ((Double(xx) + 0.5) / v.ux - 160) / k
                    let sx = sin(a), sz = cos(a)
                    let nf = n.x * sx + n.z * sz
                    for yy in y0 ..< y1 {
                        let up = (159 - (Double(yy) + 0.5) / v.uy - 60 + v.eye.pitch) / k2
                        let d = on / (nf + n.y * up)
                        if !(d > 1) { continue }
                        let q = V3(d * sx, d * up, d * sz) - o
                        let s = (q * e1).sum() / l1, r = (q * e2).sum() / l2
                        if s < 0 || s >= 1 || r < 0 || r >= 1 { continue }
                        let fx = Int(s * Double(l.w) * 256) - 128, fy = Int(r * Double(l.h) * 256) - 128
                        let ix = Swift.min(Swift.max(fx >> 8, 0), l.w - 1), iy = Swift.min(Swift.max(fy >> 8, 0), l.h - 1)
                        let jx = Swift.min(ix + 1, l.w - 1), jy = Swift.min(iy + 1, l.h - 1), tx = fx & 255, ty = fy & 255
                        let k00 = (256 - tx) * (256 - ty), k01 = tx * (256 - ty), k10 = (256 - tx) * ty, k11 = tx * ty
                        @inline(__always) func mix(_ c: Int) -> Int {
                            (Int(p[(iy * l.w + ix) * 4 + c]) * k00 + Int(p[(iy * l.w + jx) * 4 + c]) * k01
                                + Int(p[(jy * l.w + ix) * 4 + c]) * k10 + Int(p[(jy * l.w + jx) * 4 + c]) * k11) >> 16
                        }
                        let al = mix(3)
                        if al == 0 { continue }
                        let i = yy * WIN_W + xx
                        out[i] = over(out[i], (mix(0) * lit) >> 8, (mix(1) * lit) >> 8, (mix(2) * lit) >> 8, al, hz, hr, hg, hb)
                    }
                }
            }
        }
    }

    /// A block of a stand, or of the pits: 24 m long, 9 m deep, the road in front of it
    private func stand(_ buf: inout [UInt32], _ v: View, _ t: Circuit.Stand, _ dist: Double) {
        let M = Circuit.METRE, w = 24 * M, deep = 9 * M
        // Along it, left to right as seen from the road, and away from the road
        let along = V3(sin(t.along), 0, cos(t.along)), away = V3(-cos(t.along), 0, sin(t.along)), up = V3(0, 1, 0)
        let base = v.line(t.y, dist), top = v.ground(dist)
        // Sunk to the horizon where the ground there is not drawn
        let sink = base > v.horizon ? (base - v.horizon) / (32 / Circuit.HEIGHT) * dist : 0
        let c = V3(wrapped(t.x - v.eye.x), wrapped(t.y - v.eye.y) * Circuit.HEIGHT - sink, wrapped(t.z - v.eye.z))
        let cut = top > base ? (159 - top) * v.uy : .infinity
        let fl = c - along * (w / 2) - away * (deep / 2)   // front left, on the ground
        let ahead = (away * (-c)).sum() < 0 // seen from in front
        let leftIn = (along * (-c)).sum() < -w / 2, rightIn = (along * (-c)).sum() > w / 2
        func put(_ name: String, _ o: V3, _ e1: V3, _ e2: V3, _ light: Double) { face(&buf, v, faces[name]!, o, e1, e2, light, cut: cut) }
        if t.kind == 0 {
            let tall = 8.6 * M, low = 1.0 * M, high = 5.6 * M
            func roof() {
                let o = fl - away * (0.8 * M) + up * tall
                face(&buf, v, faces["roof"]!, o + away * (deep + 1.0 * M) - up * (0.9 * M), along * w, -away * (deep + 1.0 * M) + up * (0.9 * M), 0.62, cut: cut)
                face(&buf, v, faces["roof"]!, o + up * (0.35 * M), along * w, up * (-0.5 * M), 1.0, cut: cut)
            }
            func back() { put("stand_back", fl + away * deep + along * w + up * (tall - 0.8 * M), -along * w, -up * (tall - 0.8 * M), 0.8) }
            func seats() { put("stand_seats", fl + away * (deep * 0.92) + up * high, along * w, -away * (deep * 0.92) - up * (high - low), 1.0) }
            func front() { put("stand_front", fl + up * low, along * w, -up * low, 1.0) }
            func left() { put("stand_side", fl + away * deep + up * tall, -away * deep, -up * tall, 0.86) }
            func right() { put("stand_side", fl + along * w + away * deep + up * tall, -away * deep, -up * tall, 0.86) }
            if ahead {
                put("stand_back", fl + away * (deep * 0.97) + up * (tall - 0.8 * M), along * w, -up * (tall - 0.8 * M), 0.5)
                if leftIn { right(); seats(); front(); left() } else if rightIn { left(); seats(); front(); right() } else { left(); right(); seats(); front() }
                roof()
            } else {
                roof()
                if leftIn { right(); back(); left() } else { left(); back(); if rightIn { right() } }
            }
        } else {
            let tall = 7.2 * M
            func side(_ o: V3) { put("pits_side", o + up * tall, away * deep, -up * tall, 0.8) }
            if leftIn { side(fl) } else if rightIn { side(fl + along * w) }
            if ahead { put("pits_front", fl + up * tall, along * w, -up * tall, 1.0) }
            else { put("pits_side", fl + away * deep + along * w + up * tall, -along * w, -up * tall, 0.75) }
        }
    }
}
