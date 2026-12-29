import AppleShims
import RevsCore

// What the Mac shows in windows of their own, drawn in the page: the commentary beside a demo, and the replay of a race.

private func grey(_ v: CGFloat, _ a: CGFloat = 1) -> CGColor { CGColor(gray: v, alpha: a) }
private func rgb(_ r: CGFloat, _ g: CGFloat, _ b: CGFloat) -> CGColor { CGColor(srgbRed: r, green: g, blue: b, alpha: 1) }

/// Lettering, with y at its middle
private struct Pen {
    let ctx: CGContext
    static let plain = "HelveticaNeue", bold = "Arial-BoldMT", even = "MonospacedSystem-Bold"
    func line(_ s: String, _ size: CGFloat, _ c: CGColor, _ face: String) -> NSAttributedString {
        NSAttributedString(string: s, attributes: [.font: NSFont(name: face, size: size)!, NSAttributedString.Key(kCTForegroundColorAttributeName): c])
    }
    func width(_ s: String, _ size: CGFloat, _ face: String) -> CGFloat { line(s, size, .white, face).size().width }
    /// across: 0 starts at x, 0.5 has its middle there, 1 ends there
    func text(_ s: String, _ x: CGFloat, _ y: CGFloat, _ size: CGFloat, _ c: CGColor, _ face: String = plain, across: CGFloat = 0, fit: CGFloat = 1e4) {
        let l = line(s, size, c, face), w = l.size().width
        if w > fit { text(s, x, y, size * fit / w, c, face, across: across); return }
        ctx.textPosition = CGPoint(x: x - w * across, y: y + size * 0.36)
        CTLineDraw(l, ctx)
    }
    func box(_ r: CGRect, _ radius: CGFloat, _ fill: CGColor, _ edge: CGColor? = nil) {
        let p = CGPath(roundedRect: r, cornerWidth: min(radius, r.width / 2), cornerHeight: min(radius, r.height / 2), transform: nil)
        ctx.setFillColor(fill)
        ctx.addPath(p)
        ctx.fillPath()
        if let edge { ctx.setStrokeColor(edge); ctx.setLineWidth(1); ctx.addPath(p); ctx.strokePath() }
    }
    func bar(_ r: CGRect, _ share: Double, _ c: CGColor) {
        box(r, r.height / 2, grey(0.24))
        if share > 0 { box(CGRect(x: r.minX, y: r.minY, width: max(r.width * min(share, 1), r.height), height: r.height), r.height / 2, c) }
    }
}

/// The Mac's panel of that name: how fast the demo is going, and what it says about it.
final class DemoCommentaryPanel {
    var onStop: (() -> Void)?
    private(set) var shown = false
    private var telemetry: DemoTelemetry?, said: [DemoCommentaryEvent] = []
    static let widest = 340.0
    private var stop = CGRect.zero

    func reset() { telemetry = nil; said = [] }
    func orderFront(_: Any?) { shown = true }
    func orderOut(_: Any?) { shown = false }
    func update(telemetry t: DemoTelemetry, events: [DemoCommentaryEvent]) { telemetry = t; said = (said + events).suffix(40) }

    /// True if it was for the panel
    func click(_ p: CGPoint) -> Bool {
        guard shown, stop.contains(p) else { return false }
        onStop?()
        return true
    }

    func draw(_ ctx: CGContext, _ r: CGRect) {
        guard let t = telemetry else { return }
        let pen = Pen(ctx: ctx), x = r.minX + 12, w = r.width - 24, soft = grey(0.62), blue = rgb(0.45, 0.85, 1)
        pen.box(r, 10, CGColor(srgbRed: 0.07, green: 0.08, blue: 0.10, alpha: 0.94), grey(0.24))
        pen.text(t.trackName.isEmpty ? "Track Demo" : "\(t.trackName) — Demo Lap", x, r.minY + 22, 16, .white, Pen.bold, fit: w)
        pen.text("Target \(t.targetLap)  ·  W \(t.rearWing)/\(t.frontWing)  ·  Hi-Res + Line", x, r.minY + 43, 11.5, grey(0.72), fit: w)
        pen.bar(CGRect(x: x, y: r.minY + 57, width: w, height: 5), t.progress, blue)
        let third = (w - 16) / 3
        for (i, (name, value, colour)) in [("MPH", "\(t.speedMph)", CGColor.white), ("GEAR", t.gearLabel, rgb(0.98, 0.78, 0.22)), ("LAP CLOCK", t.lapTime, blue)].enumerated() {
            let b = CGRect(x: x + CGFloat(i) * (third + 8), y: r.minY + 74, width: third, height: 56)
            pen.box(b, 8, rgb(0.12, 0.14, 0.18))
            pen.text(name, b.midX, b.minY + 13, 9, soft, Pen.bold, across: 0.5)
            pen.text(value, b.midX, b.minY + 36, i == 2 ? 16 : 21, colour, Pen.bold, across: 0.5, fit: third - 8)
        }
        let (zone, back, ink) = t.zone == 2 ? ("BRAKE", rgb(0.90, 0.22, 0.20), CGColor.white) : t.zone == 1 ? ("LIFT", rgb(0.98, 0.74, 0.17), .black) : ("THROTTLE", rgb(0.22, 0.86, 0.38), .black)
        pen.box(CGRect(x: r.maxX - 12 - 78, y: r.minY + 141, width: 78, height: 18), 4, back)
        pen.text(zone, r.maxX - 12 - 39, r.minY + 150, 10, ink, Pen.bold, across: 0.5)
        pen.text(t.section.isEmpty ? "Pit Exit" : t.section, x, r.minY + 150, 12, grey(0.92), Pen.bold, fit: w - 86)
        for (i, (name, share, colour)) in [("RPM", Double(t.rpm) / 7000, blue), ("THROT", t.throttle, rgb(0.22, 0.86, 0.38)), ("BRAKE", t.brake, rgb(0.90, 0.22, 0.20))].enumerated() {
            let y = r.minY + 176 + CGFloat(i) * 19
            pen.text(name, x, y, 10, soft, Pen.bold)
            pen.bar(CGRect(x: x + 48, y: y - 4, width: w - 48, height: 8), share, colour)
        }
        pen.text("LIVE COMMENTARY", x, r.minY + 236, 10, soft, Pen.bold)
        stop = CGRect(x: x, y: r.maxY - 40, width: 104, height: 28)
        pen.box(stop, 7, rgb(0.77, 0.06, 0.11), grey(1, 0.5))
        pen.text("Stop Demo", stop.midX, stop.midY, 13, .white, Pen.bold, across: 0.5)
        let feed = CGRect(x: x, y: r.minY + 247, width: w, height: stop.minY - 10 - (r.minY + 247))
        guard feed.height > 40 else { return }
        pen.box(feed, 8, rgb(0.05, 0.06, 0.08), grey(0.22))
        // The latest at the bottom, as many as there is room for
        var y = feed.maxY - 14
        for e in said.reversed() {
            let lines = wrapped("[\(e.kind.rawValue)] " + e.text, feed.width - 16, pen)
            y -= CGFloat(lines.count - 1) * 15
            if y < feed.minY + 12 { break }
            for (i, l) in lines.enumerated() {
                let at = y + CGFloat(i) * 15
                guard i == 0 else { pen.text(l, feed.minX + 8, at, 11.5, grey(0.92)); continue }
                let tag = "[\(e.kind.rawValue)] "
                pen.text(tag, feed.minX + 8, at, 11, colour(e.kind), Pen.bold)
                pen.text(String(l.dropFirst(tag.count)), feed.minX + 8 + pen.width(tag, 11, Pen.bold), at, 11.5, grey(0.92))
            }
            y -= 19
        }
    }
    private func colour(_ k: DemoCommentaryEvent.Kind) -> CGColor {
        switch k {
        case .setup: return rgb(0.45, 0.80, 1)
        case .brake: return rgb(0.98, 0.35, 0.32)
        case .throttle: return rgb(0.30, 0.90, 0.45)
        case .shift: return rgb(0.98, 0.80, 0.25)
        case .lap, .done: return rgb(0.85, 0.60, 1)
        case .info: return grey(0.70)
        }
    }
    private var laid: [String: [String]] = [:], laidFor = 0.0
    private func wrapped(_ s: String, _ w: CGFloat, _ pen: Pen) -> [String] {
        if w != laidFor || laid.count > 200 { laid = [:]; laidFor = w }
        if let l = laid[s] { return l }
        var lines = [""]
        for word in s.split(separator: " ") {
            let longer = lines.last!.isEmpty ? String(word) : lines.last! + " " + word
            if pen.width(longer, 11.7, Pen.plain) <= w || lines.last!.isEmpty { lines[lines.count - 1] = longer } else { lines.append(String(word)) }
        }
        laid[s] = lines
        return lines
    }
}

/// The Mac's race replay window, over the whole page. The game waits behind it.
final class RaceReplayScreen {
    private let replay: RaceReplay, renderer = ChaseReplayRenderer(), done: () -> Void
    private var buf = [UInt32](repeating: 0, count: WIN_W * GAME_H), picture: CGImage?, hud = ""
    private(set) var time = 0.0, playing = true, rate = 1, camera = ChaseCameraMode.closeChase, line = true
    private var sliding = false, last: Double?
    private static let rates = [0.5, 1, 2, 4]
    private enum Part { case play, slider, rate, camera, line, close }
    private var places: [(Part, CGRect)] = []

    init(_ r: RaceReplay, done: @escaping () -> Void) { replay = r; self.done = done; render(0) }

    private func render(_ dt: Double) {
        guard let f = renderer.render(replay: replay, timeSec: time, camera: camera, showRacingLine: line, buf: &buf, dt: dt) else { return }
        picture = makeImage(buf, WIN_W, GAME_H)
        let gear = f.playerGear == 0 ? "R" : f.playerGear == 1 ? "N" : "\(max(1, Int(f.playerGear) - 1))"
        hud = "P\(f.playerPos)/20 · L\(min(Int(f.playerLap) + 1, Int(f.totalLaps)))/\(f.totalLaps) · \(f.playerSpeedMph) mph · G\(gear)"
    }
    private func jump(_ t: Double) { time = min(max(t, 0), replay.durationSec); renderer.resetCamera(); render(0) }
    private func press(_ p: Part) {
        switch p {
        case .play:
            if !playing, time >= replay.durationSec - 0.05 { jump(0) }
            playing.toggle()
        case .slider: break
        case .rate: rate = (rate + 1) % Self.rates.count
        case .camera: camera = ChaseCameraMode(rawValue: (camera.rawValue + 1) % ChaseCameraMode.allCases.count)!; renderer.resetCamera(); render(0)
        case .line: line.toggle(); render(0)
        case .close: done()
        }
    }
    func key(_ code: UInt16) {
        switch code {
        case 49: press(.play)
        case 53: press(.close)
        case 123: jump(time - 5)
        case 124: jump(time + 5)
        default: break
        }
    }
    func mouse(_ kind: Int32, _ p: CGPoint) {
        if kind == 1, let (part, _) = places.first(where: { $0.1.contains(p) }) { if part == .slider { sliding = true } else { press(part) } }
        if kind == 2 { sliding = false }
        if sliding, let r = places.first(where: { $0.0 == .slider })?.1 { jump((p.x - r.minX - 8) / (r.width - 16) * replay.durationSec) }
    }
    private func clock(_ s: Double) -> String { String(format: "%d:%04.1f", Int(s) / 60, s - Double(Int(s) / 60 * 60)) }

    func draw(_ ctx: CGContext, _ size: CGSize, _ now: Double) {
        let dt = min(max(now - (last ?? now), 0), 0.1)
        last = now
        if playing, !sliding, dt > 0 {
            time += dt * Self.rates[rate]
            if time >= replay.durationSec { time = replay.durationSec; playing = false }
            render(dt)
        }
        let pen = Pen(ctx: ctx), k = min(size.width / 1024, size.height / 680), w = 1024 * k, x0 = (size.width - w) / 2, top = (size.height - 680 * k) / 2
        ctx.setFillColor(rgb(0.06, 0.07, 0.09))
        ctx.fill(CGRect(origin: .zero, size: size))
        if let picture {
            let r = CGRect(x: x0, y: top, width: w, height: 624 * k)
            ctx.saveGState()
            ctx.interpolationQuality = .medium
            ctx.translateBy(x: 0, y: r.maxY + r.minY)
            ctx.scaleBy(x: 1, y: -1)
            ctx.draw(picture, in: r)
            ctx.restoreGState()
        }
        ctx.saveGState()
        ctx.translateBy(x: x0, y: top)
        ctx.scaleBy(x: k, y: k)
        pen.box(CGRect(x: 12, y: 12, width: 262, height: 26), 13, CGColor(gray: 0.05, alpha: 0.78))
        pen.text(hud, 143, 25, 13, rgb(0.98, 0.84, 0.28), Pen.bold, across: 0.5, fit: 240)
        pen.box(CGRect(x: 0, y: 624, width: 1024, height: 56), 0, rgb(0.09, 0.10, 0.13))
        let atEnd = !playing && time >= replay.durationSec - 0.05
        places = []
        func button(_ p: Part, _ s: String, _ x: CGFloat, _ width: CGFloat, on: Bool = false) {
            let r = CGRect(x: x, y: 638, width: width, height: 28)
            pen.box(r, 7, on ? rgb(0.17, 0.52, 0.78) : rgb(0.22, 0.24, 0.30), grey(1, 0.25))
            pen.text(s, r.midX, r.midY, 12.5, .white, Pen.bold, across: 0.5)
            places.append((p, CGRect(x: x0 + r.minX * k, y: top + r.minY * k, width: r.width * k, height: r.height * k)))
        }
        button(.play, playing ? "Pause" : atEnd ? "Replay" : "Play", 14, 72)
        let bar = CGRect(x: 96, y: 638, width: 366, height: 28), share = replay.durationSec > 0 ? time / replay.durationSec : 0
        pen.bar(CGRect(x: bar.minX + 8, y: 649, width: bar.width - 16, height: 6), share, rgb(0.45, 0.85, 1))
        ctx.setFillColor(.white)
        ctx.fillEllipse(in: CGRect(x: bar.minX + 8 + (bar.width - 16) * share - 8, y: 644, width: 16, height: 16))
        places.append((.slider, CGRect(x: x0 + bar.minX * k, y: top + bar.minY * k, width: bar.width * k, height: bar.height * k)))
        pen.text("\(clock(time)) / \(clock(replay.durationSec))", 530, 652, 12.5, grey(0.80), across: 0.5)
        button(.rate, ["0.5×", "1×", "2×", "4×"][rate], 598, 52)
        button(.camera, camera.label, 660, 112)
        button(.line, "Racing Line", 782, 112, on: line)
        button(.close, "Close", 938, 72)
        ctx.restoreGState()
    }
}
