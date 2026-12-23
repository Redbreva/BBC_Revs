import AppKit

/// The Mac's keys by position (key code), named as the Rust version's window
/// library named them, and mapped to the BBC's keys exactly as it did.
enum Key: Hashable {
    case Key0, Key1, Key2, Key3, Key4, Key5, Key6, Key7, Key8, Key9
    case A, B, C, D, E, F, G, H, I, J, K, L, M, N, O, P, Q, R, S, T, U, V, W, X, Y, Z
    case NumPad0, NumPad1, NumPad2, NumPad3, NumPad4, NumPad5, NumPad6, NumPad7, NumPad8, NumPad9, NumPadDot, NumPadEnter
    case F1, F2, F3, F4, F5, F6, F7, F8, F9, F10, F11, F12
    case Space, Enter, Tab, Escape, Backspace, Delete, End, PageDown, Up, Down, Left, Right
    case Semicolon, Apostrophe, Comma, Period, Slash, Minus
    case LeftShift, RightShift, LeftCtrl, RightCtrl, LeftSuper, RightSuper

    static let byCode: [UInt16: Key] = [
        0: .A, 1: .S, 2: .D, 3: .F, 4: .H, 5: .G, 6: .Z, 7: .X, 8: .C, 9: .V, 11: .B, 12: .Q, 13: .W, 14: .E,
        15: .R, 16: .Y, 17: .T, 18: .Key1, 19: .Key2, 20: .Key3, 21: .Key4, 22: .Key6, 23: .Key5, 25: .Key9,
        26: .Key7, 27: .Minus, 28: .Key8, 29: .Key0, 31: .O, 32: .U, 34: .I, 35: .P, 36: .Enter, 37: .L, 38: .J,
        39: .Apostrophe, 40: .K, 41: .Semicolon, 43: .Comma, 44: .Slash, 45: .N, 46: .M, 47: .Period, 48: .Tab,
        49: .Space, 51: .Backspace, 53: .Escape, 65: .NumPadDot, 76: .NumPadEnter,
        82: .NumPad0, 83: .NumPad1, 84: .NumPad2, 85: .NumPad3, 86: .NumPad4, 87: .NumPad5, 88: .NumPad6,
        89: .NumPad7, 91: .NumPad8, 92: .NumPad9,
        122: .F1, 120: .F2, 99: .F3, 118: .F4, 96: .F5, 97: .F6, 98: .F7, 100: .F8, 101: .F9, 109: .F10,
        103: .F11, 111: .F12, 117: .Delete, 119: .End, 121: .PageDown,
        123: .Left, 124: .Right, 125: .Down, 126: .Up,
        56: .LeftShift, 60: .RightShift, 59: .LeftCtrl, 62: .RightCtrl, 55: .LeftSuper, 54: .RightSuper,
    ]

    /// 1 to 12 for a function key
    var function: Int? { Self.functions.firstIndex(of: self).map { $0 + 1 } }
    private static let functions: [Key] = [.F1, .F2, .F3, .F4, .F5, .F6, .F7, .F8, .F9, .F10, .F11, .F12]

    static let numbers: [Key: Int] = [
        .Key1: 1, .Key2: 2, .Key3: 3, .Key4: 4, .Key5: 5, .Key6: 6,
        .NumPad1: 1, .NumPad2: 2, .NumPad3: 3, .NumPad4: 4, .NumPad5: 5, .NumPad6: 6,
    ]
}

/// A Mac key to the BBC's INKEY number (negated), as the Rust window did.
func key_to_inkey(_ k: Key, _ shift: Bool) -> UInt8? {
    if shift {
        switch k {
        case .Key0: return 33
        case .Key1: return 114
        case .Key2: return 115
        case .Key3: return 116
        case .Key4: return 21
        case .Key5: return 117
        case .Key6: return 118
        case .Key7: return 23
        case .Key8: return 119
        case .Key9: return 120
        case .Right: return 122
        // The BBC's own function keys: without SHIFT the Mac's work the strip
        case .F10: return 33
        case .F1: return 114
        case .F2: return 115
        case .F3: return 116
        case .F4: return 21
        case .F5: return 117
        case .F6: return 118
        case .F7: return 23
        default: break
        }
    }
    switch k {
    case .Space: return 99
    case .Enter, .NumPadEnter: return 74
    case .Tab: return 97
    case .Escape: return 113
    case .Backspace, .Delete: return 90
    case .LeftShift, .RightShift: return 1
    case .LeftCtrl, .RightCtrl: return 2
    case .Key1, .NumPad1: return 49
    case .Key2, .NumPad2: return 50
    case .Key3, .NumPad3: return 18
    case .Key4, .NumPad4: return 19
    case .Key5, .NumPad5: return 20
    case .Key6, .NumPad6: return 53
    case .Key7, .NumPad7: return 37
    case .Key8, .NumPad8: return 22
    case .Key9, .NumPad9: return 39
    case .Key0, .NumPad0: return 40
    case .A: return 66
    case .B: return 101
    case .C: return 83
    case .D: return 51
    case .E: return 35
    case .F: return 68
    case .G: return 84
    case .H: return 85
    case .I: return 38
    case .J: return 70
    case .K: return 71
    case .L: return 87
    case .M: return 102
    case .N: return 86
    case .O: return 55
    case .P: return 56
    case .Q: return 17
    case .R: return 52
    case .S: return 82
    case .T: return 36
    case .U: return 54
    case .V: return 100
    case .W: return 34
    case .X: return 67
    case .Y: return 69
    case .Z: return 98
    case .Semicolon: return 88
    case .Apostrophe: return 73
    case .Comma: return 103
    case .Period, .NumPadDot: return 104
    case .Slash: return 105
    case .End: return 106
    case .PageDown: return 122
    // Modern arrow aliases
    case .Up: return 82
    case .Down: return 66
    case .Left: return 87
    case .Right: return 88
    default: return nil
    }
}

/// A Mac key to the character typed at the game's input prompts.
func key_to_ascii(_ k: Key, _ shift: Bool) -> UInt8? {
    let letters: [Key: Character] = [
        .A: "a", .B: "b", .C: "c", .D: "d", .E: "e", .F: "f", .G: "g", .H: "h", .I: "i", .J: "j", .K: "k", .L: "l", .M: "m",
        .N: "n", .O: "o", .P: "p", .Q: "q", .R: "r", .S: "s", .T: "t", .U: "u", .V: "v", .W: "w", .X: "x", .Y: "y", .Z: "z",
    ]
    if let c = letters[k] { return (shift ? Character(c.uppercased()) : c).asciiValue }
    switch k {
    case .Enter, .NumPadEnter: return 13
    case .Space: return 32
    case .Backspace, .Delete: return 127
    case .Escape: return 27
    case .Key0, .NumPad0: return 48
    case .Key1, .NumPad1: return 49
    case .Key2, .NumPad2: return 50
    case .Key3, .NumPad3: return 51
    case .Key4, .NumPad4: return 52
    case .Key5, .NumPad5: return 53
    case .Key6, .NumPad6: return 54
    case .Key7, .NumPad7: return 55
    case .Key8, .NumPad8: return 56
    case .Key9, .NumPad9: return 57
    case .Period, .NumPadDot: return 46
    case .Comma: return 44
    case .Minus: return 45
    case .Slash: return 47
    default: return nil
    }
}
