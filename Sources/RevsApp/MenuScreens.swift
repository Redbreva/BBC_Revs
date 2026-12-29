import AppKit
import CoreText
import RevsCore

/// The Hi-Res title, track menu, pits and the menus in between, drawn at twice the
/// window's 1024 x 768 over pictures rendered in Blender (tools/title_art, tools/screen_art).
/// Everything is laid out in the 1024 x 768 frame, y down.
final class MenuScreens {
    static let W: CGFloat = 1024, H: CGFloat = 768

    // MARK: Where things are

    /// Row `i` of `n` options down the left
    static func row(_ i: Int, _ n: Int) -> CGRect {
        let top: CGFloat = n == 6 ? 128 : 411 - CGFloat(n * 95 - 12) / 2
        return CGRect(x: 40, y: top + CGFloat(i) * 95, width: 412, height: 83)
    }
    /// The bottom line's "to continue", and its hint on the left
    static let go = CGRect(x: 560, y: 717, width: 464, height: 51)
    static let hint = CGRect(x: 0, y: 717, width: 540, height: 51)
    static func wingRow(_ k: Int) -> CGRect { CGRect(x: 48, y: 528 + CGFloat(k) * 84, width: 584, height: 80) }
    static func minus(_ k: Int) -> CGRect { CGRect(x: 219, y: wingRow(k).minY + 21, width: 38, height: 38) }
    static func plus(_ k: Int) -> CGRect { CGRect(x: 521, y: wingRow(k).minY + 21, width: 38, height: 38) }
    static func slider(_ k: Int) -> CGRect { CGRect(x: 262, y: wingRow(k).minY + 18, width: 254, height: 44) }
    static func sliderValue(_ x: CGFloat) -> Int { Int((min(max((x - 278) / 222, 0), 1) * 40).rounded()) }

    static func trackName(_ t: Track) -> String {
        switch t {
        case .BrandsHatch: return "BRANDS HATCH"
        case .DoningtonPark: return "DONINGTON PARK"
        case .Nurburgring: return "NÜRBURGRING"
        case .OultonPark: return "OULTON PARK"
        case .Silverstone: return "SILVERSTONE"
        case .Snetterton: return "SNETTERTON"
        }
    }

    private static func trackPlace(_ t: Track) -> String {
        switch t {
        case .BrandsHatch: return "Kent, England  ·  2.60 miles"
        case .DoningtonPark: return "Leicestershire, England  ·  1.96 miles"
        case .Nurburgring: return "Eifel, West Germany  ·  2.82 miles"
        case .OultonPark: return "Cheshire, England  ·  2.36 miles"
        case .Silverstone: return "Northamptonshire, England  ·  2.93 miles"
        case .Snetterton: return "Norfolk, England  ·  1.92 miles"
        }
    }

    // MARK: Colours, fonts and pictures

    private static func c(_ r: CGFloat, _ g: CGFloat, _ b: CGFloat, _ a: CGFloat = 255) -> CGColor {
        CGColor(srgbRed: r / 255, green: g / 255, blue: b / 255, alpha: a / 255)
    }
    private let white = c(255, 255, 255), yellow = c(255, 214, 84), soft = c(176, 192, 222), pink = c(255, 222, 222)
    private let red = c(196, 14, 28), panel = c(18, 34, 86, 215), edge = c(70, 98, 170), dark = c(6, 14, 42)

    private enum Face: String { case italic = "Arial-BoldItalicMT", bold = "Arial-BoldMT" }
    private enum Align { case left, centre, right }

    private var pictures: [String: CGImage] = [:]
    private func picture(_ name: String) -> CGImage {
        if let p = pictures[name] { return p }
        guard let src = CGImageSourceCreateWithData(revsPicture(name) as CFData, nil),
              let img = CGImageSourceCreateImageAtIndex(src, 0, nil),
              let ctx = Self.bitmap(img.width, img.height) else { fatalError("bad picture \(name)") }
        // Decoded once, so drawing it again is only a copy
        ctx.draw(img, in: CGRect(x: 0, y: 0, width: img.width, height: img.height))
        let p = ctx.makeImage()!
        pictures[name] = p
        return p
    }

    private static func bitmap(_ w: Int, _ h: Int) -> CGContext? {
        CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpace(name: CGColorSpace.sRGB)!,
                  bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)
    }

    private var ctx: CGContext!

    private func make(_ background: String, _ body: () -> Void) -> CGImage {
        let c = Self.bitmap(2048, 1536)!
        ctx = c
        c.translateBy(x: 0, y: 1536)
        c.scaleBy(x: 2, y: -2)
        c.interpolationQuality = .high
        image(picture(background), CGRect(x: 0, y: 0, width: Self.W, height: Self.H))
        body()
        ctx = nil
        return c.makeImage()!
    }

    private func image(_ i: CGImage, _ r: CGRect) {
        ctx.saveGState()
        ctx.translateBy(x: 0, y: r.minY + r.maxY)
        ctx.scaleBy(x: 1, y: -1)
        ctx.draw(i, in: r)
        ctx.restoreGState()
    }

    private func line(_ s: String, _ size: CGFloat, _ colour: CGColor, _ face: Face) -> (CTLine, CGFloat, CGFloat) {
        let font = CTFontCreateWithName(face.rawValue as CFString, size, nil)
        let a = NSAttributedString(string: s, attributes: [
            NSAttributedString.Key(kCTFontAttributeName as String): font,
            NSAttributedString.Key(kCTForegroundColorAttributeName as String): colour,
        ])
        let l = CTLineCreateWithAttributedString(a)
        return (l, CGFloat(CTLineGetTypographicBounds(l, nil, nil, nil)), (CTFontGetAscent(font) - CTFontGetDescent(font)) / 2)
    }

    /// Text with its middle at `y`, made smaller if it would be wider than `fit`. Returns its width.
    @discardableResult
    private func text(_ s: String, _ x: CGFloat, _ y: CGFloat, _ size: CGFloat, _ colour: CGColor, _ align: Align = .left,
                      _ face: Face = .italic, fit: CGFloat = 1000) -> CGFloat {
        var (l, w, mid) = line(s, size, colour, face)
        if w > fit { (l, w, mid) = line(s, size * fit / w, colour, face) }
        ctx.textMatrix = CGAffineTransform(scaleX: 1, y: -1)
        ctx.textPosition = CGPoint(x: align == .left ? x : align == .right ? x - w : x - w / 2, y: y + mid)
        CTLineDraw(l, ctx)
        return w
    }

    private func box(_ r: CGRect, _ radius: CGFloat, _ fill: CGColor?, _ stroke: CGColor? = nil, _ width: CGFloat = 1.2, glow: CGColor? = nil) {
        let p = CGPath(roundedRect: r, cornerWidth: min(radius, r.width / 2), cornerHeight: min(radius, r.height / 2), transform: nil)
        ctx.saveGState()
        if let glow { ctx.setShadow(offset: .zero, blur: 44, color: glow) }
        if let fill { ctx.setFillColor(fill); ctx.addPath(p); ctx.fillPath() }
        ctx.restoreGState()
        if let stroke { ctx.setStrokeColor(stroke); ctx.setLineWidth(width); ctx.addPath(p); ctx.strokePath() }
    }

    private func dot(_ x: CGFloat, _ y: CGFloat, _ r: CGFloat, _ fill: CGColor?, _ stroke: CGColor? = nil) {
        let e = CGRect(x: x - r, y: y - r, width: 2 * r, height: 2 * r)
        if let fill { ctx.setFillColor(fill); ctx.fillEllipse(in: e) }
        if let stroke { ctx.setStrokeColor(stroke); ctx.setLineWidth(2); ctx.strokeEllipse(in: e) }
    }

    // MARK: Parts the screens share

    private func head(_ title: String, _ right: String) {
        let w = text(title, 196, 46, 38, white, fit: 560)
        text(right, 984, 46, 20, soft, .right, fit: 984 - 196 - w - 24)
    }

    private func foot(_ left: String, _ verb: String, _ hover: Bool, key: String = "SPACE") {
        text(left, 42, 741, 16, soft, fit: 505)
        let col = hover ? white : yellow
        let w = text(verb, 984, 741, 19, col, .right)
        let x = 984 - w - 20
        dot(x, 741, 12, nil, col)
        text("A", x, 741.5, 15, col, .centre)
        text(key + ", CLICK OR", x - 19, 741, 19, col, .right)
    }

    private func option(_ r: CGRect, _ number: Int, _ title: String, _ sub: String, _ on: Bool, _ hover: Bool) {
        box(r, 12, on ? red : hover ? Self.c(34, 58, 132, 235) : panel, on ? white : edge, on ? 2.5 : 1.2, glow: on ? Self.c(255, 40, 50, 200) : nil)
        box(CGRect(x: r.minX + 10, y: r.minY + 10, width: 48, height: 63), 8, on ? Self.c(120, 4, 14) : Self.c(8, 18, 52))
        text(String(number), r.minX + 34, r.minY + 42, 32, on ? yellow : white, .centre)
        text(title, r.minX + 74, r.minY + (sub.isEmpty ? 42 : 30), 23, white)
        text(sub, r.minX + 74, r.minY + 58, 13.5, on ? pink : soft, .left, .bold, fit: 325)
    }

    private func rightPicture(_ name: String) { image(picture(name), CGRect(x: 470, y: 112, width: 554, height: 596)) }

    // MARK: The screens

    func title() -> CGImage { make("menu_title") {} }

    func blank() -> CGImage { make("menu_back") {} }

    /// demo: it is to choose a demo to watch, not where to race
    func tracks(_ chosen: Int, demo: Bool = false, hover: Int?, go: Bool) -> CGImage {
        make("menu_back") {
            head(demo ? "WATCH A DEMO" : "SELECT TRACK", "")
            rightPicture("menu_track_\(Loader.TRACKS[chosen])")
            for (i, t) in Loader.TRACKS.enumerated() {
                let r = Self.row(i, 6), on = i == chosen
                option(r, i + 1, Self.trackName(t), Self.trackPlace(t), on, hover == i)
                outline(t, CGRect(x: 386, y: r.minY + 11, width: 52, height: 60), on ? white : Self.c(150, 178, 235))
            }
            foot("1-6, ARROWS, MOUSE OR D-PAD TO CHOOSE", demo ? "TO WATCH" : "TO RACE", go)
        }
    }

    private func outline(_ t: Track, _ r: CGRect, _ colour: CGColor) {
        let p = circuitOutline(t)
        guard let x0 = p.map({ $0.0 }).min(), let x1 = p.map({ $0.0 }).max(), let y0 = p.map({ $0.1 }).min(), let y1 = p.map({ $0.1 }).max() else { return }
        let k = min(r.width / (x1 - x0), r.height / (y1 - y0))
        ctx.addLines(between: p.map { CGPoint(x: r.midX + ($0.0 - (x0 + x1) / 2) * k, y: r.midY - ($0.1 - (y0 + y1) / 2) * k) })
        ctx.closePath()
        ctx.setStrokeColor(colour)
        ctx.setLineWidth(2.4)
        ctx.setLineJoin(.round)
        ctx.strokePath()
    }

    func options(_ kind: MenuKind, _ chosen: Int, _ track: Track, hover: Int?, go: Bool) -> CGImage {
        let title: String, items: [(String, String)]
        switch kind {
        case .main: (title, items) = ("FORMULA 3 CHAMPIONSHIP", [("PRACTICE", "The track to yourself"), ("COMPETITION", "Qualify, then race the other drivers")])
        case .raceClass: (title, items) = ("CLASS OF RACE", [("NOVICE", ""), ("AMATEUR", ""), ("PROFESSIONAL", "")])
        case .qualifying: (title, items) = ("QUALIFYING TIME", [("5 MINUTES", ""), ("10 MINUTES", ""), ("20 MINUTES", "")])
        case .anotherDriver: (title, items) = ("DRIVERS", [("ENTER ANOTHER DRIVER", ""), ("START RACE", "")])
        case .laps: (title, items) = ("NUMBER OF LAPS", [("5 LAPS", ""), ("10 LAPS", ""), ("20 LAPS", "")])
        }
        return make("menu_back") {
            head(title, Self.trackName(track))
            rightPicture("menu_helmet")
            for (i, o) in items.enumerated() { option(Self.row(i, items.count), i + 1, o.0, o.1, i + 1 == chosen, hover == i) }
            foot("1-\(items.count), ARROWS, MOUSE OR D-PAD TO CHOOSE", "TO CONTINUE", go)
        }
    }

    func name(_ typed: String, _ suggested: String, _ player: Int, _ track: Track, cursor: Bool, go: Bool) -> CGImage {
        make("menu_back") {
            head("DRIVER \(player)", Self.trackName(track))
            rightPicture("menu_helmet")
            text("ENTER THE DRIVER'S NAME", 42, 330, 21, soft)
            box(CGRect(x: 40, y: 360, width: 412, height: 83), 12, red, white, 2.5, glow: Self.c(255, 40, 50, 200))
            var w: CGFloat = 0
            if typed.isEmpty { text(suggested, 64, 402, 32, Self.c(255, 200, 200, 130)) } else { w = text(typed, 64, 402, 32, white, fit: 360) }
            if cursor { ctx.setFillColor(yellow); ctx.fill(CGRect(x: 66 + w, y: 380, width: 3, height: 43)) }
            foot("TYPE A NAME, UP TO 12 LETTERS", "TO CONTINUE", go, key: "RETURN")
        }
    }

    /// One line of news, large, beside the helmet
    func message(_ title: String, _ small: String, _ large: String, _ verb: String, _ track: Track, go: Bool) -> CGImage {
        make("menu_back") {
            head(title, Self.trackName(track))
            rightPicture("menu_helmet")
            text(small, 42, 345, 21, soft)
            box(CGRect(x: 40, y: 370, width: 412, height: 83), 12, red, white, 2.5, glow: Self.c(255, 40, 50, 200))
            text(large, 246, 412, 34, white, .centre, fit: 380)
            foot("", verb, go)
        }
    }

    func table(_ title: String, _ right: String, _ rows: [MenuTableRow], again: Bool, go: Bool) -> CGImage {
        make("menu_back") {
            head(title, right)
            for (i, r) in rows.enumerated() {
                let b = CGRect(x: i < 10 ? 40 : 518, y: 124 + CGFloat(i % 10) * 58.5, width: 466, height: 52)
                box(b, 9, r.human ? red : panel, r.human ? white : edge, r.human ? 2.2 : 1.2)
                box(CGRect(x: b.minX + 7, y: b.minY + 7, width: 46, height: 38), 6, r.human ? Self.c(120, 4, 14) : Self.c(8, 18, 52))
                text(r.position, b.minX + 30, b.midY + 0.5, 21, r.human ? yellow : white, .centre)
                text(r.name, b.minX + 68, b.midY + 0.5, 20, white, fit: 270)
                text(r.value, b.maxX - 16, b.midY + 0.5, 20, yellow, .right)
            }
            foot(again ? "LEFT OR B: SEE THE TABLES AGAIN" : "", "TO CONTINUE", go)
        }
    }

    enum PitsHover: Equatable { case minus(Int), plus(Int), slider(Int), go }

    func pits(_ rear: Int, _ front: Int, _ wing: Int, _ track: Track, hover: PitsHover?) -> CGImage {
        make("menu_pits") {
            head("THE PITS", Self.trackName(track))
            // The flaps at their settings: strips of 41 pictures, placed where bake.py cut them
            for (name, v, r) in [("wing_rear", rear, CGRect(x: 685, y: 130, width: 235, height: 170)),
                                 ("wing_front", front, CGRect(x: 107.5, y: 340, width: 205, height: 160))] {
                let h = Int(r.height * 2)
                if let part = picture(name).cropping(to: CGRect(x: 0, y: v * h, width: Int(r.width * 2), height: h)) { image(part, r) }
            }
            for (label, v, x, y, px, py) in [("REAR", rear, 906.0, 142.0, 836.0, 176.0), ("FRONT", front, 112, 262, 197, 372)] {
                ctx.setStrokeColor(yellow)
                ctx.setLineWidth(2)
                ctx.strokeLineSegments(between: [CGPoint(x: x, y: y + 17), CGPoint(x: px, y: py)])
                dot(px, py, 4, yellow)
                box(CGRect(x: x - 62, y: y - 17, width: 124, height: 34), 9, Self.c(8, 16, 46, 235), yellow, 1.6)
                text("\(label)  \(v)", x, y + 1, 18, white, .centre)
            }
            box(CGRect(x: 40, y: 520, width: 600, height: 180), 14, Self.c(12, 24, 66, 238), edge)
            box(CGRect(x: 656, y: 520, width: 328, height: 180), 14, Self.c(12, 24, 66, 238), edge)
            for (k, (label, v)) in [("REAR WING", rear), ("FRONT WING", front)].enumerated() {
                let r = Self.wingRow(k), on = k == wing, y = r.minY
                if on { box(r, 10, red, white, 2.2) }
                text(label, 64, y + 25, 21, white)
                text("0 to 40", 64, y + 55, 14, on ? pink : soft, .left, .bold)
                for (b, plus, over) in [(Self.minus(k), false, hover == .minus(k)), (Self.plus(k), true, hover == .plus(k))] {
                    box(b, 9, on ? (over ? yellow : white) : over ? Self.c(70, 104, 200) : Self.c(40, 64, 134))
                    ctx.setFillColor(on ? Self.c(20, 24, 50) : white)
                    ctx.fill(CGRect(x: b.midX - 8, y: b.midY - 1.6, width: 16, height: 3.2))
                    if plus { ctx.fill(CGRect(x: b.midX - 1.6, y: b.midY - 8, width: 3.2, height: 16)) }
                }
                let xv = 278 + 222 * CGFloat(v) / 40
                box(CGRect(x: 274, y: y + 35, width: 230, height: 10), 5, on ? Self.c(60, 4, 10) : dark)
                box(CGRect(x: 274, y: y + 35, width: max(xv - 274, 4), height: 10), 5, on ? yellow : Self.c(120, 160, 240))
                ctx.setFillColor(Self.c(255, 255, 255, 150))
                for t in 0 ... 4 { ctx.fill(CGRect(x: 278 + 55.5 * CGFloat(t) - 0.7, y: y + 52, width: 1.4, height: 6)) }
                dot(xv, y + 40, hover == .slider(k) ? 14.5 : 13, white, Self.c(20, 24, 50))
                text(String(v), 597, y + 41, 36, on ? yellow : white, .centre)
            }
            // ScaleWingSettings: grip 90 + 4 x setting x 205 / 256 for each wing, drag 60 + (3 x rear + front) / 2
            let grip = { (w: Int) in CGFloat(90 + (4 * w * 205) >> 8) / 218 }
            text("EFFECT ON THE CAR", 674, 541, 14, soft)
            for (k, (label, v, col)) in [("Rear grip", grip(rear), Self.c(76, 217, 120)), ("Front grip", grip(front), Self.c(76, 217, 120)),
                                         ("Drag", CGFloat(60 + (rear * 3 + front) / 2) / 140, Self.c(255, 120, 70))].enumerated() {
                let y = 569 + CGFloat(k) * 32
                text(label, 674, y, 17, white)
                box(CGRect(x: 776, y: y - 6, width: 190, height: 12), 6, dark)
                box(CGRect(x: 776, y: y - 6, width: 190 * min(v, 1), height: 12), 6, col)
            }
            text("More wing: more grip in the bends,", 674, 664, 13, soft, .left, .bold)
            text("less speed on the straights.", 674, 682, 13, soft, .left, .bold)
            foot("UP/DOWN: WING   LEFT/RIGHT, DRAG OR 0-9: SET", "TO DRIVE", hover == .go)
        }
    }
}
