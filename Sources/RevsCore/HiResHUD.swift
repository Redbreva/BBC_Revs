// Modern anti-aliased motorsport HUD overlay for Hi-Res mode (cockpit != nil).
// Replaces the chunky 8x8 BBC bitmap header text with crisp translucent rounded pills
// and tabular-monospaced typography, plus a live Qualifying countdown timer and F9 hint.
// Classic mode and HiResRenderer(first_art: true) (TraceTests) remain completely untouched.

import CoreGraphics
import CoreText
import Foundation

final class HiResHUD {
    private static let bandH = 92
    private var cachedKey = ""
    private var overlay = [UInt8](repeating: 0, count: WIN_W * bandH * 4)
    private static let captionH = 30
    private var cachedCaptionKey = ""
    private var captionOverlay = [UInt8](repeating: 0, count: WIN_W * captionH * 4)

    // Pre-created system fonts (crisp tabular digits for timers/positions)
    private let labelFont: CTFont = {
        let base = CTFontCreateWithName("HelveticaNeue-Bold" as CFString, 10.5, nil)
        return base
    }()
    private let valueFont: CTFont = {
        let f = CTFontCreateUIFontForLanguage(.system, 19.0, nil) ?? CTFontCreateWithName("HelveticaNeue-Bold" as CFString, 19.0, nil)
        let desc = CTFontDescriptorCreateCopyWithAttributes(CTFontCopyFontDescriptor(f), [
            kCTFontTraitsAttribute: [kCTFontWeightTrait: 0.4],
            kCTFontFeatureSettingsAttribute: [[
                kCTFontFeatureTypeIdentifierKey: kNumberSpacingType,
                kCTFontFeatureSelectorIdentifierKey: kMonospacedNumbersSelector,
            ]],
        ] as CFDictionary)
        return CTFontCreateWithFontDescriptor(desc, 19.0, nil)
    }()
    private let driverFont: CTFont = CTFontCreateWithName("HelveticaNeue-Medium" as CFString, 11.5, nil)
    private let badgeFont: CTFont = CTFontCreateWithName("HelveticaNeue-Bold" as CFString, 11.5, nil)
    private let hintFont: CTFont = CTFontCreateWithName("HelveticaNeue-Bold" as CFString, 10.5, nil)

    private struct Pill {
        var x: CGFloat
        var y: CGFloat
        var w: CGFloat
        var h: CGFloat
        var label: String
        var value: String
        var valueColor: (CGFloat, CGFloat, CGFloat)
        var labelColor: (CGFloat, CGFloat, CGFloat) = (0.72, 0.77, 0.85)
        var accentBorder: (CGFloat, CGFloat, CGFloat, CGFloat)? = nil
    }

    private struct DriverPill {
        var x: CGFloat
        var y: CGFloat
        var w: CGFloat
        var h: CGFloat
        var ahead: String
        var behind: String
    }

    func draw(_ buf: inout [UInt32], _ s: Scene, _ m: Mem, _ clip: Clip) {
        let isRace = m[S.raceStarted] & 0x80 != 0
        let isPractice = !isRace && (m[S.qualifyingTime] & 0x80 != 0)
        let isQualy = !isRace && !isPractice

        let lapTime = formatLapTimer(m, index: 1)
        let bestTime = formatBestLap(m)
        let alert = extractAlert(s, isRace: isRace)

        let key: String
        var leftPill: Pill? = nil
        var centerPill: Pill? = nil
        var rightPill: Pill? = nil
        var driverPill: DriverPill? = nil
        var hintPill: (text: String, bg: (CGFloat, CGFloat, CGFloat, CGFloat), fg: (CGFloat, CGFloat, CGFloat))? = nil

        if isQualy {
            let limitSec = (bcd(m[S.qualifyingTime]) + 1) * 60
            let elapsedSec = bcd(m[S.clockMinutes]) * 60 + bcd(m[S.clockSeconds])
            let ending = m[S.qualifyTimeEnding]
            let expired = (ending & 0xC0 == 0xC0) || elapsedSec >= limitSec
            let rem = Swift.max(0, limitSec - elapsedSec)
            let remText = expired ? "TIME UP" : String(format: "%d:%02d", rem / 60, rem % 60)
            let remCol: (CGFloat, CGFloat, CGFloat)
            let borderCol: (CGFloat, CGFloat, CGFloat, CGFloat)?
            if expired || rem < 15 {
                remCol = (1.0, 0.36, 0.30)
                borderCol = (1.0, 0.36, 0.30, 0.70)
            } else if rem < 60 {
                remCol = (1.0, 0.78, 0.20)
                borderCol = (1.0, 0.78, 0.20, 0.60)
            } else {
                remCol = (0.98, 0.99, 1.0)
                borderCol = nil
            }
            leftPill = Pill(x: 16, y: 10, w: 152, h: 36, label: "LAP", value: lapTime, valueColor: (0.97, 0.98, 1.0))
            centerPill = Pill(x: (CGFloat(WIN_W) - 168) / 2, y: 10, w: 168, h: 36, label: "QUALY", value: remText, valueColor: remCol, accentBorder: borderCol)
            rightPill = Pill(x: CGFloat(WIN_W) - 16 - 164, y: 10, w: 164, h: 36, label: "BEST", value: bestTime, valueColor: bestTime == "--:--.-" ? (0.62, 0.67, 0.75) : (0.45, 0.95, 0.58))
            if !expired && bestTime != "--:--.-" && alert.isEmpty {
                hintPill = ("F9  TO RACE", (0.08, 0.11, 0.16, 0.62), (0.86, 0.90, 0.96))
            }
            key = "Q|\(lapTime)|\(remText)|\(bestTime)|\(alert)|\(hintPill?.text ?? "")"
        } else if isPractice {
            leftPill = Pill(x: 16, y: 10, w: 152, h: 36, label: "LAP", value: lapTime, valueColor: (0.97, 0.98, 1.0))
            centerPill = Pill(x: (CGFloat(WIN_W) - 134) / 2, y: 10, w: 134, h: 36, label: "", value: "PRACTICE", valueColor: (0.88, 0.92, 0.98))
            rightPill = Pill(x: CGFloat(WIN_W) - 16 - 164, y: 10, w: 164, h: 36, label: "BEST", value: bestTime, valueColor: bestTime == "--:--.-" ? (0.62, 0.67, 0.75) : (0.45, 0.95, 0.58))
            key = "P|\(lapTime)|\(bestTime)|\(alert)"
        } else {
            let pos = Swift.max(1, Swift.min(20, bcd(m[S.currentPositionBCD])))
            let totalLaps = Swift.max(1, Int(m[S.numberOfLaps]))
            let me = Int(m[S.currentPlayer])
            let rawLap = Int(m[S.driverLapNumber + me])
            let shownLap = Swift.max(1, Swift.min(totalLaps, rawLap == 0 ? 1 : rawLap))
            let finalLap = (rawLap == totalLaps) && totalLaps > 1
            let lapLabel = finalLap ? "FINAL" : "LAP"
            let lapValue = "\(shownLap)/\(totalLaps)"
            let lapCol: (CGFloat, CGFloat, CGFloat) = finalLap ? (1.0, 0.80, 0.24) : (0.97, 0.98, 1.0)
            let rawAhead = readSlice(s, y: 24, from: 27, to: 40)
            let rawBehind = readSlice(s, y: 33, from: 27, to: 40)
            let ahead = (rawAhead.contains(":") || rawAhead.contains("Time")) ? "" : rawAhead
            let behind = (rawBehind.contains(":") || rawBehind.contains("Time")) ? "" : rawBehind
            leftPill = Pill(x: 16, y: 10, w: 146, h: 36, label: "POS", value: "\(pos)/20", valueColor: pos <= 3 ? (1.0, 0.85, 0.30) : (0.97, 0.98, 1.0))
            centerPill = Pill(x: (CGFloat(WIN_W) - 152) / 2, y: 10, w: 152, h: 36, label: lapLabel, value: lapValue, valueColor: lapCol)
            if !ahead.isEmpty || !behind.isEmpty {
                driverPill = DriverPill(x: CGFloat(WIN_W) - 16 - 196, y: 10, w: 196, h: 36, ahead: ahead, behind: behind)
            }
            key = "R|\(pos)|\(shownLap)/\(totalLaps)|\(finalLap)|\(ahead)|\(behind)|\(alert)"
        }

        if key != cachedKey {
            cachedKey = key
            rasterize(left: leftPill, center: centerPill, right: rightPill, drivers: driverPill, alert: alert, hint: hintPill)
        }

        let maxY = Swift.min(HiResHUD.bandH, clip.3)
        let minY = Swift.max(0, clip.1)
        let minX = Swift.max(0, clip.0)
        let maxX = Swift.min(WIN_W, clip.2)
        if minY >= maxY || minX >= maxX { return }
        overlay.withUnsafeBufferPointer { src in
            for y in minY ..< maxY {
                let row = y * WIN_W
                let sRow = row * 4
                for x in minX ..< maxX {
                    let p = sRow + x * 4
                    let a = UInt32(src[p + 3])
                    if a == 0 { continue }
                    let i = row + x
                    if a == 255 {
                        buf[i] = (UInt32(src[p]) << 16) | (UInt32(src[p + 1]) << 8) | UInt32(src[p + 2])
                    } else {
                        // Premultiplied RGBA over opaque RGB buffer
                        let inv = 255 - a
                        let dst = buf[i]
                        let dr = (dst >> 16) & 0xFF, dg = (dst >> 8) & 0xFF, db = dst & 0xFF
                        let rr = Swift.min(255, UInt32(src[p]) + (dr * inv) / 255)
                        let gg = Swift.min(255, UInt32(src[p + 1]) + (dg * inv) / 255)
                        let bb = Swift.min(255, UInt32(src[p + 2]) + (db * inv) / 255)
                        buf[i] = (rr << 16) | (gg << 8) | bb
                    }
                }
            }
        }
    }

    /// Crisp anti-aliased caption pill rendered directly below the Hi-Res starting-lights gantry
    /// (matches the top HUD glass pills pixel-for-pixel).
    func drawGantryCaption(_ buf: inout [UInt32], text: String, color: (CGFloat, CGFloat, CGFloat),
                           borderColor: (CGFloat, CGFloat, CGFloat, CGFloat), topY: Int, clip: Clip) {
        let key = "\(text)|\(color.0),\(color.1),\(color.2)"
        if key != cachedCaptionKey {
            cachedCaptionKey = key
            for i in captionOverlay.indices { captionOverlay[i] = 0 }
            let W = WIN_W, H = HiResHUD.captionH
            let cs = CGColorSpaceCreateDeviceRGB()
            if let ctx = captionOverlay.withUnsafeMutableBytes({ ptr -> CGContext? in
                CGContext(data: ptr.baseAddress, width: W, height: H, bitsPerComponent: 8, bytesPerRow: W * 4,
                          space: cs, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
            }) {
                ctx.translateBy(x: 0, y: CGFloat(H))
                ctx.scaleBy(x: 1, y: -1)
                ctx.setShouldAntialias(true)
                ctx.setAllowsAntialiasing(true)
                ctx.setShouldSmoothFonts(false)
                let tw = measureText(text, font: badgeFont)
                let pw = tw + 26, ph = CGFloat(24)
                let px = (CGFloat(W) - pw) / 2, py = CGFloat(2)
                let rect = CGRect(x: px, y: py, width: pw, height: ph)
                drawRoundBox(ctx, rect.offsetBy(dx: 0, dy: 2), radius: 7, fill: (0, 0, 0, 0.34), border: nil)
                drawRoundBox(ctx, rect, radius: 7, fill: (0.06, 0.08, 0.11, 0.84), border: borderColor)
                drawText(ctx, text, font: badgeFont, color: color, x: px + pw / 2, y: py + ph / 2, alignCenter: true)
            }
        }
        let minY = Swift.max(topY, clip.1)
        let maxY = Swift.min(topY + HiResHUD.captionH, clip.3)
        let minX = Swift.max(0, clip.0)
        let maxX = Swift.min(WIN_W, clip.2)
        if minY >= maxY || minX >= maxX { return }
        captionOverlay.withUnsafeBufferPointer { src in
            for y in minY ..< maxY {
                let sy = y - topY
                let row = y * WIN_W
                let sRow = sy * WIN_W * 4
                for x in minX ..< maxX {
                    let p = sRow + x * 4
                    let a = UInt32(src[p + 3])
                    if a == 0 { continue }
                    let i = row + x
                    if a == 255 {
                        buf[i] = (UInt32(src[p]) << 16) | (UInt32(src[p + 1]) << 8) | UInt32(src[p + 2])
                    } else {
                        let inv = 255 - a
                        let dst = buf[i]
                        let dr = (dst >> 16) & 0xFF, dg = (dst >> 8) & 0xFF, db = dst & 0xFF
                        let rr = Swift.min(255, UInt32(src[p]) + (dr * inv) / 255)
                        let gg = Swift.min(255, UInt32(src[p + 1]) + (dg * inv) / 255)
                        let bb = Swift.min(255, UInt32(src[p + 2]) + (db * inv) / 255)
                        buf[i] = (rr << 16) | (gg << 8) | bb
                    }
                }
            }
        }
    }

    private func rasterize(left: Pill?, center: Pill?, right: Pill?, drivers: DriverPill?, alert: String,
                           hint: (text: String, bg: (CGFloat, CGFloat, CGFloat, CGFloat), fg: (CGFloat, CGFloat, CGFloat))?) {
        for i in overlay.indices { overlay[i] = 0 }
        let W = WIN_W, H = HiResHUD.bandH
        let cs = CGColorSpaceCreateDeviceRGB()
        guard let ctx = overlay.withUnsafeMutableBytes({ ptr -> CGContext? in
            CGContext(data: ptr.baseAddress, width: W, height: H, bitsPerComponent: 8, bytesPerRow: W * 4,
                      space: cs, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
        }) else { return }

        // Flip to top-left origin so drawing matches pixel buffer coordinates
        ctx.translateBy(x: 0, y: CGFloat(H))
        ctx.scaleBy(x: 1, y: -1)
        ctx.setShouldAntialias(true)
        ctx.setAllowsAntialiasing(true)
        ctx.setShouldSmoothFonts(false)

        if let p = left { drawPill(ctx, p) }
        if let p = center { drawPill(ctx, p) }
        if let p = right { drawPill(ctx, p) }
        if let d = drivers { drawDriverPill(ctx, d) }

        if !alert.isEmpty {
            let textW = measureText(alert, font: badgeFont)
            let pw = textW + 28, ph = CGFloat(24)
            let px = (CGFloat(W) - pw) / 2, py = CGFloat(54)
            let isUrgent = alert.contains("TIME") || alert.contains("WAIT")
            let bg: (CGFloat, CGFloat, CGFloat, CGFloat) = isUrgent ? (0.58, 0.14, 0.12, 0.88) : (0.08, 0.10, 0.14, 0.84)
            let bd: (CGFloat, CGFloat, CGFloat, CGFloat) = isUrgent ? (1.0, 0.42, 0.36, 0.72) : (1.0, 0.82, 0.24, 0.65)
            drawRoundBox(ctx, CGRect(x: px, y: py, width: pw, height: ph), radius: 7, fill: bg, border: bd)
            drawText(ctx, alert, font: badgeFont, color: (1.0, 0.96, 0.90), x: px + pw / 2, y: py + ph / 2, alignCenter: true)
        } else if let h = hint {
            let textW = measureText(h.text, font: hintFont)
            let pw = textW + 20, ph = CGFloat(20)
            let px = CGFloat(W) - 16 - pw, py = CGFloat(51)
            drawRoundBox(ctx, CGRect(x: px, y: py, width: pw, height: ph), radius: 6, fill: h.bg, border: (1, 1, 1, 0.18))
            drawText(ctx, h.text, font: hintFont, color: h.fg, x: px + pw / 2, y: py + ph / 2, alignCenter: true)
        }
    }

    private func drawPill(_ ctx: CGContext, _ p: Pill) {
        let rect = CGRect(x: p.x, y: p.y, width: p.w, height: p.h)
        // Subtle shadow
        drawRoundBox(ctx, rect.offsetBy(dx: 0, dy: 2), radius: 9, fill: (0, 0, 0, 0.34), border: nil)
        // Glass dark pill
        drawRoundBox(ctx, rect, radius: 9, fill: (0.06, 0.08, 0.11, 0.78),
                     border: p.accentBorder ?? (1.0, 1.0, 1.0, 0.16))
        if p.label.isEmpty {
            drawText(ctx, p.value, font: badgeFont, color: p.valueColor, x: p.x + p.w / 2, y: p.y + p.h / 2, alignCenter: true)
        } else {
            drawText(ctx, p.label, font: labelFont, color: p.labelColor, x: p.x + 12, y: p.y + p.h / 2 + 0.5, alignCenter: false)
            let vw = measureText(p.value, font: valueFont)
            drawText(ctx, p.value, font: valueFont, color: p.valueColor, x: p.x + p.w - 12 - vw, y: p.y + p.h / 2, alignCenter: false)
        }
    }

    private func drawDriverPill(_ ctx: CGContext, _ d: DriverPill) {
        let rect = CGRect(x: d.x, y: d.y, width: d.w, height: d.h)
        drawRoundBox(ctx, rect.offsetBy(dx: 0, dy: 2), radius: 9, fill: (0, 0, 0, 0.34), border: nil)
        drawRoundBox(ctx, rect, radius: 9, fill: (0.06, 0.08, 0.11, 0.78), border: (1.0, 1.0, 1.0, 0.16))
        if !d.ahead.isEmpty {
            drawText(ctx, "▲ \(d.ahead)", font: driverFont, color: (0.94, 0.96, 0.99), x: d.x + 11, y: d.y + 11, alignCenter: false)
        }
        if !d.behind.isEmpty {
            drawText(ctx, "▼ \(d.behind)", font: driverFont, color: (0.76, 0.81, 0.89), x: d.x + 11, y: d.y + 25, alignCenter: false)
        }
    }

    private func drawRoundBox(_ ctx: CGContext, _ rect: CGRect, radius: CGFloat,
                              fill: (CGFloat, CGFloat, CGFloat, CGFloat),
                              border: (CGFloat, CGFloat, CGFloat, CGFloat)?) {
        let path = CGPath(roundedRect: rect, cornerWidth: radius, cornerHeight: radius, transform: nil)
        ctx.saveGState()
        ctx.addPath(path)
        ctx.setFillColor(red: fill.0, green: fill.1, blue: fill.2, alpha: fill.3)
        ctx.fillPath()
        if let b = border {
            ctx.addPath(CGPath(roundedRect: rect.insetBy(dx: 0.5, dy: 0.5), cornerWidth: radius - 0.5, cornerHeight: radius - 0.5, transform: nil))
            ctx.setStrokeColor(red: b.0, green: b.1, blue: b.2, alpha: b.3)
            ctx.setLineWidth(1.0)
            ctx.strokePath()
        }
        ctx.restoreGState()
    }

    private func measureText(_ str: String, font: CTFont) -> CGFloat {
        let attrs: [CFString: Any] = [kCTFontAttributeName: font]
        let line = CTLineCreateWithAttributedString(NSAttributedString(string: str, attributes: attrs as [NSAttributedString.Key: Any]))
        return ceil(CGFloat(CTLineGetTypographicBounds(line, nil, nil, nil)))
    }

    private func drawText(_ ctx: CGContext, _ str: String, font: CTFont,
                          color: (CGFloat, CGFloat, CGFloat), x: CGFloat, y: CGFloat, alignCenter: Bool) {
        let cgCol = CGColor(red: color.0, green: color.1, blue: color.2, alpha: 1.0)
        let attrs: [CFString: Any] = [
            kCTFontAttributeName: font,
            kCTForegroundColorAttributeName: cgCol,
        ]
        let line = CTLineCreateWithAttributedString(NSAttributedString(string: str, attributes: attrs as [NSAttributedString.Key: Any]))
        var ascent: CGFloat = 0, descent: CGFloat = 0, leading: CGFloat = 0
        let width = CGFloat(CTLineGetTypographicBounds(line, &ascent, &descent, &leading))
        let drawX = alignCenter ? x - width / 2 : x
        let baselineY = y + (ascent - descent) / 2
        ctx.saveGState()
        // Flip text matrix locally because context has top-left origin
        ctx.textMatrix = CGAffineTransform(scaleX: 1, y: -1)
        ctx.textPosition = CGPoint(x: drawX, y: baselineY)
        CTLineDraw(line, ctx)
        ctx.restoreGState()
    }

    // MARK: Formatting helpers

    private func bcd(_ v: UInt8) -> Int {
        Int(v >> 4) * 10 + Int(v & 0x0F)
    }

    private func formatLapTimer(_ m: Mem, index: Int) -> String {
        let minV = bcd(m[S.clockMinutes + index])
        let secV = bcd(m[S.clockSeconds + index])
        let tenV = Int(m[S.clockTenths + index] >> 4) % 10
        return String(format: "%d:%02d.%d", minV, secV, tenV)
    }

    private func formatBestLap(_ m: Mem) -> String {
        let me = Int(m[S.currentPlayer])
        let bm = bcd(m[S.bestLapMinutes + me])
        let bs = bcd(m[S.bestLapSeconds + me])
        let bt = Int(m[S.bestLapTenths + me] >> 4) % 10
        if bm >= 10 { return "--:--.-" }
        return String(format: "%d:%02d.%d", bm, bs, bt)
    }

    private func readSlice(_ s: Scene, y: UInt8, from: Int, to: Int) -> String {
        var chars: [Character] = []
        for col in from ..< to {
            let b = s.text[TextPos(x: UInt8(col), y: y)] ?? 0x20
            if (32 ..< 127).contains(b) { chars.append(Character(UnicodeScalar(b))) }
        }
        return String(chars).trimmingCharacters(in: .whitespaces)
    }

    private func extractAlert(_ s: Scene, isRace: Bool) -> String {
        let row1 = readSlice(s, y: 33, from: 0, to: 40)
        if row1.contains("PLEASE") { return "PLEASE WAIT — CALCULATING GRID" }
        if !isRace {
            let row0 = readSlice(s, y: 24, from: 0, to: 40)
            if row0.contains("TIME IS UP") { return "TIME UP" }
            if row0.contains("MINUTE") || row0.contains("LAST") { return row0.trimmingCharacters(in: .whitespaces) }
        } else {
            if row1.contains("FINAL LAP") { return "FINAL LAP" }
            if row1.contains("FINISHED") || row1.contains("OVER") { return row1.trimmingCharacters(in: .whitespaces) }
        }
        return ""
    }
}
