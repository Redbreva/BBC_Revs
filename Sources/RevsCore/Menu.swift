// The menus in the game's own terms: which question the original is asking, and
// a driver that answers it as a player at the BBC's keyboard would (holding its
// keys, typing its characters). It only listens to the game: MainLoop and the
// rest note the question in `g.menu`, which is no part of the BBC's memory.

import Foundation

public enum MenuKind: Equatable {
    case main, raceClass, qualifying, anotherDriver, laps
    public var count: Int { self == .main || self == .anotherDriver ? 2 : 3 }
}

public enum MenuPrompt: Equatable {
    case options(MenuKind)
    case name
    /// 0: asking for the rear wing, 1: the front, 2: waiting for SPACE
    case wings(Int)
    case raceStandard
    case driver
    /// The header it is printed under: 2 grid, 1 race points, 6 best laps, 3 accumulated points
    case table(Int)
}

public struct MenuTableRow: Equatable {
    public var position: String, name: String, value: String, human: Bool
}

public extension GameState {
    /// A driver's name (0 to 19)
    func driverName(_ n: Int) -> String {
        let at = S.driverNames1 + (n >> 2) * 256 + (n & 3) * 12
        let s = String(decoding: (0 ..< 12).map { m[at + $0] }.map { (32 ..< 127).contains($0) ? $0 : 32 }, as: UTF8.self)
        return s.trimmingCharacters(in: .whitespaces)
    }

    /// The number of the player whose turn it is: 1 for the first to enter
    var playerNumber: Int { 20 - Int(m[S.currentPlayer]) }
    var currentDriverName: String { driverName(Int(m[S.currentPlayer]) % 20) }
    var raceClassName: String { ["Novice", "Amateur", "Professional"][Swift.min(Int(m[S.raceClass]), 2)] }
    var lapsInRace: Int { Int(m[S.numberOfLaps]) }
    var isRace: Bool { m[S.raceStarted] & 0x80 != 0 }

    /// The driver table on the teletext screen, as far as it has been printed
    func menuTableRows() -> [MenuTableRow] {
        var rows: [MenuTableRow] = []
        for line in 0 ..< 25 where rows.count < 20 {
            var parts: [String] = [], part = ""
            for x in 0 ..< 40 {
                let c = scr[0x7C00 + line * 40 + x]
                if (32 ..< 127).contains(c) { part.append(Character(Unicode.Scalar(c))) } else { parts.append(part); part = "" }
            }
            parts.append(part)
            parts = parts.map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
            // The BBC's font prints nought as a letter O
            let digits = { (s: String) in s.replacingOccurrences(of: "O", with: "0") }
            guard let p = parts.first.map(digits), let n = Int(p), (1 ... 20).contains(n) else { continue }
            let driver = Int(m[S.driversInOrder + rows.count]) % 20
            let name = driverName(driver)
            let last = parts.count > 2 ? digits(parts[parts.count - 1]) : ""
            rows.append(MenuTableRow(position: p, name: name, value: last,
                                     human: driver >= Int(m[S.lowestPlayerNumber])))
        }
        return rows
    }
}

/// What the player did this frame, from the keyboard, the mouse or the controller
public struct MenuEvents {
    public var up = false, down = false, left = false, right = false
    public var confirm = false, back = false, restart = false
    /// Return in the pits: on to the front wing, then away
    public var next = false
    public var digits: [Int] = []
    public var text: [UInt8] = []
    public var erase = 0
    /// An option clicked (1 up): chooses it, or continues if it was chosen already
    public var click: Int?
    /// A wing (0 rear, 1 front) set to a value or moved by a step
    public var setWing: (Int, Int)?
    public var stepWing: (Int, Int)?
    public init() {}
}

public final class MenuDriver {
    public private(set) var prompt: MenuPrompt?
    /// The option chosen, 1 up
    public private(set) var choice = 1
    /// The wing being set: 0 rear, 1 front
    public private(set) var wing = 0
    public private(set) var rear = 20, front = 20
    public private(set) var name: [UInt8] = []
    /// What the pits start from: the last settings driven with, 20 and 20 at first
    public var wings = (rear: 20, front: 20)

    private enum Finish { case drive, restart }
    private var serial = -1
    private var finish: Finish?
    private var fed = -1
    private var queue: [([UInt8], Int)] = []
    private var busy = 0
    private var typed = 0, typedFor = 0

    private static let SPACE: UInt8 = 99, RETURN: UInt8 = 74, RESTART: [UInt8] = [1, 122], DEL: UInt8 = 127, CR: UInt8 = 13

    public init() {}

    /// The BBC key for option `n`
    private func key(_ n: Int, _ g: GameState) -> UInt8 { UInt8(truncatingIfNeeded: 256 - Int(g.m[menu_keys() + n])) }

    /// The option the game itself has highlighted (0: none yet)
    private func highlighted(_ g: GameState, _ kind: MenuKind) -> Int {
        g.m[S.W] == 0 ? 0 : Swift.min(Int(g.m[S.G]), kind.count)
    }

    /// Follow the game to its latest question. `fresh`: the player has just come to
    /// this display, so take up what was chosen on the other one.
    public func sync(_ g: GameState, fresh: Bool = false) {
        if g.menuSerial == serial && !fresh { return }
        let changed = g.menuSerial != serial
        var going = false
        if case .wings = prompt, case .wings(let n) = g.menu, n > 0, !fresh { going = true }
        serial = g.menuSerial
        prompt = g.menu
        queue = []
        busy = 0
        if going { return }
        finish = nil
        typed = 0
        wing = 0
        if changed { name = []; choice = 1 }
        switch prompt {
        case .options(let kind): if !changed || fresh { choice = Swift.max(highlighted(g, kind), 1) }
        case .wings(let n):
            rear = n > 0 ? Int(g.m[S.rearWingSetting]) : wings.rear
            front = n > 1 ? Int(g.m[S.frontWingSetting]) : wings.front
            wing = Swift.min(n, 1)
        default: break
        }
    }

    private func set(_ w: Int, _ v: Int) {
        let v = Swift.min(Swift.max(v, 0), 40)
        if w == 0 { rear = v } else { front = v }
    }

    /// Act on the player's input, in the Hi-Res menus
    public func handle(_ e: MenuEvents, _ g: GameState) {
        if typedFor > 0 { typedFor -= 1 } else { typed = 0 }
        if busy > 0 { busy -= 1; return }
        guard finish == nil, let prompt else { return }
        switch prompt {
        case .options(let kind):
            let was = choice
            var go = e.confirm || e.next
            if e.up { choice -= 1 }
            if e.down { choice += 1 }
            for d in e.digits where (1 ... kind.count).contains(d) { choice = d }
            if let c = e.click, (1 ... kind.count).contains(c) { if c == choice { go = true } else { choice = c } }
            choice = Swift.min(Swift.max(choice, 1), kind.count)
            if go {
                queue = [([key(choice, g)], 3), ([], 1), ([Self.SPACE], 6)]
                busy = 40
            } else if choice != was {
                queue = [([key(choice, g)], 3), ([], 1)]
            }
        case .name:
            for c in e.text where name.count < 12 && !(c == 32 && name.isEmpty) { name.append(c) }
            for _ in 0 ..< Swift.min(e.erase, name.count) { name.removeLast() }
            if e.confirm || e.next {
                fed = -1
                finish = .drive
            }
        case .wings:
            if e.up { wing = 0; typed = 0 }
            if e.down { wing = 1; typed = 0 }
            let now = wing == 0 ? rear : front
            if e.left { set(wing, now - 1); typed = 0 }
            if e.right { set(wing, now + 1); typed = 0 }
            for d in e.digits {
                let v = wing == 0 ? rear : front
                if typed == 1, v * 10 + d <= 40 { set(wing, v * 10 + d); typed = 0 } else { set(wing, d); typed = 1 }
                typedFor = 100
            }
            if e.erase > 0 { set(wing, (wing == 0 ? rear : front) / 10); typed = 0 }
            if let (w, v) = e.setWing { wing = w; set(w, v); typed = 0 }
            if let (w, d) = e.stepWing { wing = w; set(w, (w == 0 ? rear : front) + d); typed = 0 }
            if e.confirm || (e.next && wing == 1) { finish = .drive } else if e.next { wing = 1; typed = 0 }
            if e.restart { finish = .restart }
        case .raceStandard, .driver, .table:
            if e.confirm || e.next {
                queue = [([], 1), ([Self.SPACE], 6)]
                busy = 40
            } else if e.back, prompt == .table(3) {
                queue = [([], 1), ([Self.RETURN], 6)]
                busy = 40
            }
        }
    }

    /// The name that goes in: "Player 1" and so on if none was typed
    public func nameToEnter(_ g: GameState) -> [UInt8] { name.isEmpty ? Array("Player \(g.playerNumber)".utf8) : name }

    /// Type and hold what is due this frame; returns the BBC keys held
    public func advance(_ g: GameState, _ h: BbcHost) -> [UInt8] {
        if let finish, fed != g.menuSerial {
            let ready = h.waiting_for_key && h.key_buffer.isEmpty
            switch prompt {
            case .name where ready:
                h.key_buffer += [UInt8](repeating: Self.DEL, count: 12) + nameToEnter(g) + [Self.CR]
                fed = g.menuSerial
            case .wings(let n) where n < 2 && ready:
                h.key_buffer += [Self.DEL, Self.DEL] + Array(String(n == 0 ? rear : front).utf8) + [Self.CR]
                fed = g.menuSerial
            case .wings(2):
                // Both are in, unless one was typed on the BBC's screen and changed on this one
                g.m[S.rearWingSetting] = UInt8(rear)
                g.m[S.frontWingSetting] = UInt8(front)
                queue = finish == .drive ? [([], 1), ([Self.SPACE], 6)] : [([], 1), (Self.RESTART, 6)]
                fed = g.menuSerial
            default: break
            }
        }
        guard let (keys, frames) = queue.first else { return [] }
        if frames <= 1 { queue.removeFirst() } else { queue[0].1 = frames - 1 }
        return keys
    }

    /// The controller on the BBC's own menus: the D-pad chooses and sets, A enters
    /// a number or a name (A is also SPACE there, as it always was)
    public func classic(_ e: MenuEvents, _ g: GameState, _ h: BbcHost) -> [UInt8] {
        let ready = h.waiting_for_key && h.key_buffer.isEmpty
        let count = Int(g.y)
        switch prompt {
        case .options(let kind) where e.up || e.down:
            let now = highlighted(g, kind)
            let to = now == 0 ? 1 : Swift.min(Swift.max(now + (e.down ? 1 : -1), 1), kind.count)
            queue = [([key(to, g)], 3)]
        case .wings(let n) where n < 2 && ready:
            var v = n == 0 ? wings.rear : wings.front
            if count > 0 {
                let t = (0 ..< Swift.min(count, 2)).map { g.m[S.T + $0] }
                v = Int(String(decoding: t, as: UTF8.self)) ?? v
            }
            let step = (e.up || e.right ? 1 : 0) - (e.down || e.left ? 1 : 0)
            if step != 0 {
                h.key_buffer += [Self.DEL, Self.DEL] + Array(String(Swift.min(Swift.max(v + step, 0), 40)).utf8)
            } else if e.confirm {
                h.key_buffer += (count == 0 ? Array(String(v).utf8) : []) + [Self.CR]
            }
        case .name where ready && e.confirm:
            h.key_buffer += (count == 0 ? Array("Player \(g.playerNumber)".utf8) : []) + [Self.CR]
        default: break
        }
        guard let (keys, frames) = queue.first else { return [] }
        if frames <= 1 { queue.removeFirst() } else { queue[0].1 = frames - 1 }
        return keys
    }

    /// On the track: remember the wings for the next visit to the pits
    public func driving(_ g: GameState) {
        let r = Int(g.m[S.rearWingSetting]), f = Int(g.m[S.frontWingSetting])
        if r <= 40, f <= 40 { wings = (r, f) }
    }
}

/// A picture in the core's resources
public func revsPicture(_ name: String) -> Data { resourceData(name, "jpg") }

/// A circuit's centreline, for its outline on the track menu
public func circuitOutline(_ track: Track) -> [(Double, Double)] { circuits["\(track)"] ?? [] }
