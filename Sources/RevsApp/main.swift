import AppKit
import BBCAppShell
import BBCController
import BBCFrame
import RevsCore

/// The game view: draws the latest picture, kept in proportion and centred,
/// and passes keys and the mouse to the game thread.
final class GameView: NSView {
    weak var app: AppDelegate?
    private let stripPicture = StripPicture()
    override var isFlipped: Bool { true }
    override var acceptsFirstResponder: Bool { true }
    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }

    /// The standard 1024 x 832 frame fitted to the view. The BBC picture was full width but only 208 of
    /// the 256 lines high, so it is 1024 x 624 in the middle of the 1024 x 768 area, over the key strip.
    static func frameRects(_ size: CGSize) -> (picture: CGRect, strip: CGRect) {
        let k = min(size.width / 1024, size.height / 832)
        let x = (size.width - 1024 * k) / 2, y = (size.height - 832 * k) / 2
        return (CGRect(x: x, y: y + 72 * k, width: 1024 * k, height: 624 * k),
                CGRect(x: x, y: y + 768 * k, width: 1024 * k, height: 64 * k))
    }

    static func menuRect(_ size: CGSize) -> CGRect {
        let s = frameRects(size).strip
        return CGRect(x: s.minX, y: s.minY - s.width * 0.75, width: s.width, height: s.width * 0.75)
    }

    /// Draws a frame-buffer image in the standard frame, in a flipped context.
    /// A Hi-Res menu fills the whole 1024 x 768 over the strip.
    static func drawFrame(_ image: CGImage, menu: CGImage? = nil, strip look: CGImage?, in ctx: CGContext, size: CGSize) {
        ctx.setFillColor(.black)
        ctx.fill(CGRect(origin: .zero, size: size))
        let (picture, strip) = frameRects(size)
        let shown = menu ?? image.cropping(to: CGRect(x: 0, y: 0, width: WIN_W, height: GAME_H))
        for (part, r) in [(shown, menu == nil ? picture : menuRect(size)), (look, strip)] {
            guard let part else { continue }
            ctx.saveGState()
            ctx.interpolationQuality = .medium
            // The view is flipped: draw the image the right way up
            ctx.translateBy(x: 0, y: r.maxY + r.minY)
            ctx.scaleBy(x: 1, y: -1)
            ctx.draw(part, in: r)
            ctx.restoreGState()
        }
    }

    override func draw(_ dirtyRect: NSRect) {
        guard let app, let ctx = NSGraphicsContext.current?.cgContext else { return }
        let (pixels, menu, look) = app.shared.with { (app.shared.frame, app.shared.menu, app.shared.strip) }
        guard let image = makeImage(pixels) else { return }
        // As many pixels as the strip covers, so its lettering stays sharp
        let width = Self.frameRects(bounds.size).strip.width * (window?.backingScaleFactor ?? 1)
        Self.drawFrame(image, menu: menu, strip: stripPicture.image(look, width: Int(width.rounded())), in: ctx, size: bounds.size)
        app.drawRacingLineLegend(in: ctx, size: bounds.size)
        app.drawControllerPill(in: ctx, size: bounds.size)
    }

    override func updateTrackingAreas() {
        super.updateTrackingAreas()
        for t in trackingAreas { removeTrackingArea(t) }
        addTrackingArea(NSTrackingArea(rect: bounds, options: [.mouseMoved, .activeAlways, .inVisibleRect, .mouseEnteredAndExited],
                                       owner: self, userInfo: nil))
    }

    override func keyDown(with event: NSEvent) {
        if event.modifierFlags.contains(.command) { super.keyDown(with: event); return }
        guard let k = Key.byCode[event.keyCode] else { return }
        app?.shared.with {
            app?.shared.held.insert(k)
            app?.shared.pressed.append((k, event.isARepeat))
        }
    }

    override func keyUp(with event: NSEvent) {
        guard let k = Key.byCode[event.keyCode] else { return }
        _ = app?.shared.with { app?.shared.held.remove(k) }
    }

    override func flagsChanged(with event: NSEvent) {
        guard let k = Key.byCode[event.keyCode], let s = app?.shared else { return }
        let f = event.modifierFlags
        let down: Bool
        switch k {
        case .LeftShift, .RightShift: down = f.contains(.shift)
        case .LeftCtrl, .RightCtrl: down = f.contains(.control)
        case .LeftSuper, .RightSuper: down = f.contains(.command)
        default: return
        }
        s.with {
            let wasCmd = s.held.contains(.LeftSuper) || s.held.contains(.RightSuper)
            if down { s.held.insert(k) } else { s.held.remove(k) }
            let isCmd = s.held.contains(.LeftSuper) || s.held.contains(.RightSuper)
            // The Mac sends no key-up for a key let go while Cmd is down
            if wasCmd != isCmd {
                s.held = s.held.filter { [.LeftShift, .RightShift, .LeftCtrl, .RightCtrl, .LeftSuper, .RightSuper].contains($0) }
            }
        }
    }

    private func bufferPoint(_ e: NSEvent) -> (Float, Float)? {
        let p = convert(e.locationInWindow, from: nil)
        let (picture, strip) = Self.frameRects(bounds.size)
        for (top, h, r) in [(0, GAME_H, picture), (GAME_H, STRIP_H, strip)] where r.contains(p) {
            return (Float((p.x - r.minX) / r.width * CGFloat(WIN_W)), Float(CGFloat(top) + (p.y - r.minY) / r.height * CGFloat(h)))
        }
        return nil
    }

    /// The mouse in a Hi-Res menu's 1024 x 768 picture (beyond its edges too, for a slider being dragged)
    private func menuPoint(_ e: NSEvent) -> CGPoint {
        let p = convert(e.locationInWindow, from: nil), r = Self.menuRect(bounds.size)
        return CGPoint(x: (p.x - r.minX) / r.width * 1024, y: (p.y - r.minY) / r.height * 768)
    }

    override func mouseMoved(with event: NSEvent) {
        let p = bufferPoint(event), m = menuPoint(event)
        app?.shared.with {
            app?.shared.mouse = p
            app?.shared.menuMouse = m
        }
    }
    override func mouseDragged(with event: NSEvent) { mouseMoved(with: event) }
    override func mouseExited(with event: NSEvent) {
        app?.shared.with {
            app?.shared.mouse = nil
            if app?.shared.menuMouseDown == false { app?.shared.menuMouse = nil }
        }
    }
    override func mouseDown(with event: NSEvent) {
        let p = bufferPoint(event), m = menuPoint(event)
        app?.shared.with {
            app?.shared.menuMouse = m
            app?.shared.menuMouseDown = true
            app?.shared.menuClicks.append(m)
            guard let p else { return }
            app?.shared.mouse = p
            app?.shared.clicks.append(p)
        }
    }
    override func mouseUp(with event: NSEvent) { app?.shared.with { app?.shared.menuMouseDown = false } }
}

/// 0x00RRGGBB pixels as an image
func makeImage(_ pixels: [UInt32], _ w: Int = WIN_W, _ h: Int = WIN_H) -> CGImage? {
    let data = pixels.withUnsafeBufferPointer { Data(buffer: $0) }
    guard let provider = CGDataProvider(data: data as CFData) else { return nil }
    return CGImage(width: w, height: h, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: w * 4,
                   space: CGColorSpace(name: CGColorSpace.sRGB)!,
                   bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.noneSkipFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue),
                   provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent)
}

final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate {
    var window: NSWindow!
    var view: GameView!
    let shared = Shared()
    var game: Game?
    let options: (track: Track?, demo: DemoRecording?, frames: UInt64?, sound: Bool)
    private var displayLink: CADisplayLink?
    private var shownSerial = -1
    private var demoPanel: DemoCommentaryPanel?
    private var replayWindow: ChaseReplayWindow?
    private var replayMenuItem: NSMenuItem?
    private var replayButton: NSButton?
    private var lineMenuItems: [RacingLineMode: NSMenuItem] = [:]
    private var lineSubmenuItem: NSMenuItem?
    private var stopDemoItem: NSMenuItem?
    private var lastDemoActive = false
    private var lastLineModeShown: RacingLineMode = .off
    private var lastLineAvailShown = false
    private lazy var controllerSession = BBCControllerSession(
        monitor: sharedControllerMonitor,
        allowedModes: [.keys, .joystick],
        defaultsKey: "revs.controlMode"
    )
    /// Until the player has chosen on F8, connecting a controller chooses JOYSTICK
    private var controlChosen = UserDefaults.standard.bool(forKey: "revs.controlChosen") {
        didSet { UserDefaults.standard.set(controlChosen, forKey: "revs.controlChosen") }
    }
    private var hadController = false
    private var lastTickTime: CFTimeInterval = 0
    private var bannerText: String?
    private var bannerTimer: Double = 0
    private var bannerAccent: NSColor = .systemOrange
    private let rumble = PadRumble()

    init(track: Track?, demo: DemoRecording?, frames: UInt64?, sound: Bool) {
        options = (track, demo, frames, sound)
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        Extras.set_all(true) // the post-1.00 changes, on for play
        buildMenu()
        // The collection's standard frame: a 1024 x 768 picture over the 64-high key strip
        window = BBCAppShell.makeWindow(BBCWindowConfig(title: "Revs"), delegate: self)
        view = GameView(frame: NSRect(origin: .zero, size: window.contentLayoutRect.size))
        view.app = self
        view.autoresizingMask = [.width, .height]
        window.contentView = view
        window.makeKeyAndOrderFront(nil)
        window.makeFirstResponder(view)
        let link = view.displayLink(target: self, selector: #selector(tick(_:)))
        link.add(to: .main, forMode: .common)
        displayLink = link
        NSApp.activate(ignoringOtherApps: true)
        DispatchQueue.main.async { self.loadData() }
    }

    /// The game data: found, or (with the player's say-so) downloaded
    private func loadData() {
        let first = options.track ?? .Silverstone
        if GameData.findDataDir() != nil {
            do { startGame(try GameData.load(first)) } catch { fail("\(error)") }
            return
        }
        let target = GameData.userDataDir
        let a = NSAlert()
        a.messageText = "Revs needs the original game data"
        a.informativeText = "The Acornsoft files, the Revs+ tracks and two fonts (about 85 KB) are downloaded from Mark Moxon's Revs source and jsbeeb on GitHub, checked, and kept in:\n\n\(target.path)"
        a.addButton(withTitle: "Download")
        a.addButton(withTitle: "Quit")
        guard a.runModal() == .alertFirstButtonReturn else { NSApp.terminate(nil); return }
        window.title = "Revs: downloading the game data…"
        DispatchQueue.global(qos: .userInitiated).async {
            do {
                try GameData.install(to: target)
                let d = try GameData.load_from_dir(target, first)
                DispatchQueue.main.async {
                    self.window.title = "Revs"
                    self.startGame(d)
                }
            } catch {
                DispatchQueue.main.async { self.fail("\(error)") }
            }
        }
    }

    private func fail(_ msg: String) {
        let a = NSAlert()
        a.messageText = "Revs cannot start"
        a.informativeText = msg
        a.runModal()
        NSApp.terminate(nil)
    }

    private func startGame(_ data: GameData) {
        let g = Game(shared: shared, data: data, sound: options.sound, track: options.track, demo: options.demo, maxFrames: options.frames,
                     toggleFullScreen: { [weak self] in DispatchQueue.main.async { self?.window.toggleFullScreen(nil) } },
                     chooseControl: { [weak self] joystick in DispatchQueue.main.async { self?.chooseControl(joystick) } })
        game = g
        g.start()
    }

    /// F8, on any screen: KEYS or JOYSTICK, remembered; nil for the other one
    private func chooseControl(_ joystick: Bool?) {
        guard readController() != nil else { return }
        controllerSession.selectMode(joystick ?? !controllerSession.isJoystickActive ? .joystick : .keys)
        controlChosen = true
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
    func applicationDidResignActive(_ notification: Notification) { shared.with { shared.held.removeAll() } }
    func windowDidEnterFullScreen(_ notification: Notification) { shared.with { shared.fullScreen = true } }
    func windowDidExitFullScreen(_ notification: Notification) { shared.with { shared.fullScreen = false } }
    /// Nothing calls tick while the window can't be seen, so the steady rumble would go on
    func windowDidChangeOcclusionState(_ notification: Notification) {
        if !window.occlusionState.contains(.visible) { rumble.play(hum: 0, knock: nil) }
    }

    private func buildMenu() {
        let main = NSMenu()
        let appItem = NSMenuItem()
        main.addItem(appItem)
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "About Revs", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        appMenu.addItem(.separator())
        appMenu.addItem(withTitle: "Hide Revs", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        appMenu.addItem(.separator())
        appMenu.addItem(withTitle: "Quit Revs", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu

        let gameItem = NSMenuItem()
        main.addItem(gameItem)
        let gameMenu = NSMenu(title: "Game")
        gameMenu.addItem(withTitle: "Change Track", action: #selector(menuChangeTrack), keyEquivalent: "t")
        gameMenu.addItem(withTitle: "Restart Game", action: #selector(menuRestart), keyEquivalent: "")
        gameMenu.addItem(.separator())

        // Practice-only Optimal Racing Line submenu (Hi-Res only)
        let lineItem = NSMenuItem(title: "Racing Line (Practice)", action: nil, keyEquivalent: "")
        let lineMenu = NSMenu(title: "Racing Line (Practice)")
        for mode in RacingLineMode.allCases {
            let item = NSMenuItem(title: mode.label, action: #selector(menuSelectRacingLine(_:)), keyEquivalent: "")
            item.tag = mode.rawValue
            item.target = self
            lineMenu.addItem(item)
            lineMenuItems[mode] = item
        }
        lineItem.submenu = lineMenu
        lineSubmenuItem = lineItem
        gameMenu.addItem(lineItem)

        // Hi-Res Demo Mode submenu (with live commentary panel)
        let demoItem = NSMenuItem(title: "Watch Track Demo (Hi-Res)", action: nil, keyEquivalent: "")
        let demoMenu = NSMenu(title: "Watch Track Demo (Hi-Res)")
        let demoTracks: [(Track, String)] = [
            (.Silverstone, "Silverstone"),
            (.BrandsHatch, "Brands Hatch"),
            (.DoningtonPark, "Donington Park"),
            (.OultonPark, "Oulton Park"),
            (.Snetterton, "Snetterton"),
            (.Nurburgring, "Nürburgring"),
        ]
        for (i, (t, label)) in demoTracks.enumerated() {
            let time = RacingLine.lineSet(for: t)?.optimised.lapTime ?? "--:--.-"
            let it = NSMenuItem(title: "\(label)  (\(time))", action: #selector(menuStartDemo(_:)), keyEquivalent: "")
            it.tag = i
            it.target = self
            demoMenu.addItem(it)
        }
        demoMenu.addItem(.separator())
        let stopIt = NSMenuItem(title: "Stop Demo", action: #selector(menuStopDemo), keyEquivalent: "")
        stopIt.target = self
        stopIt.isEnabled = false
        stopDemoItem = stopIt
        demoMenu.addItem(stopIt)
        demoItem.submenu = demoMenu
        gameMenu.addItem(demoItem)

        let repItem = NSMenuItem(title: "Watch Last Race Replay (Chase Cam)", action: #selector(menuWatchReplay), keyEquivalent: "")
        repItem.target = self
        repItem.isEnabled = false
        replayMenuItem = repItem
        gameMenu.addItem(repItem)

        gameMenu.addItem(.separator())
        gameMenu.addItem(withTitle: "Show Game Data in Finder", action: #selector(menuData), keyEquivalent: "")
        gameItem.submenu = gameMenu

        let viewItem = NSMenuItem()
        main.addItem(viewItem)
        let viewMenu = NSMenu(title: "View")
        viewMenu.addItem(withTitle: "Toggle Full Screen", action: #selector(menuFullScreen), keyEquivalent: "f")
        viewItem.submenu = viewMenu
        NSApp.mainMenu = main
    }

    @objc func menuChangeTrack() { shared.with { shared.changeTrack = true } }
    @objc func menuRestart() { shared.with { shared.restartGame = true } }
    @objc func menuFullScreen() { window.toggleFullScreen(nil) }
    @objc func menuSelectRacingLine(_ sender: NSMenuItem) {
        guard let mode = RacingLineMode(rawValue: sender.tag) else { return }
        shared.with {
            shared.racingLineMode = mode
            UserDefaults.standard.set(mode.rawValue, forKey: "revs.racingLineMode")
        }
        bannerText = "RACING LINE: \(mode.label.uppercased()) (PRACTICE ONLY)"
        bannerTimer = 2.0
        bannerAccent = mode == .optimised ? .systemGreen : mode == .conservative ? .systemYellow : .systemGray
    }
    @objc func menuStartDemo(_ sender: NSMenuItem) {
        let tracks: [Track] = [.Silverstone, .BrandsHatch, .DoningtonPark, .OultonPark, .Snetterton, .Nurburgring]
        guard sender.tag >= 0 && sender.tag < tracks.count else { return }
        let t = tracks[sender.tag]
        shared.with {
            shared.demoRequestTrack = t
            shared.demoStopRequest = false
        }
    }
    @objc func menuStopDemo() {
        shared.with { shared.demoStopRequest = true }
    }
    @objc func menuWatchReplay() {
        guard let rep = shared.with({ shared.lastRaceReplay }), !rep.isEmpty else { return }
        replayButton?.isHidden = true
        let w = ChaseReplayWindow(replay: rep)
        replayWindow = w
        w.makeKeyAndOrderFront(nil)
    }
    private func showReplayOfferButton() {
        guard let cv = window.contentView else { return }
        if replayButton == nil {
            let b = NSButton(title: "▶ Watch Race Replay (Chase Cam)", target: self, action: #selector(menuWatchReplay))
            b.bezelStyle = .rounded
            b.translatesAutoresizingMaskIntoConstraints = false
            cv.addSubview(b)
            NSLayoutConstraint.activate([
                b.trailingAnchor.constraint(equalTo: cv.trailingAnchor, constant: -16),
                b.topAnchor.constraint(equalTo: cv.topAnchor, constant: 14),
            ])
            replayButton = b
        }
        replayButton?.isHidden = false
    }
    @objc func menuData() {
        let d = GameData.findDataDir() ?? GameData.userDataDir
        NSWorkspace.shared.activateFileViewerSelecting([d])
    }

    @objc func tick(_ link: CADisplayLink) {
        let dt = lastTickTime == 0 ? 1.0 / 60 : min(max(link.timestamp - lastTickTime, 0.0), 0.1)
        lastTickTime = link.timestamp

        let r = readController()
        if r != nil, !hadController, !controlChosen, !controllerSession.isJoystickActive { controllerSession.selectMode(.joystick) }
        hadController = r != nil
        let prevLow = controllerSession.showLowBatteryBanner
        let (driving, paused) = shared.with { (shared.padDriving, shared.paused) }
        let tick = controllerSession.tick(dt: dt, isPlaying: driving, isPaused: paused, allowBatteryPopup: true)
        var bannerChanged = false
        if tick.shouldAutoPause {
            shared.with { shared.autoPause = true }
            bannerText = "CONTROLLER DISCONNECTED - PRESS P TO CARRY ON"
            bannerTimer = 8
            bannerAccent = .systemOrange
            bannerChanged = true
        } else if tick.modeChanged && !tick.didReconnect {
            bannerText = "CONTROLLER DISCONNECTED"
            bannerTimer = 4.5
            bannerAccent = .systemOrange
            bannerChanged = true
        } else if tick.didReconnect && tick.afterDropOut {
            bannerText = paused ? "CONTROLLER RECONNECTED - PRESS P TO CARRY ON" : "CONTROLLER RECONNECTED"
            bannerTimer = 3.0
            bannerAccent = .systemGreen
            bannerChanged = true
        } else if !prevLow && controllerSession.showLowBatteryBanner {
            bannerText = "CONTROLLER BATTERY LOW (\(controllerSession.lowBatteryToastPercent)%)"
            bannerTimer = 4.5
            bannerAccent = .systemOrange
            bannerChanged = true
        }
        if bannerTimer > 0 {
            bannerTimer = max(0, bannerTimer - dt)
            if bannerTimer == 0 {
                bannerText = nil
                bannerChanged = true
            }
        }

        let (serial, lineMode, lineAvail, demoActive, demoTel, demoEvs, hasReplay, offerReplay) = shared.with { () -> (Int, RacingLineMode, Bool, Bool, DemoTelemetry?, [DemoCommentaryEvent], Bool, Bool) in
            shared.controller = r != nil
            shared.joystick = r != nil && controllerSession.isJoystickActive
            shared.pad = shared.joystick ? r : nil
            let evs = shared.demoEvents
            shared.demoEvents.removeAll()
            let offer = shared.replayReadyOffer
            shared.replayReadyOffer = false
            return (shared.frameSerial, shared.racingLineMode, shared.racingLineAvailable, shared.demoActive, shared.demoTelemetry, evs, shared.lastRaceReplay != nil, offer)
        }
        let (hum, knock) = shared.with { () -> (Float, RoadFeel.Knock?) in
            defer { shared.knock = nil }
            return (shared.hum, shared.knock)
        }
        rumble.play(hum: hum, knock: knock)
        replayMenuItem?.isEnabled = hasReplay
        if offerReplay {
            bannerText = "RACE COMPLETE — REPLAY READY"
            bannerTimer = 6.0
            bannerAccent = .systemGreen
            showReplayOfferButton()
            bannerChanged = true
        }
        if lineMode != lastLineModeShown || lineAvail != lastLineAvailShown {
            lastLineModeShown = lineMode
            lastLineAvailShown = lineAvail
            for (m, it) in lineMenuItems { it.state = m == lineMode ? .on : .off }
            lineSubmenuItem?.title = lineAvail ? "Racing Line (Practice)" : "Racing Line (Practice Only)"
            bannerChanged = true
        }
        if demoActive != lastDemoActive {
            lastDemoActive = demoActive
            stopDemoItem?.isEnabled = demoActive
            if demoActive {
                if demoPanel == nil {
                    let p = DemoCommentaryPanel()
                    p.onStop = { [weak self] in self?.shared.with { self?.shared.demoStopRequest = true } }
                    demoPanel = p
                }
                demoPanel?.reset()
                demoPanel?.position(beside: window)
                demoPanel?.orderFront(nil)
            } else {
                demoPanel?.orderOut(nil)
            }
        }
        if demoActive, let tel = demoTel {
            demoPanel?.update(telemetry: tel, events: demoEvs)
        }
        if serial != shownSerial || bannerChanged {
            shownSerial = serial
            view.needsDisplay = true
        }
    }

    func drawRacingLineLegend(in ctx: CGContext, size: CGSize) {
        let (show, mode, trackName) = shared.with { (shared.racingLineAvailable && shared.racingLineMode != .off, shared.racingLineMode, shared.currentTrackName) }
        guard show else { return }
        let (pic, _) = GameView.frameRects(size)
        let lap = track_from_name(trackName).flatMap { RacingLine.lineSet(for: $0)?.profile(for: mode)?.lapTime } ?? ""
        let title = "\(mode.shortLabel) LINE\(lap.isEmpty ? "" : " · \(lap)")"
        let padX: CGFloat = 10, padY: CGFloat = 5
        let font = NSFont.monospacedSystemFont(ofSize: 11, weight: .bold)
        let attrs: [NSAttributedString.Key: Any] = [.font: font, .foregroundColor: NSColor.white]
        let titleAttr = NSAttributedString(string: title, attributes: attrs)
        let legendAttr = NSAttributedString(
            string: "  ● PWR  ● LIFT  ● BRAKE",
            attributes: [.font: NSFont.monospacedSystemFont(ofSize: 10, weight: .semibold), .foregroundColor: NSColor(calibratedWhite: 0.85, alpha: 1.0)]
        )
        let full = NSMutableAttributedString(attributedString: titleAttr)
        full.append(legendAttr)
        // Colour the three dots
        let s = full.string as NSString
        var searchStart = titleAttr.length
        for dotCol in [NSColor(calibratedRed: 0.22, green: 0.88, blue: 0.38, alpha: 1.0),
                       NSColor(calibratedRed: 0.98, green: 0.74, blue: 0.17, alpha: 1.0),
                       NSColor(calibratedRed: 0.94, green: 0.22, blue: 0.20, alpha: 1.0)] {
            let rng = s.range(of: "●", options: [], range: NSRange(location: searchStart, length: s.length - searchStart))
            if rng.location != NSNotFound {
                full.addAttribute(.foregroundColor, value: dotCol, range: rng)
                searchStart = rng.location + rng.length
            }
        }
        let ts = full.size()
        let w = ts.width + padX * 2, h = ts.height + padY * 2
        let rect = CGRect(x: pic.maxX - w - 12, y: pic.minY + 12, width: w, height: h)
        let path = CGPath(roundedRect: rect, cornerWidth: h * 0.45, cornerHeight: h * 0.45, transform: nil)
        ctx.saveGState()
        ctx.setFillColor(NSColor(white: 0.05, alpha: 0.78).cgColor)
        ctx.addPath(path)
        ctx.fillPath()
        ctx.setStrokeColor(NSColor(white: 1.0, alpha: 0.22).cgColor)
        ctx.setLineWidth(1)
        ctx.addPath(path)
        ctx.strokePath()
        ctx.restoreGState()
        full.draw(at: CGPoint(x: rect.minX + padX, y: rect.minY + padY))
    }

    func drawControllerPill(in ctx: CGContext, size: CGSize) {
        guard let text = bannerText else { return }
        let attrs: [NSAttributedString.Key: Any] = [
            .font: NSFont.monospacedSystemFont(ofSize: 13, weight: .bold),
            .foregroundColor: NSColor.white,
        ]
        let attr = NSAttributedString(string: text, attributes: attrs)
        let textSize = attr.size()
        let padX: CGFloat = 16, padY: CGFloat = 8
        let pillW = textSize.width + padX * 2
        let pillH = textSize.height + padY * 2
        let rect = CGRect(x: (size.width - pillW) * 0.5, y: 18, width: pillW, height: pillH)
        let path = CGPath(roundedRect: rect, cornerWidth: pillH * 0.5, cornerHeight: pillH * 0.5, transform: nil)
        ctx.saveGState()
        ctx.setFillColor(NSColor(white: 0.06, alpha: 0.88).cgColor)
        ctx.addPath(path)
        ctx.fillPath()
        ctx.setStrokeColor(bannerAccent.withAlphaComponent(0.95).cgColor)
        ctx.setLineWidth(2)
        ctx.addPath(path)
        ctx.strokePath()
        ctx.restoreGState()
        attr.draw(at: CGPoint(x: rect.minX + padX, y: rect.minY + padY))
    }
}

// MARK: - Entry

let args = CommandLine.arguments
func arg(_ name: String) -> String? {
    guard let i = args.firstIndex(of: name), i + 1 < args.count else { return nil }
    return args[i + 1]
}

if let dir = arg("--trace") {
    Trace.run(dir, arg("--trace-frames").flatMap { UInt64($0) } ?? 3600)
    exit(0)
}
if let i = args.firstIndex(of: "--contact-range"), i + 5 < args.count {
    Snapshot.contactRange(args[i + 1], Int(args[i + 2])!, UInt64(args[i + 3])!, UInt64(args[i + 4])!, args[i + 5] == "hi")
    exit(0)
}
if let path = arg("--icon") {
    Icon.write(to: path)
    exit(0)
}
if let i = args.firstIndex(of: "--views"), i + 4 < args.count, let t = track_from_name(args[i + 2]) {
    Snapshot.views(args[i + 1], t, Int(args[i + 3])!, Int(args[i + 4])!)
    exit(0)
}
if let i = args.firstIndex(of: "--race-sound"), i + 3 < args.count {
    Snapshot.raceSound(args[i + 1], UInt64(args[i + 2])!, UInt64(args[i + 3])!)
    exit(0)
}
if let dir = arg("--survey") {
    TrackSurvey.run(dir)
    exit(0)
}
if let dir = arg("--snapshot") {
    Snapshot.run(dir)
    Snapshot.menus(dir, checks: false)
    exit(0)
}
if args.contains("--playtest") { exit(Snapshot.playtest() ? 0 : 1) }
if let dir = arg("--menus") {
    Snapshot.menus(dir)
    exit(0)
}
if let dir = arg("--contact") {
    Snapshot.contact(dir)
    exit(0)
}
if args.contains("--help") || args.contains("-h") {
    print("Acornsoft REVS (Swift)\nUsage: RevsApp [--track <name>] [--demo <track|path>] [--frames <n>] [--no-sound]")
    exit(0)
}
var demoRec: DemoRecording?
if let demoArg = arg("--demo") {
    if let t = track_from_name(demoArg) {
        demoRec = DemoPlayer.load(track: t)
    } else {
        demoRec = DemoPlayer.load(from: demoArg)
    }
    if demoRec == nil {
        FileHandle.standardError.write("Could not load demo '\(demoArg)'\n".data(using: .utf8)!)
        exit(1)
    }
}
var track: Track?
if let name = arg("--track") {
    track = track_from_name(name) ?? {
        FileHandle.standardError.write("Unknown track '\(name)', using Silverstone\n".data(using: .utf8)!)
        return .Silverstone
    }()
}
let frames = (arg("--frames") ?? ProcessInfo.processInfo.environment["REVS_FRAMES"]).flatMap { UInt64($0) }

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let delegate = AppDelegate(track: track, demo: demoRec, frames: frames, sound: !args.contains("--no-sound"))
app.delegate = delegate
app.run()
