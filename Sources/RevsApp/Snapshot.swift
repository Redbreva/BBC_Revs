import AppKit
import BBCFrame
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
    static func framed(_ img: CGImage, menu: CGImage? = nil, _ look: StripLook) -> CGImage {
        let ctx = CGContext(data: nil, width: 1024, height: 832, bitsPerComponent: 8, bytesPerRow: 0,
                            space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
        ctx.translateBy(x: 0, y: 832)
        ctx.scaleBy(x: 1, y: -1)
        GameView.drawFrame(img, menu: menu, strip: StripPicture().image(look, width: 1024), in: ctx, size: CGSize(width: 1024, height: 832))
        return ctx.makeImage()!
    }

    /// The window's frame buffer as the game fills it
    final class Composer {
        var bmp = [UInt32](repeating: 0, count: BBC_W * BBC_H)
        var tt = [UInt32](repeating: 0, count: TT_W * TT_H)
        var win = [UInt32](repeating: 0, count: WIN_W * WIN_H)
        let hr = HiResRenderer()
        let tm = TrackMap(true_start: true)
        let data: GameData
        /// The strip that goes under the last picture
        var strip = StripLook()
        init(_ data: GameData) { self.data = data }

        func compose(_ g: GameState, _ snap: FrameSnapshot, hires: Bool, map: Bool, level: AutoLevel?) -> CGImage? {
            let on_track = snap.end_ula_ctrl & 0x02 == 0
            if hires && on_track {
                hr.render(g, data.mos_font, &win)
            } else {
                render_to_window(g, snap, data.teletext_font, &bmp, &tt, &win)
            }
            if map && on_track { tm.draw(&win, g.m, others: !g.finishing) }
            var s = Strip.State(place: on_track ? .track : .menu, map: map, hires: hires)
            s.paused = on_track && g.m[Sym.configPause] & 0x80 != 0
            s.lineAvailable = hires && on_track && RacingLine.isPractice(g.m)
            s.lineMode = hr.racingLineMode
            strip = Strip.look(Strip.buttons(s))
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

    /// Twelve views round a circuit in Hi-Res, every `step` segments from `first`, on one sheet (`--views <png> <track> <first> <step>`)
    static func views(_ out: String, _ track: Track, _ first: Int, _ step: Int) {
        let c = Composer(try! GameData.load(track))
        let tw = 640, th = 432, cols = 3, rows = 4
        let ctx = CGContext(data: nil, width: tw * cols, height: th * rows, bitsPerComponent: 8, bytesPerRow: 0,
                            space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
        ctx.interpolationQuality = .medium
        var n = 0, spent = 0.0, worst = 0.0
        TrackSurvey.views(track, first, step, cols * rows) { seg, g, snap in
            let t = CFAbsoluteTimeGetCurrent()
            c.hr.render(g, c.data.mos_font, &c.win)
            let took = CFAbsoluteTimeGetCurrent() - t
            spent += took
            worst = Swift.max(worst, took)
            guard let img = c.compose(g, snap, hires: true, map: true, level: nil) else { return }
            ctx.draw(img, in: CGRect(x: (n % cols) * tw, y: (rows - 1 - n / cols) * th, width: tw, height: th))
            n += 1
        }
        print(String(format: "a picture takes %.1f ms, at worst %.1f ms", spent / Double(Swift.max(n, 1)) * 1000, worst * 1000))
        write(ctx.makeImage()!, URL(fileURLWithPath: out))
    }

    /// The scripted race as it sounds in Hi-Res (`--race-sound <wav> <first frame> <frames>`), with what is heard, for checking the other cars' engines
    static func raceSound(_ out: String, _ first: UInt64, _ count: UInt64) {
        let (track, comp) = Trace.runs[6]
        let data = try! GameData.load(track)
        let own = PulseEngine(), rivals = RivalMix(), ears = RivalEars()
        var pcm = Data(), spent = 0.0, peak: Float = 0, sums = (0.0, 0.0)
        own.active = true
        _ = Trace.trace(track, comp, (first + count) / 2 + 1, data) { f, g, snap, _, _, _ in
            guard f >= first, f < first + count else { return }
            let on_track = snap.end_ula_ctrl & 0x02 == 0, running = g.m[Sym.engineStatus] & 0x80 != 0
            own.target_rpm = on_track && running ? Double(g.m[Sym.revCount]) * 1000 / 16.89 : 0
            own.target_throttle = running && g.m[Sym.throttleBrakeState] == 1 ? Double(g.m[Sym.throttleBrake]) / 255 : 0
            let t = CFAbsoluteTimeGetCurrent()
            let cars = on_track ? ears.hear(g.m) : []
            rivals.set(cars)
            for _ in 0 ..< 960 {
                let v = own.next_sample(48000), (l, r) = rivals.next(48000)
                for s in [Audio.limited(v + l), Audio.limited(v + r)] {
                    peak = Swift.max(peak, abs(s))
                    withUnsafeBytes(of: Int16(s * 32767).littleEndian) { pcm.append(contentsOf: $0) }
                }
                sums.0 += Double(l * l); sums.1 += Double(r * r)
            }
            spent += CFAbsoluteTimeGetCurrent() - t
            if (f - first) % 25 == 24 {
                print(f, String(format: "L %.3f R %.3f |", (sums.0 / 24000).squareRoot(), (sums.1 / 24000).squareRoot()),
                      cars.map { String(format: "car %d %.0f m side %.2f %.0f rpm%@", $0.driver, $0.distance, $0.side, $0.rpm, $0.throttle == 0 ? " lifted" : "") }.joined(separator: ", "))
                sums = (0, 0)
            }
        }
        var head = Data()
        func u32(_ v: Int) { withUnsafeBytes(of: UInt32(v).littleEndian) { head.append(contentsOf: $0) } }
        func u16(_ v: Int) { withUnsafeBytes(of: UInt16(v).littleEndian) { head.append(contentsOf: $0) } }
        head.append(contentsOf: "RIFF".utf8); u32(36 + pcm.count); head.append(contentsOf: "WAVEfmt ".utf8); u32(16); u16(1); u16(2)
        u32(48000); u32(192000); u16(4); u16(16); head.append(contentsOf: "data".utf8); u32(pcm.count)
        try! (head + pcm).write(to: URL(fileURLWithPath: out))
        // For comparison, the player's own engine flat out
        let alone = PulseEngine()
        alone.active = true; alone.target_rpm = 6000; alone.target_throttle = 1
        for _ in 0 ..< 48000 { _ = alone.next_sample(48000) }
        let loud = ((0 ..< 48000).reduce(0.0) { a, _ in let v = Double(alone.next_sample(48000)); return a + v * v } / 48000).squareRoot()
        print(String(format: "the player's engine flat out %.3f", loud))
        print(String(format: "peak %.2f; working it out took %.1f%% of the time it lasts", peak, spent / (Double(pcm.count) / 192000) * 100))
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
        write(framed(makeImage(win)!, Strip.look(Strip.buttons(Strip.State(place: .title)))), dir.appendingPathComponent("00_loading_screen.png"))
        let w = Loader.menu(scr)
        Loader.choose(w, 5)
        render_teletext_to_window(w.scr, data.teletext_font, &tt, &win)
        write(framed(makeImage(win)!, Strip.look(Strip.buttons(Strip.State(place: .tracks)))), dir.appendingPathComponent("01_track_menu.png"))

        for run in Set(shots.map { $0.0 }).sorted() {
            let (track, comp) = Trace.runs[run]
            let mine = shots.filter { $0.0 == run }
            let last = mine.map { $0.1 }.max()!
            let d = try! GameData.load(track)
            let c = Composer(d)
            _ = Trace.trace(track, comp, comp ? last / 2 + 1 : last + 1, d) { f, g, snap, hires, map, level in
                for (_, frame, hi, name) in mine where frame == f {
                    if let img = c.compose(g, snap, hires: hi || hires, map: map, level: level) {
                        write(framed(img, c.strip), dir.appendingPathComponent(name + ".png"))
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

    // MARK: The Hi-Res menus

    /// One thing the scripted player does at a menu
    private enum Act {
        case shot(String), key(Key), click(CGFloat, CGFloat), drag(CGFloat, CGFloat, CGFloat), pad(PadReading), wait(Int)
        /// Go on when this is asked; `track`: when driving
        case until((MenuPrompt?) -> Bool), track, untilTable
        case bbc([UInt8])
        case qualified
    }

    /// Plays the Hi-Res menus as a player would (keys, mouse and controller through HiResMenu),
    /// from the title to a race and its tables, writing each screen: the README's pictures, and a check
    static func menus(_ out: String, checks: Bool = true) {
        let dir = URL(fileURLWithPath: out)
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let data = try! GameData.load(.Silverstone)
        let blank = makeImage([UInt32](repeating: 0, count: WIN_W * WIN_H))!
        let strip = { (place: Strip.Place) in Strip.look(Strip.buttons(Strip.State(place: place, hires: true))) }
        let loader = HiResMenu()
        write(framed(blank, menu: loader.titlePicture(), strip(.title)), dir.appendingPathComponent("12_hires_title.png"))
        for i in 0 ..< 6 where checks || i == 4 {
            write(framed(blank, menu: loader.tracksPicture(i), strip(.tracks)), dir.appendingPathComponent(i == 4 ? "13_hires_track_menu.png" : "x_track_\(i + 1).png"))
        }

        var a = PadReading(), down = PadReading(), right = PadReading(), b = PadReading()
        a.fire = true; down.down = true; right.right = true; b.back = true
        let option = { (i: Int, n: Int) in Act.click(MenuScreens.row(i, n).midX, MenuScreens.row(i, n).midY) }
        let isWings = Act.until { if case .wings = $0 { return true } else { return false } }
        let practice: [Act] = [
            .until { $0 == .options(.main) }, .wait(30), .shot("14_hires_main_menu"), .key(.Enter),
            isWings, .wait(20), .shot("x_pits_20_20"),
            // Rear 35 by dragging, front 12 typed, then two steps with the controller
            .drag(400, 568, 278 + 222 * 35 / 40), .key(.Down), .key(.Key1), .key(.Key2), .pad(right), .pad(right), .wait(3),
            .shot("15_hires_pits"), .key(.Space), .track, .wait(60), .shot("x_driving"),
        ]
        let competition: [Act] = [
            .until { $0 == .options(.main) }, .wait(20), .pad(down), .wait(8), .shot("x_main_2"), .pad(a),
            .until { $0 == .options(.raceClass) }, .wait(20), .shot("x_class"), option(1, 3), .wait(8), option(1, 3),
            .until { $0 == .options(.qualifying) }, .wait(20), .shot("x_qualifying"), .key(.Key1), .key(.Space),
            .until { $0 == .name }, .wait(20), .shot("x_name_empty"), .key(.M), .key(.A), .key(.R), .key(.K), .key(.X), .key(.Backspace), .wait(3),
            .shot("16_hires_driver"), .key(.Enter),
            isWings, .wait(20), .pad(a), .track, .wait(100), .qualified,
            .until { $0 == .options(.anotherDriver) }, .wait(20), .shot("x_another"), option(0, 2),
            .until { $0 == .name }, .wait(20), .pad(a), isWings, .wait(20), .pad(a), .track, .wait(100), .qualified,
            .until { $0 == .options(.anotherDriver) }, .wait(20), .key(.Down), .key(.Space),
            .until { $0 == .raceStandard }, .wait(20), .shot("x_standard"), .pad(a),
            .untilTable, .wait(60), .shot("17_hires_grid"), .key(.Space),
            .until { $0 == .options(.laps) }, .wait(20), .shot("x_laps"), .key(.Enter),
            .until { $0 == .driver }, .wait(20), .shot("x_driver"), .click(500, 300),
            isWings, .wait(20), .key(.Space), .track, .wait(200), .shot("x_race"),
            // Retire, and the tables after a race
            .bbc([1, 23]), .untilTable, .wait(60), .shot("x_table_1"), .key(.Space), .wait(120), .shot("x_table_2"), .key(.Space), .wait(120), .shot("x_table_3"),
            .pad(b), .wait(120), .shot("x_table_4"),
        ]
        for (label, script) in [("practice", practice), ("competition", competition)] {
            let menu = HiResMenu(), comp = Composer(data)
            Extras.set_all(true)
            var acts = script, wait = 0, frames = 0
            var hold: (MenuRaw, Int)?
            var strike = 0
            var bbc: ([UInt8], Int) = ([], 0)
            run_revs(.Silverstone, data) { g, h, snap in
                frames += 1
                h.sound_log.removeAll()
                let on_track = snap.end_ula_ctrl & 0x02 == 0
                var raw = MenuRaw()
                if let (r, n) = hold {
                    raw = r
                    raw.pressed = []
                    raw.clicks = []
                    hold = n > 1 ? (r, n - 1) : nil
                } else if wait > 0 {
                    wait -= 1
                } else if let act = acts.first {
                    var done = true
                    switch act {
                    case .wait(let n): wait = n
                    case .shot(let name) where !checks && name.hasPrefix("x_"): break
                    case .shot(let name):
                        let img = comp.compose(g, snap, hires: true, map: false, level: nil)!
                        write(framed(img, menu: on_track ? nil : menu.picture(g, .Silverstone), comp.strip), dir.appendingPathComponent(name + ".png"))
                        if !on_track, checks { // and the BBC's screen, to compare
                            write(framed(img, comp.strip), dir.appendingPathComponent("bbc_" + name + ".png"))
                        }
                    case .key(let k): raw.pressed = [(k, false)]; raw.held = [k]; hold = (raw, 3); wait = 5
                    case .click(let x, let y):
                        raw.mouse = CGPoint(x: x, y: y); raw.clicks = [raw.mouse!]; raw.mouseDown = true; hold = (raw, 3); wait = 5
                    case .drag(let x, let y, let to):
                        raw.mouse = CGPoint(x: x, y: y); raw.clicks = [raw.mouse!]; raw.mouseDown = true
                        var r = raw; r.mouse = CGPoint(x: to, y: y + 60); hold = (r, 5); wait = 5
                    case .pad(let p): raw.pad = p; hold = (raw, 3); wait = 5
                    case .until(let f): done = !on_track && f(g.menu)
                    case .untilTable: done = { if case .table = g.menu { return true } else { return false } }()
                    case .track: done = on_track
                    case .bbc(let k): bbc = (k, 10); wait = 12
                    case .qualified:
                        // Run the qualifying clock out
                        Trace.endQualifying(g, UInt8(min(strike / 100, 1)))
                        strike += 1
                        done = !on_track
                        if done { strike = 0 }
                    }
                    if done { acts.removeFirst() }
                }
                h.keys_down.removeAll()
                if on_track { menu.driving(g, raw.pad) } else {
                    if !h.waiting_for_key { h.key_buffer.removeAll() }
                    h.keys_down.formUnion(menu.frame(g, h, raw, hires: true, restart: false))
                }
                if bbc.1 > 0 { h.keys_down.formUnion(bbc.0); bbc.1 -= 1 }
                if frames > 40000 { print("STUCK in \(label): \(acts.count) steps left, at \(String(describing: g.menu)), driver \(String(describing: menu.driver.prompt))"); return false }
                if acts.isEmpty {
                    print("\(label) played through in \(frames) frames: wings \(menu.driver.wings), drivers \((0 ..< 20).map { g.driverName($0) })")
                    return false
                }
                return true
            }
        }
    }

    // MARK: The window's own loop

    /// Runs Game itself, with the keys, mouse and controller put where the window puts them
    /// (`RevsApp --playtest`): the loader, F12 on every screen, the pits, the track and Change Track
    static func playtest() -> Bool {
        let shared = Shared()
        Extras.set_all(true)
        let game = Game(shared: shared, data: try! GameData.load(.Silverstone), sound: false, track: nil, maxFrames: nil, toggleFullScreen: {},
                        chooseControl: { j in shared.with { if shared.controller { shared.joystick = j ?? !shared.joystick } } })
        game.hiresMode = false
        var ok = true
        func check(_ what: String, _ limit: Double = 4, _ f: () -> Bool) {
            let end = CFAbsoluteTimeGetCurrent() + limit
            while CFAbsoluteTimeGetCurrent() < end { if shared.with(f) { print("ok    \(what)"); return }; Thread.sleep(forTimeInterval: 0.01) }
            print("FAIL  \(what) (at \(String(describing: game.menu.driver.prompt)))")
            ok = false
        }
        func press(_ k: Key) {
            shared.with { shared.held.insert(k); shared.pressed.append((k, false)) }
            Thread.sleep(forTimeInterval: 0.08)
            _ = shared.with { shared.held.remove(k) }
            Thread.sleep(forTimeInterval: 0.1)
        }
        func click(_ x: CGFloat, _ y: CGFloat, to: CGFloat? = nil) {
            shared.with { shared.menuMouse = CGPoint(x: x, y: y); shared.menuClicks.append(shared.menuMouse!); shared.menuMouseDown = true }
            Thread.sleep(forTimeInterval: 0.08)
            if let to { shared.with { shared.menuMouse = CGPoint(x: to, y: y) }; Thread.sleep(forTimeInterval: 0.08) }
            shared.with { shared.menuMouseDown = false }
            Thread.sleep(forTimeInterval: 0.1)
        }
        func pad(_ f: (inout PadReading) -> Void) {
            var p = PadReading(); f(&p)
            shared.with { shared.pad = p }
            Thread.sleep(forTimeInterval: 0.08)
            shared.with { shared.pad = PadReading() }
            Thread.sleep(forTimeInterval: 0.1)
        }
        /// The strip's button for F\(n), clicked
        func strip(_ n: Int) {
            shared.with { shared.clicks.append((8 + Float(n - 1) * 79 + 30, Float(GAME_H) + 30)) }
            Thread.sleep(forTimeInterval: 0.15)
        }
        let hires = { shared.menu != nil }
        var wings: MenuPrompt? { game.menu.driver.prompt }
        game.start()
        check("the title in Classic") { shared.frameSerial > 5 && !hires() }
        press(.F12)
        check("F12 on the title") { hires() }
        press(.F8)
        check("F8 does nothing with no controller") { !shared.joystick }
        shared.with { shared.controller = true }
        strip(8)
        check("CONTROL clicked on the title: JOYSTICK") { shared.joystick && hires() }
        press(.F8)
        check("F8 on the title: KEYS") { !shared.joystick }
        press(.F3)
        check("F3 on the title: the sound off") { !game.soundOn }
        press(.F3)
        Thread.sleep(forTimeInterval: 3.5)
        press(.F1)
        strip(8)
        check("CONTROL clicked on the track menu: JOYSTICK") { shared.joystick }
        press(.F12)
        check("F12 on the track menu, to Classic") { !hires() }
        pad { $0.down = true } // Classic: the first track
        pad { $0.down = true } // Donington
        press(.F12)
        check("and back") { hires() }
        press(.Up) // Brands Hatch
        click(246, 128 + 3 * 95 + 40) // Oulton Park
        pad { $0.fire = true }
        check("the first menu") { hires() && game.menu.driver.prompt == .options(.main) }
        Thread.sleep(forTimeInterval: 0.4)
        press(.Space)
        check("the pits") { wings == .wings(0) }
        Thread.sleep(forTimeInterval: 0.3)
        click(400, 568, to: 278 + 222 * 0.75)
        check("the rear wing dragged to 30") { game.menu.driver.rear == 30 }
        press(.F12)
        check("F12 in the pits, to Classic") { !hires() }
        press(.F12)
        check("and back again") { hires() }
        press(.Down); press(.Key1); press(.Key7)
        check("the front wing typed as 17") { game.menu.driver.front == 17 }
        click(800, 741)
        check("on the track") { !hires() && game.menu.driver.wings == (game.menu.driver.rear, 17) }
        Thread.sleep(forTimeInterval: 0.5)
        let mem = { (a: Int) in game.memory?[a] ?? 0 }
        let bbcJoystick = { mem(Sym.configJoystick) & 0x80 != 0 }, paused = { mem(Sym.configPause) & 0x80 != 0 }
        // The pads above come and go; from here one stays
        shared.with { shared.pad = shared.joystick ? PadReading() : nil }
        check("JOYSTICK reaches the game") { bbcJoystick() }
        press(.F8); shared.with { shared.pad = nil }
        check("F8 on the track: KEYS reaches the game") { !shared.joystick && !bbcJoystick() }
        press(.F2)
        check("F2 pauses") { paused() }
        strip(8); shared.with { shared.pad = PadReading() }
        check("CONTROL clicked while paused") { shared.joystick && paused() }
        press(.F1)
        check("F1 resumes, with the joystick") { !paused() && bbcJoystick() }
        press(.F2)
        check("F2 pauses again") { paused() }
        press(.F2)
        check("F2 resumes") { !paused() }
        press(.F5)
        check("F5: CAS on") { mem(Sym.configAssist) & 0x80 != 0 }
        press(.F5)
        check("F5: CAS off") { mem(Sym.configAssist) & 0x80 == 0 }
        press(.F6)
        check("F6: the map") { game.showMap }
        let serial = shared.with { shared.frameSerial }
        check("the track is moving at 50 Hz") { shared.frameSerial > serial + 40 }
        // In practice the original's Retire goes back to the start, with the engine off
        shared.with { game.memory?[Sym.engineStatus] = 0xFF }
        press(.F9)
        check("F9 retires: back to the start") { !hires() && mem(Sym.engineStatus) == 0 }
        Thread.sleep(forTimeInterval: 0.3)
        press(.F4)
        check("F4: the pits") { if case .wings = game.menu.driver.prompt { return hires() } else { return false } }
        press(.F11)
        Thread.sleep(forTimeInterval: 0.3)
        press(.F1)
        check("F11 and F1: back to the last track's first menu") { hires() && game.menu.driver.prompt == .options(.main) }
        press(.F1)
        check("F1 to the pits again") { if case .wings = game.menu.driver.prompt { return true } else { return false } }
        Thread.sleep(forTimeInterval: 0.3)
        press(.F9)
        check("F9 in the pits: Restart Game") { hires() && game.menu.driver.prompt == .options(.main) }
        press(.F1)
        Thread.sleep(forTimeInterval: 0.6)
        press(.F1)
        check("on the second track, still with the joystick") { !hires() && bbcJoystick() }
        shared.with { shared.changeTrack = true }
        check("Change Track: the track menu") { hires() }
        return ok
    }
}
