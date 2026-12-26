import AppKit
import RevsCore

/// Floating dark motorsport commentary and telemetry panel shown alongside the game window
/// during Hi-Res Track Demo playback.
final class DemoCommentaryPanel: NSPanel, NSWindowDelegate {
    var onStop: (() -> Void)?

    private let titleLabel = NSTextField(labelWithString: "")
    private let metaLabel = NSTextField(labelWithString: "")
    private let sectionLabel = NSTextField(labelWithString: "—")
    private let zonePill = NSTextField(labelWithString: "READY")
    private let speedLabel = NSTextField(labelWithString: "0")
    private let gearLabel = NSTextField(labelWithString: "N")
    private let clockLabel = NSTextField(labelWithString: "0:00.0")
    private let revsBar = NSProgressIndicator()
    private let throttleBar = NSProgressIndicator()
    private let brakeBar = NSProgressIndicator()
    private let progressBar = NSProgressIndicator()
    private let textView = NSTextView()
    private let scrollView = NSScrollView()
    private let stopButton = NSButton(title: "Stop Demo", target: nil, action: nil)
    private var lineCount = 0

    init() {
        super.init(
            contentRect: NSRect(x: 0, y: 0, width: 340, height: 640),
            styleMask: [.titled, .closable, .utilityWindow, .resizable],
            backing: .buffered,
            defer: false
        )
        title = "Demo Commentary"
        isFloatingPanel = true
        becomesKeyOnlyIfNeeded = true
        hidesOnDeactivate = false
        minSize = NSSize(width: 300, height: 420)
        backgroundColor = NSColor(calibratedRed: 0.07, green: 0.08, blue: 0.10, alpha: 1.0)
        appearance = NSAppearance(named: .darkAqua)
        delegate = self
        buildUI()
    }

    func windowWillClose(_ notification: Notification) {
        onStop?()
    }

    func position(beside mainWindow: NSWindow) {
        let f = mainWindow.frame
        let screen = mainWindow.screen?.visibleFrame ?? NSScreen.main?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 900)
        var x = f.maxX + 12
        if x + frame.width > screen.maxX {
            x = max(screen.minX, screen.maxX - frame.width - 8)
        }
        let h = min(max(f.height, 480), screen.height - 24)
        let y = max(screen.minY + 12, f.maxY - h)
        setFrame(NSRect(x: x, y: y, width: frame.width, height: h), display: true)
    }

    private func buildUI() {
        let root = NSView(frame: contentView!.bounds)
        root.autoresizingMask = [.width, .height]
        contentView = root

        let pad: CGFloat = 14
        let stack = NSStackView()
        stack.orientation = .vertical
        stack.alignment = .leading
        stack.spacing = 10
        stack.translatesAutoresizingMaskIntoConstraints = false
        root.addSubview(stack)
        NSLayoutConstraint.activate([
            stack.topAnchor.constraint(equalTo: root.topAnchor, constant: pad),
            stack.leadingAnchor.constraint(equalTo: root.leadingAnchor, constant: pad),
            stack.trailingAnchor.constraint(equalTo: root.trailingAnchor, constant: -pad),
            stack.bottomAnchor.constraint(equalTo: root.bottomAnchor, constant: -pad),
        ])

        titleLabel.font = .systemFont(ofSize: 17, weight: .bold)
        titleLabel.textColor = .white
        metaLabel.font = .monospacedSystemFont(ofSize: 11, weight: .medium)
        metaLabel.textColor = NSColor(calibratedWhite: 0.72, alpha: 1.0)
        stack.addArrangedSubview(titleLabel)
        stack.addArrangedSubview(metaLabel)

        // Progress bar across demo
        progressBar.isIndeterminate = false
        progressBar.minValue = 0
        progressBar.maxValue = 1
        progressBar.style = .bar
        progressBar.translatesAutoresizingMaskIntoConstraints = false
        stack.addArrangedSubview(progressBar)
        progressBar.widthAnchor.constraint(equalTo: stack.widthAnchor).isActive = true

        // Telemetry row: Speed | Gear | Clock
        let telRow = NSStackView()
        telRow.orientation = .horizontal
        telRow.distribution = .fillEqually
        telRow.spacing = 8
        telRow.translatesAutoresizingMaskIntoConstraints = false

        func metricBox(_ caption: String, _ value: NSTextField, _ accent: NSColor) -> NSView {
            let box = NSView()
            box.wantsLayer = true
            box.layer?.backgroundColor = NSColor(calibratedRed: 0.12, green: 0.14, blue: 0.18, alpha: 1.0).cgColor
            box.layer?.cornerRadius = 8
            let cap = NSTextField(labelWithString: caption)
            cap.font = .systemFont(ofSize: 9, weight: .semibold)
            cap.textColor = NSColor(calibratedWhite: 0.55, alpha: 1.0)
            cap.alignment = .center
            cap.translatesAutoresizingMaskIntoConstraints = false
            value.font = .monospacedDigitSystemFont(ofSize: 22, weight: .bold)
            value.textColor = accent
            value.alignment = .center
            value.translatesAutoresizingMaskIntoConstraints = false
            box.addSubview(cap)
            box.addSubview(value)
            NSLayoutConstraint.activate([
                box.heightAnchor.constraint(equalToConstant: 58),
                cap.topAnchor.constraint(equalTo: box.topAnchor, constant: 7),
                cap.leadingAnchor.constraint(equalTo: box.leadingAnchor, constant: 4),
                cap.trailingAnchor.constraint(equalTo: box.trailingAnchor, constant: -4),
                value.topAnchor.constraint(equalTo: cap.bottomAnchor, constant: 2),
                value.leadingAnchor.constraint(equalTo: box.leadingAnchor, constant: 4),
                value.trailingAnchor.constraint(equalTo: box.trailingAnchor, constant: -4),
            ])
            return box
        }

        telRow.addArrangedSubview(metricBox("MPH", speedLabel, .white))
        telRow.addArrangedSubview(metricBox("GEAR", gearLabel, NSColor(calibratedRed: 0.98, green: 0.78, blue: 0.22, alpha: 1.0)))
        clockLabel.font = .monospacedDigitSystemFont(ofSize: 16, weight: .bold)
        telRow.addArrangedSubview(metricBox("LAP CLOCK", clockLabel, NSColor(calibratedRed: 0.45, green: 0.85, blue: 1.0, alpha: 1.0)))
        clockLabel.font = .monospacedDigitSystemFont(ofSize: 16, weight: .bold)
        stack.addArrangedSubview(telRow)
        telRow.widthAnchor.constraint(equalTo: stack.widthAnchor).isActive = true

        // Corner & zone row
        let secRow = NSStackView()
        secRow.orientation = .horizontal
        secRow.alignment = .centerY
        secRow.spacing = 8
        sectionLabel.font = .systemFont(ofSize: 12, weight: .semibold)
        sectionLabel.textColor = NSColor(calibratedWhite: 0.92, alpha: 1.0)
        sectionLabel.lineBreakMode = .byTruncatingTail
        zonePill.font = .monospacedSystemFont(ofSize: 10, weight: .bold)
        zonePill.textColor = .black
        zonePill.wantsLayer = true
        zonePill.layer?.cornerRadius = 4
        zonePill.layer?.backgroundColor = NSColor.systemGreen.cgColor
        zonePill.alignment = .center
        zonePill.translatesAutoresizingMaskIntoConstraints = false
        zonePill.widthAnchor.constraint(greaterThanOrEqualToConstant: 86).isActive = true
        secRow.addArrangedSubview(sectionLabel)
        secRow.addArrangedSubview(NSView())
        secRow.addArrangedSubview(zonePill)
        stack.addArrangedSubview(secRow)
        secRow.widthAnchor.constraint(equalTo: stack.widthAnchor).isActive = true

        // Pedal / rev bars
        func barRow(_ name: String, _ bar: NSProgressIndicator, _ max: Double) -> NSView {
            let r = NSStackView()
            r.orientation = .horizontal
            r.alignment = .centerY
            r.spacing = 6
            let lbl = NSTextField(labelWithString: name)
            lbl.font = .monospacedSystemFont(ofSize: 10, weight: .semibold)
            lbl.textColor = NSColor(calibratedWhite: 0.65, alpha: 1.0)
            lbl.translatesAutoresizingMaskIntoConstraints = false
            lbl.widthAnchor.constraint(equalToConstant: 46).isActive = true
            bar.isIndeterminate = false
            bar.minValue = 0
            bar.maxValue = max
            bar.style = .bar
            r.addArrangedSubview(lbl)
            r.addArrangedSubview(bar)
            return r
        }
        let rRow = barRow("REVS", revsBar, 145)
        let tRow = barRow("THROT", throttleBar, 1.0)
        let bRow = barRow("BRAKE", brakeBar, 1.0)
        stack.addArrangedSubview(rRow); rRow.widthAnchor.constraint(equalTo: stack.widthAnchor).isActive = true
        stack.addArrangedSubview(tRow); tRow.widthAnchor.constraint(equalTo: stack.widthAnchor).isActive = true
        stack.addArrangedSubview(bRow); bRow.widthAnchor.constraint(equalTo: stack.widthAnchor).isActive = true

        // Scrolling commentary feed
        let feedHdr = NSTextField(labelWithString: "LIVE COMMENTARY")
        feedHdr.font = .systemFont(ofSize: 10, weight: .bold)
        feedHdr.textColor = NSColor(calibratedWhite: 0.55, alpha: 1.0)
        stack.addArrangedSubview(feedHdr)

        textView.isEditable = false
        textView.isSelectable = true
        textView.backgroundColor = NSColor(calibratedRed: 0.05, green: 0.06, blue: 0.08, alpha: 1.0)
        textView.textContainerInset = NSSize(width: 8, height: 8)
        textView.isVerticallyResizable = true
        textView.isHorizontallyResizable = false
        textView.autoresizingMask = [.width]
        textView.textContainer?.widthTracksTextView = true

        scrollView.documentView = textView
        scrollView.hasVerticalScroller = true
        scrollView.borderType = .noBorder
        scrollView.wantsLayer = true
        scrollView.layer?.cornerRadius = 8
        scrollView.layer?.borderWidth = 1
        scrollView.layer?.borderColor = NSColor(calibratedWhite: 0.22, alpha: 1.0).cgColor
        scrollView.translatesAutoresizingMaskIntoConstraints = false
        stack.addArrangedSubview(scrollView)
        scrollView.widthAnchor.constraint(equalTo: stack.widthAnchor).isActive = true
        scrollView.heightAnchor.constraint(greaterThanOrEqualToConstant: 200).isActive = true
        scrollView.setContentHuggingPriority(.defaultLow, for: .vertical)

        // Stop Demo button
        stopButton.bezelStyle = .rounded
        stopButton.target = self
        stopButton.action = #selector(stopClicked)
        stack.addArrangedSubview(stopButton)
    }

    @objc private func stopClicked() {
        onStop?()
    }

    func reset() {
        textView.string = ""
        lineCount = 0
        titleLabel.stringValue = "Track Demo"
        metaLabel.stringValue = "Loading verified lap…"
        sectionLabel.stringValue = "—"
        speedLabel.stringValue = "0"
        gearLabel.stringValue = "N"
        clockLabel.stringValue = "0:00.0"
        revsBar.doubleValue = 0
        throttleBar.doubleValue = 0
        brakeBar.doubleValue = 0
        progressBar.doubleValue = 0
    }

    func update(telemetry t: DemoTelemetry, events: [DemoCommentaryEvent]) {
        titleLabel.stringValue = "\(t.trackName) — Demo Lap"
        metaLabel.stringValue = "Target \(t.targetLap)  ·  W \(t.rearWing)/\(t.frontWing)  ·  Hi-Res + Line"
        speedLabel.stringValue = "\(t.speedMph)"
        gearLabel.stringValue = t.gearLabel
        clockLabel.stringValue = t.lapTime
        sectionLabel.stringValue = t.section.isEmpty ? "Pit Exit" : t.section
        revsBar.doubleValue = Double(t.revs)
        throttleBar.doubleValue = t.throttle
        brakeBar.doubleValue = t.brake
        progressBar.doubleValue = t.progress

        switch t.zone {
        case 2:
            zonePill.stringValue = "BRAKE"
            zonePill.textColor = .white
            zonePill.layer?.backgroundColor = NSColor(calibratedRed: 0.90, green: 0.22, blue: 0.20, alpha: 1.0).cgColor
        case 1:
            zonePill.stringValue = "LIFT"
            zonePill.textColor = .black
            zonePill.layer?.backgroundColor = NSColor(calibratedRed: 0.98, green: 0.74, blue: 0.17, alpha: 1.0).cgColor
        default:
            zonePill.stringValue = "THROTTLE"
            zonePill.textColor = .black
            zonePill.layer?.backgroundColor = NSColor(calibratedRed: 0.22, green: 0.86, blue: 0.38, alpha: 1.0).cgColor
        }

        if !events.isEmpty, let storage = textView.textStorage {
            for e in events {
                let tagColour: NSColor
                switch e.kind {
                case .setup: tagColour = NSColor(calibratedRed: 0.45, green: 0.80, blue: 1.0, alpha: 1.0)
                case .brake: tagColour = NSColor(calibratedRed: 0.98, green: 0.35, blue: 0.32, alpha: 1.0)
                case .throttle: tagColour = NSColor(calibratedRed: 0.30, green: 0.90, blue: 0.45, alpha: 1.0)
                case .shift: tagColour = NSColor(calibratedRed: 0.98, green: 0.80, blue: 0.25, alpha: 1.0)
                case .lap, .done: tagColour = NSColor(calibratedRed: 0.85, green: 0.60, blue: 1.0, alpha: 1.0)
                case .info: tagColour = NSColor(calibratedWhite: 0.70, alpha: 1.0)
                }
                let prefix = lineCount == 0 ? "" : "\n"
                lineCount += 1
                let tag = NSAttributedString(
                    string: "\(prefix)[\(e.kind.rawValue)] ",
                    attributes: [
                        .font: NSFont.monospacedSystemFont(ofSize: 10.5, weight: .bold),
                        .foregroundColor: tagColour,
                    ]
                )
                let body = NSAttributedString(
                    string: e.text,
                    attributes: [
                        .font: NSFont.systemFont(ofSize: 11.5, weight: .regular),
                        .foregroundColor: NSColor(calibratedWhite: 0.92, alpha: 1.0),
                    ]
                )
                storage.append(tag)
                storage.append(body)
            }
            textView.scrollToEndOfDocument(nil)
        }
    }
}
