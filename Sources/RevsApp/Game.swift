import AppKit
import BBCFrame
import RevsCore

/// What the window and the game thread share: the keys, the mouse, the
/// controller and the finished picture. Everything in it is behind `lock`.
final class Shared {
    let lock = NSLock()
    var held = Set<Key>()
    var pressed: [(Key, Bool)] = [] // key, is a repeat
    var clicks: [(Float, Float)] = []
    var mouse: (Float, Float)?
    /// The controller, while JOYSTICK is chosen (F8); nil with KEYS or no controller
    var pad: PadReading?
    /// A controller is connected; and JOYSTICK is chosen
    var controller = false, joystick = false
    var fullScreen = false
    var changeTrack = false
    /// Restart Game, from the Game menu
    var restartGame = false
    /// Practice-only optimal racing line mode (Hi-Res only)
    var racingLineMode: RacingLineMode = RacingLineMode(rawValue: UserDefaults.standard.integer(forKey: "revs.racingLineMode")) ?? .off
    /// True only while driving in Hi-Res Practice mode (never Qualifying or Race)
    var racingLineAvailable = false
    var hiresActive = false
    /// Currently active track name (for the racing line legend badge)
    var currentTrackName = "Silverstone"
    /// Demo playback requests and live telemetry for DemoCommentaryPanel
    var demoRequestTrack: Track?
    var demoRequestPath: String?
    var demoStopRequest = false
    var demoActive = false
    var demoTelemetry: DemoTelemetry?
    var demoEvents: [DemoCommentaryEvent] = []
    /// Last completed race replay (held in memory for chase-cam PoC playback)
    var lastRaceReplay: RaceReplay?
    var replayReadyOffer = false
    /// The controller is driving on the track, so losing it should pause the game
    var padDriving = false
    var paused = false
    /// Set to pause the game (the controller has gone)
    var autoPause = false
    /// The rumble: what the driver feels, while the controller is driving
    var hum: Float = 0, knock: RoadFeel.Knock?
    var frame = [UInt32](repeating: 0, count: WIN_W * WIN_H)
    var frameSerial = 0
    /// The key strip under the picture
    var strip = StripLook()
    /// A Hi-Res menu, in place of the picture in `frame`,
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
    let firstDemo: DemoRecording?
    var maxFrames: UInt64?
    let toggleFullScreen: () -> Void
    /// F8: joystick (true), keys (false) or the other one (nil)
    let chooseControl: (Bool?) -> Void

    // What the window keeps from one track to the next
    var showMap = false
    /// Classic the first time the game is run, then the display last chosen
    var hiresMode = UserDefaults.standard.bool(forKey: "hiresMode") {
        didSet { UserDefaults.standard.set(hiresMode, forKey: "hiresMode") }
    }
    /// F3
    private(set) var soundOn = true { didSet { audio?.muted = !soundOn } }
    let pad = Pad()
    let menu = HiResMenu()
    /// The running game's memory, for --playtest
    private(set) var memory: Mem?
    /// The track menu starts on the track last raced
    private var lastTrack = Track.Silverstone
    private var pendingDemo: DemoRecording?

    private static let wingsKey = "revs.wingsByTrack"

    private static func loadWings(for track: Track) -> (rear: Int, front: Int) {
        let dict = UserDefaults.standard.dictionary(forKey: wingsKey) as? [String: [String: Int]]
        if let entry = dict?["\(track)"], let r = entry["rear"], let f = entry["front"],
           (0 ... 40).contains(r), (0 ... 40).contains(f) {
            return (r, f)
        }
        return (20, 20)
    }

    private static func saveWings(for track: Track, rear: Int, front: Int) {
        guard (0 ... 40).contains(rear), (0 ... 40).contains(front) else { return }
        var dict = (UserDefaults.standard.dictionary(forKey: wingsKey) as? [String: [String: Int]]) ?? [:]
        if dict["\(track)"]?["rear"] == rear && dict["\(track)"]?["front"] == front { return }
        dict["\(track)"] = ["rear": rear, "front": front]
        UserDefaults.standard.set(dict, forKey: wingsKey)
    }

    private let framePeriod = 0.020

    init(shared: Shared, data: GameData, sound: Bool, track: Track?, demo: DemoRecording? = nil, maxFrames: UInt64?, toggleFullScreen: @escaping () -> Void,
         chooseControl: @escaping (Bool?) -> Void) {
        self.shared = shared
        self.data = data
        audio = sound ? Audio() : nil
        firstTrack = track
        firstDemo = demo
        pendingDemo = demo
        self.maxFrames = maxFrames
        self.toggleFullScreen = toggleFullScreen
        self.chooseControl = chooseControl
        if demo != nil {
            self.hiresMode = true
        }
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
            if let picture, picture === shared.menu, strip == shared.strip, buf == shared.frame { return }
            shared.menu = picture
            shared.strip = strip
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
            var demoForRun: DemoRecording? = nil
            if let d = pendingDemo {
                pendingDemo = nil
                demoForRun = d
                track = track_from_name(d.track) ?? .Silverstone
                hiresMode = true
                do { try data.reload_track(track) } catch { fatalError("\(error)") }
            } else if let t = firstTrack, first {
                track = t
            } else {
                guard let (chosen, loaderFrames) = runLoader(&tt, &win, loadingScreen: first) else { return }
                if let d = pendingDemo {
                    pendingDemo = nil
                    demoForRun = d
                    track = track_from_name(d.track) ?? chosen
                    hiresMode = true
                    do { try data.reload_track(track) } catch { fatalError("\(error)") }
                } else {
                    if let limit = maxFrames {
                        if loaderFrames >= limit { return }
                        maxFrames = limit - loaderFrames
                    }
                    do { try data.reload_track(chosen) } catch { fatalError("\(error)") }
                    track = chosen
                }
            }
            first = false
            lastTrack = track
            if !play(track, &tt, &win, demo: demoForRun) { return }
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

    /// What the strip shows that does not come from the game
    private func stripState(_ place: Strip.Place) -> Strip.State {
        shared.with {
            Strip.State(place: place, sound: soundOn, controller: shared.controller, joystick: shared.joystick,
                        full: shared.fullScreen, hires: hiresMode)
        }
    }

    /// The buttons that work on every screen; false for any other
    private func pressAnywhere(_ n: Int) -> Bool {
        switch n {
        case 3: soundOn.toggle()
        case 8: chooseControl(nil)
        case 10: toggleFullScreen()
        case 12: hiresMode.toggle()
        default: return false
        }
        return true
    }

    /// The strip the next picture is published with
    private var strip = StripLook()

    private func showStrip(_ btns: [StripButton], _ mouse: (Float, Float)?) {
        strip = Strip.look(btns, hover: mouse.flatMap { RevsCore.KeyStrip.button_at($0.0, $0.1, btns.count) })
    }

    /// F7 on the title screen: the track menu is there to choose which demo to watch
    private var choosingDemo = false

    /// The strip in the loader; true when F1 (PLAY) was pressed. F7 asks for the demo of `track`, or without one for the menu to choose it from
    private func loaderStrip(_ place: Strip.Place, _ raw: MenuRaw, _ clicks: [(Float, Float)],
                             _ mouse: (Float, Float)?, _ track: Track? = nil) -> Bool {
        var play = false
        for n in Strip.pressed(raw.pressed, shift: raw.shift, clicks, Strip.buttons(stripState(place))) {
            if pressAnywhere(n) { continue }
            if n == 1 { play = true }
            if n == 7 { if let track { shared.with { shared.demoRequestTrack = track } } else { choosingDemo = true } }
        }
        showStrip(Strip.buttons(stripState(place)), mouse)
        return play
    }

    private func runLoader(_ tt: inout [UInt32], _ win: inout [UInt32], loadingScreen: Bool) -> (Track, UInt64)? {
        let scr = Mem()
        var frames: UInt64 = 0
        var next = CFAbsoluteTimeGetCurrent()
        _ = takeInput()
        choosingDemo = false

        // 1. The PLUSCRN title screen, up to 150 frames or until a key is pressed
        Loader.loading_screen(scr, data.pluscrn)
        render_teletext_to_window(scr, data.teletext_font, &tt, &win)
        // In Hi-Res it waits to be started; in Classic it goes on by itself, as it always has
        var shown = loadingScreen ? 0 : Loader.LOADING_FRAMES
        while shown < Loader.LOADING_FRAMES {
            let (raw, clicks, mouse) = takeInput()
            let play = loaderStrip(.title, raw, clicks, mouse)
            let keys = raw.pressed.filter { !$0.1 }.map { $0.0 }
            let e = menu.events(raw, nil)
            publish(win, hiresMode ? menu.titlePicture() : nil)
            frames += 1
            if let limit = maxFrames, frames >= limit { return (.Silverstone, frames) }
            if play || keys.contains(where: { $0.function == nil }) || e.confirm { break }
            if choosingDemo || shared.with({ shared.demoRequestTrack != nil }) { break }      // taken up below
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
            let play = loaderStrip(.tracks, raw, clicks, mouse, Loader.TRACKS[(chosen ?? last) - 1])
            var keyboard = raw
            if !hiresMode { // The BBC's menu takes 1 to 6, SPACE and Return; and the controller
                keyboard.pressed = raw.pressed.filter { Key.numbers[$0.0] != nil || [.Space, .Enter, .NumPadEnter].contains($0.0) }
                keyboard.clicks = []
                keyboard.mouse = nil
            }
            let e = menu.events(keyboard, nil, tracks: true)
            let escape = raw.pressed.contains { $0.0 == .Escape }
            if e.back || escape || play || !hiresMode { choosingDemo = false }        // demos are only in Hi-Res
            let was = chosen
            var go = e.confirm || e.next || play
            let now = chosen ?? (hiresMode ? last : 0)
            if e.up { chosen = max(now - 1, 1) }
            if e.down { chosen = min(now + 1, 6) }
            for d in e.digits where (1 ... 6).contains(d) { chosen = d }
            if let c = e.click { if c == now { go = true }; chosen = c }
            if shared.with({ shared.demoRequestTrack != nil || shared.demoRequestPath != nil }) {
                if let p = shared.with({ let x = shared.demoRequestPath; shared.demoRequestPath = nil; return x }) {
                    pendingDemo = DemoPlayer.load(from: p)
                } else if let t = shared.with({ let x = shared.demoRequestTrack; shared.demoRequestTrack = nil; return x }) {
                    pendingDemo = DemoPlayer.load(track: t)
                }
                if let d = pendingDemo { return (track_from_name(d.track) ?? lastTrack, frames) }
            }
            if hiresMode && go { chosen = chosen ?? last }
            if let n = chosen, n != was {
                w = Loader.menu(scr)
                Loader.choose(w, n)
                render_teletext_to_window(w.scr, data.teletext_font, &tt, &win)
            }
            publish(win, hiresMode ? menu.tracksPicture((chosen ?? last) - 1, demo: choosingDemo) : nil)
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
                if choosingDemo { pendingDemo = DemoPlayer.load(track: lastTrack) }
                return (lastTrack, frames)
            }
            next += framePeriod
            sleepUntil(next)
        }
    }

    // MARK: The game

    /// Plays a track until Change Track (true) or quitting (false).
    private func play(_ track: Track, _ tt: inout [UInt32], _ win: inout [UInt32], demo: DemoRecording? = nil) -> Bool {
        audio?.reset(true)
        defer { audio?.reset(false) }
        let teletext_font = data.teletext_font, mos_font = data.mos_font
        var bmp = [UInt32](repeating: 0, count: BBC_W * BBC_H)
        var ttBuf = tt, winBuf = win
        var strip_inject: ([UInt8], UInt8)?
        var was_waiting = false
        var suppress_enter_space = false
        var suppress_enter_in_buffer = false
        var activeReplay: RaceReplay?
        var replayElapsed = 0
        var lastOnTrack = false
        var lastControlWasJoystick: Bool? = nil
        let demoPlayer = demo.map { DemoPlayer($0) }
        if demoPlayer == nil {
            menu.driver.wings = Self.loadWings(for: track)
        }
        var lastSavedWings = Self.loadWings(for: track)
        let savedLineMode = shared.with { shared.racingLineMode }
        if demoPlayer != nil {
            hiresMode = true
            shared.with {
                shared.demoActive = true
                shared.demoStopRequest = false
                shared.demoEvents.removeAll()
                shared.demoTelemetry = demoPlayer?.telemetry
                if shared.racingLineMode == .off { shared.racingLineMode = .optimised }
            }
        }
        // Frames left to go on asking for a pause
        var pause_frames = 0
        let track_map = TrackMap(true_start: true)
        let hires_renderer = HiResRenderer()
        let ears = RivalEars()
        var feel = RoadFeel()
        var next_tick = CFAbsoluteTimeGetCurrent() + framePeriod
        var change_track = false
        let maxFrames = self.maxFrames
        _ = takeInput()
        shared.with {
            shared.changeTrack = false; shared.restartGame = false; shared.autoPause = false
            shared.currentTrackName = "\(track)"
        }
        defer {
            if let r = activeReplay, r.frames.count >= 50 {
                shared.with {
                    shared.lastRaceReplay = r
                    shared.replayReadyOffer = true
                }
            }
            shared.with {
                shared.padDriving = false; shared.paused = false
                shared.hum = 0; shared.knock = nil
                shared.racingLineAvailable = false
                if demoPlayer != nil {
                    shared.demoActive = false
                    shared.demoTelemetry = nil
                    shared.racingLineMode = savedLineMode
                }
            }
        }

        defer { memory = nil }
        let on_frame: FrameCallback = { [self] g, h, snap in
            memory = g.m
            let on_track = snap.end_ula_ctrl & 0x02 == 0
            let knock = feel.frame(g, h.sound_log)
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
                au.setHiRes(hiresMode && on_track, paused: paused, rpm: rpm, throttle: throttle, starter: starter,
                             rivals: hiresMode && on_track && !paused && !g.finishing ? ears.hear(g.m) : [])
            } else {
                h.sound_log.removeAll()
            }

            Extras.solid_cars = hiresMode
            let lineMode = shared.with { shared.racingLineMode }
            hires_renderer.racingLineMode = lineMode
            let practiceHere = on_track && RacingLine.isPractice(g.m)
            shared.with {
                shared.racingLineAvailable = hiresMode && practiceHere
                shared.hiresActive = hiresMode
            }
            let hires_menu = hiresMode && !on_track
            let qualyHere = on_track && !RaceReplay.isRacing(g) && !RacingLine.isPractice(g.m)
            let fastFinishingQualy = g.finishing && qualyHere
            if !fastFinishingQualy || snap.frame_num % 120 == 0 {
                if hiresMode && on_track {
                    hires_renderer.render(g, mos_font, &winBuf)
                } else {
                    render_to_window(g, snap, teletext_font, &bmp, &ttBuf, &winBuf)
                }
                if showMap && on_track { track_map.draw(&winBuf, g.m, others: !g.finishing) }
            }

            let (raw, clicks, mouse) = takeInput()
            var (pressedAll, held) = (raw.pressed, raw.held)
            let reading = raw.pad
            var restart = false
            let (wantTracks, wantRestart, wantDemoStop, reqDemoTrack, reqDemoPath) = shared.with { () -> (Bool, Bool, Bool, Track?, String?) in
                let t = (shared.changeTrack, shared.restartGame, shared.demoStopRequest, shared.demoRequestTrack, shared.demoRequestPath)
                shared.changeTrack = false
                shared.restartGame = false
                shared.demoStopRequest = false
                shared.demoRequestTrack = nil
                shared.demoRequestPath = nil
                return t
            }
            if let p = reqDemoPath, let rec = DemoPlayer.load(from: p) {
                pendingDemo = rec
                change_track = true
                return false
            }
            if let dt = reqDemoTrack, let rec = DemoPlayer.load(track: dt) {
                pendingDemo = rec
                change_track = true
                return false
            }
            if demoPlayer != nil && (wantDemoStop || pressedAll.contains(where: { $0.0 == .Escape && !$0.1 })) {
                change_track = true
                return false
            }
            let paused_now = on_track && g.m[Sym.configPause] & 0x80 != 0
            let joystick_mode = g.m[Sym.configJoystick] & 0x80 != 0
            shared.with {
                shared.paused = paused_now
                shared.padDriving = on_track && !paused_now && joystick_mode && demoPlayer == nil
                let felt = shared.padDriving && !g.finishing
                shared.hum = felt ? feel.hum : 0
                shared.knock = felt ? knock ?? shared.knock : nil
                if shared.autoPause { pause_frames = 100 }
                shared.autoPause = false
            }
            if paused_now || !on_track { pause_frames = 0 }
            if wantTracks {
                change_track = true
                return false
            }

            let strip = { [self] () -> [StripButton] in
                var s = stripState(on_track ? .track : .menu)
                s.paused = paused_now
                s.lineMode = lineMode
                s.lineAvailable = hiresMode && practiceHere
                s.demoActive = demoPlayer != nil
                s.qualifying = qualyHere
                s.finishing = g.finishing
                s.map = showMap
                return Strip.buttons(s)
            }
            let shifted = raw.shift
            var numbers = Strip.pressed(pressedAll, shift: shifted, clicks, strip())
            if wantRestart, !on_track { numbers.append(9) } else if wantRestart { strip_inject = ([1, 122], 5) }
            for n in numbers where !pressAnywhere(n) {
                switch n {
                case 1 where paused_now: strip_inject = ([90], 5) // DELETE
                case 1 where !on_track:
                    // Continue, as SPACE or RETURN would
                    if hires_menu {
                        pressedAll.append((menu.driver.prompt == .name ? .Enter : .Space, false))
                    } else if h.waiting_for_key { pressedAll.append((.Enter, false)) } else { strip_inject = ([99], 5) }
                case 2: strip_inject = (paused_now ? [90] : [1, 106], 5) // DELETE or SHIFT+COPY
                case 4: strip_inject = ([1, 33], 5) // SHIFT+f0
                case 5:
                    if on_track && hiresMode && practiceHere {
                        shared.with {
                            shared.racingLineMode = shared.racingLineMode.next
                            UserDefaults.standard.set(shared.racingLineMode.rawValue, forKey: "revs.racingLineMode")
                        }
                    }
                case 6: showMap.toggle()
                case 7:
                    if demoPlayer != nil {
                        change_track = true
                        return false
                    } else if let rec = DemoPlayer.load(track: track) {
                        pendingDemo = rec
                        change_track = true
                        return false
                    }
                case 9 where on_track: strip_inject = ([1, 23], 5) // SHIFT+f7
                case 9:
                    // Restart Game: the Hi-Res pits only look for it once both wings are in
                    restart = hires_menu
                    strip_inject = ([1, 122], 5)
                case 11:
                    change_track = true
                    return false
                default: break
                }
            }
            if !fastFinishingQualy || snap.frame_num % 120 == 0 {
                showStrip(strip(), mouse)
                publish(winBuf, hires_menu ? menu.picture(g, track) : nil)
            }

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
            if let (iks, rem) = strip_inject {
                for ik in iks { h.keys_down.insert(ik) }
                strip_inject = rem - 1 == 0 ? nil : (iks, rem - 1)
            }

            // SHIFT+f3 until the game has paused: it reads one shifted key at a time, and
            // the pad asks for the keyboard (SHIFT+f1) as soon as the controller goes
            if pause_frames > 0 {
                pause_frames -= 1
                h.keys_down.formUnion([1, 106])
            }

            let pressed = pressedAll.map { $0.0 }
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
                    // P: pause or resume (as F2); C or R: Practice-only Optimal Racing Line (as F5)
                    case .P where on_track && !shift: strip_inject = (paused_now ? [90] : [1, 106], 5)
                    // The BBC's own SHIFT+f1 (keyboard) and SHIFT+f2 (joystick) choose as F8 does
                    case .Key1 where on_track && shift, .F1 where on_track && shift: chooseControl(false)
                    case .Key2 where on_track && shift, .F2 where on_track && shift: chooseControl(true)
                    case .C where on_track && hiresMode && practiceHere && !shift,
                         .R where on_track && hiresMode && practiceHere && !shift:
                        shared.with {
                            shared.racingLineMode = shared.racingLineMode.next
                            UserDefaults.standard.set(shared.racingLineMode.rawValue, forKey: "revs.racingLineMode")
                        }
                    default: break
                    }
                }
            }

            if let dp = demoPlayer {
                dp.step(g, h, on_track)
                let evs = dp.drainEvents()
                shared.with {
                    shared.demoTelemetry = dp.telemetry
                    if !evs.isEmpty { shared.demoEvents.append(contentsOf: evs) }
                }
            } else {
                let joystickNow = reading != nil
                if on_track && (!lastOnTrack || lastControlWasJoystick != joystickNow) {
                    // Default CAS ON for keyboard, OFF for analogue controller/joystick.
                    // Manual toggles (SHIFT+6 / SHIFT+3) remain respected until control mode or session changes.
                    g.m[Sym.configAssist] = joystickNow ? 0x00 : 0x80
                }
                lastOnTrack = on_track
                lastControlWasJoystick = joystickNow
                let pad_keys = pad.update(reading, g, h, on_track)
                if !hires_menu { h.keys_down.formUnion(pad_keys) }
            }
            if demoPlayer == nil {
                let racingNow = on_track && RaceReplay.isRacing(g)
                if racingNow {
                    if activeReplay == nil {
                        activeReplay = RaceReplay(track: track, totalLaps: RaceReplay.totalLaps(g))
                        replayElapsed = 0
                    }
                    activeReplay?.recordFrame(g, elapsedFrame: replayElapsed)
                    replayElapsed += 1
                } else if let r = activeReplay, !on_track, r.frames.count >= 50 {
                    // Race finished and returned to tables/menus: publish replay immediately
                    shared.with {
                        shared.lastRaceReplay = r
                        shared.replayReadyOffer = true
                    }
                    activeReplay = nil
                }
            }
            if demoPlayer == nil {
                if on_track {
                    menu.driving(g, reading)
                    let (r, f) = menu.driver.wings
                    if (0 ... 40).contains(r), (0 ... 40).contains(f), (r, f) != lastSavedWings {
                        lastSavedWings = (r, f)
                        Self.saveWings(for: track, rear: r, front: f)
                    }
                } else {
                    var r = raw
                    r.pressed = pressedAll
                    r.held = held
                    h.keys_down.formUnion(menu.frame(g, h, r, hires: hires_menu, restart: restart))
                }
            }

            if fastFinishingQualy {
                next_tick = CFAbsoluteTimeGetCurrent() + framePeriod
            } else {
                let now = CFAbsoluteTimeGetCurrent()
                if next_tick > now { Thread.sleep(forTimeInterval: next_tick - now) }
                next_tick += framePeriod
                if next_tick + framePeriod * 4 < CFAbsoluteTimeGetCurrent() { next_tick = CFAbsoluteTimeGetCurrent() + framePeriod }
            }
            return true
        }
        run_revs(track, data, on_frame)
        tt = ttBuf
        win = winBuf
        return change_track
    }
}
