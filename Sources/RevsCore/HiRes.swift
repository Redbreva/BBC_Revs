// The Hi-Res renderer (F12) and the Hi-Res engine and starter sound
// (RUST/src/hires.rs, from PYTHON/revs/hires.py and PYTHON/hires/engine_sound.py).
// It draws only from the scene the game records and the game's variables.

import Foundation

private let PIC_H = GAME_H
private let VIEW_W = 320.0
private let VIEW_H = 208.0
private let TEXT_LINES = 24.0
private let LAYOUT_SCALE = 6.0

typealias RGB3 = (UInt8, UInt8, UInt8)
typealias Clip = (Int, Int, Int, Int)

private let SKY_TOP: RGB3 = (58, 104, 182)
private let SKY_HORIZON: RGB3 = (176, 206, 236)
private let GRASS_FAR: RGB3 = (78, 138, 64)
private let GRASS_NEAR: RGB3 = (52, 112, 44)
private let ROAD_FAR: RGB3 = (98, 98, 102)
private let ROAD_NEAR: RGB3 = (62, 62, 66)
private let KERB_RED: RGB3 = (172, 58, 52)
private let KERB_WHITE: RGB3 = (214, 214, 206)
private let KERB_SHARE = 0.06
private let FENCE_COL: RGB3 = (150, 120, 84)
private let TEXT_COL: RGB3 = (250, 226, 60)

private let BBC_COLOURS: [RGB3] = [(18, 18, 20), (196, 40, 34), (236, 236, 232), (60, 150, 60)]

@inline(__always) private func eq(_ a: RGB3, _ b: RGB3) -> Bool { a.0 == b.0 && a.1 == b.1 && a.2 == b.2 }

/// Rust's `f.round() as i32` (half away from zero, saturating), widened.
@inline(__always) func ri(_ f: Double) -> Int { Int(as_i32(f.rounded())) }

@inline(__always) func rgb(_ r: UInt8, _ g: UInt8, _ b: UInt8) -> UInt32 {
    (UInt32(r) << 16) | (UInt32(g) << 8) | UInt32(b)
}

@inline(__always) private func rgb_arr(_ c: RGB3) -> UInt32 { rgb(c.0, c.1, c.2) }

@inline(__always) private func lerp_col(_ a: RGB3, _ b: RGB3, _ tIn: Double) -> RGB3 {
    let t = tIn.clamp(0.0, 1.0)
    return (as_u8((Double(a.0) + (Double(b.0) - Double(a.0)) * t).round()),
            as_u8((Double(a.1) + (Double(b.1) - Double(a.1)) * t).round()),
            as_u8((Double(a.2) + (Double(b.2) - Double(a.2)) * t).round()))
}

@inline(__always) func blend_rgba(_ dst: UInt32, _ r: UInt8, _ g: UInt8, _ b: UInt8, _ alpha: UInt8) -> UInt32 {
    let a = UInt32(alpha)
    let inv = 255 - a
    let dr = (dst >> 16) & 0xFF, dg = (dst >> 8) & 0xFF, db = dst & 0xFF
    let rr = (UInt32(r) * a + dr * inv) / 255
    let gg = (UInt32(g) * a + dg * inv) / 255
    let bb = (UInt32(b) * a + db * inv) / 255
    return (rr << 16) | (gg << 8) | bb
}

@inline(__always) private func bbc_colour(_ byte: UInt8) -> RGB3 {
    BBC_COLOURS[Int(((byte >> 6) & 2) | ((byte >> 3) & 1))]
}

extension Double {
    @inline(__always) func to_degrees() -> Double { self * (180.0 / Double.pi) }
}

extension RgbaImage {
    func blit_onto(_ buf: inout [UInt32], _ dx: Int, _ dy: Int, _ clip: Clip) {
        let (cx0, cy0, cx1, cy1) = clip
        let y_start = Swift.max(0, cy0 - dy), y_end = Swift.min(h, cy1 - dy)
        let x_start = Swift.max(0, cx0 - dx), x_end = Swift.min(w, cx1 - dx)
        if y_start >= y_end || x_start >= x_end { return }
        for sy in y_start ..< y_end {
            let row = (dy + sy) * WIN_W
            let src_row = sy * w
            for sx in x_start ..< x_end {
                let p = (src_row + sx) * 4
                let a = px[p + 3]
                if a == 0 { continue }
                let i = row + dx + sx
                buf[i] = a == 255 ? rgb(px[p], px[p + 1], px[p + 2]) : blend_rgba(buf[i], px[p], px[p + 1], px[p + 2], a)
            }
        }
    }
}

func wheel_angle(_ m: Mem) -> Double {
    let lo = m[S.steeringLo]
    var a = (Int(m[S.steeringHi]) << 1) | Int(lo >> 7)
    if a > 60 { a = 60 }
    let angle: Double
    if a < 38 {
        angle = Double(a).atan2(Double(m[S.wheelPixels + a])).to_degrees()
    } else {
        let b = 76 - a
        angle = 90.0 - Double(b).atan2(Double(m[S.wheelPixels + b])).to_degrees()
    }
    return lo & 1 != 0 ? -angle : angle
}

struct Rect {
    var x: Int, y: Int, w: Int, h: Int
    var right: Int { x + w }
    var bottom: Int { y + h }
    var cx: Int { x + w / 2 }
    var cy: Int { y + h / 2 }
    func union(_ o: Rect) -> Rect {
        let x0 = Swift.min(x, o.x), y0 = Swift.min(y, o.y)
        let x1 = Swift.max(right, o.right), y1 = Swift.max(bottom, o.bottom)
        return Rect(x: x0, y: y0, w: Swift.max(x1 - x0, 0), h: Swift.max(y1 - y0, 0))
    }
}

public final class HiResRenderer {
    let dash_base: RgbaImage
    let dash_glass: RgbaImage
    let dash_lamp: RgbaImage
    let wheel_square: RgbaImage
    let ux: Double
    let uy: Double
    /// The 3D car's pictures (nil: the first drawn cockpit and cars, which the trace's hashes are of)
    let cars: CarArt?
    let cockpit: CockpitArt?
    /// The trees and stands beside the road (nil with the first pictures: there were none)
    let scenery: SceneryArt?
    /// The fence, when the car runs into it (nil with the first pictures: a plain brown)
    let crash: CrashArt?
    /// Crisp CoreGraphics/CoreText top HUD bar (nil with first_art: uses raw BBC bitmap text)
    let hud: HiResHUD?
    private var outside = [UInt32](repeating: 0, count: WIN_W * PIC_H)
    private var outside_serial = -1
    private var roadBounds = [(Int, Int)](repeating: (WIN_W, -1), count: PIC_H)
    /// Practice-only racing line overlay mode (Hi-Res only; ignored by first_art / TraceTests)
    public var racingLineMode: RacingLineMode = .off {
        didSet {
            if racingLineMode != oldValue { outside_serial = -1 }
        }
    }
    private var lastWasPractice = false
    /// Visually smoothed cockpit wheel angle (degrees) for silky 50 Hz motion
    private var shownWheelAngle = 0.0
    private var wheelInitialized = false

    public init(first_art: Bool = false) {
        cars = first_art ? nil : CarArt()
        cockpit = first_art ? nil : CockpitArt()
        scenery = first_art ? nil : SceneryArt()
        crash = first_art ? nil : CrashArt()
        hud = first_art ? nil : HiResHUD()
        ux = Double(WIN_W) / VIEW_W
        uy = Double(PIC_H) / VIEW_H
        dash_base = RgbaImage.resource("dash_base").scaled_bilinear(WIN_W, PIC_H)
        dash_glass = RgbaImage.resource("dash_glass").scaled_bilinear(WIN_W, PIC_H)
        dash_lamp = RgbaImage.resource("dash_lamp").scaled_bilinear(WIN_W, PIC_H)
        let wheel_raw = RgbaImage.resource("wheel")
        let k = ux / LAYOUT_SCALE
        let ws_w = as_usize((Double(wheel_raw.w) * k).round().max(1.0))
        let ws_h = as_usize((Double(wheel_raw.h) * k).round().max(1.0))
        wheel_square = wheel_raw.scaled_bilinear(ws_w, ws_h)
    }

    public func render(_ g: GameState, _ mos_font: [UInt8], _ buf: inout [UInt32]) {
        var s = g.scene_shown
        if s.fence && crash != nil {   // the engine has stopped, and so has the car
            let t = CrashArt.time(g.m)
            s.dashboard.speed = UInt8(Double(s.dashboard.speed) * Swift.max(1 - t / 0.25, 0))
            s.dashboard.revs = UInt8(Double(s.dashboard.revs) * Swift.max(1 - t / 0.6, 0))
        }
        // "PLEASE WAIT" comes after the last view (the trace's pinned pictures are without it)
        if g.finishing, scenery != nil { s.text = g.scene.text }
        let clip: Clip = (0, 0, WIN_W, PIC_H)
        // The game shows a new view only every few frames: until then, what is outside the car is as it was
        let practiceNow = RacingLine.isPractice(g.m)
        if practiceNow != lastWasPractice {
            lastWasPractice = practiceNow
            outside_serial = -1
        }
        if scenery == nil || s.serial != outside_serial || s.serial == 0 {
            draw_outside(g, s, &buf, clip)
            if scenery != nil {
                outside.replaceSubrange(0 ..< WIN_W * PIC_H, with: buf[0 ..< WIN_W * PIC_H])
                outside_serial = s.serial
            }
        } else {
            buf.replaceSubrange(0 ..< WIN_W * PIC_H, with: outside)
        }
        if s.fence, let crash { crash.draw(&buf, g.m, s.serial, (159 - Double(s.horizon != 0 ? s.horizon : 60)) * uy, ux, uy, clip) }
        draw_dashboard(&buf, ux, uy, s, g.m, mos_font, clip)
        if cockpit != nil && !s.fence {
            HiResRenderer.draw_starting_lights(&buf, g.m, mos_font, clip, hud: hud)
        }
        if s.fence, let crash { crash.shake(&buf, g.m, s.serial, PIC_H) }
        if let hud {
            hud.draw(&buf, s, g.m, clip)
        } else {
            HiResRenderer.draw_text(&buf, ux, uy, s, mos_font, clip, edged: scenery != nil)
        }
    }

    private func draw_outside(_ g: GameState, _ s: Scene, _ buf: inout [UInt32], _ clip: Clip) {
        let horizon_y = (159.0 - (s.horizon != 0 ? Double(s.horizon) : 60.0)) * uy
        HiResRenderer.draw_sky(&buf, horizon_y)
        HiResRenderer.draw_ground(&buf, horizon_y)
        if s.fence && crash == nil {
            fill_rect(&buf, 0, ri(TEXT_LINES * uy), WIN_W, ri((horizon_y - TEXT_LINES * uy).round().max(0.0)),
                      rgb_arr(FENCE_COL), clip)
        } else {
            let on_road = !(g.scr[S.leftSurface] == 0xFF && g.scr[S.rightSurface] == 0xFF)
            let wantLine = scenery != nil && racingLineMode != .off && RacingLine.isPractice(g.m)
            if wantLine {
                for y in 0 ..< PIC_H { roadBounds[y] = (WIN_W, -1) }
                HiResRenderer.draw_track(&buf, ux, uy, s, on_road, clip, roadBounds: &roadBounds)
            } else {
                HiResRenderer.draw_track(&buf, ux, uy, s, on_road, clip)
            }
            if let scenery, let circuit = Circuit.of(g.m) {
                if wantLine {
                    RacingLine.draw(&buf, s, g.m, circuit, racingLineMode, roadBounds, ux, uy, clip)
                }
                let (ux, uy, m, cars) = (ux, uy, g.m, cars)
                scenery.draw(&buf, s, m, circuit, ux, uy, clip) { buf, part in
                    HiResRenderer.draw_objects(&buf, ux, uy, part, m, clip, cars)
                }
            } else {
                HiResRenderer.draw_objects(&buf, ux, uy, s, g.m, clip, cars)
            }
        }
    }

    static func draw_sky(_ buf: inout [UInt32], _ horizon_y: Double) {
        let hy = as_usize(horizon_y.ceil().clamp(0.0, Double(PIC_H)))
        let bands = 48
        for y in 0 ..< hy {
            let band = ((Double(y) / horizon_y.max(1.0)) * Double(bands)).floor().clamp(0.0, Double(bands - 1))
            let t = (band / Double(bands - 1)).powf(1.6)
            let col = rgb_arr(lerp_col(SKY_TOP, SKY_HORIZON, t))
            for i in y * WIN_W ..< (y + 1) * WIN_W { buf[i] = col }
        }
    }

    static func draw_ground(_ buf: inout [UInt32], _ horizon_y: Double) {
        let y0 = as_usize(horizon_y.floor().clamp(0.0, Double(PIC_H)))
        let span = (Double(PIC_H) - horizon_y).max(1.0)
        let bands = 32
        if y0 >= PIC_H { return }
        for y in y0 ..< PIC_H {
            let band = (((Double(y) - horizon_y) / span) * Double(bands)).floor().clamp(0.0, Double(bands - 1))
            let t = band / Double(bands - 1)
            let col = rgb_arr(lerp_col(GRASS_FAR, GRASS_NEAR, t))
            for i in y * WIN_W ..< (y + 1) * WIN_W { buf[i] = col }
        }
    }

    typealias EP = (Double, Double, Bool)

    static func extended(_ pts: [EP]) -> [EP] {
        var out = pts
        if out.count >= 2 {
            let (y0, l0, _) = out[out.count - 2]
            let (y1, l1, d1) = out[out.count - 1]
            if l1 < l0 && l1 > -60.0 {
                let t = (l1 - -60.0) / (l0 - l1)
                out.append((y1 + (y1 - y0) * t, -60.0, d1))
            }
        }
        return out
    }

    static func yaw_at(_ pts: [EP], _ line: Double) -> Double? {
        if pts.count < 2 { return nil }
        for k in 0 ..< pts.count - 1 {
            let (y0, l0, _) = pts[k]
            let (y1, l1, _) = pts[k + 1]
            if l0.min(l1) <= line && line <= l0.max(l1) {
                return (l0 - l1).abs() < 1e-9 ? y0 : y0 + (y1 - y0) * (line - l0) / (l1 - l0)
            }
        }
        return nil
    }

    static func draw_track(_ buf: inout [UInt32], _ ux: Double, _ uy: Double, _ s: Scene, _ on_road: Bool, _ clip: Clip) {
        var unused: [(Int, Int)]? = nil
        draw_track_impl(&buf, ux, uy, s, on_road, clip, &unused)
    }

    static func draw_track(_ buf: inout [UInt32], _ ux: Double, _ uy: Double, _ s: Scene, _ on_road: Bool, _ clip: Clip, roadBounds: inout [(Int, Int)]) {
        var opt: [(Int, Int)]? = roadBounds
        draw_track_impl(&buf, ux, uy, s, on_road, clip, &opt)
        if let out = opt { roadBounds = out }
    }

    private static func draw_track_impl(_ buf: inout [UInt32], _ ux: Double, _ uy: Double, _ s: Scene, _ on_road: Bool, _ clip: Clip, _ bounds: inout [(Int, Int)]?) {
        func xy(_ yaw: Double, _ line: Double) -> (Double, Double) { ((160.0 + yaw / 32.0) * ux, (159.0 - line) * uy) }
        var edge1: [EP]? = nil
        var edge2: [EP]? = nil
        for e in s.edges {
            if e.points.isEmpty { continue }
            // The line is a signed byte (80 to 127 above the view, 128 and over below it)
            let raw: [EP] = e.points.map { (Double($0.yaw), Double(Int8(bitPattern: $0.pitch)), $0.drawn) }
            if e.kind == 1 { edge1 = extended(raw) } else if e.kind == 2 { edge2 = extended(raw) }
        }
        guard let e1 = edge1, let e2 = edge2 else { return }

        // Kerbs along both inner edges
        for (inner, other) in [(e1, e2), (e2, e1)] {
            var band: [(Double, Double, Double)?] = []
            for (yaw, line, drawn) in inner {
                if !drawn { band.append(nil); continue }
                guard let across = yaw_at(other, line) else { band.append(nil); continue }
                let outward = across > yaw ? -1.0 : 1.0
                band.append((yaw, yaw + outward * (across - yaw).abs() * KERB_SHARE, line))
            }
            if band.count >= 2 {
                for k in 0 ..< band.count - 1 {
                    if let a = band[k], let b = band[k + 1] {
                        let quad = [xy(a.0, a.2), xy(b.0, b.2), xy(b.1, b.2), xy(a.1, a.2)]
                        let col = rgb_arr(k % 2 != 0 ? KERB_RED : KERB_WHITE)
                        fill_polygon(&buf, quad, { _ in col }, clip)
                    }
                }
            }
        }

        let left = e1.map { xy($0.0, $0.1) }
        let right = e2.map { xy($0.0, $0.1) }
        var shape = left
        if on_road {
            let lx = (left.last?.0 ?? 0.0).min(0.0)
            let rx = (right.last?.0 ?? Double(WIN_W)).max(Double(WIN_W))
            shape.append((lx, Double(PIC_H) + 2.0))
            shape.append((rx, Double(PIC_H) + 2.0))
        }
        shape.append(contentsOf: right.reversed())
        if shape.count >= 3 {
            fill_polygon(&buf, shape, { y in
                let t = ((Double(y) / Double(PIC_H) - 0.35) / 0.65).clamp(0.0, 1.0)
                return rgb_arr(lerp_col(ROAD_FAR, ROAD_NEAR, t))
            }, clip)
            if var b = bounds {
                let minY = Swift.max(clip.1, Int(shape.map(\.1).min()!.rounded(.down)))
                let maxY = Swift.min(Swift.min(clip.3, b.count) - 1, Int(shape.map(\.1).max()!.rounded(.up)))
                if minY <= maxY {
                    let sn = shape.count
                    for y in minY ... maxY {
                        let yf = Double(y) + 0.5
                        var lo = Double.infinity, hi = -Double.infinity
                        for i in 0 ..< sn {
                            let p0 = shape[i], p1 = shape[(i + 1) % sn]
                            if (p0.1 <= yf && p1.1 > yf) || (p1.1 <= yf && p0.1 > yf) {
                                let x = p0.0 + (yf - p0.1) / (p1.1 - p0.1) * (p1.0 - p0.0)
                                if x < lo { lo = x }
                                if x > hi { hi = x }
                            }
                        }
                        if lo <= hi {
                            b[y] = (Swift.max(clip.0, Int(lo.rounded(.down))), Swift.min(clip.2 - 1, Int(hi.rounded(.up))))
                        }
                    }
                }
                bounds = b
            }
        }
        let line_col = rgb(240, 240, 236)
        for pts in [left, right] where pts.count >= 2 {
            for k in 0 ..< pts.count - 1 {
                draw_line(&buf, ri(pts[k].0), ri(pts[k].1), ri(pts[k + 1].0), ri(pts[k + 1].1), 1, line_col, clip)
            }
        }
    }

    static func driver_colour(_ o: DrawnObject, _ m: Mem) -> RGB3 {
        var n = Int(o.number)
        if (20 ... 22).contains(n) {
            let ahead = Int(m[S.positionAhead])
            n = Int(m[S.driversInOrder + ahead])
        }
        return BBC_COLOURS[n & 3]
    }

    /// How far a near car's parts are to be moved to be on its own side: the game keeps their places in a byte, and with the
    /// car off the edge of the view some of them can come round to the other side
    static func side(_ o: DrawnObject, _ s: Scene, _ m: Mem) -> Int32? {
        let n = (20 ... 22).contains(o.number) ? Int(m[S.driversInOrder + Int(m[S.positionAhead])]) : Int(o.number)
        guard n < 20, let p = SolidCars.place(m, n) else { return nil }
        let turn = wrapped(atan2(wrapped(p.x - s.eye.x), wrapped(p.z - s.eye.z)) * 32768 / Double.pi - s.eye.yaw)
        return abs(80 + turn / 64 - Double(o.x)) <= 128 ? 0 : 256
    }

    static func spans(_ o: DrawnObject, _ ux: Double, _ uy: Double, _ by: Int32? = nil) -> [(Rect, UInt8)] {
        var out: [(Rect, UInt8)] = []
        let shift: Int32 = by ?? (o.x >= 200 ? 256 : 0)
        for part in o.parts {
            if part.bottom_line > part.top_line { continue }
            let y0 = (159.0 - Double(part.top_line)) * uy
            let y1 = (159.0 - Double(part.bottom_line) + 1.0) * uy
            if y1 - y0 < 1.0 { continue }
            var x = part.left_col - shift
            var colour = part.fill_byte
            var pieces: [(Int32, Int32, UInt8)] = []
            for (at, after) in part.extra_edges {
                pieces.append((x, at - shift, colour))
                x = at - shift
                colour = after
            }
            pieces.append((x, part.right_col - shift, colour))
            for (a, b, byte) in pieces {
                var x0 = 2.0 * Double(a) * ux
                var x1 = 2.0 * Double(b) * ux
                if x0 > x1 { swap(&x0, &x1) }
                if x1 - x0 >= 1.0 {
                    out.append((Rect(x: ri(x0), y: ri(y0), w: ri((x1 - x0).round().max(1.0)), h: ri((y1 - y0).round().max(1.0))), byte))
                }
            }
        }
        return out
    }

    static func union_box(_ spans: [(Rect, UInt8)]) -> Rect {
        var r = spans[0].0
        for k in 1 ..< spans.count { r = r.union(spans[k].0) }
        return r
    }

    static func draw_objects(_ buf: inout [UInt32], _ ux: Double, _ uy: Double, _ s: Scene, _ m: Mem, _ clip: Clip, _ cars: CarArt? = nil) {
        func car_art(_ buf: inout [UInt32], _ box: Rect, _ colour: RGB3, _ front: Bool, _ clip: Clip) {
            if let cars {
                cars.drawRear(&buf, box, BBC_COLOURS.firstIndex { eq($0, colour) } ?? 1, uy / ux, clip)
            } else {
                HiResRenderer.car_art(&buf, box, colour, front, clip)
            }
        }
        var near: [(Rect, UInt8)] = []
        for o in s.objects {
            let sp = spans(o, ux, uy, cars != nil && o.kind <= 3 ? side(o, s, m) : nil)
            if o.kind <= 3 {
                near.append(contentsOf: sp)
                if o.kind == 3 && !near.isEmpty {
                    car_art(&buf, union_box(near), driver_colour(o, m), false, clip)
                    near.removeAll()
                }
                continue
            }
            if !near.isEmpty {
                car_art(&buf, union_box(near), driver_colour(o, m), false, clip)
                near.removeAll()
            }
            if sp.isEmpty { continue }
            if o.kind <= 5 {
                car_art(&buf, union_box(sp), driver_colour(o, m), false, clip)
            } else if o.kind == 6 {
                marker(&buf, sp, clip)
            } else {
                sign(&buf, sp, o.kind, clip)
            }
        }
        if !near.isEmpty {
            car_art(&buf, union_box(near), BBC_COLOURS[1], false, clip)
        }
    }

    static func shade(_ buf: inout [UInt32], _ r: Rect, _ colour: RGB3, _ clip: Clip) {
        if r.w <= 0 || r.h <= 0 { return }
        let light = lerp_col(colour, (255, 255, 255), 0.22)
        let dark = lerp_col(colour, (0, 0, 0), 0.3)
        fill_rect(&buf, r.x, r.y, r.w, r.h, rgb_arr(dark), clip)
        let dx = Swift.min(r.w / 4, 1)
        let dy = Swift.min(r.h / 4, 1)
        let iw = Swift.max(r.w - 2 * dx, 0)
        let ih = Swift.max(r.h - 2 * dy, 0)
        fill_rect(&buf, r.x + dx, r.y + dy, iw, ih, rgb_arr(colour), clip)
        if ih >= 3 {
            fill_rect(&buf, r.x + dx, r.y + dy, iw, Swift.max(ih / 3, 1), rgb_arr(light), clip)
        }
    }

    static func tyre(_ buf: inout [UInt32], _ r: Rect, _ clip: Clip) {
        if r.w < 1 || r.h < 1 { return }
        fill_rect(&buf, r.x, r.y, r.w, r.h, rgb(22, 22, 24), clip)
        if r.w >= 5 && r.h >= 5 {
            fill_rect(&buf, r.x + r.w / 6, r.y + 1, r.w - r.w / 3, Swift.max(r.h / 6, 1), rgb(58, 58, 62), clip)
        }
    }

    static func helmet(_ buf: inout [UInt32], _ r: Rect, _ clip: Clip) {
        if r.w < 1 || r.h < 1 { return }
        fill_ellipse(&buf, r, rgb(236, 200, 40), clip)
        if r.h >= 4 {
            let visor = Rect(x: r.x + r.w / 5, y: r.y + r.h / 3, w: Swift.max(r.w * 3 / 5, 1), h: Swift.max(r.h / 3, 1))
            fill_ellipse(&buf, visor, rgb(30, 30, 36), clip)
        }
    }

    static func car_art(_ buf: inout [UInt32], _ box_r: Rect, _ colour: RGB3, _ front: Bool, _ clip: Clip) {
        let body: RGB3 = eq(colour, BBC_COLOURS[0]) ? (40, 40, 48) : colour
        let w = box_r.w, h = box_r.h
        if w < 6 || h < 4 {
            fill_rect(&buf, box_r.x, box_r.y, w, h, rgb_arr(body), clip)
            return
        }
        func fx(_ f: Double) -> Int { box_r.x + ri(Double(w) * f) }
        func fy(_ f: Double) -> Int { box_r.y + ri(Double(h) * f) }
        func rw(_ f: Double) -> Int { ri(Double(w) * f) }
        func rh(_ f: Double) -> Int { ri(Double(h) * f) }
        let wing_col: RGB3 = eq(colour, BBC_COLOURS[0]) ? (210, 210, 206) : body
        if !front {
            tyre(&buf, Rect(x: fx(0.14), y: fy(0.36), w: rw(0.17), h: rh(0.34)), clip)
            tyre(&buf, Rect(x: fx(0.69), y: fy(0.36), w: rw(0.17), h: rh(0.34)), clip)
            shade(&buf, Rect(x: fx(0.3), y: fy(0.34), w: rw(0.4), h: rh(0.5)), body, clip)
            shade(&buf, Rect(x: fx(0.4), y: fy(0.24), w: rw(0.2), h: rh(0.2)), body, clip)
            helmet(&buf, Rect(x: fx(0.42), y: fy(0.2), w: rw(0.16), h: rh(0.17)), clip)
            let gear = Rect(x: fx(0.36), y: fy(0.66), w: rw(0.28), h: rh(0.22))
            fill_rect(&buf, gear.x, gear.y, gear.w, gear.h, rgb(52, 52, 58), clip)
            fill_circle(&buf, box_r.cx, fy(0.8), Swift.max(ri(Double(Swift.min(w, h)) * 0.035), 1), rgb(230, 40, 30), clip)
            tyre(&buf, Rect(x: box_r.x, y: fy(0.42), w: rw(0.27), h: rh(0.58)), clip)
            tyre(&buf, Rect(x: fx(0.73), y: fy(0.42), w: rw(0.27), h: rh(0.58)), clip)
            fill_rect(&buf, fx(0.47), fy(0.1), rw(0.06), rh(0.2), rgb(36, 36, 40), clip)
            let wing = Rect(x: fx(0.12), y: box_r.y, w: rw(0.76), h: Swift.max(rh(0.13), 2))
            shade(&buf, wing, wing_col, clip)
            let ew = Swift.max(rw(0.04), 1)
            for ex in [wing.x, wing.right - ew] {
                fill_rect(&buf, ex, wing.y - Swift.max(wing.h / 2, 1), ew, wing.h * 2, rgb(28, 28, 30), clip)
            }
        } else {
            for ex in [box_r.x, fx(0.78)] {
                tyre(&buf, Rect(x: ex, y: fy(0.3), w: rw(0.22), h: rh(0.5)), clip)
            }
            shade(&buf, Rect(x: fx(0.38), y: fy(0.3), w: rw(0.24), h: rh(0.55)), body, clip)
            helmet(&buf, Rect(x: fx(0.41), y: fy(0.12), w: rw(0.18), h: rh(0.25)), clip)
            let wing = Rect(x: fx(0.06), y: fy(0.78), w: rw(0.88), h: Swift.max(rh(0.14), 2))
            shade(&buf, wing, wing_col, clip)
        }
    }

    static func marker(_ buf: inout [UInt32], _ spans: [(Rect, UInt8)], _ clip: Clip) {
        for (r, byte) in spans {
            var c = bbc_colour(byte)
            if eq(c, BBC_COLOURS[0]) { c = (70, 70, 74) }
            shade(&buf, r, c, clip)
        }
    }

    static func sign(_ buf: inout [UInt32], _ spans: [(Rect, UInt8)], _ kind: UInt8, _ clip: Clip) {
        // Rust's max_by_key: the last of equal largest
        var best: Rect? = nil
        for (r, _) in spans where best == nil || r.w * r.h >= best!.w * best!.h { best = r }
        guard let board = best else { return }
        for (r, byte) in spans {
            if r.x == board.x && r.y == board.y && r.w == board.w && r.h == board.h { continue }
            if r.w <= Swift.max(board.w / 5, 3) {
                fill_rect(&buf, r.x, r.y, r.w, r.h, rgb(120, 122, 128), clip)
                draw_line(&buf, r.x, r.y, r.x, r.bottom, 1, rgb(170, 172, 178), clip)
            } else {
                shade(&buf, r, bbc_colour(byte), clip)
            }
        }
        if kind == 8 {
            fill_rect(&buf, board.x, board.y, board.w, board.h, rgb(240, 240, 236), clip)
            let n = 6
            let cw = Double(board.w) / Double(n)
            let rows = Swift.max(ri(Double(n) * Double(board.h) / Double(Swift.max(board.w, 1))), 1)
            let ch = Double(board.h) / Double(rows)
            for i in 0 ..< n {
                for j in 0 ..< rows where (i + j) % 2 != 0 {
                    fill_rect(&buf, board.x + ri(Double(i) * cw), board.y + ri(Double(j) * ch),
                              Int(as_i32(cw.ceil())), Int(as_i32(ch.ceil())), rgb(20, 20, 20), clip)
                }
            }
            return
        }
        fill_rect(&buf, board.x, board.y, board.w, board.h, rgb(244, 244, 240), clip)
        let bw = Swift.max(board.h / 10, 1)
        let red = rgb(200, 30, 28)
        fill_rect(&buf, board.x, board.y, board.w, bw, red, clip)
        fill_rect(&buf, board.x, board.bottom - bw, board.w, bw, red, clip)
        fill_rect(&buf, board.x, board.y, bw, board.h, red, clip)
        fill_rect(&buf, board.right - bw, board.y, bw, board.h, red, clip)
        if board.w < 8 || board.h < 6 { return }
        let cx = Double(board.cx), cy = Double(board.cy)
        let w = Double(board.w) * 0.32
        let h = Double(board.h) * 0.3
        let t = ri((Double(board.h) / 9.0).round().max(1.0))
        let ink = rgb(20, 20, 24)
        if kind == 11 || kind == 12 {
            let d = kind == 11 ? 1.0 : -1.0
            let p0 = (ri(cx - d * w), ri(cy + h))
            let p1 = (ri(cx - d * w), ri(cy - h * 0.2))
            let p2 = (ri(cx + d * w * 0.5), ri(cy - h * 0.2))
            draw_line(&buf, p0.0, p0.1, p1.0, p1.1, t, ink, clip)
            draw_line(&buf, p1.0, p1.1, p2.0, p2.1, t, ink, clip)
            fill_polygon(&buf, [(cx + d * w * 0.5, cy - h * 0.75), (cx + d * w * 1.1, cy - h * 0.2), (cx + d * w * 0.5, cy + h * 0.35)],
                         { _ in ink }, clip)
        } else if kind == 10 {
            let p0 = (ri(cx - w * 0.3), ri(cy + h))
            let p1 = (ri(cx - w * 0.3), ri(cy + h * 0.3))
            let p2 = (ri(cx + w * 0.3), ri(cy - h * 0.1))
            let p3 = (ri(cx + w * 0.3), ri(cy - h * 0.55))
            draw_line(&buf, p0.0, p0.1, p1.0, p1.1, t, ink, clip)
            draw_line(&buf, p1.0, p1.1, p2.0, p2.1, t, ink, clip)
            draw_line(&buf, p2.0, p2.1, p3.0, p3.1, t, ink, clip)
            fill_polygon(&buf, [(cx + w * 0.3 - w * 0.45, cy - h * 0.5), (cx + w * 0.3 + w * 0.45, cy - h * 0.5), (cx + w * 0.3, cy - h * 1.1)],
                         { _ in ink }, clip)
        } else if kind == 7 {
            draw_line(&buf, ri(cx), ri(cy + h), ri(cx), ri(cy - h * 0.4), t, ink, clip)
            fill_polygon(&buf, [(cx - w * 0.45, cy - h * 0.35), (cx + w * 0.45, cy - h * 0.35), (cx, cy - h * 1.05)],
                         { _ in ink }, clip)
        }
    }

    func draw_dashboard(_ buf: inout [UInt32], _ ux: Double, _ uy: Double, _ s: Scene, _ m: Mem, _ mos_font: [UInt8], _ clip: Clip) {
        if let cockpit {
            draw_cockpit(&buf, cockpit, s, m, clip)
            return
        }
        dash_base.blit_onto(&buf, 0, 0, clip)
        // The lamp above the rev counter is lit while computer assisted steering is on
        if m[S.configAssist] & 0x80 != 0 { dash_lamp.blit_onto(&buf, 0, 0, clip) }

        // The rev needle (true revs below 30 with the engine off; the BBC's stops at 30)
        var revs = Double(m[S.revCount])
        if m[S.engineStatus] & 0x80 != 0 { revs = revs.max(30.0) }
        let a = (revs * 0.75 - 76.0).rem_euclid(152.0) * 2.0 * Double.pi / 152.0
        let px = 160.0, py = 175.0
        let length = 28.38
        let sx = a.sin(), sy = -a.cos()
        let tip_x = ri((px + length * sx) * ux)
        let tip_y = ri((py + length * sy) * uy)
        let tail_x = ri((px - length * 0.22 * sx) * ux)
        let tail_y = ri((py - length * 0.22 * sy) * uy)
        let width = ri((0.9 * ux).round().max(2.0))
        draw_line(&buf, tail_x + 2, tail_y + 3, tip_x + 2, tip_y + 3, width, rgb(0, 0, 0), clip)
        draw_line(&buf, tail_x, tail_y, tip_x, tip_y, width, rgb(242, 100, 24), clip)

        HiResRenderer.draw_mirrors(&buf, ux, uy, s, m)
        dash_glass.blit_onto(&buf, 0, 0, clip)

        // Gear number (0 R, 1 N, 2 to 6 first to fifth)
        let gear = m[S.gearNumber]
        let ch: UInt8 = gear == 0 ? 0x52 : gear == 1 ? 0x4E : 0x30 + Swift.min(gear.saturating_sub(1), 9)
        let gx = ri(280.0 * ux), gy = ri(194.0 * uy)
        draw_char_scaled(&buf, mos_font, ch, gx - 12, gy - 12, 3, rgb(22, 22, 24), clip)

        // The wheel, turned by wheel_angle at square scale, then stretched by uy/ux
        let turn_rad = wheel_angle(m).to_radians()
        blit_rotated_wheel(&buf, turn_rad, 160.0 * ux, 232.0 * uy, uy / ux, clip)
    }

    /// The cockpit rendered from the 3D car: dials, needle, mirrors, gear knob, then the wheel over them all
    private func draw_cockpit(_ buf: inout [UInt32], _ art: CockpitArt, _ s: Scene, _ m: Mem, _ clip: Clip) {
        art.base.blit_onto(&buf, 0, 0, clip)
        if m[S.configAssist] & 0x80 != 0 { art.lamp.blit_onto(&buf, 0, 0, clip) }

        // The rev needle (true revs below 30 with the engine off; the BBC's stops at 30). In a crash it falls: the game leaves it
        var revs = Double(s.fence ? s.dashboard.revs : m[S.revCount])
        if m[S.engineStatus] & 0x80 != 0 { revs = revs.max(30.0) }
        let a = (revs * 0.75 - 76.0).rem_euclid(152.0) * 2.0 * Double.pi / 152.0
        let sx = a.sin(), sy = -a.cos(), length = 28.38 * ux
        let cx = 160.0 * ux, cy = 175.0 * uy
        func needle(_ dx: Double, _ dy: Double, _ half: Double, _ r: Double, _ g: Double, _ b: Double, _ strength: Double) {
            for y in ri(cy - length - 4) ... ri(cy + length + 4) where y >= clip.1 && y < clip.3 {
                for x in ri(cx - length - 4) ... ri(cx + length + 4) {
                    let ox = Double(x) + 0.5 - cx - dx, oy = (Double(y) + 0.5 - cy - dy) * ux / uy
                    let along = ox * sx + oy * sy, off = (ox * sy - oy * sx).abs()
                    if along < -length * 0.2 || along > length { continue }
                    let wide = half * (1 - 0.55 * Swift.max(along / length, 0))
                    let cover = (wide + 0.5 - off).clamp(0, 1) * strength
                    if cover <= 0 { continue }
                    let i = y * WIN_W + x
                    buf[i] = blend_rgba(buf[i], UInt8(r), UInt8(g), UInt8(b), UInt8(cover * 255))
                }
            }
        }
        needle(2.5, 3.5, 2.6, 0, 0, 0, 0.45)
        needle(0, 0, 2.2, 246, 104, 24, 1)
        art.hub.blit_onto(&buf, 0, 0, clip)

        // Real speedometer in the left-hand bezel (replaces the decorative oil dial)
        let scx = CockpitArt.speedoCX * ux, scy = CockpitArt.speedoCY * uy
        let sr = CockpitArt.speedoR * ux
        art.speedoFace.blit_onto(&buf, ri(scx - Double(art.speedoFace.w) * 0.5), ri(scy - Double(art.speedoFace.h) * 0.5), clip)
        let spHi = Double(s.fence ? s.dashboard.speed : m[S.playerSpeedHi])
        let spLo = s.fence ? 0.0 : Double(m[S.playerSpeedLo]) / 256.0
        let mph = ((spHi + spLo) * (2.0 + 33.0 / 256.0)).clamp(0.0, 180.0)
        let sa = (-74.0 + 148.0 * (mph / 180.0)) * Double.pi / 180.0
        let ssx = sa.sin(), ssy = -sa.cos(), slen = sr * 0.85
        func speedNeedle(_ dx: Double, _ dy: Double, _ half: Double, _ r: Double, _ g: Double, _ b: Double, _ strength: Double) {
            let y0 = Swift.max(clip.1, ri(scy - slen - 4)), y1 = Swift.min(clip.3 - 1, ri(scy + slen * 0.25 + 4))
            let x0 = Swift.max(clip.0, ri(scx - slen - 4)), x1 = Swift.min(clip.2 - 1, ri(scx + slen + 4))
            if y0 > y1 || x0 > x1 { return }
            for y in y0 ... y1 {
                for x in x0 ... x1 {
                    let ox = Double(x) + 0.5 - scx - dx, oy = (Double(y) + 0.5 - scy - dy) * ux / uy
                    let along = ox * ssx + oy * ssy, off = (ox * ssy - oy * ssx).abs()
                    if along < -slen * 0.18 || along > slen { continue }
                    let wide = half * (1 - 0.55 * Swift.max(along / slen, 0))
                    let cover = (wide + 0.5 - off).clamp(0, 1) * strength
                    if cover <= 0 { continue }
                    let i = y * WIN_W + x
                    buf[i] = blend_rgba(buf[i], UInt8(r), UInt8(g), UInt8(b), UInt8(cover * 255))
                }
            }
        }
        speedNeedle(2.0, 3.0, 2.2, 0, 0, 0, 0.45)
        speedNeedle(0, 0, 1.9, 246, 104, 24, 1)
        fill_circle(&buf, ri(scx), ri(scy), ri(sr * 0.10), rgb(26, 26, 30), clip)
        fill_circle(&buf, ri(scx), ri(scy), ri(sr * 0.05), rgb(52, 52, 58), clip)

        // The mirrors: one car in each that has one, as tall as the BBC's
        let behind = Int(m[S.driversInOrder + Int(m[S.positionBehind])] & 3)
        for side in 0 ..< 2 {
            var tall = 0.0, sum = 0.0, across = 0.0
            for third in 0 ..< 3 {
                let seg = UInt8(side * 3 + third)
                guard let entry = s.mirrors[seg], let (first, last) = entry else { continue }
                let start = m[S.startMirror + Int(seg)], end = m[S.endMirror + Int(seg)]
                let lo = Double(Swift.min(start, end)), hi = Double(Swift.max(start, end))
                if hi <= lo { continue }
                let f = ((Double(Swift.max(first, last)) - lo) / (hi - lo)).clamp(0, 1) - ((Double(Swift.min(first, last)) - lo) / (hi - lo)).clamp(0, 1)
                if f < 0.05 { continue }
                tall = Swift.max(tall, f); sum += f; across += f * (Double(third) + 0.5) / 3
            }
            if sum == 0 { continue }
            let gx = (side == 0 ? 6.2 : 285.2) * ux, gy = 134.2 * uy, gw = 28.6 * ux, gh = 18.6 * uy
            cars?.drawFront(&buf, centre: gx + gw * across / sum, bottom: gy + gh * (0.62 + tall * 0.36), height: gh * tall, behind, uy / ux,
                            (ri(gx) + 1, ri(gy) + 1, ri(gx + gw) - 1, ri(gy + gh) - 1))
        }

        // Gear number (0 R, 1 N, 2 to 6 first to fifth), wrapped onto the ivory knob sphere
        let gear = m[S.gearNumber]
        let name = gear == 0 ? "R" : gear == 1 ? "N" : String(Swift.min(gear.saturating_sub(1), 9))
        art.digit(name)?.draw(&buf, 270.667 * ux, 183.833 * uy, 18.333 * ux, 18.333 * uy, clip)

        // Smooth fractional steering wheel angle (uses all 7 sub-bits of steeringLo, damped at 50 Hz)
        let targetAngle = HiResRenderer.smooth_wheel_angle(m)
        if !wheelInitialized {
            shownWheelAngle = targetAngle
            wheelInitialized = true
        } else {
            shownWheelAngle += (targetAngle - shownWheelAngle) * 0.35
            if abs(targetAngle - shownWheelAngle) < 0.02 { shownWheelAngle = targetAngle }
        }
        art.drawWheel(&buf, shownWheelAngle, ux, uy, clip)
    }

    /// Continuous steering wheel angle using the full fractional precision of steeringLo
    /// (avoids the integer-step dead spot and jumps on small thumbstick movements).
    private static func smooth_wheel_angle(_ m: Mem) -> Double {
        let lo = m[S.steeringLo]
        let aRaw = (Double(m[S.steeringHi]) * 2.0 + Double(lo & 0xFE) / 128.0).clamp(0.0, 60.0)
        let angleAt: (Int) -> Double = { a in
            let k = Swift.max(0, Swift.min(60, a))
            if k < 38 {
                return Double(k).atan2(Double(m[S.wheelPixels + k])).to_degrees()
            } else {
                let b = 76 - k
                return 90.0 - Double(b).atan2(Double(m[S.wheelPixels + b])).to_degrees()
            }
        }
        let i0 = Int(aRaw.rounded(.down))
        let frac = aRaw - Double(i0)
        let mag = angleAt(i0) * (1.0 - frac) + angleAt(Swift.min(60, i0 + 1)) * frac
        return lo & 1 != 0 ? -mag : mag
    }

    func blit_rotated_wheel(_ buf: inout [UInt32], _ angle_rad: Double, _ cx_dst: Double, _ cy_dst: Double, _ y_stretch: Double, _ clip: Clip) {
        let src = wheel_square
        let scx = Double(src.w) * 0.5
        let scy = Double(src.h) * 0.5
        let cos_a = angle_rad.cos()
        let sin_a = angle_rad.sin()
        let bound_rx = Int(as_i32((scx * cos_a.abs() + scy * sin_a.abs()).ceil()))
        let bound_ry = Int(as_i32(((scx * sin_a.abs() + scy * cos_a.abs()) * y_stretch).ceil()))
        let cxi = Int(as_i32(cx_dst)), cyi = Int(as_i32(cy_dst))
        let x0 = Swift.max(cxi - bound_rx, clip.0), x1 = Swift.min(cxi + bound_rx + 1, clip.2)
        let y0 = Swift.max(cyi - bound_ry, clip.1), y1 = Swift.min(cyi + bound_ry + 1, clip.3)
        if x0 >= x1 || y0 >= y1 { return }
        for dy in y0 ..< y1 {
            let oy = (Double(dy) - cy_dst) / y_stretch
            let row = dy * WIN_W
            for dx in x0 ..< x1 {
                let ox = Double(dx) - cx_dst
                let sx = as_isize((ox * cos_a + oy * sin_a + scx).round())
                let sy = as_isize((-ox * sin_a + oy * cos_a + scy).round())
                if sx >= 0 && sx < src.w && sy >= 0 && sy < src.h {
                    let p = (sy * src.w + sx) * 4
                    let a = src.px[p + 3]
                    if a == 0 { continue }
                    let i = row + dx
                    buf[i] = a == 255 ? rgb(src.px[p], src.px[p + 1], src.px[p + 2])
                        : blend_rgba(buf[i], src.px[p], src.px[p + 1], src.px[p + 2], a)
                }
            }
        }
    }

    static func draw_mirrors(_ buf: inout [UInt32], _ ux: Double, _ uy: Double, _ s: Scene, _ m: Mem) {
        let behind = BBC_COLOURS[Int(m[S.driversInOrder + Int(m[S.positionBehind])] & 3)]
        for seg in UInt8(0) ..< 6 {
            guard let entry = s.mirrors[seg], let (first, last) = entry else { continue }
            let start = m[S.startMirror + Int(seg)]
            let end = m[S.endMirror + Int(seg)]
            let lo = Double(Swift.min(start, end)), hi = Double(Swift.max(start, end))
            if hi <= lo { continue }
            let (gx, gy, gw, gh) = seg < 3 ? (6.2, 134.2, 28.6, 18.6) : (285.2, 134.2, 28.6, 18.6)
            let third = Double(seg < 3 ? seg : seg - 3)
            let glass = Rect(x: ri(gx * ux), y: ri(gy * uy), w: ri(gw * ux), h: ri(gh * uy))
            let f0 = ((Double(Swift.min(first, last)) - lo) / (hi - lo)).clamp(0.0, 1.0)
            let f1 = ((Double(Swift.max(first, last)) - lo) / (hi - lo)).clamp(0.0, 1.0)
            if f1 - f0 < 0.05 { continue }
            let cx = Double(glass.x) + Double(glass.w) * (third + 0.5) / 3.0
            let ch = Double(glass.h) * (f1 - f0)
            let cw = (Double(glass.w) / 3.0 * 1.4).min(ch * 2.0)
            let bottom = Double(glass.y) + Double(glass.h) * (0.55 + (f1 - f0) * 0.45)
            let car = Rect(x: ri(cx - cw * 0.5), y: ri(bottom - ch), w: ri(cw.round().max(1.0)), h: ri(ch.round().max(1.0)))
            car_art(&buf, car, behind, true, (glass.x, glass.y, glass.right, glass.bottom))
        }
    }

    /// Classic F3/F1 starting-lights gantry for Hi-Res mode, driven directly by the BBC's
    /// `raceStarted` / `raceStarting` countdown (which `ShowStartingLights` writes only to the
    /// Classic dashboard bitmap). Hidden outside a race start and once lights go out.
    static func draw_starting_lights(_ buf: inout [UInt32], _ m: Mem, _ mos_font: [UInt8], _ clip: Clip, hud: HiResHUD? = nil) {
        let raceStarted = m[S.raceStarted]
        let rs = m[S.raceStarting]
        guard raceStarted & 0x80 != 0, rs != 0 else { return }

        let litCount: Int
        let lampRGB: (UInt8, UInt8, UInt8)
        let coreRGB: (UInt8, UInt8, UInt8)
        let caption: String
        let captionCol: (CGFloat, CGFloat, CGFloat)
        let borderCol: (CGFloat, CGFloat, CGFloat, CGFloat)

        if rs == 128 {
            litCount = 0
            lampRGB = (0, 0, 0)
            coreRGB = (0, 0, 0)
            caption = "START ENGINE: T / Y"
            captionCol = (0.99, 0.88, 0.38)
            borderCol = (0.99, 0.88, 0.38, 0.45)
        } else if rs >= 192 {
            // Progressive 1 -> 5 red lamps across 240 -> 192
            let elapsed = Swift.max(0, 240 - Int(rs))
            litCount = Swift.min(5, Swift.max(1, (elapsed * 5) / 48 + 1))
            lampRGB = (248, 36, 26)
            coreRGB = (255, 168, 128)
            caption = "HOLD"
            captionCol = (1.0, 0.50, 0.46)
            borderCol = (1.0, 0.36, 0.30, 0.55)
        } else if rs >= 160 {
            litCount = 5
            lampRGB = (252, 184, 18)
            coreRGB = (255, 242, 152)
            caption = "GET SET"
            captionCol = (1.0, 0.86, 0.36)
            borderCol = (1.0, 0.78, 0.20, 0.55)
        } else {
            litCount = 5
            lampRGB = (30, 228, 76)
            coreRGB = (182, 255, 198)
            caption = "GO!"
            captionCol = (0.50, 1.0, 0.62)
            borderCol = (0.28, 0.92, 0.44, 0.60)
        }

        let gw = 318, gh = 62
        let gx = (WIN_W - gw) / 2
        let gy = 66

        // Soft drop shadow
        fill_round_rect_alpha(&buf, gx + 2, gy + 5, gw, gh, 12, 0, 0, 0, 115, clip)
        // Outer metallic bevel border
        fill_round_rect_alpha(&buf, gx, gy, gw, gh, 11, 78, 84, 94, 245, clip)
        // Inner dark graphite gantry body
        fill_round_rect_alpha(&buf, gx + 2, gy + 2, gw - 4, gh - 4, 9, 24, 26, 30, 248, clip)
        // Subtle top highlight stripe along housing
        fill_round_rect_alpha(&buf, gx + 10, gy + 3, gw - 20, 3, 2, 130, 138, 150, 90, clip)

        // Five circular lamp housings
        let pitch = 56
        let cy = gy + gh / 2
        let startCX = WIN_W / 2 - 2 * pitch
        for i in 0 ..< 5 {
            let cx = startCX + i * pitch
            // Dark rubber surround bezel
            fill_circle_aa(&buf, Double(cx), Double(cy), 22.0, 12, 13, 16, 1.0, clip)
            fill_circle_aa(&buf, Double(cx), Double(cy), 20.0, 46, 50, 56, 1.0, clip)
            if i < litCount {
                // Soft outer bloom halo
                draw_radial_glow(&buf, Double(cx), Double(cy), 34.0, lampRGB.0, lampRGB.1, lampRGB.2, 0.42, clip)
                // Main lit lens
                fill_circle_aa(&buf, Double(cx), Double(cy), 17.5, lampRGB.0, lampRGB.1, lampRGB.2, 1.0, clip)
                // Hot inner core
                draw_radial_glow(&buf, Double(cx), Double(cy - 1), 13.0, coreRGB.0, coreRGB.1, coreRGB.2, 0.85, clip)
                // Top-left glass specular glint
                fill_circle_aa(&buf, Double(cx) - 5.5, Double(cy) - 6.0, 3.6, 255, 255, 255, 0.52, clip)
            } else {
                // Unlit smoked glass lens
                fill_circle_aa(&buf, Double(cx), Double(cy), 17.5, 32, 34, 38, 1.0, clip)
                fill_circle_aa(&buf, Double(cx), Double(cy), 14.0, 22, 24, 28, 0.8, clip)
                fill_circle_aa(&buf, Double(cx) - 5.5, Double(cy) - 6.0, 3.2, 145, 152, 164, 0.28, clip)
            }
        }

        // Crisp modern caption pill beneath the gantry (matches top HUD bar)
        if let hud {
            hud.drawGantryCaption(&buf, text: caption, color: captionCol, borderColor: borderCol, topY: gy + gh + 6, clip: clip)
        } else {
            let scale = 2
            let textW = caption.utf8.count * 8 * scale
            let pillPadX = 12, pillH = 24
            let pillW = textW + pillPadX * 2
            let pillX = (WIN_W - pillW) / 2
            let pillY = gy + gh + 8
            fill_round_rect_alpha(&buf, pillX, pillY, pillW, pillH, 6, 14, 16, 22, 195, clip)
            let tx = pillX + pillPadX
            let ty = pillY + (pillH - 8 * scale) / 2
            let colU32 = rgb(UInt8(captionCol.0 * 255), UInt8(captionCol.1 * 255), UInt8(captionCol.2 * 255))
            var curX = tx
            for b in caption.utf8 {
                draw_char_scaled(&buf, mos_font, b, curX, ty, scale, colU32, clip)
                curX += 8 * scale
            }
        }
    }

    static func draw_text(_ buf: inout [UInt32], _ ux: Double, _ uy: Double, _ s: Scene, _ mos_font: [UInt8], _ clip: Clip, edged: Bool = false) {
        let rows = Array(Set(s.text.keys.map { $0.y })).sorted()
        let col_rgb = rgb_arr(TEXT_COL)
        for (i, row) in rows.prefix(2).enumerated() {
            let py = ri((2.0 + 10.0 * Double(i)) * uy)
            for col in UInt8(0) ..< 40 {
                let code = s.text[TextPos(x: col, y: row)] ?? 0x20
                if (32 ..< 127).contains(code) && code != 0x20 {
                    let px = ri((4.0 + Double(col) * 7.8) * ux)
                    // Trees and white roofs pass behind it: a dark edge keeps it readable
                    if edged {
                        for (dx, dy) in [(-1, 0), (1, 0), (0, -1), (0, 1), (2, 2)] {
                            draw_char_scaled(&buf, mos_font, code, px + dx, py + dy, 2, rgb(24, 30, 44), clip)
                        }
                    }
                    draw_char_scaled(&buf, mos_font, code, px, py, 2, col_rgb, clip)
                }
            }
        }
    }
}

func draw_char_scaled(_ buf: inout [UInt32], _ mos_font: [UInt8], _ ch: UInt8, _ dx: Int, _ dy: Int, _ scale: Int, _ col: UInt32, _ clip: Clip) {
    if !(32 ..< 127).contains(ch) { return }
    let base = (Int(ch) - 32) * 8
    for row_idx in 0 ..< 8 {
        let bits = mos_font[base + row_idx]
        for bit in 0 ..< 8 where bits & (0x80 >> UInt8(bit)) != 0 {
            fill_rect(&buf, dx + bit * scale, dy + row_idx * scale, scale, scale, col, clip)
        }
    }
}

func fill_rect(_ buf: inout [UInt32], _ x: Int, _ y: Int, _ w: Int, _ h: Int, _ col: UInt32, _ clip: Clip) {
    let x0 = Swift.max(x, clip.0), y0 = Swift.max(y, clip.1)
    let x1 = Swift.min(x + w, clip.2), y1 = Swift.min(y + h, clip.3)
    if x0 >= x1 || y0 >= y1 { return }
    for py in y0 ..< y1 {
        let row = py * WIN_W
        for i in row + x0 ..< row + x1 { buf[i] = col }
    }
}

func fill_circle(_ buf: inout [UInt32], _ cx: Int, _ cy: Int, _ r: Int, _ col: UInt32, _ clip: Clip) {
    let r2 = r * r
    if r < 0 { return }
    for dy in -r ... r {
        let py = cy + dy
        if py < clip.1 || py >= clip.3 { continue }
        let row = py * WIN_W
        for dx in -r ... r where dx * dx + dy * dy <= r2 {
            let px = cx + dx
            if px >= clip.0 && px < clip.2 { buf[row + px] = col }
        }
    }
}

private func fill_circle_aa(_ buf: inout [UInt32], _ cx: Double, _ cy: Double, _ r: Double, _ cr: UInt8, _ cg: UInt8, _ cb: UInt8, _ opacity: Double, _ clip: Clip) {
    let y0 = Swift.max(clip.1, Int((cy - r - 1.5).rounded(.down)))
    let y1 = Swift.min(clip.3 - 1, Int((cy + r + 1.5).rounded(.up)))
    let x0 = Swift.max(clip.0, Int((cx - r - 1.5).rounded(.down)))
    let x1 = Swift.min(clip.2 - 1, Int((cx + r + 1.5).rounded(.up)))
    if y0 > y1 || x0 > x1 { return }
    for py in y0 ... y1 {
        let dy = Double(py) + 0.5 - cy
        let dy2 = dy * dy
        let row = py * WIN_W
        for px in x0 ... x1 {
            let dx = Double(px) + 0.5 - cx
            let dist = (dx * dx + dy2).squareRoot()
            let cov = (r + 0.5 - dist).clamp(0.0, 1.0) * opacity
            if cov <= 0 { continue }
            let a = UInt8((cov * 255.0).rounded().clamp(0.0, 255.0))
            if a == 0 { continue }
            let i = row + px
            buf[i] = a == 255 ? rgb(cr, cg, cb) : blend_rgba(buf[i], cr, cg, cb, a)
        }
    }
}

private func draw_radial_glow(_ buf: inout [UInt32], _ cx: Double, _ cy: Double, _ r: Double, _ cr: UInt8, _ cg: UInt8, _ cb: UInt8, _ peak: Double, _ clip: Clip) {
    let y0 = Swift.max(clip.1, Int((cy - r).rounded(.down)))
    let y1 = Swift.min(clip.3 - 1, Int((cy + r).rounded(.up)))
    let x0 = Swift.max(clip.0, Int((cx - r).rounded(.down)))
    let x1 = Swift.min(clip.2 - 1, Int((cx + r).rounded(.up)))
    if y0 > y1 || x0 > x1 { return }
    let invR = 1.0 / r
    for py in y0 ... y1 {
        let dy = Double(py) + 0.5 - cy
        let dy2 = dy * dy
        let row = py * WIN_W
        for px in x0 ... x1 {
            let dx = Double(px) + 0.5 - cx
            let t = (dx * dx + dy2).squareRoot() * invR
            if t >= 1.0 { continue }
            let fall = (1.0 - t)
            let a = UInt8((fall * fall * peak * 255.0).rounded().clamp(0.0, 255.0))
            if a == 0 { continue }
            let i = row + px
            buf[i] = blend_rgba(buf[i], cr, cg, cb, a)
        }
    }
}

private func fill_round_rect_alpha(_ buf: inout [UInt32], _ x: Int, _ y: Int, _ w: Int, _ h: Int, _ radius: Int, _ cr: UInt8, _ cg: UInt8, _ cb: UInt8, _ alpha: UInt8, _ clip: Clip) {
    let x0 = Swift.max(x, clip.0), y0 = Swift.max(y, clip.1)
    let x1 = Swift.min(x + w, clip.2), y1 = Swift.min(y + h, clip.3)
    if x0 >= x1 || y0 >= y1 { return }
    let r = Double(Swift.min(radius, Swift.min(w, h) / 2))
    let lx = Double(x) + r, rx = Double(x + w) - r
    let ty = Double(y) + r, by = Double(y + h) - r
    for py in y0 ..< y1 {
        let fy = Double(py) + 0.5
        let dy: Double = fy < ty ? ty - fy : (fy > by ? fy - by : 0.0)
        let row = py * WIN_W
        for px in x0 ..< x1 {
            let fx = Double(px) + 0.5
            let dx: Double = fx < lx ? lx - fx : (fx > rx ? fx - rx : 0.0)
            var a = alpha
            if dx > 0 && dy > 0 {
                let cov = (r + 0.5 - (dx * dx + dy * dy).squareRoot()).clamp(0.0, 1.0)
                if cov <= 0 { continue }
                a = UInt8((Double(alpha) * cov).rounded())
            }
            if a == 0 { continue }
            let i = row + px
            buf[i] = a == 255 ? rgb(cr, cg, cb) : blend_rgba(buf[i], cr, cg, cb, a)
        }
    }
}

func fill_ellipse(_ buf: inout [UInt32], _ r: Rect, _ col: UInt32, _ clip: Clip) {
    let rx = (Double(r.w) * 0.5).max(0.5)
    let ry = (Double(r.h) * 0.5).max(0.5)
    let cx = Double(r.x) + rx
    let cy = Double(r.y) + ry
    let y0 = Swift.max(r.y, clip.1), y1 = Swift.min(r.bottom, clip.3)
    let x0 = Swift.max(r.x, clip.0), x1 = Swift.min(r.right, clip.2)
    if y0 >= y1 || x0 >= x1 { return }
    for py in y0 ..< y1 {
        let ny = (Double(py) + 0.5 - cy) / ry
        let ny2 = ny * ny
        if ny2 > 1.0 { continue }
        let row = py * WIN_W
        for px in x0 ..< x1 {
            let nx = (Double(px) + 0.5 - cx) / rx
            if nx * nx + ny2 <= 1.0 { buf[row + px] = col }
        }
    }
}

func draw_line(_ buf: inout [UInt32], _ x0: Int, _ y0: Int, _ x1: Int, _ y1: Int, _ width: Int, _ col: UInt32, _ clip: Clip) {
    let dx = Double(x1 - x0)
    let dy = Double(y1 - y0)
    let steps = Int(as_i32(dx.abs().max(dy.abs()).ceil().max(1.0)))
    let r = Swift.max(width / 2, 0)
    for s in 0 ... steps {
        let t = Double(s) / Double(steps)
        let x = ri(Double(x0) + dx * t)
        let y = ri(Double(y0) + dy * t)
        if r == 0 {
            if x >= clip.0 && x < clip.2 && y >= clip.1 && y < clip.3 { buf[y * WIN_W + x] = col }
        } else {
            fill_circle(&buf, x, y, r, col, clip)
        }
    }
}

func fill_polygon(_ buf: inout [UInt32], _ pts: [(Double, Double)], _ col_fn: (Int) -> UInt32, _ clip: Clip) {
    if pts.count < 3 { return }
    var min_y = Double.infinity
    var max_y = -Double.infinity
    for (_, y) in pts {
        min_y = min_y.min(y)
        max_y = max_y.max(y)
    }
    let y0 = Swift.max(Int(as_i32(min_y.floor())), clip.1)
    let y1 = Swift.min(Int(as_i32(max_y.ceil())), clip.3 - 1)
    if y0 > y1 { return }
    let n = pts.count
    var xs: [Double] = []
    xs.reserveCapacity(8)
    for py in y0 ... y1 {
        let fy = Double(py) + 0.5
        xs.removeAll(keepingCapacity: true)
        for i in 0 ..< n {
            let (x0, y0p) = pts[i]
            let (x1, y1p) = pts[(i + 1) % n]
            if (y0p <= fy && y1p > fy) || (y1p <= fy && y0p > fy) {
                xs.append(x0 + (fy - y0p) * (x1 - x0) / (y1p - y0p))
            }
        }
        if xs.count < 2 { continue }
        xs.sort()
        let col = col_fn(py)
        let row = py * WIN_W
        var k = 0
        while k + 1 < xs.count {
            let sx0 = Swift.max(Int(as_i32(xs[k].ceil())), clip.0)
            let sx1 = Swift.min(Int(as_i32(xs[k + 1].floor())), clip.2 - 1)
            if sx0 <= sx1 { for i in row + sx0 ... row + sx1 { buf[i] = col } }
            k += 2
        }
    }
}

// MARK: The first Hi-Res engine (from PYTHON/hires/engine_sound.py), kept for the trace; the app
// plays PulseEngine

private let SYNTH_RATE = 22050.0
private let MIN_RPM = 700.0
private let MAX_RPM = 11000.0
private let BANDS = 26

private let RESONANCES: [(Double, Double, Double, Double)] = [
    (95.0, 0.90, 1.00, 60.0), (210.0, 1.00, 0.70, 95.0), (430.0, 0.80, 0.34, 150.0),
    (880.0, 0.62, 0.16, 260.0), (1750.0, 0.40, 0.07, 420.0), (3100.0, 0.22, 0.03, 700.0),
]
private let CYLINDERS: [(Double, Double)] = [(1.00, 0.000), (0.84, 0.012), (0.95, -0.006), (0.78, 0.009)]

private func band_rpm(_ i: Int) -> Double {
    MIN_RPM * (MAX_RPM / MIN_RPM).powf(Double(i) / Double(BANDS - 1))
}

private func make_table(_ rpm: Double, _ load: Bool) -> [Double] {
    let cycle = 120.0 / rpm
    let n = as_usize((cycle * SYNTH_RATE).round().max(64.0))
    let firing = cycle / 4.0
    var table = [Double](repeating: 0.0, count: n)
    let brightness = (rpm / 6500.0).min(1.0)
    for (cyl, (strength, late)) in CYLINDERS.enumerated() {
        let t0 = (Double(cyl) + late) * firing
        for back in 0 ..< 3 {
            let start = t0 - Double(back) * cycle
            for (f, on_level, off_level, decay) in RESONANCES {
                var level = (load ? on_level : off_level) * strength
                if f > 600.0 { level *= load ? 0.35 + 0.65 * brightness : 0.5 }
                if level * (-decay * Double(back) * cycle).exp() < 0.002 { continue }
                let w = 2.0 * Double.pi * f
                for i in 0 ..< n {
                    let t = Double(i) / SYNTH_RATE - start
                    if t < 0.0 { continue }
                    let e = (-decay * t).exp()
                    if e < 0.001 { break }
                    table[i] += level * e * (w * t).sin()
                }
            }
        }
        let width = firing * (load ? 0.30 : 0.45)
        for i in 0 ..< n {
            let t = (Double(i) / SYNTH_RATE - t0).rem_euclid(cycle)
            if t < width {
                let s = (Double.pi * t / width).sin()
                table[i] += strength * (load ? 1.1 : 0.7) * s * s
            } else if t < width * 2.4 {
                let u = (t - width) / (width * 1.4)
                table[i] -= strength * 0.45 * (Double.pi * u).sin()
            }
        }
    }
    var sum = 0.0
    for v in table { sum += v }
    let mean = sum / Double(n)
    var peak = 0.0
    for v in table { peak = peak.max((v - mean).abs()) }
    peak = peak.max(1.0)
    return table.map { ($0 - mean) / peak }
}

private func make_noise() -> [Double] {
    let n = as_usize(1.5 * SYNTH_RATE)
    var rng_state: UInt32 = 7
    var out: [Double] = []
    out.reserveCapacity(n)
    var low = 0.0, slow = 0.0
    for _ in 0 ..< n {
        rng_state = rng_state &* 1664525 &+ 1013904223
        let x = (Double(rng_state) / Double(UInt32.max)) * 2.0 - 1.0
        low += 0.35 * (x - low)
        slow += 0.02 * (low - slow)
        out.append(low - slow)
    }
    var peak = 0.0
    for v in out { peak = peak.max(v.abs()) }
    peak = peak.max(1.0)
    return out.map { $0 / peak }
}

public final class EngineSynth {
    let on: [[Double]]
    let off: [[Double]]
    let noise: [Double]
    var phase = 0.0
    var noise_pos = 0
    public var target_rpm = 0.0
    public var target_throttle = 0.0
    public var active = false
    /// The starter motor is turning the engine over (heard while active)
    public var starter_on = false
    let starter = StarterSynth()
    var firing_gain: [Double] = [1.0, 1.0, 1.0, 1.0]
    var rng: UInt32 = 11

    public init() {
        on = (0 ..< BANDS).map { make_table(band_rpm($0), true) }
        off = (0 ..< BANDS).map { make_table(band_rpm($0), false) }
        noise = make_noise()
    }

    public func next_sample(_ sample_rate: Double) -> Float {
        let crank = active ? starter.next_sample(starter_on, sample_rate) : 0.0
        if !active || target_rpm <= 150.0 { return Float(crank) }
        let r = target_rpm.clamp(MIN_RPM * 0.6, MAX_RPM)
        let th = target_throttle.clamp(0.0, 1.0)
        let span = (MAX_RPM / MIN_RPM).ln()
        let b = ((r.max(MIN_RPM) / MIN_RPM).ln() / span) * Double(BANDS - 1)
        let b0 = Swift.min(as_usize(b), BANDS - 2)
        let bf = b >= Double(BANDS - 1) ? 1.0 : b - Double(b0)

        let p_old = phase
        phase += r / (120.0 * sample_rate)
        if phase >= 1.0 { phase -= 1.0 }
        let q = Swift.min(as_usize(phase * 4.0), 3)
        if q != Swift.min(as_usize(p_old * 4.0), 3) {
            rng = rng &* 1664525 &+ 1013904223
            let u = (Double(rng) / Double(UInt32.max)) * 2.0 - 1.0
            firing_gain[q] = 1.0 + u * 0.09 * (1.3 - th)
        }
        let t0 = on[b0], t1 = on[b0 + 1], u0 = off[b0], u1 = off[b0 + 1]
        let loaded = t0[as_usize(phase * Double(t0.count)) % t0.count] * (1.0 - bf)
            + t1[as_usize(phase * Double(t1.count)) % t1.count] * bf
        let coast = u0[as_usize(phase * Double(u0.count)) % u0.count] * (1.0 - bf)
            + u1[as_usize(phase * Double(u1.count)) % u1.count] * bf
        var s = (loaded * th + coast * (1.0 - th) * 0.55) * firing_gain[q]

        noise_pos = (noise_pos + 1) % noise.count
        let breath = 0.55 + 0.45 * (phase * 8.0 * Double.pi).sin()
        s += noise[noise_pos] * breath * (0.05 + 0.22 * th) * (0.35 + 0.65 * (r / 7000.0).min(1.0))
        let level = (0.34 + 0.66 * th) * (0.55 + 0.45 * (r / 6000.0).min(1.0))
        let out = Foundation.tanh(s * level * (1.5 + 1.3 * th)) * 0.35 + crank
        return Float(out)
    }
}

/// The starter motor (see hires/engine_sound.py's StarterSynth): the solenoid's
/// clack, the motor spinning up with the pinion's whine and the commutator's
/// buzz, the crank labouring at each compression, and a puff from the exhaust.
final class StarterSynth {
    var spin = 0.0, crank = 0.0, mesh = 0.0, comm = 0.0
    var engaged = false
    var clack = 0.0, clack_level = 0.0, clack_t = 0.0
    var puff = 0.0, puff_phase = 0.0
    var strength = 1.0
    var hp = 0.0
    var rng: UInt32 = 7

    static let CRANK_RPM = 250.0
    static let RING_RATIO = 13.0
    static let PINION_TEETH = 9.0
    static let COMMUTATOR = 24.0
    static let SPIN_UP = 0.12
    static let SPIN_DOWN = 0.07
    static let LEVEL = 0.6 * 0.35 / (21000.0 / 32768.0)

    func uniform(_ lo: Double, _ hi: Double) -> Double {
        rng = rng &* 1664525 &+ 1013904223
        return lo + (hi - lo) * (Double(rng) / Double(UInt32.max))
    }

    func next_sample(_ active: Bool, _ rate: Double) -> Double {
        let two_pi = 2.0 * Double.pi
        if active && !engaged {
            (clack, clack_level, clack_t) = (1.0, 1.0, 0.0)
        } else if engaged && !active {
            (clack, clack_level, clack_t) = (1.0, 0.55, 0.0)
        }
        engaged = active
        if active {
            spin = (spin + (1.15 - spin) / (StarterSynth.SPIN_UP * rate)).min(1.0)
        } else {
            spin = (spin - 1.0 / (StarterSynth.SPIN_DOWN * rate)).max(0.0)
        }
        if spin == 0.0 && clack < 0.002 && puff < 0.002 { return 0.0 }
        let c_old = (crank * 2.0).truncatingRemainder(dividingBy: 1.0)
        let load = (Double.pi * c_old).sin().max(0.0).powi(3) * strength
        let speed = spin * (1.0 - 0.38 * load)
        crank = (crank + speed * StarterSynth.CRANK_RPM / 60.0 / rate).truncatingRemainder(dividingBy: 1.0)
        let c = (crank * 2.0).truncatingRemainder(dividingBy: 1.0)
        if c < c_old { strength = 1.0 + uniform(-0.15, 0.12) }
        if c_old < 0.55 && 0.55 <= c && spin > 0.3 { puff = 1.0 }
        let motor_hz = speed * StarterSynth.CRANK_RPM / 60.0 * StarterSynth.RING_RATIO
        mesh = (mesh + motor_hz * StarterSynth.PINION_TEETH / rate).truncatingRemainder(dividingBy: 1.0)
        comm = (comm + motor_hz * StarterSynth.COMMUTATOR / rate).truncatingRemainder(dividingBy: 1.0)
        let m = two_pi * mesh
        let whine = m.sin() + 0.45 * (2.0 * m + 0.3).sin() + 0.2 * (3.0 * m + 1.1).sin()
        let buzz = comm < 0.5 ? 1.0 : -1.0
        let white = uniform(-1.0, 1.0)
        hp = 0.6 * hp + 0.4 * white
        let rattle = white - hp
        let level = spin * (0.55 + 0.6 * load)
        var s = level * (0.30 * whine + 0.06 * buzz + 0.16 * rattle)
        s += spin * load * 0.35 * (two_pi * crank * 2.0 * 6.0).sin()
        if puff > 0.002 {
            puff_phase += 82.0 / rate
            s += puff * (0.45 * (two_pi * puff_phase).sin() + 0.25 * hp)
            puff *= (-1.0 / (0.07 * rate)).exp()
        }
        if clack > 0.002 {
            clack_t += 1.0 / rate
            s += clack * clack_level * (0.7 * white + 0.5 * (two_pi * 1900.0 * clack_t).sin())
            clack *= (-1.0 / (0.012 * rate)).exp()
        }
        return Foundation.tanh(s * 1.4) * StarterSynth.LEVEL
    }
}
