import AppKit
import RevsCore

/// Custom canvas view displaying the rendered chase-camera frame buffer.
private final class ChaseCanvasView: NSView {
    var cgImage: CGImage? {
        didSet { needsDisplay = true }
    }
    override var isFlipped: Bool { true }
    override func draw(_ dirtyRect: NSRect) {
        guard let ctx = NSGraphicsContext.current?.cgContext else { return }
        ctx.setFillColor(.black)
        ctx.fill(bounds)
        guard let img = cgImage else { return }
        let k = min(bounds.width / CGFloat(WIN_W), bounds.height / CGFloat(GAME_H))
        let rw = CGFloat(WIN_W) * k, rh = CGFloat(GAME_H) * k
        let r = CGRect(x: (bounds.width - rw) * 0.5, y: (bounds.height - rh) * 0.5, width: rw, height: rh)
        ctx.saveGState()
        ctx.interpolationQuality = .medium
        ctx.translateBy(x: 0, y: r.maxY + r.minY)
        ctx.scaleBy(x: 1, y: -1)
        ctx.draw(img, in: r)
        ctx.restoreGState()
    }
}

/// Standalone dark motorsport Race Replay window with elevated chase camera,
/// scrubbable timeline, speed selector, camera angle picker, and live telemetry bar.
final class ChaseReplayWindow: NSWindow, NSWindowDelegate {
    private let replay: RaceReplay
    private let renderer = ChaseReplayRenderer()
    private let canvas = ChaseCanvasView()
    private var buf = [UInt32](repeating: 0, count: WIN_W * GAME_H)
    private var displayLink: CADisplayLink?
    private var lastTick: CFTimeInterval = 0

    private var currentTime = 0.0
    private var playing = true
    private var playbackRate = 1.0
    private var cameraMode: ChaseCameraMode = .closeChase
    private var showLine = true

    private let playButton = NSButton(title: "Pause", target: nil, action: nil)
    private let slider = NSSlider(value: 0, minValue: 0, maxValue: 1, target: nil, action: nil)
    private let timeLabel = NSTextField(labelWithString: "0:00.0 / 0:00.0")
    private let speedPop = NSPopUpButton()
    private let camPop = NSPopUpButton()
    private let lineToggle = NSButton(checkboxWithTitle: "Racing Line", target: nil, action: nil)
    private let hudLabel = NSTextField(labelWithString: "")

    init(replay: RaceReplay) {
        self.replay = replay
        super.init(
            contentRect: NSRect(x: 0, y: 0, width: 1024, height: 696),
            styleMask: [.titled, .closable, .miniaturizable, .resizable],
            backing: .buffered,
            defer: false
        )
        title = "Race Replay — \(replay.trackName) (Chase Camera PoC)"
        minSize = NSSize(width: 720, height: 480)
        backgroundColor = NSColor(calibratedRed: 0.06, green: 0.07, blue: 0.09, alpha: 1.0)
        appearance = NSAppearance(named: .darkAqua)
        delegate = self
        buildUI()
        slider.maxValue = max(0.1, replay.durationSec)
        center()
        renderCurrent()
        let link = canvas.displayLink(target: self, selector: #selector(tick(_:)))
        link.add(to: .main, forMode: .common)
        displayLink = link
    }

    func windowWillClose(_ notification: Notification) {
        displayLink?.invalidate()
        displayLink = nil
    }

    private func buildUI() {
        let root = NSView(frame: contentView!.bounds)
        root.autoresizingMask = [.width, .height]
        contentView = root

        canvas.translatesAutoresizingMaskIntoConstraints = false
        root.addSubview(canvas)

        let bar = NSView()
        bar.wantsLayer = true
        bar.layer?.backgroundColor = NSColor(calibratedRed: 0.09, green: 0.10, blue: 0.13, alpha: 1.0).cgColor
        bar.translatesAutoresizingMaskIntoConstraints = false
        root.addSubview(bar)

        playButton.bezelStyle = .rounded
        playButton.target = self
        playButton.action = #selector(togglePlay)

        slider.target = self
        slider.action = #selector(scrubbed)
        slider.isContinuous = true

        timeLabel.font = .monospacedDigitSystemFont(ofSize: 11, weight: .medium)
        timeLabel.textColor = NSColor(calibratedWhite: 0.80, alpha: 1.0)

        for lbl in ["0.5×", "1×", "2×", "4×"] { speedPop.addItem(withTitle: lbl) }
        speedPop.selectItem(at: 1)
        speedPop.target = self
        speedPop.action = #selector(speedChanged)

        for mode in ChaseCameraMode.allCases { camPop.addItem(withTitle: mode.label) }
        camPop.selectItem(at: cameraMode.rawValue)
        camPop.target = self
        camPop.action = #selector(camChanged)

        lineToggle.state = showLine ? .on : .off
        lineToggle.target = self
        lineToggle.action = #selector(lineChanged)

        hudLabel.font = .monospacedDigitSystemFont(ofSize: 12, weight: .bold)
        hudLabel.textColor = NSColor(calibratedRed: 0.98, green: 0.84, blue: 0.28, alpha: 1.0)

        let controls = NSStackView(views: [playButton, slider, timeLabel, speedPop, camPop, lineToggle, hudLabel])
        controls.orientation = .horizontal
        controls.alignment = .centerY
        controls.spacing = 10
        controls.translatesAutoresizingMaskIntoConstraints = false
        bar.addSubview(controls)

        slider.setContentHuggingPriority(.defaultLow, for: .horizontal)
        slider.widthAnchor.constraint(greaterThanOrEqualToConstant: 160).isActive = true

        NSLayoutConstraint.activate([
            canvas.topAnchor.constraint(equalTo: root.topAnchor),
            canvas.leadingAnchor.constraint(equalTo: root.leadingAnchor),
            canvas.trailingAnchor.constraint(equalTo: root.trailingAnchor),
            canvas.bottomAnchor.constraint(equalTo: bar.topAnchor),

            bar.leadingAnchor.constraint(equalTo: root.leadingAnchor),
            bar.trailingAnchor.constraint(equalTo: root.trailingAnchor),
            bar.bottomAnchor.constraint(equalTo: root.bottomAnchor),
            bar.heightAnchor.constraint(equalToConstant: 56),

            controls.leadingAnchor.constraint(equalTo: bar.leadingAnchor, constant: 14),
            controls.trailingAnchor.constraint(equalTo: bar.trailingAnchor, constant: -14),
            controls.centerYAnchor.constraint(equalTo: bar.centerYAnchor),
        ])
    }

    override func keyDown(with event: NSEvent) {
        if event.keyCode == 49 { // Space
            togglePlay()
        } else if event.keyCode == 53 { // Escape
            close()
        } else {
            super.keyDown(with: event)
        }
    }

    @objc private func togglePlay() {
        if !playing && currentTime >= replay.durationSec - 0.05 {
            currentTime = 0
            renderer.resetCamera()
        }
        playing.toggle()
        playButton.title = playing ? "Pause" : "Play"
    }

    @objc private func scrubbed() {
        currentTime = slider.doubleValue
        renderer.resetCamera()
        renderCurrent()
    }

    @objc private func speedChanged() {
        let rates = [0.5, 1.0, 2.0, 4.0]
        playbackRate = rates[max(0, min(rates.count - 1, speedPop.indexOfSelectedItem))]
    }

    @objc private func camChanged() {
        cameraMode = ChaseCameraMode(rawValue: camPop.indexOfSelectedItem) ?? .closeChase
        renderer.resetCamera()
        renderCurrent()
    }

    @objc private func lineChanged() {
        showLine = lineToggle.state == .on
        renderCurrent()
    }

    @objc private func tick(_ link: CADisplayLink) {
        let dt = lastTick == 0 ? 1.0 / 60.0 : min(max(link.timestamp - lastTick, 0), 0.1)
        lastTick = link.timestamp
        guard playing else { return }
        currentTime += dt * playbackRate
        if currentTime >= replay.durationSec {
            currentTime = replay.durationSec
            playing = false
            playButton.title = "Replay"
        }
        slider.doubleValue = currentTime
        renderCurrent()
    }

    private func renderCurrent() {
        guard let f = renderer.render(replay: replay, timeSec: currentTime, camera: cameraMode, showRacingLine: showLine, buf: &buf) else { return }
        canvas.cgImage = makeImage(buf, WIN_W, GAME_H)
        let gStr: String
        switch f.playerGear {
        case 0: gStr = "R"
        case 1: gStr = "N"
        default: gStr = "\(max(1, Int(f.playerGear) - 1))"
        }
        hudLabel.stringValue = "P\(f.playerPos)/20 · L\(min(Int(f.playerLap) + 1, Int(f.totalLaps)))/\(f.totalLaps) · \(f.playerSpeedMph) mph · G\(gStr)"
        timeLabel.stringValue = "\(fmt(currentTime)) / \(fmt(replay.durationSec))"
    }

    private func fmt(_ sec: Double) -> String {
        let t = max(0, sec)
        let m = Int(t) / 60
        let s = t - Double(m * 60)
        return String(format: "%d:%04.1f", m, s)
    }
}
