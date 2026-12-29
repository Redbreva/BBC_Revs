import BBCFrame
import RevsCore

/// The strip as the player sees it: F1 to F12, laid out as in the other games of the series.
/// (KeyStrip.buttons in RevsCore is the first strip, which the trace's hashes are of.)
enum Strip {
    enum Place { case title, tracks, menu, track }

    struct State {
        var place = Place.title
        var paused = false, sound = true, map = false
        var lineMode: RacingLineMode = .off
        var lineAvailable = false
        var demoActive = false
        var qualifying = false
        /// PLEASE WAIT: the race is being finished without the player
        var finishing = false
        /// A controller is connected, and is chosen (F8)
        var controller = false, joystick = false
        var full = false, hires = false
    }

    /// The twelve buttons: number n is at n - 1
    static func buttons(_ s: State) -> [StripButton] {
        let track = s.place == .track, game = track || s.place == .menu
        // A demo drives itself, a race finishes by itself, and paused, the game looks for nothing but the key to go on
        let driving = track && !s.demoActive && !s.finishing, going = driving && !s.paused
        func key(_ n: Int, _ title: String, _ status: String = "", on: Bool = false, enabled: Bool = true) -> StripButton {
            StripButton(key_cap: "F\(n)", label1: title, label2: status, enabled: enabled, active_on: on && enabled)
        }
        func toggle(_ n: Int, _ title: String, _ on: Bool, enabled: Bool = true) -> StripButton {
            key(n, title, on ? "ON" : "OFF", on: on, enabled: enabled)
        }
        return [
            key(1, !track ? "PLAY" : s.paused ? "RESUME" : "PLAYING", on: track && !s.paused),
            key(2, "PAUSE", s.paused ? "ON" : "", on: s.paused, enabled: driving),
            key(3, "SOUND", s.sound ? "ON" : "OFF"),
            key(4, "PIT STOP", enabled: going),
            key(5, "LINE", s.lineMode.shortLabel, on: s.lineMode != .off, enabled: s.lineAvailable),
            toggle(6, "MAP", s.map, enabled: track),
            key(7, "DEMO", s.demoActive ? "STOP" : "WATCH", on: s.demoActive, enabled: s.hires || s.demoActive),
            key(8, "CONTROL", s.joystick ? "JOYSTICK" : "KEYS", on: s.joystick, enabled: s.controller),
            key(9, s.place == .menu ? "RESTART" : s.qualifying ? "END QUAL" : "RETIRE",
                s.place != .menu && s.qualifying ? "TO RACE" : "", enabled: track ? going : game && !s.demoActive),
            key(10, "FULLSCRN", on: s.full),
            key(11, "TRACKS", enabled: game),
            toggle(12, "HI-RES", s.hires),
        ]
    }

    /// The buttons as BBCGameKit's strip draws them
    static func look(_ btns: [StripButton], hover: Int? = nil) -> StripLook {
        StripLook(keys: btns.map {
            StripKey(label: $0.key_cap, title: $0.label1, status: $0.label2, state: !$0.enabled ? .dim : $0.active_on ? .on : .normal)
        }, hover: hover)
    }

    /// The function keys pressed (not with SHIFT, which makes them the BBC's own) and the buttons
    /// clicked, as numbers 1 to 12; those that cannot be used now are left out.
    static func pressed(_ keys: [(Key, Bool)], shift: Bool, _ clicks: [(Float, Float)], _ btns: [StripButton]) -> [Int] {
        let typed = shift ? [] : keys.filter { !$0.1 }.compactMap { $0.0.function }
        let clicked = clicks.compactMap { RevsCore.KeyStrip.button_at($0.0, $0.1, btns.count).map { $0 + 1 } }
        return (typed + clicked).filter { btns[$0 - 1].enabled }
    }
}
