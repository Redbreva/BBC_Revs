import AppKit
import RevsCore

/// What the window has for the menus in one frame
struct MenuRaw {
    var pressed: [(Key, Bool)] = [] // key, is a repeat
    var held = Set<Key>()
    /// The mouse in the 1024 x 768 picture (nil: outside the window), its button, and where it went down
    var mouse: CGPoint?
    var mouseDown = false
    var clicks: [CGPoint] = []
    var pad: PadReading?
    var shift: Bool { held.contains(.LeftShift) || held.contains(.RightShift) }
}

/// A place on a Hi-Res menu that the mouse can use
enum MenuSpot: Equatable {
    case option(Int), minus(Int), plus(Int), slider(Int), wing(Int), go, back
}

/// The menus outside the driving: the player's keys, mouse and controller turned into
/// menu events, and the Hi-Res pictures. MenuDriver (RevsCore) answers the game with them.
final class HiResMenu {
    let screens = MenuScreens()
    let driver = MenuDriver()
    private(set) var hover: MenuSpot?
    private var drag: MenuSpot?
    private var dragFor = 0
    private var padWas = PadReading()
    private var padFor = 0
    private var ticks = 0
    private var hires: Bool?
    private var key = "", image: CGImage?

    // MARK: Input

    private func spot(_ p: CGPoint, _ prompt: MenuPrompt?, tracks: Bool) -> MenuSpot? {
        typealias M = MenuScreens
        var count = tracks ? 6 : 0
        switch prompt {
        case .options(let kind): count = kind.count
        case .wings:
            for k in 0 ..< 2 where M.wingRow(k).contains(p) {
                return M.minus(k).contains(p) ? .minus(k) : M.plus(k).contains(p) ? .plus(k) : M.slider(k).contains(p) ? .slider(k) : .wing(k)
            }
        default: break
        }
        for i in 0 ..< count where M.row(i, count).contains(p) { return .option(i) }
        if M.go.contains(p) { return .go }
        return prompt == .table(3) && M.hint.contains(p) ? .back : nil
    }

    /// The controller's part: each press once, a direction again while it is held
    private func padEvents(_ r: PadReading?, _ e: inout MenuEvents) {
        let now = r ?? PadReading()
        let dir = { (p: PadReading) in [p.up, p.down, p.left, p.right] }
        padFor = dir(now) == dir(padWas) ? padFor + 1 : 0
        let again = padFor >= 20 && padFor % 4 == 0
        e.up = e.up || now.up && (!padWas.up || again)
        e.down = e.down || now.down && (!padWas.down || again)
        e.left = e.left || now.left && (!padWas.left || again)
        e.right = e.right || now.right && (!padWas.right || again)
        e.confirm = e.confirm || now.fire && !padWas.fire || now.start && !padWas.start
        e.back = e.back || now.back && !padWas.back
        padWas = now
    }

    /// Everything the player did this frame. `tracks`: at the track menu
    func events(_ raw: MenuRaw, _ prompt: MenuPrompt?, tracks: Bool = false) -> MenuEvents {
        var e = MenuEvents()
        let shift = raw.shift
        for (k, again) in raw.pressed {
            switch k {
            case .Up: e.up = true
            case .Down: e.down = true
            case .Left: e.left = !shift; e.back = e.back || !again
            case .Right: if shift { e.restart = true } else { e.right = true }
            case .Enter, .NumPadEnter: if !again { e.next = true }
            case .Backspace, .Delete: e.erase += 1
            default:
                if k == .Space, prompt != .name { if !again { e.confirm = true }; continue }
                guard !again, let c = key_to_ascii(k, shift), c >= 32, c < 127 else { continue }
                if prompt == .name { e.text.append(c) } else if (48 ... 57).contains(c), !shift { e.digits.append(Int(c) - 48) }
            }
        }
        padEvents(raw.pad, &e)

        for p in raw.clicks where p.y < MenuScreens.H {
            let s = spot(p, prompt, tracks: tracks)
            drag = s
            dragFor = 0
            switch s {
            case .option(let i): e.click = i + 1
            case .minus(let k): e.stepWing = (k, -1)
            case .plus(let k): e.stepWing = (k, 1)
            case .wing(let k): e.stepWing = (k, 0)
            case .slider, nil: break
            case .go: e.confirm = true
            case .back: e.back = true
            }
            // With only one way on, anywhere will do
            if s == nil {
                switch prompt { case .raceStandard, .driver, .table: e.confirm = true; default: break }
            }
        }
        if !raw.mouseDown && raw.clicks.isEmpty { drag = nil }
        if let p = raw.mouse, let d = drag {
            dragFor += 1
            switch d {
            case .slider(let k): e.setWing = (k, MenuScreens.sliderValue(p.x))
            case .minus(let k) where dragFor > 20 && dragFor % 4 == 0 && MenuScreens.minus(k).contains(p): e.stepWing = (k, -1)
            case .plus(let k) where dragFor > 20 && dragFor % 4 == 0 && MenuScreens.plus(k).contains(p): e.stepWing = (k, 1)
            default: break
            }
        }
        if case .slider = drag { hover = drag } else { hover = raw.mouse.flatMap { spot($0, prompt, tracks: tracks) } }
        return e
    }

    /// One frame of a menu while the game runs: returns the BBC keys to hold down
    func frame(_ g: GameState, _ h: BbcHost, _ raw: MenuRaw, hires on: Bool, restart: Bool) -> [UInt8] {
        ticks += 1
        driver.sync(g, fresh: on != hires)
        hires = on
        if on {
            var e = events(raw, driver.prompt)
            e.restart = e.restart || restart
            driver.handle(e, g)
            return driver.advance(g, h)
        }
        // Classic: the keyboard goes to the game as it always has; only the controller is helped
        var e = MenuEvents()
        padEvents(raw.pad, &e)
        return driver.classic(e, g, h)
    }

    /// Off the menus: forget what was going on
    func driving(_ g: GameState, _ reading: PadReading?) {
        driver.driving(g)
        driver.sync(g)
        hires = nil
        hover = nil
        drag = nil
        padWas = reading ?? PadReading()
    }

    // MARK: Pictures (drawn again only when something in them changes)

    private func show(_ k: String, _ draw: () -> CGImage) -> CGImage {
        if k != key || image == nil {
            key = k
            image = draw()
        }
        return image!
    }

    private var hoverOption: Int? { if case .option(let i) = hover { return i } else { return nil } }

    func titlePicture() -> CGImage { show("title") { screens.title() } }

    func tracksPicture(_ chosen: Int, demo: Bool = false) -> CGImage {
        show("tracks \(chosen) \(demo) \(String(describing: hover))") { screens.tracks(chosen, demo: demo, hover: hoverOption, go: hover == .go) }
    }

    func picture(_ g: GameState, _ track: Track) -> CGImage {
        let d = driver, go = hover == .go, name = MenuScreens.trackName(track)
        guard let prompt = d.prompt else { return image ?? show("blank") { screens.blank() } }
        var k = "\(prompt) \(track) \(String(describing: hover)) "
        switch prompt {
        case .options(let kind):
            k += "\(d.choice)"
            return show(k) { screens.options(kind, d.choice, track, hover: hoverOption, go: go) }
        case .name:
            let typed = String(decoding: d.name, as: UTF8.self), cursor = ticks / 25 % 2 == 0
            let n = g.playerNumber
            k += "\(typed) \(cursor) \(n)"
            return show(k) { screens.name(typed, String(decoding: d.nameToEnter(g), as: UTF8.self), n, track, cursor: cursor, go: go) }
        case .wings:
            let over: MenuScreens.PitsHover?
            switch hover {
            case .minus(let w): over = .minus(w)
            case .plus(let w): over = .plus(w)
            case .slider(let w): over = .slider(w)
            case .go: over = .go
            default: over = nil
            }
            k = "wings \(track) \(d.rear) \(d.front) \(d.wing) \(String(describing: over))"
            return show(k) { screens.pits(d.rear, d.front, d.wing, track, hover: over) }
        case .raceStandard:
            return show(k) { screens.message("COMPETITION", "STANDARD OF RACE", g.raceClassName.uppercased(), "TO CONTINUE", track, go: go) }
        case .driver:
            let who = g.currentDriverName
            return show(k + who) { screens.message("NEXT DRIVER", "DRIVER", who, "TO CONTINUE", track, go: go) }
        case .table(let n):
            let rows = g.menuTableRows()
            k += rows.map { $0.position + $0.name + $0.value }.joined()
            let title = [1: "POINTS FOR THE RACE", 2: "GRID POSITIONS", 3: "ACCUMULATED POINTS", 6: "BEST LAP TIMES"][n] ?? ""
            // The BBC gives the class and the laps over each of the tables after a race
            let race = n == 2 ? name : "\(name)  ·  \(g.raceClassName.uppercased())  ·  \(g.lapsInRace) LAPS"
            return show(k + race) { screens.table(title, race, rows, again: n == 3, go: go) }
        }
    }
}
