import AppKit
import ImageIO
import RevsCore
import UniformTypeIdentifiers

/// Renders moments of the scripted sessions (the ones the trace proves) to
/// PNG files without opening a window (`RevsApp --snapshot <dir>`), for the
/// README and the user guide; `--contact <dir>` writes contact sheets of
/// every session for choosing them.
enum Snapshot {
    static func write(_ img: CGImage, _ url: URL) {
        guard let dest = CGImageDestinationCreateWithURL(url as CFURL, UTType.png.identifier as CFString, 1, nil) else { return }
        CGImageDestinationAddImage(dest, img, nil)
        CGImageDestinationFinalize(dest)
        print("wrote \(url.path)")
    }

    /// A frame-buffer image in the window's standard 1024 x 832 frame
    static func framed(_ img: CGImage) -> CGImage {
        let ctx = CGContext(data: nil, width: 1024, height: 832, bitsPerComponent: 8, bytesPerRow: 0,
                            space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
        ctx.translateBy(x: 0, y: 832)
        ctx.scaleBy(x: 1, y: -1)
        GameView.drawFrame(img, in: ctx, size: CGSize(width: 1024, height: 832))
        return ctx.makeImage()!
    }

    /// The window's frame buffer as the game fills it
    final class Composer {
        var bmp = [UInt32](repeating: 0, count: BBC_W * BBC_H)
        var tt = [UInt32](repeating: 0, count: TT_W * TT_H)
        var win = [UInt32](repeating: 0, count: WIN_W * WIN_H)
        let hr = HiResRenderer()
        let tm = TrackMap()
        let data: GameData
        init(_ data: GameData) { self.data = data }

        func compose(_ g: GameState, _ snap: FrameSnapshot, hires: Bool, map: Bool, level: AutoLevel?) -> CGImage? {
            let on_track = snap.end_ula_ctrl & 0x02 == 0
            if hires && on_track {
                hr.render(g, data.mos_font, &win)
            } else {
                render_to_window(g, snap, data.teletext_font, &bmp, &tt, &win)
            }
            if map && on_track { tm.draw(&win, g.m) }
            KeyStrip.render_strip(&win, data.mos_font, g.m, nil, nil, map, level, hires, false, false)
            return makeImage(win)
        }
    }

    /// One session from frame `start` every `step` frames, in Hi-Res (`hi`) or as scripted
    static func contactRange(_ out: String, _ run: Int, _ start: UInt64, _ step: UInt64, _ hi: Bool) {
        let (track, comp) = Trace.runs[run]
        let data = try! GameData.load(track)
        let c = Composer(data)
        let tw = 320, th = 216, cols = 4, rows = 5
        let ctx = CGContext(data: nil, width: tw * cols, height: th * rows, bitsPerComponent: 8, bytesPerRow: 0,
                            space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
        ctx.interpolationQuality = .medium
        var n = 0
        _ = Trace.trace(track, comp, start / (comp ? 2 : 1) + step * 20, data) { f, g, snap, hires, map, level in
            guard f >= start, (f - start) % step == 0, n < cols * rows,
                  let img = c.compose(g, snap, hires: hi || hires, map: map, level: level) else { return }
            ctx.draw(img, in: CGRect(x: (n % cols) * tw, y: (rows - 1 - n / cols) * th, width: tw, height: th))
            n += 1
        }
        write(ctx.makeImage()!, URL(fileURLWithPath: out))
    }

    /// The gallery: (session index in Trace.runs, frame, force Hi-Res, file name)
    static let shots: [(Int, UInt64, Bool, String)] = [
        (0, 120, false, "02_bbc_main_menu"),
        (0, 240, false, "03_bbc_pits"),
        (0, 480, false, "04_bbc_silverstone"),
        (0, 1200, false, "05_hires_silverstone_map"),
        (1, 1440, false, "06_hires_brands_hatch_map"),
        (1, 2160, false, "07_bbc_brands_hatch_map"),
        (5, 1320, false, "08_hires_nurburgring_map"),
        (6, 3840, false, "09_bbc_race_grid"),
        (6, 4620, true, "10_hires_race"),
        (6, 5280, true, "11_hires_race_map"),
    ]

    static func run(_ out: String) {
        let dir = URL(fileURLWithPath: out)
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        // The Revs+ loader: its loading screen and the track menu with Silverstone chosen
        let data = try! GameData.load(.Silverstone)
        var tt = [UInt32](repeating: 0, count: TT_W * TT_H)
        var win = [UInt32](repeating: 0, count: WIN_W * WIN_H)
        let scr = Mem()
        Loader.loading_screen(scr, data.pluscrn)
        render_teletext_to_window(scr, data.teletext_font, &tt, &win)
        KeyStrip.render_loader_strip(&win, data.mos_font, Mem(), nil, false, false)
        write(framed(makeImage(win)!), dir.appendingPathComponent("00_loading_screen.png"))
        let w = Loader.menu(scr)
        Loader.choose(w, 5)
        render_teletext_to_window(w.scr, data.teletext_font, &tt, &win)
        KeyStrip.render_loader_strip(&win, data.mos_font, Mem(), nil, false, false)
        write(framed(makeImage(win)!), dir.appendingPathComponent("01_track_menu.png"))

        for run in Set(shots.map { $0.0 }).sorted() {
            let (track, comp) = Trace.runs[run]
            let mine = shots.filter { $0.0 == run }
            let last = mine.map { $0.1 }.max()!
            let d = try! GameData.load(track)
            let c = Composer(d)
            _ = Trace.trace(track, comp, comp ? last / 2 + 1 : last + 1, d) { f, g, snap, hires, map, level in
                for (_, frame, hi, name) in mine where frame == f {
                    if let img = c.compose(g, snap, hires: hi || hires, map: map, level: level) {
                        write(framed(img), dir.appendingPathComponent(name + ".png"))
                    }
                }
            }
        }
    }

    static func contact(_ out: String) {
        let dir = URL(fileURLWithPath: out)
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let tw = 240, th = 162, cols = 6, rows = 5, every: UInt64 = 120
        for (track, comp) in Trace.runs {
            let data = try! GameData.load(track)
            let c = Composer(data)
            let ctx = CGContext(data: nil, width: tw * cols, height: th * rows, bitsPerComponent: 8, bytesPerRow: 0,
                                space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
            ctx.interpolationQuality = .medium
            var n = 0
            let step = comp ? every * 2 : every
            _ = Trace.trace(track, comp, comp ? 7200 / 2 : 3600, data) { f, g, snap, hires, map, level in
                guard f % step == 0, n < cols * rows, let img = c.compose(g, snap, hires: hires, map: map, level: level) else { return }
                ctx.draw(img, in: CGRect(x: (n % cols) * tw, y: (rows - 1 - n / cols) * th, width: tw, height: th))
                n += 1
            }
            write(ctx.makeImage()!, dir.appendingPathComponent("\(track)\(comp ? "_comp" : "").png"))
        }
    }
}
