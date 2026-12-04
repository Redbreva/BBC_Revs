// The Revs+ loading screen (PLUSCRN) and the mode 7 track menu, rebuilt line
// for line from the BASIC $.REVSPLUS (RUST/src/loader.rs).

import Foundation

public enum Loader {
    public static let TRACKS: [Track] = [.BrandsHatch, .DoningtonPark, .Nurburgring, .OultonPark, .Silverstone, .Snetterton]
    static let NAMES = ["BRANDS HATCH", "DONINGTON PARK", "NURBURGRING", "OULTON PARK", "SILVERSTONE", "SNETTERTON"]
    static let SCREEN = 0x7C00
    public static let LOADING_FRAMES = 150

    public static func loading_screen(_ scr: Mem, _ pluscrn: [UInt8]) {
        let n = Swift.min(pluscrn.count, 1000)
        for i in 0 ..< n { scr[SCREEN + i] = pluscrn[i] }
    }

    public static func menu(_ scr: Mem) -> Mode7Writer {
        let w = Mode7Writer(scr)
        w.newline(2)
        w.vdu([151])
        w.vdu([UInt8](repeating: 185, count: 39))
        for _ in 0 ..< 2 {
            w.vdu([141, 133, 32, 32, 32, 32, 82, 131, 69, 134, 86, 130, 83, 32, 32, 32, 133, 82, 131, 69,
                   134, 86, 130, 83, 32, 32, 32, 133, 82, 131, 69, 134, 86, 130, 83])
            w.newline(1)
        }
        w.vdu([151])
        w.vdu([UInt8](repeating: 185, count: 39))
        w.newline(3)
        w.vdu([134, 136])
        w.text("    PRESS")
        w.newline(2)
        for (i, name) in NAMES.enumerated() {
            w.vdu([32, 32, 32, 32, 32, 132, 157, 134])
            w.text("\(i + 1)  ")
            w.vdu([156, 131])
            w.text("       \(name)")
            w.newline(2)
        }
        return w
    }

    public static func choose(_ w: Mode7Writer, _ number: Int) {
        w.tab(5, 9 + 2 * number)
        w.vdu([129, 157, 131])
        w.tab(0, 24)
        w.vdu([134])
        w.text("     PRESS SPACE BAR TO CONTINUE")
    }
}

public final class Mode7Writer {
    public let scr: Mem
    var x = 0, y = 0

    init(_ scr: Mem) {
        self.scr = scr
        for i in 0 ..< 1000 { scr[Loader.SCREEN + i] = 32 }
    }

    func vdu(_ codes: [UInt8]) {
        for c in codes {
            if y < 25 && x < 40 { scr[Loader.SCREEN + y * 40 + x] = c }
            x += 1
            if x == 40 { x = 0; y += 1 }
        }
    }

    func text(_ s: String) { vdu(Array(s.utf8)) }
    func newline(_ n: Int) { x = 0; y += n }
    func tab(_ x: Int, _ y: Int) { self.x = x; self.y = y }
}
