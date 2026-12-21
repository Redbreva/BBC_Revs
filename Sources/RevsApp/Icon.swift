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

            // 5. Hero 2027 Shaded British Formula 3 Racing Car (low chase rear view, centered on track)
            drawFormula3Car(ctx: ctx, cs: cs, cx: cx, baseY: rect.minY + 130)
        }
    }

    private static func drawFormula3Car(ctx: CGContext, cs: CGColorSpace, cx: CGFloat, baseY: CGFloat) {
        // Soft wide ground contact shadow
        ctx.saveGState()
        ctx.translateBy(x: cx, y: baseY + 12)
        ctx.scaleBy(x: 1.0, y: 0.24)
        radialGrad(
            ctx, cs,
            [col(0, 0, 0, 0.72), col(0, 0, 0, 0.32), col(0, 0, 0, 0.0)],
            [0.0, 0.58, 1.0],
            center: .zero,
            radius: 265
        )
        ctx.restoreGState()

        // Slight front wheels peeking beside nose
        for side in [-1.0 as CGFloat, 1.0] {
            let fw = CGRect(x: cx + side * 144 - 28, y: baseY + 150, width: 56, height: 84)
            let fp = CGPath(roundedRect: fw, cornerWidth: 18, cornerHeight: 18, transform: nil)
            ctx.setFillColor(col(18, 20, 24))
            ctx.addPath(fp); ctx.fillPath()
        }

        // Rear suspension wishbones (dark gunmetal struts)
        ctx.setStrokeColor(col(44, 48, 58))
        ctx.setLineWidth(12)
        ctx.setLineCap(.round)
        for side in [-1.0 as CGFloat, 1.0] {
            ctx.move(to: CGPoint(x: cx + side * 46, y: baseY + 86))
            ctx.addLine(to: CGPoint(x: cx + side * 165, y: baseY + 72))
            ctx.move(to: CGPoint(x: cx + side * 52, y: baseY + 126))
            ctx.addLine(to: CGPoint(x: cx + side * 165, y: baseY + 106))
        }
        ctx.strokePath()

        // Rear wide glossy slick tyres (left & right)
        for side in [-1.0 as CGFloat, 1.0] {
            let tw: CGFloat = 104, th: CGFloat = 154
            let tx = cx + side * 170 - tw * 0.5
            let ty = baseY + 18
            let tyreRect = CGRect(x: tx, y: ty, width: tw, height: th)
            let tyrePath = CGPath(roundedRect: tyreRect, cornerWidth: 28, cornerHeight: 28, transform: nil)

            ctx.saveGState()
            ctx.addPath(tyrePath)
            ctx.clip()
            linearGrad(
                ctx, cs,
                [col(14, 16, 20), col(48, 52, 62), col(26, 28, 34), col(10, 12, 16)],
                [0.0, 0.28, 0.65, 1.0],
                from: CGPoint(x: tx, y: ty + th * 0.5),
                to: CGPoint(x: tx + tw, y: ty + th * 0.5)
            )
            // Soft top curved tread specular sheen
            linearGrad(
                ctx, cs,
                [col(255, 255, 255, 0.26), col(255, 255, 255, 0.0)],
                [0.0, 1.0],
                from: CGPoint(x: tx + tw * 0.5, y: ty + th),
                to: CGPoint(x: tx + tw * 0.5, y: ty + th * 0.52)
            )
            // Subtle warm edge scuff on rubber
            ctx.setStrokeColor(col(80, 86, 100, 0.35))
            ctx.setLineWidth(4)
            ctx.stroke(tyreRect.insetBy(dx: 12, dy: 6))
            ctx.restoreGState()
        }

        // Rear carbon diffuser & gearbox housing
        let diff = CGMutablePath()
        diff.move(to: CGPoint(x: cx - 94, y: baseY + 42))
        diff.addLine(to: CGPoint(x: cx + 94, y: baseY + 42))
        diff.addLine(to: CGPoint(x: cx + 76, y: baseY + 114))
        diff.addLine(to: CGPoint(x: cx - 76, y: baseY + 114))
        diff.closeSubpath()
        ctx.saveGState()
        ctx.addPath(diff); ctx.clip()
        linearGrad(ctx, cs, [col(52, 58, 70), col(20, 22, 28)], [0.0, 1.0],
                   from: CGPoint(x: cx, y: baseY + 114), to: CGPoint(x: cx, y: baseY + 42))
        ctx.restoreGState()

        // Vertical diffuser strakes
        ctx.setStrokeColor(col(78, 86, 102, 0.65))
        ctx.setLineWidth(4)
        for ox in [-58, -28, 0, 28, 58] as [CGFloat] {
            ctx.move(to: CGPoint(x: cx + ox, y: baseY + 44))
            ctx.addLine(to: CGPoint(x: cx + ox * 0.85, y: baseY + 76))
        }
        ctx.strokePath()

        // Twin metallic chrome exhaust tips + glowing red rear rain light
        for side in [-1.0 as CGFloat, 1.0] {
            let ex = cx + side * 24
            let er = CGRect(x: ex - 10, y: baseY + 74, width: 20, height: 20)
            ctx.setFillColor(col(170, 178, 192))
            ctx.fillEllipse(in: er)
            ctx.setFillColor(col(18, 20, 26))
            ctx.fillEllipse(in: er.insetBy(dx: 4, dy: 4))
        }
        radialGrad(
            ctx, cs,
            [col(255, 70, 50, 0.95), col(255, 30, 20, 0.35), col(255, 20, 10, 0.0)],
            [0.0, 0.45, 1.0],
            center: CGPoint(x: cx, y: baseY + 58),
            radius: 26
        )
        ctx.setFillColor(col(255, 110, 90))
        ctx.fill(CGRect(x: cx - 10, y: baseY + 52, width: 20, height: 12))

        // Sculpted scarlet-red & white sidepods
        for side in [-1.0 as CGFloat, 1.0] {
            let pod = CGMutablePath()
            pod.move(to: CGPoint(x: cx + side * 52, y: baseY + 96))
            pod.addQuadCurve(to: CGPoint(x: cx + side * 126, y: baseY + 126), control: CGPoint(x: cx + side * 102, y: baseY + 96))
            pod.addLine(to: CGPoint(x: cx + side * 114, y: baseY + 196))
            pod.addQuadCurve(to: CGPoint(x: cx + side * 50, y: baseY + 216), control: CGPoint(x: cx + side * 88, y: baseY + 220))
            pod.closeSubpath()
            ctx.saveGState()
            ctx.addPath(pod); ctx.clip()
            linearGrad(
                ctx, cs,
                [col(245, 58, 52), col(200, 24, 30), col(130, 12, 18)],
                [0.0, 0.55, 1.0],
                from: CGPoint(x: cx + side * 82, y: baseY + 214),
                to: CGPoint(x: cx + side * 90, y: baseY + 96)
            )
            // Crisp white British livery stripe on sidepod shoulder
            ctx.setFillColor(col(248, 250, 254, 0.92))
            ctx.fill(CGRect(x: side > 0 ? cx + 62 : cx - 108, y: baseY + 162, width: 46, height: 14))
            ctx.restoreGState()
        }

        // Tapered central engine cover & monocoque body (scarlet-red with white dorsal stripe)
        let body = CGMutablePath()
        body.move(to: CGPoint(x: cx - 54, y: baseY + 102))
        body.addCurve(to: CGPoint(x: cx - 56, y: baseY + 242),
                      control1: CGPoint(x: cx - 80, y: baseY + 148),
                      control2: CGPoint(x: cx - 72, y: baseY + 208))
        body.addQuadCurve(to: CGPoint(x: cx + 56, y: baseY + 242), control: CGPoint(x: cx, y: baseY + 278))
        body.addCurve(to: CGPoint(x: cx + 54, y: baseY + 102),
                      control1: CGPoint(x: cx + 72, y: baseY + 208),
                      control2: CGPoint(x: cx + 80, y: baseY + 148))
        body.closeSubpath()

        ctx.saveGState()
        ctx.addPath(body); ctx.clip()
        linearGrad(
            ctx, cs,
            [col(255, 76, 66), col(218, 28, 34), col(138, 12, 18)],
            [0.0, 0.52, 1.0],
            from: CGPoint(x: cx - 28, y: baseY + 266),
            to: CGPoint(x: cx + 44, y: baseY + 100)
        )
        // White centre racing stripe
        ctx.setFillColor(col(248, 250, 255, 0.94))
        ctx.move(to: CGPoint(x: cx - 15, y: baseY + 102))
        ctx.addLine(to: CGPoint(x: cx - 20, y: baseY + 270))
        ctx.addLine(to: CGPoint(x: cx + 20, y: baseY + 270))
        ctx.addLine(to: CGPoint(x: cx + 15, y: baseY + 102))
        ctx.closePath()
        ctx.fillPath()
        // Glossy specular ridge highlight along upper left spine
        ctx.setStrokeColor(col(255, 224, 214, 0.55))
        ctx.setLineWidth(6)
        ctx.move(to: CGPoint(x: cx - 24, y: baseY + 130))
        ctx.addLine(to: CGPoint(x: cx - 26, y: baseY + 252))
        ctx.strokePath()
        ctx.restoreGState()

        // Roll hoop + dark airbox intake behind helmet
        let hoopRect = CGRect(x: cx - 32, y: baseY + 228, width: 64, height: 64)
        ctx.setFillColor(col(206, 26, 32))
        ctx.addPath(CGPath(roundedRect: hoopRect, cornerWidth: 28, cornerHeight: 28, transform: nil))
        ctx.fillPath()
        ctx.setFillColor(col(18, 20, 28))
        ctx.fillEllipse(in: CGRect(x: cx - 19, y: baseY + 242, width: 38, height: 34))

        // Driver's glossy golden-amber racing helmet & visor
        let helmetRect = CGRect(x: cx - 30, y: baseY + 266, width: 60, height: 64)
        ctx.saveGState()
        ctx.addEllipse(in: helmetRect); ctx.clip()
        radialGrad(
            ctx, cs,
            [col(255, 236, 130), col(236, 174, 34), col(148, 92, 12)],
            [0.0, 0.55, 1.0],
            center: CGPoint(x: cx - 12, y: baseY + 312),
            radius: 48
        )
        // Dark reflective visor band across upper front edge
        ctx.setFillColor(col(18, 24, 36))
        ctx.fill(CGRect(x: cx - 30, y: baseY + 300, width: 60, height: 14))
        // Crisp white specular glint on helmet crown
        ctx.setFillColor(col(255, 255, 255, 0.72))
        ctx.fillEllipse(in: CGRect(x: cx - 18, y: baseY + 312, width: 16, height: 9))
        ctx.restoreGState()

        // Elevated rear wing pylons
        ctx.setFillColor(col(30, 34, 42))
        ctx.fill(CGRect(x: cx - 22, y: baseY + 114, width: 12, height: 96))
        ctx.fill(CGRect(x: cx + 10, y: baseY + 114, width: 12, height: 96))

        // Wide glossy carbon-slate rear wing planes + white endplates
        let wingY = baseY + 190
        let wingW: CGFloat = 336
        let lowerPlane = CGRect(x: cx - wingW * 0.5, y: wingY, width: wingW, height: 28)
        let upperPlane = CGRect(x: cx - wingW * 0.5, y: wingY + 34, width: wingW, height: 34)

        // Wing shadow onto body
        ctx.saveGState()
        ctx.setShadow(offset: CGSize(width: 0, height: -8), blur: 16, color: col(0, 0, 0, 0.55))
        for plane in [lowerPlane, upperPlane] {
            ctx.saveGState()
            ctx.addPath(CGPath(roundedRect: plane, cornerWidth: 6, cornerHeight: 6, transform: nil))
            ctx.clip()
            linearGrad(
                ctx, cs,
                [col(84, 92, 108), col(38, 42, 52), col(20, 22, 28)],
                [0.0, 0.45, 1.0],
                from: CGPoint(x: cx, y: plane.maxY),
                to: CGPoint(x: cx, y: plane.minY)
            )
            // Scarlet-red centre flash across upper plane
            if plane == upperPlane {
                ctx.setFillColor(col(224, 30, 34))
                ctx.fill(CGRect(x: cx - 72, y: plane.minY + 4, width: 144, height: plane.height - 8))
                ctx.setFillColor(col(248, 250, 255, 0.92))
                ctx.fill(CGRect(x: cx - 18, y: plane.minY + 4, width: 36, height: plane.height - 8))
            }
            ctx.setFillColor(col(255, 255, 255, 0.34))
            ctx.fill(CGRect(x: plane.minX, y: plane.maxY - 4, width: plane.width, height: 4))
            ctx.restoreGState()
        }
        ctx.restoreGState()

        // Crisp white wing endplates with red trim
        for side in [-1.0 as CGFloat, 1.0] {
            let ex = cx + side * (wingW * 0.5) - (side > 0 ? 4 : 18)
            let plate = CGRect(x: ex, y: wingY - 10, width: 22, height: 86)
            let pp = CGPath(roundedRect: plate, cornerWidth: 5, cornerHeight: 5, transform: nil)
            ctx.saveGState()
            ctx.addPath(pp); ctx.clip()
            linearGrad(ctx, cs, [col(248, 250, 254), col(190, 198, 212)], [0.0, 1.0],
                       from: CGPoint(x: ex, y: plate.maxY), to: CGPoint(x: ex, y: plate.minY))
            ctx.setFillColor(col(224, 30, 34))
            ctx.fill(CGRect(x: ex, y: plate.maxY - 16, width: 22, height: 10))
            ctx.restoreGState()
        }
    }
}
