import AppKit
import BBCController
import RevsCore

/// The game view: draws the latest picture, kept in proportion and centred,
/// and passes keys and the mouse to the game thread.
final class GameView: NSView {
    weak var app: AppDelegate?
    override var isFlipped: Bool { true }
    override var acceptsFirstResponder: Bool { true }
    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }

    /// The picture's rectangle in the view
    func pictureRect() -> CGRect {
        let k = min(bounds.width / CGFloat(WIN_W), bounds.height / CGFloat(WIN_H))
        let w = CGFloat(WIN_W) * k, h = CGFloat(WIN_H) * k
        return CGRect(x: (bounds.width - w) / 2, y: (bounds.height - h) / 2, width: w, height: h)
    }

    override func draw(_ dirtyRect: NSRect) {
        guard let app, let ctx = NSGraphicsContext.current?.cgContext else { return }
        ctx.setFillColor(.black)
        ctx.fill(bounds)
        let pixels = app.shared.with { app.shared.frame }
        guard let image = makeImage(pixels) else { return }
        let r = pictureRect()
        ctx.saveGState()
        ctx.interpolationQuality = .none
        // The view is flipped: draw the image the right way up
        ctx.translateBy(x: 0, y: r.maxY + r.minY)
        ctx.scaleBy(x: 1, y: -1)
        ctx.draw(image, in: r)
        ctx.restoreGState()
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
        let r = pictureRect()
        guard r.width > 0 else { return nil }
        let x = (p.x - r.minX) / r.width * CGFloat(WIN_W), y = (p.y - r.minY) / r.height * CGFloat(WIN_H)
        if x < 0 || y < 0 || x >= CGFloat(WIN_W) || y >= CGFloat(WIN_H) { return nil }
        return (Float(x), Float(y))
    }

    override func mouseMoved(with event: NSEvent) { let p = bufferPoint(event); app?.shared.with { app?.shared.mouse = p } }
    override func mouseDragged(with event: NSEvent) { mouseMoved(with: event) }
    override func mouseExited(with event: NSEvent) { app?.shared.with { app?.shared.mouse = nil } }
    override func mouseDown(with event: NSEvent) {
        guard let p = bufferPoint(event) else { return }
        app?.shared.with {
            app?.shared.mouse = p
            app?.shared.clicks.append(p)
        }
    }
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
    let options: (track: Track?, frames: UInt64?, sound: Bool)
    private var displayLink: CADisplayLink?
    private var shownSerial = -1
    private lazy var controllerSession = BBCControllerSession(
        monitor: sharedControllerMonitor,
        allowedModes: [.keys, .joystick],
        defaultsKey: "revs.controlMode"
    )
    private var lastPadConnected = false
    private var lastTickTime: CFTimeInterval = 0
    private var bannerText: String?
    private var bannerTimer: Double = 0
    private var bannerAccent: NSColor = .systemOrange

    init(track: Track?, frames: UInt64?, sound: Bool) {
        options = (track, frames, sound)
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        Extras.set_all(true) // the post-1.00 changes, on for play
        buildMenu()
        let size = NSSize(width: WIN_W, height: WIN_H)
        window = NSWindow(contentRect: NSRect(origin: .zero, size: size), styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
        window.title = "Revs"
        window.collectionBehavior = [.fullScreenPrimary]
        window.contentAspectRatio = size
        window.contentMinSize = NSSize(width: WIN_W / 2, height: WIN_H / 2)
        window.backgroundColor = .black
        window.colorSpace = .sRGB
        window.delegate = self
        window.acceptsMouseMovedEvents = true
        window.center()
        view = GameView(frame: NSRect(origin: .zero, size: size))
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
        let g = Game(shared: shared, data: data, sound: options.sound, track: options.track, maxFrames: options.frames,
                     toggleFullScreen: { [weak self] in DispatchQueue.main.async { self?.window.toggleFullScreen(nil) } })
        game = g
        g.start()
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
    func applicationDidResignActive(_ notification: Notification) { shared.with { shared.held.removeAll() } }
    func windowDidEnterFullScreen(_ notification: Notification) { shared.with { shared.fullScreen = true } }
    func windowDidExitFullScreen(_ notification: Notification) { shared.with { shared.fullScreen = false } }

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
    @objc func menuFullScreen() { window.toggleFullScreen(nil) }
    @objc func menuData() {
        let d = GameData.findDataDir() ?? GameData.userDataDir
        NSWorkspace.shared.activateFileViewerSelecting([d])
    }

    @objc func tick(_ link: CADisplayLink) {
        let dt = lastTickTime == 0 ? 1.0 / 60 : min(max(link.timestamp - lastTickTime, 0.0), 0.1)
        lastTickTime = link.timestamp

        let r = readController()
        let hasPad = (r != nil)
        // The first connection picks the controller; after a drop-out the session goes back to it itself
        if hasPad && !lastPadConnected && !controllerSession.preferredJoystick {
            controllerSession.selectMode(.joystick)
        }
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
        } else if tick.didReconnect {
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
        lastPadConnected = hasPad

        let serial = shared.with { () -> Int in
            shared.pad = r
            return shared.frameSerial
        }
        if serial != shownSerial || bannerChanged {
            shownSerial = serial
            view.needsDisplay = true
        }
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
if let dir = arg("--snapshot") {
    Snapshot.run(dir)
    exit(0)
}
if let dir = arg("--contact") {
    Snapshot.contact(dir)
    exit(0)
}
if args.contains("--help") || args.contains("-h") {
    print("Acornsoft REVS (Swift)\nUsage: RevsApp [--track <name>] [--frames <n>] [--no-sound]")
    exit(0)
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
let delegate = AppDelegate(track: track, frames: frames, sound: !args.contains("--no-sound"))
app.delegate = delegate
app.run()
