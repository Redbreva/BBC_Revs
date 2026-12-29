import AppleShims
import BBCController
import BBCFrame
import RevsCore

/// The Mac's rumble. A browser can only be asked for one of a set length, each taking over from the last, so the steady one is asked for
/// again before it has run out, and waits for a knock to end.
final class PadRumble {
    private(set) var hum: Float = 0, knocks = 0
    private var due = 0.0

    func play(hum: Float, knock: RoadFeel.Knock?) {
        self.hum = hum
        let now = WebClock.now
        if let f = knock?.force {
            sharedControllerMonitor.playRumble(impactIntensity: f.strength, impactSharpness: f.sharpness, continuousIntensity: f.strength * 0.85,
                                               continuousSharpness: f.sharpness, duration: f.seconds)
            knocks += 1
            due = now + f.seconds
        }
        guard hum > 0, now >= due || now < due - 1, let motors = sharedControllerMonitor.haptics else { return }
        due = now + 0.1
        let event = CHHapticEvent(eventType: .hapticContinuous, parameters: [CHHapticEventParameter(parameterID: .hapticIntensity, value: hum),
                                                                             CHHapticEventParameter(parameterID: .hapticSharpness, value: 0.2)],
                                  relativeTime: 0, duration: 0.25)
        if let pattern = try? CHHapticPattern(events: [event], parameters: []) { try? motors.makePlayer(with: pattern).start(atTime: CHHapticTimeImmediate) }
    }
}

/// What the Mac's AppDelegate keeps between frames, and how it starts. The rest of it, from main.swift, is the class AppDelegate made from
/// this one.
class Player {
    /// The Mac's view, as far as the game needs one.
    final class View { var size = CGSize.zero, needsDisplay = true }
    let view = View(), shared = Shared(), stripPicture = StripPicture()
    var game: Game!
    var shownSerial = -1, demoPanel: DemoCommentaryPanel?, lastDemoActive = false, lastLineModeShown: RacingLineMode = .off, lastLineAvailShown = false
    lazy var controllerSession = BBCControllerSession(monitor: sharedControllerMonitor, allowedModes: [.keys, .joystick], defaultsKey: "revs.controlMode")
    /// Until the player has chosen on F8, connecting a controller chooses JOYSTICK
    var controlChosen = UserDefaults.standard.bool(forKey: "revs.controlChosen") {
        didSet { UserDefaults.standard.set(controlChosen, forKey: "revs.controlChosen") }
    }
    var hadController = false, lastTickTime = 0.0
    let rumble = PadRumble()
    var bannerText: String?, bannerTimer = 0.0, bannerAccent: NSColor = .systemOrange
    /// The last race again, while it is being watched, and the button that offers it
    var replay: RaceReplayScreen?, replayButton = CGRect.zero
    /// How far the wheel has been held to the right, for the tests.
    var turned = 0.0

    func showReplayOfferButton() {}
}

func makeGame() -> PaintedGame {
    Extras.set_all(true)        // the post-1.00 changes, on for play
    let app = AppDelegate()
    do {
        app.game = Game(shared: app.shared, data: try GameData.load(.Silverstone), sound: true, track: nil, maxFrames: nil, toggleFullScreen: { js_fullscreen() },
                        chooseControl: { [weak app] in app?.chooseControl($0) })
    } catch { fatalError("\(error)") }
    app.game.start()
    return app
}

/// A picture that the page has unpacked.
func webPicture(_ name: String) -> CGImage {
    CGImageSourceCreateImageAtIndex(CGImageSourceCreateWithURL(URL(fileURLWithPath: "/bundle/" + name + ".jpg"), nil)!, 0, nil)!
}

extension Game {
    /// The wings each circuit was last driven with, which the Mac keeps in one dictionary.
    static func loadWings(for track: Track) -> (rear: Int, front: Int) {
        let parts = (UserDefaults.standard.string(forKey: "revs.wings.\(track)") ?? "").split(separator: "/").compactMap { Int($0) }
        return parts.count == 2 && parts.allSatisfy((0 ... 40).contains) ? (parts[0], parts[1]) : (20, 20)
    }
    static func saveWings(for track: Track, rear: Int, front: Int) {
        guard (0 ... 40).contains(rear), (0 ... 40).contains(front) else { return }
        UserDefaults.standard.set("\(rear)/\(front)", forKey: "revs.wings.\(track)")
    }
}

/// What the Mac's GameView and windows do.
extension AppDelegate: PaintedGame {
    /// The commentary goes beside the picture, which moves over for it; over the picture's right, if there is no room.
    private var panelWidth: CGFloat { min(DemoCommentaryPanel.widest, max(view.size.width - GameView.frameRects(view.size).strip.width - 16, 250)) }
    private var movedOver: CGFloat {
        guard demoPanel?.shown == true else { return 0 }
        let spare = view.size.width - GameView.frameRects(view.size).strip.width
        return min(spare, panelWidth + 16) / 2
    }

    /// The page keeps what it last drew, so when the game has no new frame there is nothing to do.
    func drawFrame(_ ctx: CGContext, _ size: CGSize) {
        if size != view.size { view.needsDisplay = true }
        view.size = size
        if let replay { replay.draw(ctx, size, WebClock.now); view.needsDisplay = true; return }
        Thread.webRun()
        tick(WebClock.now)
        guard view.needsDisplay else { return }
        view.needsDisplay = false
        if driving, let m = game.memory { turned += WebCar.wheel(m) }
        guard let image = makeImage(shared.frame) else { return }
        ctx.setFillColor(.black)
        ctx.fill(CGRect(origin: .zero, size: size))
        ctx.saveGState()
        ctx.translateBy(x: -movedOver, y: 0)
        // As many pixels as the strip covers, so its lettering stays sharp
        let strip = GameView.frameRects(size).strip
        GameView.drawFrame(image, menu: shared.menu, strip: stripPicture.image(shared.strip, width: Int((strip.width * ctx.ctm.a).rounded())), in: ctx, size: size)
        NSGraphicsContext.current = NSGraphicsContext(cgContext: ctx, flipped: true)
        drawRacingLineLegend(ctx, size)
        drawControllerPill(in: ctx, size: size)
        drawReplayButton(ctx, size)
        ctx.restoreGState()
        if let demoPanel, demoPanel.shown { demoPanel.draw(ctx, CGRect(x: strip.maxX - movedOver + (movedOver * 2 >= panelWidth + 16 ? 8 : -panelWidth - 8 + movedOver), y: strip.maxY - strip.width * 832 / 1024 + 6,
                                                                       width: panelWidth, height: strip.width * (movedOver * 2 >= panelWidth + 16 ? 832 : 768) / 1024 - 12)) }
    }
    private var driving: Bool { game.memory != nil && shared.menu == nil && !(game.memory.map { _ in shared.paused } ?? true) && onTrack }
    private var loading: Bool { shared.strip.keys.count > 10 && shared.strip.keys[10].state == .dim }        // nor TRACKS, before there is a game
    private var onTrack: Bool { shared.strip.keys.count > 5 && shared.strip.keys[5].state != .dim }        // MAP can be used

    /// As the Mac's, whose lettering changes colour along the line.
    private func drawRacingLineLegend(_ ctx: CGContext, _ size: CGSize) {
        guard shared.racingLineAvailable, shared.racingLineMode != .off else { return }
        let mode = shared.racingLineMode, pic = GameView.frameRects(size).picture
        let lap = track_from_name(shared.currentTrackName).flatMap { RacingLine.lineSet(for: $0)?.profile(for: mode)?.lapTime } ?? ""
        let font = NSFont.monospacedSystemFont(ofSize: 10, weight: .bold), pale = NSColor(calibratedWhite: 0.85, alpha: 1)
        var parts = [NSAttributedString(string: "\(mode.shortLabel) LINE\(lap.isEmpty ? "" : " · \(lap)")", attributes: [.font: NSFont.monospacedSystemFont(ofSize: 11, weight: .bold), .foregroundColor: NSColor.white])]
        for (name, colour) in [("PWR", NSColor(calibratedRed: 0.22, green: 0.88, blue: 0.38, alpha: 1)), ("LIFT", NSColor(calibratedRed: 0.98, green: 0.74, blue: 0.17, alpha: 1)),
                               ("BRAKE", NSColor(calibratedRed: 0.94, green: 0.22, blue: 0.20, alpha: 1))] {
            parts += [NSAttributedString(string: "  ●", attributes: [.font: font, .foregroundColor: colour]), NSAttributedString(string: " " + name, attributes: [.font: font, .foregroundColor: pale])]
        }
        let w = parts.reduce(20) { $0 + $1.size().width }, h = parts[0].size().height + 10
        let r = CGRect(x: pic.maxX - w - 12, y: pic.minY + 12, width: w, height: h), path = CGPath(roundedRect: r, cornerWidth: h * 0.45, cornerHeight: h * 0.45, transform: nil)
        ctx.setFillColor(CGColor(gray: 0.05, alpha: 0.78)); ctx.addPath(path); ctx.fillPath()
        ctx.setStrokeColor(CGColor(gray: 1, alpha: 0.22)); ctx.setLineWidth(1); ctx.addPath(path); ctx.strokePath()
        var x = r.minX + 10
        for p in parts { p.draw(at: CGPoint(x: x, y: r.minY + 5 + parts[0].size().height - p.size().height)); x += p.size().width }
    }

    /// The Mac has this in its Game menu too. Here it stays on the menus for as long as there is a race to watch.
    private func drawReplayButton(_ ctx: CGContext, _ size: CGSize) {
        replayButton = .zero
        guard shared.lastRaceReplay?.isEmpty == false, !onTrack, demoPanel?.shown != true else { return }
        let r = GameView.menuRect(size), k = r.width / 1024
        replayButton = CGRect(x: r.maxX - 236 * k, y: r.minY + 5 * k, width: 226 * k, height: 24 * k)
        let path = CGPath(roundedRect: replayButton, cornerWidth: 12 * k, cornerHeight: 12 * k, transform: nil)
        ctx.setFillColor(CGColor(srgbRed: 0.10, green: 0.42, blue: 0.20, alpha: 0.95)); ctx.addPath(path); ctx.fillPath()
        ctx.setStrokeColor(CGColor(gray: 1, alpha: 0.6)); ctx.setLineWidth(1); ctx.addPath(path); ctx.strokePath()
        let l = NSAttributedString(string: "WATCH RACE REPLAY (CHASE CAM)", attributes: [.font: NSFont.monospacedSystemFont(ofSize: 11.5 * k, weight: .bold), .foregroundColor: NSColor.white]), s = l.size()
        l.draw(at: CGPoint(x: replayButton.midX - s.width / 2, y: replayButton.midY - s.height / 2))
    }

    // MARK: Keys and the mouse

    func keyDown(_ k: WebKey) {
        if let replay { if !k.isARepeat || k.keyCode == 123 || k.keyCode == 124 { replay.key(k.keyCode) }; return }
        guard let key = Key.byCode[k.keyCode] else { return }
        shared.held.insert(key)
        shared.pressed.append((key, k.isARepeat))
    }
    func keyUp(_ k: WebKey) { if let key = Key.byCode[k.keyCode] { shared.held.remove(key) } }
    func modifiers(shift: Bool, control: Bool) {
        if shift { shared.held.insert(.LeftShift) } else { shared.held.remove(.LeftShift) }
        if control { shared.held.insert(.LeftCtrl) } else { shared.held.remove(.LeftCtrl) }
    }
    private func bufferPoint(_ p: CGPoint) -> (Float, Float)? {
        let (picture, strip) = GameView.frameRects(view.size)
        for (top, h, r) in [(0, GAME_H, picture), (GAME_H, STRIP_H, strip)] where r.contains(p) {
            return (Float((p.x - r.minX) / r.width * CGFloat(WIN_W)), Float(CGFloat(top) + (p.y - r.minY) / r.height * CGFloat(h)))
        }
        return nil
    }
    func mouse(_ kind: Int32, _ button: Int, _ at: CGPoint) {
        if let replay { replay.mouse(kind, at); return }
        if kind == 1, button == 0, demoPanel?.click(at) == true { return }
        let p = CGPoint(x: at.x + movedOver, y: at.y), r = GameView.menuRect(view.size), over = bufferPoint(p)
        let m = CGPoint(x: (p.x - r.minX) / r.width * 1024, y: (p.y - r.minY) / r.height * 768)
        if kind == 1, button == 0, replayButton.contains(p), let last = shared.lastRaceReplay {
            replay = RaceReplayScreen(last) { [weak self] in self?.replay = nil }
            return
        }
        switch kind {
        case 0: shared.mouse = over; shared.menuMouse = m
        case 1 where button == 0:
            shared.menuMouse = m
            shared.menuMouseDown = true
            shared.menuClicks.append(m)
            if let over { shared.mouse = over; shared.clicks.append(over) }
        case 2: shared.menuMouseDown = false
        case 3: shared.mouse = nil; if !shared.menuMouseDown { shared.menuMouse = nil }
        default: break
        }
    }

    func command(_ letter: String) -> Bool {
        guard letter == "f" else { return false }
        js_fullscreen()
        return true
    }
    /// Pauses too, which the Mac game doesn't: a browser stops drawing a page that is out of sight.
    func leave() {
        shared.held.removeAll()
        if onTrack, !shared.paused, !shared.demoActive { shared.autoPause = true }
    }
    func fullscreen(_ on: Bool) { shared.fullScreen = on }
    /// The menus and the pits want all ten digits, and on the track the BBC's own function keys are SHIFT and a digit. A name may have a dash.
    var numberKeysInPlay: Int { game.menu.driver.prompt == .name ? 11 : 10 }

    // MARK: Tests

    /// 1 the speed, 2 which track, 4 the title or the tracks, driving, or a menu, 7 how far it has turned, 8 the engine, 9 the gear, 10 the map, 11 the racing
    /// line, 12 the sound, 13 a demo, 14 a race to watch, 15 watching it, 16 the wings, 17 which menu, 18 the best controls, 19 CAS, 20 frames
    /// drawn, 21 the wheel, 22 where the replay is, 23 the lap, 24 the strip's buttons that can be used, F1 the lowest bit, 25 the steady
    /// rumble, 26 the knocks so far.
    func testState(_ which: Int32) -> Double {
        let m = game.memory
        switch which {
        case 1: return m.map { Double(WebCar.mph($0)) } ?? 0
        case 2: return Double(Loader.TRACKS.firstIndex { "\($0)" == shared.currentTrackName } ?? -1) + 1
        case 4: return loading ? 0 : onTrack ? 1 : 3
        case 5: return game.hiresMode ? 0 : 2
        case 6: return shared.paused ? 1 : 0
        case 7: return turned
        case 8: return m.map { $0[Sym.engineStatus] & 0x80 != 0 ? 1 : 0 } ?? 0
        case 9: return m.map { Double(WebCar.gear($0)) } ?? 0
        case 10: return game.showMap ? 1 : 0
        case 11: return Double(shared.racingLineMode.rawValue)
        case 12: return game.soundOn ? 1 : 0
        case 13: return shared.demoActive ? 1 : 0
        case 14: return shared.lastRaceReplay?.isEmpty == false ? 1 : 0
        case 15: return replay == nil ? 0 : 1
        case 16: return Double(game.menu.driver.rear * 100 + game.menu.driver.front)
        case 17:
            switch game.menu.driver.prompt {
            case .options(let k): return k == .main ? 1 : k == .raceClass ? 2 : k == .qualifying ? 3 : k == .anotherDriver ? 4 : 5
            case .name: return 6
            case .wings: return 7
            case .raceStandard: return 8
            case .driver: return 9
            case .table(let n): return Double(10 + n)
            case nil: return game.atTracks && loading ? 20 : 0
            }
        case 18: return shared.joystick ? 1 : 0
        case 19: return m.map { $0[Sym.configAssist] & 0x80 != 0 ? 1 : 0 } ?? 0
        case 20: return Double(shared.frameSerial)
        case 21: return m.map { WebCar.wheel($0) } ?? 0
        case 22: return replay?.time ?? 0
        case 23: return shared.demoTelemetry?.progress ?? 0
        case 24: return Double(shared.strip.keys.enumerated().reduce(0) { $0 | ($1.element.state == .dim ? 0 : 1 << $1.offset) })
        case 25: return Double(rumble.hum)
        case 26: return Double(rumble.knocks)
        default: return 0
        }
    }

    /// 0 runs the qualifying clock out, 1 puts the car at a speed, 2 makes up a short race to watch from what is on the track now.
    func testSet(_ which: Int32, _ value: Int) {
        guard let m = game.memory else { return }
        switch which {
        case 0: WebCar.endQualifying(m, value)
        case 1: WebCar.speed(m, value)
        default: break
        }
    }
}

// MARK: The Mac's proofs, run in the browser

nonisolated(unsafe) var webShots: [(name: String, picture: CGImage, menu: CGImage?, strip: StripLook)] = []
/// Draws the n-th, counting from 1, of the moments that the Mac's --snapshot saves, and says how many there are. Its name is left in the inbox.
@_expose(wasm, "test_picture") @_cdecl("test_picture")
public func testPicture(_ n: Int32) -> Int32 {
    if webShots.isEmpty {
        Snapshot.run("")
        Snapshot.menus("", checks: false)
    }
    let s = webShots[Int(n) - 1], name = Array(s.name.utf8) + [0]
    name.withUnsafeBytes { inbox.copyMemory(from: $0.baseAddress!, byteCount: $0.count) }
    canvas.begin(scaleX: 2, scaleY: 2, shadows: 1)
    GameView.drawFrame(s.picture, menu: s.menu, strip: StripPicture().image(s.strip, width: 2048), in: canvas, size: CGSize(width: 1024, height: 832))
    canvas.show()
    return Int32(webShots.count)
}

nonisolated(unsafe) var traced: [UInt8] = []
/// Leaves a part of what one of the Mac's --trace scripts prints in the inbox, in parts of 256 KB from 0.
@_expose(wasm, "test_trace") @_cdecl("test_trace")
public func testTrace(_ run: Int32, _ frames: Int32, _ part: Int32) -> Int32 {
    if part == 0 {
        let (track, race) = Trace.runs[Int(run)]
        traced = Array(Trace.trace(track, race, UInt64(frames), try! GameData.load(track)).utf8)
    }
    let some = traced.dropFirst(Int(part) << 18).prefix(1 << 18)
    some.withUnsafeBytes { if $0.count > 0 { inbox.copyMemory(from: $0.baseAddress!, byteCount: $0.count) } }
    return Int32(some.count)
}
