import AppKit
import BBCIconMask
import CoreGraphics

/// Renders the `1024×1024` macOS App Icon (`RevsApp --icon <file.png>`):
/// High horizon Silverstone straightaway, lush grass & kerbs, bright British sky,
/// and a sleek shaded scarlet-and-white Formula 3 racing car — zero 3-colour bar.
enum Icon {
    private static func col(_ r: CGFloat, _ g: CGFloat, _ b: CGFloat, _ a: CGFloat = 1.0) -> CGColor {
        CGColor(red: r / 255.0, green: g / 255.0, blue: b / 255.0, alpha: a)
    }

    private static func linearGrad(
        _ ctx: CGContext, _ cs: CGColorSpace, _ colors: [CGColor], _ locs: [CGFloat],
        from a: CGPoint, to b: CGPoint
    ) {
        if let g = CGGradient(colorsSpace: cs, colors: colors as CFArray, locations: locs) {
            ctx.drawLinearGradient(g, start: a, end: b, options: [.drawsBeforeStartLocation, .drawsAfterEndLocation])
        }
    }

    private static func radialGrad(
        _ ctx: CGContext, _ cs: CGColorSpace, _ colors: [CGColor], _ locs: [CGFloat],
        center: CGPoint, radius: CGFloat
    ) {
        if let g = CGGradient(colorsSpace: cs, colors: colors as CFArray, locations: locs) {
            ctx.drawRadialGradient(g, startCenter: center, startRadius: 0, endCenter: center, endRadius: radius, options: [])
        }
    }

    static func write(to path: String) {
        let cs = CGColorSpace(name: CGColorSpace.sRGB)!
        BBCIconMask.render(to: URL(fileURLWithPath: path), backgroundColor: col(20, 68, 158)) { ctx, rect in
            let cx = rect.midX
            let horizonY = rect.minY + rect.height * 0.60

            // 1. Bright British Sky (upper 40%)
            ctx.saveGState()
            ctx.clip(to: CGRect(x: rect.minX, y: horizonY, width: rect.width, height: rect.maxY - horizonY))
            linearGrad(
                ctx, cs,
                [col(18, 72, 178), col(54, 128, 224), col(138, 198, 248)],
                [0.0, 0.58, 1.0],
                from: CGPoint(x: cx, y: rect.maxY),
                to: CGPoint(x: cx, y: horizonY)
            )
            // Warm sun glow near right horizon
            radialGrad(
                ctx, cs,
                [col(255, 248, 210, 0.68), col(255, 232, 170, 0.22), col(255, 220, 150, 0.0)],
                [0.0, 0.35, 1.0],
                center: CGPoint(x: rect.minX + rect.width * 0.78, y: horizonY + 125),
                radius: 260
            )

            // Sculpted layered cumulus clouds (rendered in transparency layers so puffs blend seamlessly)
            func drawCloud(x: CGFloat, y: CGFloat, s: CGFloat) {
                let puffs: [(CGFloat, CGFloat, CGFloat)] = [
                    (-68, -6, 36), (-36, 12, 46), (8, 24, 54), (52, 8, 42), (82, -8, 30), (0, -14, 48),
                ]
                ctx.saveGState()
                ctx.setAlpha(0.62)
                ctx.beginTransparencyLayer(auxiliaryInfo: nil)
                ctx.setFillColor(col(176, 206, 238, 1.0))
                for (dx, dy, r) in puffs {
                    let rr = r * s
                    ctx.fillEllipse(in: CGRect(x: x + dx * s - rr, y: y + (dy - 9) * s - rr * 0.62, width: rr * 2, height: rr * 1.24))
                }
                ctx.endTransparencyLayer()
                ctx.restoreGState()

                ctx.saveGState()
                ctx.setAlpha(0.92)
                ctx.beginTransparencyLayer(auxiliaryInfo: nil)
                ctx.setFillColor(col(252, 253, 255, 1.0))
                for (dx, dy, r) in puffs {
                    let rr = r * s
                    ctx.fillEllipse(in: CGRect(x: x + dx * s - rr, y: y + dy * s - rr * 0.60, width: rr * 2, height: rr * 1.20))
                }
                ctx.endTransparencyLayer()
                ctx.restoreGState()
            }
            drawCloud(x: rect.minX + 185, y: horizonY + 150, s: 1.05)
            drawCloud(x: rect.minX + 615, y: horizonY + 185, s: 0.90)
            drawCloud(x: rect.minX + 410, y: horizonY + 95, s: 0.68)
            ctx.restoreGState()

            // 2. Distant rolling hedgerow, woodland trees & Silverstone grandstand strip
            ctx.setFillColor(col(22, 88, 38))
            ctx.move(to: CGPoint(x: rect.minX, y: horizonY))
            let bumps: [(CGFloat, CGFloat)] = [
                (0.05, 18), (0.14, 28), (0.24, 16), (0.35, 22), (0.46, 12),
                (0.54, 10), (0.64, 24), (0.76, 30), (0.87, 20), (0.96, 14), (1.02, 8),
            ]
            for (fx, h) in bumps {
                ctx.addLine(to: CGPoint(x: rect.minX + fx * rect.width, y: horizonY + h))
            }
            ctx.addLine(to: CGPoint(x: rect.maxX, y: horizonY))
            ctx.closePath()
            ctx.fillPath()

            // Subtle white grandstand roofs along left-mid horizon
            ctx.setFillColor(col(228, 236, 244))
            ctx.fill(CGRect(x: rect.minX + 125, y: horizonY + 3, width: 155, height: 18))
            ctx.setFillColor(col(55, 72, 98))
            ctx.fill(CGRect(x: rect.minX + 125, y: horizonY + 1, width: 155, height: 7))
            ctx.setFillColor(col(205, 42, 42))
            ctx.fill(CGRect(x: rect.minX + 125, y: horizonY + 21, width: 155, height: 5))

            ctx.setFillColor(col(228, 236, 244))
            ctx.fill(CGRect(x: rect.minX + 530, y: horizonY + 3, width: 130, height: 14))
            ctx.setFillColor(col(55, 72, 98))
            ctx.fill(CGRect(x: rect.minX + 530, y: horizonY + 1, width: 130, height: 6))

            // 3. Lush emerald British trackside grass (lower 60%)
            ctx.saveGState()
            ctx.clip(to: CGRect(x: rect.minX, y: rect.minY, width: rect.width, height: horizonY - rect.minY))
            linearGrad(
                ctx, cs,
                [col(42, 168, 56), col(26, 128, 42), col(18, 92, 32)],
                [0.0, 0.50, 1.0],
                from: CGPoint(x: cx, y: horizonY),
                to: CGPoint(x: cx, y: rect.minY)
            )
            // Subtle perspective mowing stripes
            for i in 0..<8 {
                let t0 = pow(CGFloat(i) / 8.0, 1.65)
                let t1 = pow(CGFloat(i + 1) / 8.0, 1.65)
                if i % 2 == 0 {
                    let y0 = horizonY - (horizonY - rect.minY) * t0
                    let y1 = horizonY - (horizonY - rect.minY) * t1
                    ctx.setFillColor(col(255, 255, 220, 0.055))
                    ctx.fill(CGRect(x: rect.minX, y: y1, width: rect.width, height: y0 - y1))
                }
            }

            // 4. Perspective Silverstone asphalt straightaway
            func halfRoad(_ t: CGFloat) -> CGFloat {
                18 + t * 405
            }
            func kerbWidth(_ t: CGFloat) -> CGFloat {
                5 + t * 46
            }

            let roadPath = CGMutablePath()
            roadPath.move(to: CGPoint(x: cx - halfRoad(0), y: horizonY))
            roadPath.addLine(to: CGPoint(x: cx + halfRoad(0), y: horizonY))
            roadPath.addLine(to: CGPoint(x: cx + halfRoad(1), y: rect.minY))
            roadPath.addLine(to: CGPoint(x: cx - halfRoad(1), y: rect.minY))
            roadPath.closeSubpath()

            ctx.saveGState()
            ctx.addPath(roadPath)
            ctx.clip()
            linearGrad(
                ctx, cs,
                [col(66, 72, 84), col(44, 48, 58), col(26, 29, 38)],
                [0.0, 0.45, 1.0],
                from: CGPoint(x: cx, y: horizonY),
                to: CGPoint(x: cx, y: rect.minY)
            )
            // Subtle worn tarmac sheen down racing centreline
            linearGrad(
                ctx, cs,
                [col(255, 255, 255, 0.0), col(220, 232, 255, 0.09), col(255, 255, 255, 0.0)],
                [0.0, 0.5, 1.0],
                from: CGPoint(x: rect.minX, y: rect.minY),
                to: CGPoint(x: rect.maxX, y: rect.minY)
            )
            ctx.restoreGState()

            // Crisp alternating scarlet-red and white kerbs in perspective
            let kerbSegs = 14
            for i in 0..<kerbSegs {
                let t0 = pow(CGFloat(i) / CGFloat(kerbSegs), 1.85)
                let t1 = pow(CGFloat(i + 1) / CGFloat(kerbSegs), 1.85)
                let y0 = horizonY - (horizonY - rect.minY) * t0
                let y1 = horizonY - (horizonY - rect.minY) * t1
                let r0 = halfRoad(t0), r1 = halfRoad(t1)
                let k0 = kerbWidth(t0), k1 = kerbWidth(t1)
                ctx.setFillColor(i % 2 == 0 ? col(224, 30, 34) : col(246, 248, 250))

                // Left kerb
                ctx.move(to: CGPoint(x: cx - r0 - k0, y: y0))
                ctx.addLine(to: CGPoint(x: cx - r0, y: y0))
                ctx.addLine(to: CGPoint(x: cx - r1, y: y1))
                ctx.addLine(to: CGPoint(x: cx - r1 - k1, y: y1))
                ctx.closePath()
                ctx.fillPath()

                // Right kerb
                ctx.move(to: CGPoint(x: cx + r0, y: y0))
                ctx.addLine(to: CGPoint(x: cx + r0 + k0, y: y0))
                ctx.addLine(to: CGPoint(x: cx + r1 + k1, y: y1))
                ctx.addLine(to: CGPoint(x: cx + r1, y: y1))
                ctx.closePath()
                ctx.fillPath()

                // Dashed white centreline
                if i % 2 == 0 && i >= 2 {
                    let w0 = 1.5 + t0 * 8.0
                    let w1 = 1.5 + t1 * 8.0
                    ctx.setFillColor(col(242, 246, 252, 0.85))
                    ctx.move(to: CGPoint(x: cx - w0, y: y0))
                    ctx.addLine(to: CGPoint(x: cx + w0, y: y0))
                    ctx.addLine(to: CGPoint(x: cx + w1, y: y1))
                    ctx.addLine(to: CGPoint(x: cx - w1, y: y1))
                    ctx.closePath()
                    ctx.fillPath()
                }
            }

            // Crisp horizon atmospheric haze line
            linearGrad(
                ctx, cs,
                [col(190, 224, 252, 0.36), col(190, 224, 252, 0.0)],
                [0.0, 1.0],
                from: CGPoint(x: cx, y: horizonY),
                to: CGPoint(x: cx, y: horizonY - 52)
            )
            ctx.restoreGState()

            // 5. The game's own Formula 3 car, from behind
            drawCar(ctx: ctx, cs: cs, cx: cx, baseY: rect.minY + 112, width: 520)
        }
    }

    /// The 3D car from behind (`tools/cockpit_art/car_views.py`), standing on the road
    private static func drawCar(ctx: CGContext, cs: CGColorSpace, cx: CGFloat, baseY: CGFloat, width: CGFloat) {
        // Soft wide ground contact shadow
        ctx.saveGState()
        ctx.translateBy(x: cx, y: baseY + 16)
        ctx.scaleBy(x: 1.0, y: 0.20)
        radialGrad(ctx, cs, [col(0, 0, 0, 0.80), col(0, 0, 0, 0.42), col(0, 0, 0, 0.0)], [0.0, 0.62, 1.0], center: .zero, radius: width * 0.60)
        ctx.restoreGState()
        guard let image = NSImage(contentsOfFile: "assets/icon_car.png")?.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
            fatalError("assets/icon_car.png is missing: run --icon from the repository")
        }
        // In the picture the tyres are 1022 of its 1200 across, and stand 54 above its bottom edge
        let k = width / 1022
        ctx.interpolationQuality = .high
        ctx.draw(image, in: CGRect(x: cx - 600 * k, y: baseY - 54 * k, width: 1200 * k, height: 700 * k))
    }
}
