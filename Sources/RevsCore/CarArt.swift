// The pictures rendered from the 3D car: the other drivers' cars and the
// cockpit. Pixels are kept premultiplied, and each picture in a run of
// halved sizes, so that a far-off car shrinks cleanly. Made by
// tools/cockpit_art (render.sh).

import Foundation

private let PIC_H = GAME_H

struct Sprite {
    private var levels: [(w: Int, h: Int, px: [Float])] = []

    init(_ im: RgbaImage) {
        var px = [Float](repeating: 0, count: im.w * im.h * 4)
        for i in 0 ..< im.w * im.h {
            let a = Float(im.px[i * 4 + 3]) / 255
            for c in 0 ..< 3 { px[i * 4 + c] = Float(im.px[i * 4 + c]) * a }
            px[i * 4 + 3] = a
        }
        levels.append((im.w, im.h, px))
        while let l = levels.last, l.w > 8, l.h > 8 {
            let w = l.w / 2, h = l.h / 2
            var q = [Float](repeating: 0, count: w * h * 4)
            for y in 0 ..< h {
                for x in 0 ..< w {
                    for c in 0 ..< 4 {
                        let i = (y * 2 * l.w + x * 2) * 4 + c, j = i + l.w * 4
                        q[(y * w + x) * 4 + c] = (l.px[i] + l.px[i + 4] + l.px[j] + l.px[j + 4]) / 4
                    }
                }
            }
            levels.append((w, h, q))
        }
    }

    /// The picture's height for a width of 1
    var aspect: Double { Double(levels[0].h) / Double(levels[0].w) }

    /// Draws it to fill the rectangle, turned about (cx, cy) by `turn` radians in a picture whose upright scale is `stretch`
    func draw(_ buf: inout [UInt32], _ x: Double, _ y: Double, _ w: Double, _ h: Double, _ clip: Clip,
              turn: Double = 0, cx: Double = 0, cy: Double = 0, stretch: Double = 1, strength: Float = 1) {
        let l = levels.last { Double($0.w) >= w && Double($0.h) >= h } ?? levels[0]
        let grow = turn == 0 ? 0 : 24
        let x0 = Swift.max(Int(x.rounded(.down)) - grow, clip.0), x1 = Swift.min(Int((x + w).rounded(.up)) + grow, clip.2)
        let y0 = Swift.max(Int(y.rounded(.down)) - grow, clip.1), y1 = Swift.min(Int((y + h).rounded(.up)) + grow, clip.3)
        if x0 >= x1 || y0 >= y1 || w <= 0 || h <= 0 { return }
        let kx = Double(l.w) / w, ky = Double(l.h) / h
        let ca = Foundation.cos(turn), sa = Foundation.sin(turn)
        l.px.withUnsafeBufferPointer { p in
            @inline(__always) func at(_ xx: Int, _ yy: Int, _ c: Int) -> Float {
                xx < 0 || yy < 0 || xx >= l.w || yy >= l.h ? 0 : p[(yy * l.w + xx) * 4 + c]
            }
            for dy in y0 ..< y1 {
                for dx in x0 ..< x1 {
                    var px = Double(dx) + 0.5, py = Double(dy) + 0.5
                    if turn != 0 {
                        let ox = px - cx, oy = (py - cy) / stretch
                        px = cx + ox * ca + oy * sa
                        py = cy + (-ox * sa + oy * ca) * stretch
                    }
                    let fx = (px - x) * kx - 0.5, fy = (py - y) * ky - 0.5
                    let ix = Int(fx.rounded(.down)), iy = Int(fy.rounded(.down))
                    if ix < -1 || iy < -1 || ix >= l.w || iy >= l.h { continue }
                    let tx = Float(fx - Double(ix)), ty = Float(fy - Double(iy))
                    @inline(__always) func mix(_ c: Int) -> Float {
                        (at(ix, iy, c) * (1 - tx) + at(ix + 1, iy, c) * tx) * (1 - ty)
                            + (at(ix, iy + 1, c) * (1 - tx) + at(ix + 1, iy + 1, c) * tx) * ty
                    }
                    let a = mix(3) * strength
                    if a < 0.004 { continue }
                    let i = dy * WIN_W + dx, d = buf[i], k = 1 - a
                    let r = mix(0) * strength + Float((d >> 16) & 255) * k
                    let g = mix(1) * strength + Float((d >> 8) & 255) * k
                    let b = mix(2) * strength + Float(d & 255) * k
                    buf[i] = rgb(UInt8(Swift.min(r.rounded(), 255)), UInt8(Swift.min(g.rounded(), 255)), UInt8(Swift.min(b.rounded(), 255)))
                }
            }
        }
    }
}

/// The other drivers' cars, in the game's four driver colours
final class CarArt {
    private let rear = (0 ..< 4).map { Sprite(RgbaImage.resource("car_rear_\($0)")) }
    private let front = (0 ..< 4).map { Sprite(RgbaImage.resource("car_front_\($0)")) }

    /// On the track: as wide as the BBC's car, standing where it stands, in the 3D car's own proportions
    func drawRear(_ buf: inout [UInt32], _ box: Rect, _ colour: Int, _ yx: Double, _ clip: Clip) {
        let s = rear[colour & 3], shape = s.aspect * yx
        var w = Double(box.w), x = Double(box.x)
        let whole = Double(box.h) / 0.485   // the BBC's car is about this wide for its height
        if whole > w * 1.2 {                // cut off by the edge of the picture: keep it whole, the rest is out of sight
            if box.x <= 2 { x = Double(box.right) - whole; w = whole } else if box.right >= WIN_W - 2 { w = whole }
        }
        s.draw(&buf, x, Double(box.bottom) - w * shape, w, w * shape, clip)
    }

    /// In a mirror
    func drawFront(_ buf: inout [UInt32], centre: Double, bottom: Double, height: Double, _ colour: Int, _ yx: Double, _ clip: Clip) {
        let s = front[colour & 3], w = height / (s.aspect * yx)
        s.draw(&buf, centre - w / 2, bottom - height, w, height, clip)
    }
}

/// The view from the driver's seat
final class CockpitArt {
    static let step = 6, most = 72
    let base = RgbaImage.resource("cockpit_base").scaled_bilinear(WIN_W, PIC_H)
    let hub = RgbaImage.resource("cockpit_hub").scaled_bilinear(WIN_W, PIC_H)
    let lamp = RgbaImage.resource("cockpit_lamp").scaled_bilinear(WIN_W, PIC_H)
    /// Speedometer dial face fitted inside the left-hand chrome bezel (replaces decorative oil gauge)
    static let speedoCX = 99.098, speedoCY = 206.409, speedoR = 25.830
    let speedoFace: RgbaImage = {
        let d = Swift.max(Int((speedoR * 2.0 * Double(WIN_W) / 320.0).rounded()), 1)
        return RgbaImage.resource("speedo_face").scaled_bilinear(d, d)
    }()
    private let wheel = stride(from: -most, through: most, by: step).map { Sprite(RgbaImage.resource("cockpit_wheel_\($0 + most)")) }

    private let digits = Dictionary(uniqueKeysWithValues: ["R", "N", "1", "2", "3", "4", "5"].map { ($0, Sprite(RgbaImage.resource("gear_\($0)"))) })
    func digit(_ name: String) -> Sprite? { digits[name] }

    /// The wheel: the nearest rendered position, turned the rest of the way
    func drawWheel(_ buf: inout [UInt32], _ degrees: Double, _ ux: Double, _ uy: Double, _ clip: Clip) {
        let at = ((degrees + Double(Self.most)) / Double(Self.step)).clamp(0, Double(wheel.count - 1))
        let i = Swift.min(Int(at), wheel.count - 2)
        let k = at - Double(i) < 0.5 ? i : i + 1
        let rest = (degrees - Double(k * Self.step - Self.most)) * Double.pi / 180
        wheel[k].draw(&buf, 55 * ux, 118 * uy, 210 * ux, 90 * uy, clip, turn: rest == 0 ? 1e-9 : rest, cx: 160 * ux, cy: 232 * uy, stretch: uy / ux)
    }
}
