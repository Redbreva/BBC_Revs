import AppKit
import RevsCore

/// What the window and the game thread share: the keys, the mouse, the
/// controller and the finished picture. Everything in it is behind `lock`.
final class Shared {
    let lock = NSLock()
    var held = Set<Key>()
    var pressed: [(Key, Bool)] = [] // key, is a repeat
    var clicks: [(Float, Float)] = []
    var mouse: (Float, Float)?
    var pad: PadReading?
    var fullScreen = false
    var changeTrack = false
    /// The controller is driving on the track, so losing it should pause the game
    var padDriving = false
    var paused = false
    /// Set to pause the game (the controller has gone)
    var autoPause = false
    var frame = [UInt32](repeating: 0, count: WIN_W * WIN_H)
    var frameSerial = 0
    /// A Hi-Res menu, in place of the picture in `frame` (the key strip still comes from there),
    /// with the mouse in its 1024 x 768
    var menu: CGImage?
    var menuMouse: CGPoint?
    var menuMouseDown = false
    var menuClicks: [CGPoint] = []

    func with<T>(_ f: () -> T) -> T { lock.lock(); defer { lock.unlock() }; return f() }
}

/// The game, on its own thread: the Revs+ loader, then the track, at 50 Hz
/// (RUST/src/main.rs).
final class Game {
    let shared: Shared
    var data: GameData
    let audio: Audio?
    let firstTrack: Track?
    var maxFrames: UInt64?
    let toggleFullScreen: () -> Void

    // What the window keeps from one track to the next
    var showMap = false
    /// Classic the first time the game is run, then the display last chosen
    var hiresMode = UserDefaults.standard.bool(forKey: "hiresMode") {
        didSet { UserDefaults.standard.set(hiresMode, forKey: "hiresMode") }
    }
    let pad = Pad()
    let menu = HiResMenu()
    /// The track menu starts on the track last raced
    private var lastTrack = Track.Silverstone

    private let framePeriod = 0.020

    init(shared: Shared, data: GameData, sound: Bool, track: Track?, maxFrames: UInt64?, toggleFullScreen: @escaping () -> Void) {
        self.shared = shared
        self.data = data
        audio = sound ? Audio() : nil
        firstTrack = track
        self.maxFrames = maxFrames
        self.toggleFullScreen = toggleFullScreen
    }

    func start() {
        let t = Thread { [self] in
            run()
            DispatchQueue.main.async { NSApp.terminate(nil) }
        }
        t.qualityOfService = .userInteractive
        t.stackSize = 16 << 20
        t.start()
    }

    private func publish(_ buf: [UInt32], _ picture: CGImage? = nil) {
        shared.with {
            // A menu mostly stands still: nothing to draw again
            if let picture, picture === shared.menu, buf == shared.frame { return }
            shared.menu = picture
            shared.frame = buf
            shared.frameSerial += 1
        }
    }

    private func sleepUntil(_ t: Double) {
        let d = t - CFAbsoluteTimeGetCurrent()
        if d > 0 { Thread.sleep(forTimeInterval: d) }
    }

    private func run() {
        var first = true
        while true {
            var tt = [UInt32](repeating: 0, count: TT_W * TT_H)
            var win = [UInt32](repeating: 0, count: WIN_W * WIN_H)
            let track: Track
            if let t = firstTrack, first {
                track = t
            } else {
                guard let (chosen, loaderFrames) = runLoader(&tt, &win, loadingScreen: first) else { return }
                if let limit = maxFrames {
                    if loaderFrames >= limit { return }
                    maxFrames = limit - loaderFrames
                }
                do { try data.reload_track(chosen) } catch { fatalError("\(error)") }
                track = chosen
            }
            first = false
            if !play(track, &tt, &win) { return }
        }
    }

    // MARK: The Revs+ loader

    /// Everything since last asked: for the menus, and the strip's clicks and mouse
    private func takeInput() -> (MenuRaw, [(Float, Float)], (Float, Float)?) {
        shared.with {
            let raw = MenuRaw(pressed: shared.pressed, held: shared.held, mouse: shared.menuMouse, mouseDown: shared.menuMouseDown,
                              clicks: shared.menuClicks, pad: shared.pad)
            let c = shared.clicks
            shared.pressed.removeAll()
            shared.clicks.removeAll()
            shared.menuClicks.removeAll()
            return (raw, c, shared.mouse)
        }
    }

    /// The strip in the loader: every button greyed out but Full Screen and F12
    private func loaderStrip(_ win: inout [UInt32], _ clicks: [(Float, Float)], _ mouse: (Float, Float)?, _ ctl: Bool) {
        let empty = Mem()
        let actions = KeyStrip.buttons(empty, false, nil, false, false, false).map { $0.action }
        let at = { (p: (Float, Float)) in KeyStrip.button_at(p.0, p.1, actions.count).flatMap { ["fullscreen", "hires"].contains(actions[$0]) ? $0 : nil } }
        for i in clicks.compactMap(at) { if actions[i] == "hires" { hiresMode.toggle() } else { toggleFullScreen() } }
        let full = shared.with { shared.fullScreen }
        KeyStrip.render_loader_strip(&win, data.mos_font, empty, mouse.flatMap(at), hiresMode, full, ctl)
    }

    private func runLoader(_ tt: inout [UInt32], _ win: inout [UInt32], loadingScreen: Bool) -> (Track, UInt64)? {
        let scr = Mem()
        var frames: UInt64 = 0
        var next = CFAbsoluteTimeGetCurrent()
        _ = takeInput()

        // 1. The PLUSCRN title screen, up to 150 frames or until a key is pressed
        Loader.loading_screen(scr, data.pluscrn)
        render_teletext_to_window(scr, data.teletext_font, &tt, &win)
        // In Hi-Res it waits to be started; in Classic it goes on by itself, as it always has
        var shown = loadingScreen ? 0 : Loader.LOADING_FRAMES
        while shown < Loader.LOADING_FRAMES {
            let (raw, clicks, mouse) = takeInput()
            loaderStrip(&win, clicks, mouse, pad.poll_connected(raw.pad))
            let keys = raw.pressed.filter { !$0.1 }.map { $0.0 }
            for k in keys where k == .F12 { hiresMode.toggle() }
            let e = menu.events(raw, nil)
            publish(win, hiresMode ? menu.titlePicture() : nil)
            frames += 1
            if let limit = maxFrames, frames >= limit { return (.Silverstone, frames) }
            if keys.contains(where: { $0 != .F12 }) || e.confirm { break }
            if hiresMode && raw.clicks.contains(where: { $0.y < MenuScreens.H }) { break }
            if !hiresMode { shown += 1 }
            next += framePeriod
            sleepUntil(next)
        }

        // 2. The mode 7 track menu, and the Hi-Res one
        var chosen: Int? // 1 to 6
        var w = Loader.menu(scr)
        render_teletext_to_window(w.scr, data.teletext_font, &tt, &win)
        let last = (Loader.TRACKS.firstIndex(of: lastTrack) ?? 4) + 1
        while true {
            let (raw, clicks, mouse) = takeInput()
            loaderStrip(&win, clicks, mouse, pad.poll_connected(raw.pad))
            for (k, again) in raw.pressed where k == .F12 && !again { hiresMode.toggle() }
            var keyboard = raw
            if !hiresMode { // The BBC's menu takes 1 to 6, SPACE and Return; and the controller
                keyboard.pressed = raw.pressed.filter { Key.numbers[$0.0] != nil || [.Space, .Enter, .NumPadEnter].contains($0.0) }
                keyboard.clicks = []
                keyboard.mouse = nil
            }
            let e = menu.events(keyboard, nil, tracks: true)
            let was = chosen
            var go = e.confirm || e.next
            let now = chosen ?? (hiresMode ? last : 0)
            if e.up { chosen = max(now - 1, 1) }
            if e.down { chosen = min(now + 1, 6) }
            for d in e.digits where (1 ... 6).contains(d) { chosen = d }
            if let c = e.click { if c == now { go = true }; chosen = c }
            if hiresMode && go { chosen = chosen ?? last }
            if let n = chosen, n != was {
                w = Loader.menu(scr)
                Loader.choose(w, n)
                render_teletext_to_window(w.scr, data.teletext_font, &tt, &win)
                loaderStrip(&win, [], mouse, pad.connected)
            }
            publish(win, hiresMode ? menu.tracksPicture((chosen ?? last) - 1) : nil)
            frames += 1
            if let limit = maxFrames, frames >= limit {
                return (chosen.map { Loader.TRACKS[$0 - 1] } ?? .Silverstone, frames)
            }
            if go, let n = chosen {
                // Wait for the key to be let go, so it does not reach the game
                while shared.with({ !shared.held.isDisjoint(with: [.Space, .Enter, .NumPadEnter]) }) {
                    Thread.sleep(forTimeInterval: framePeriod)
                }
                lastTrack = Loader.TRACKS[n - 1]
                return (lastTrack, frames)
            }
            next += framePeriod
            sleepUntil(next)
        }
    }

    // MARK: The game

    /// Plays a track until Change Track (true) or quitting (false).
    private func play(_ track: Track, _ tt: inout [UInt32], _ win: inout [UInt32]) -> Bool {
        audio?.reset(true)
        defer { audio?.reset(false) }
        let teletext_font = data.teletext_font, mos_font = data.mos_font
        var bmp = [UInt32](repeating: 0, count: BBC_W * BBC_H)
        var ttBuf = tt, winBuf = win
        var strip_inject: ([UInt8], UInt8, Int)?
        var was_waiting = false
        var suppress_enter_space = false
        var suppress_enter_in_buffer = false
        var auto_driver: AutoDriver?
        // Frames left to go on asking for a pause
        var pause_frames = 0
        let track_map = TrackMap(true_start: true)
        let hires_renderer = HiResRenderer()
        var next_tick = CFAbsoluteTimeGetCurrent() + framePeriod
        var change_track = false
        let maxFrames = self.maxFrames
        _ = takeInput()
        shared.with { shared.changeTrack = false; shared.autoPause = false }
        defer { shared.with { shared.padDriving = false; shared.paused = false } }

        let on_frame: FrameCallback = { [self] g, h, snap in
            let on_track = snap.end_ula_ctrl & 0x02 == 0
            if let au = audio {
                let events = h.sound_log
                h.sound_log.removeAll()
                au.push(events)
                let running = g.m[Sym.engineStatus] & 0x80 != 0
                let paused = g.m[Sym.configPause] & 0x80 != 0
                // The Hi-Res starter motor in place of the BBC's: while the engine is
                // off and T (INKEY 36, also the controller's Y) is held, unpaused
                let starter = !running && h.keys_down.contains(36) && !paused
                let rpm = running ? Double(g.m[Sym.revCount]) * 1000.0 / 16.89 : 0.0
                let throttle = running && g.m[Sym.throttleBrakeState] == 1 ? Double(g.m[Sym.throttleBrake]) / 255.0 : 0.0
                au.setHiRes(hiresMode && on_track, paused: paused, rpm: rpm, throttle: throttle, starter: starter)
            } else {
                h.sound_log.removeAll()
            }

            let hires_menu = hiresMode && !on_track
            if hiresMode && on_track {
                hires_renderer.render(g, mos_font, &winBuf)
            } else {
                render_to_window(g, snap, teletext_font, &bmp, &ttBuf, &winBuf)
            }
            if showMap && on_track { track_map.draw(&winBuf, g.m) }

            let (raw, clicks, mouse) = takeInput()
            var (pressedAll, held) = (raw.pressed, raw.held)
            let reading = raw.pad
            var restart = false
            let (full, wantTracks) = shared.with { () -> (Bool, Bool) in
                let t = shared.changeTrack
                shared.changeTrack = false
                return (shared.fullScreen, t)
            }
            let paused_now = on_track && g.m[Sym.configPause] & 0x80 != 0
            let joystick_mode = g.m[Sym.configJoystick] & 0x80 != 0
            shared.with {
                shared.paused = paused_now
                shared.padDriving = on_track && !paused_now && joystick_mode && auto_driver == nil
                if shared.autoPause { pause_frames = 100 }
                shared.autoPause = false
            }
            if paused_now || !on_track { pause_frames = 0 }
            if wantTracks {
                change_track = true
                return false
            }

            let auto_level = auto_driver?.level
            let joystick = pad.connected
            let btns = KeyStrip.buttons(g.m, showMap, auto_level, hiresMode, full, joystick)
            let hover = mouse.flatMap { KeyStrip.button_at($0.0, $0.1, btns.count) }
            for c in clicks {
                guard let idx = KeyStrip.button_at(c.0, c.1, btns.count), btns[idx].enabled else { continue }
                switch btns[idx].action {
                case "map": showMap.toggle()
                case "hires": hiresMode.toggle()
                case "fullscreen": toggleFullScreen()
                case "tracks":
                    change_track = true
                    return false
                case "autodrive": auto_driver = AutoLevel.next(auto_level).map { AutoDriver($0) }
                case nil where hires_menu && btns[idx].inkeys == [1, 122]:
                    // Restart Game: the pits only look for it once both wings are in
                    restart = true
                    strip_inject = ([1, 122], 5, idx)
                default: if !btns[idx].inkeys.isEmpty { strip_inject = (btns[idx].inkeys, 5, idx) }
                }
            }
            KeyStrip.render_strip(&winBuf, mos_font, g.m, hover, strip_inject?.2, showMap, auto_driver?.level, hiresMode, full, joystick)
            publish(winBuf, hires_menu ? menu.picture(g, track) : nil)

            if let limit = maxFrames, snap.frame_num >= limit { return false }

            // With Cmd down no key reaches the game (the menu has Cmd-T, Cmd-F, Cmd-Q)
            if held.contains(.LeftSuper) || held.contains(.RightSuper) {
                held.removeAll()
                pressedAll.removeAll()
            }
            let shift = held.contains(.LeftShift) || held.contains(.RightShift)
            let in_mode7 = snap.end_ula_ctrl & 0x02 != 0
            let enter_held = held.contains(.Enter) || held.contains(.NumPadEnter)
            if was_waiting && !h.waiting_for_key { suppress_enter_space = true }
            if !was_waiting && h.waiting_for_key && enter_held { suppress_enter_in_buffer = true }
            was_waiting = h.waiting_for_key
            if !enter_held {
                suppress_enter_space = false
                suppress_enter_in_buffer = false
            }

            h.keys_down.removeAll()
            // A Hi-Res menu has the keys to itself, but for SHIFT with an arrow (Restart Game)
            for k in held where !hires_menu || shift && (k == .Right || k == .LeftShift || k == .RightShift) {
                if let ik = key_to_inkey(k, shift) { h.keys_down.insert(ik) }
                // Return acts as SPACE in the mode 7 menus and at "press SPACE"
                if in_mode7 && !h.waiting_for_key && !suppress_enter_space && (k == .Enter || k == .NumPadEnter) {
                    h.keys_down.insert(99)
                }
            }
            if let (iks, rem, idx) = strip_inject {
                for ik in iks { h.keys_down.insert(ik) }
                strip_inject = rem - 1 == 0 ? nil : (iks, rem - 1, idx)
            }

            // SHIFT+f3 until the game has paused: it reads one shifted key at a time, and
            // the pad asks for the keyboard (SHIFT+f1) as soon as the controller goes
            if pause_frames > 0 {
                pause_frames -= 1
                h.keys_down.formUnion([1, 106])
            }

            let pressed = pressedAll.map { $0.0 }
            for (k, again) in pressedAll where k == .F12 && !again { hiresMode.toggle() }
            if hires_menu {
                if !h.waiting_for_key { h.key_buffer.removeAll() }
            } else if h.waiting_for_key {
                for k in pressed {
                    if suppress_enter_in_buffer && (k == .Enter || k == .NumPadEnter) { continue }
                    if let ch = key_to_ascii(k, shift) { h.key_buffer.append(ch) }
                }
            } else {
                h.key_buffer.removeAll()
                for k in pressed {
                    switch k {
                    case .M where on_track: showMap.toggle()
                    // P: pause or resume, C: computer assisted steering, as the strip's buttons
                    case .P where on_track && !shift, .C where on_track && !shift:
                        let cap = k == .P ? "P" : "C"
                        let b = KeyStrip.buttons(g.m, false, nil, false, false, false)
                        if let idx = b.firstIndex(where: { $0.key_cap == cap }) { strip_inject = (b[idx].inkeys, 5, idx) }
                    case .D where on_track: auto_driver = AutoLevel.next(auto_driver?.level).map { AutoDriver($0) }
                    default: break
                    }
                }
            }

            if let d = auto_driver {
                for ik in d.update(g, h, on_track) { h.keys_down.insert(ik) }
            } else {
                // The self-driver drives as a controller would, in place of the pad
                let pad_keys = pad.update(reading, g, h, on_track)
                if !hires_menu { h.keys_down.formUnion(pad_keys) }
            }
            if on_track {
                menu.driving(g, reading)
            } else {
                var r = raw
                r.pressed = pressedAll
                r.held = held
                h.keys_down.formUnion(menu.frame(g, h, r, hires: hires_menu, restart: restart))
            }

            let now = CFAbsoluteTimeGetCurrent()
            if next_tick > now { Thread.sleep(forTimeInterval: next_tick - now) }
            next_tick += framePeriod
            if next_tick + framePeriod * 4 < CFAbsoluteTimeGetCurrent() { next_tick = CFAbsoluteTimeGetCurrent() + framePeriod }
            return true
        }
        run_revs(track, data, on_frame)
        tt = ttBuf
        win = winBuf
        return change_track
    }
}
