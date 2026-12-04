// The function-key strip drawn in the bottom 64 pixels of the window, in the
// BBC MOS 8x8 font (RUST/src/key_strip.rs).

import Foundation

private let BG: UInt32 = 0x0014_1418
private let BORDER: UInt32 = 0x0032_323C
private let BTN_BG: UInt32 = 0x0024_242E
private let BTN_HOVER: UInt32 = 0x0034_3444
private let BTN_ACTIVE: UInt32 = 0x009E_1818
private let CAP_RED: UInt32 = 0x00D8_2828
private let TEXT_WHITE: UInt32 = 0x00EC_ECEC
private let TEXT_DIM: UInt32 = 0x0078_7884

public struct StripButton {
    public var key_cap: String
    public var label1: String
    public var label2: String
    public var inkeys: [UInt8]
    public var action: String?
    public var enabled: Bool
    public var active_on: Bool
}

public enum KeyStrip {
    public static func buttons(_ mem: Mem, _ show_map: Bool, _ auto_level: AutoLevel?, _ hires: Bool,
                               _ full_screen: Bool, _ controller: Bool) -> [StripButton] {
        let cas_on = mem[S.configAssist] & 0x80 != 0
        let paused = mem[S.configPause] & 0x80 != 0
        let joystick = mem[S.configJoystick] & 0x80 != 0
        return [
            StripButton(key_cap: "⇧0", label1: "Pit", label2: "Stop", inkeys: [1, 33], action: nil, enabled: true, active_on: false),
            // Keyboard or joystick: greyed out with no controller
            StripButton(key_cap: joystick ? "⇧1" : "⇧2", label1: "Use", label2: joystick ? "Keyboard" : "Joystick",
                        inkeys: joystick ? [1, 114] : [1, 115], action: nil, enabled: controller, active_on: joystick),
            StripButton(key_cap: "C", label1: "CAS", label2: cas_on ? "Off" : "On",
                        inkeys: cas_on ? [1, 116] : [1, 118], action: nil, enabled: true, active_on: cas_on),
            StripButton(key_cap: "⇧7", label1: "Retire", label2: "", inkeys: [1, 23], action: nil, enabled: true, active_on: false),
            StripButton(key_cap: "P", label1: paused ? "Resume" : "Pause", label2: "",
                        inkeys: paused ? [90] : [1, 106], action: nil, enabled: true, active_on: paused),
            StripButton(key_cap: "⇧→", label1: "Restart", label2: "Game", inkeys: [1, 122], action: nil, enabled: true, active_on: false),
            StripButton(key_cap: "M", label1: show_map ? "Hide" : "Show", label2: "Map", inkeys: [], action: "map",
                        enabled: true, active_on: show_map),
            StripButton(key_cap: "D", label1: "Self-Drive", label2: auto_level?.label ?? "Off", inkeys: [], action: "autodrive",
                        enabled: true, active_on: auto_level != nil),
            StripButton(key_cap: "⌘T", label1: "Change", label2: "Track", inkeys: [], action: "tracks", enabled: true, active_on: false),
            StripButton(key_cap: "⌘F", label1: full_screen ? "Exit Full" : "Full", label2: "Screen", inkeys: [], action: "fullscreen",
                        enabled: true, active_on: full_screen),
            StripButton(key_cap: "F12", label1: hires ? "BBC" : "Hi-Res", label2: "View", inkeys: [], action: "hires",
                        enabled: true, active_on: hires),
        ]
    }

    public static func button_at(_ mx: Float, _ my: Float, _ count: Int) -> Int? {
        if my < Float(GAME_H) || my >= Float(GAME_H + STRIP_H) || mx < 0 || mx >= Float(WIN_W) { return nil }
        let pad = 6
        let slot_w = (WIN_W - pad * 2) / Swift.max(count, 1)
        let idx = Swift.max(Int(mx) - pad, 0) / Swift.max(slot_w, 1)
        return idx < count ? idx : nil
    }

    /// The strip in the Revs+ loader: no game is running to take the keys, so
    /// every button but Full Screen is greyed out. Returns Full Screen's index.
    @discardableResult
    public static func render_loader_strip(_ buf: inout [UInt32], _ mos_font: [UInt8], _ mem: Mem, _ hover: Int?,
                                           _ full_screen: Bool, _ controller: Bool) -> Int {
        var btns = buttons(mem, false, nil, false, full_screen, controller)
        for i in btns.indices {
            btns[i].enabled = btns[i].action == "fullscreen"
            btns[i].active_on = btns[i].active_on && btns[i].enabled
        }
        draw_buttons(&buf, mos_font, btns, hover, nil)
        return btns.firstIndex(where: { $0.enabled }) ?? 0
    }

    public static func render_strip(_ buf: inout [UInt32], _ mos_font: [UInt8], _ mem: Mem, _ hover: Int?, _ active: Int?,
                                    _ show_map: Bool, _ auto_level: AutoLevel?, _ hires: Bool, _ full_screen: Bool,
                                    _ controller: Bool) {
        let btns = buttons(mem, show_map, auto_level, hires, full_screen, controller)
        draw_buttons(&buf, mos_font, btns, hover, active)
    }

    private static func fill_rect(_ buf: inout [UInt32], _ x0: Int, _ y0: Int, _ w: Int, _ h: Int, _ color: UInt32) {
        let x1 = Swift.min(x0 + w, WIN_W), y1 = Swift.min(y0 + h, GAME_H + STRIP_H)
        if y0 >= y1 || x0 >= x1 { return }
        for y in y0 ..< y1 { for x in x0 ..< x1 { buf[y * WIN_W + x] = color } }
    }

    /// The Mac's key symbols, drawn in the style of the BBC font (which has none)
    private static func symbol_glyph(_ ch: Unicode.Scalar) -> [UInt8]? {
        switch ch {
        case "⇧": return [0x18, 0x24, 0x42, 0xE7, 0x24, 0x24, 0x3C, 0x00]
        case "⌘": return [0x66, 0xA5, 0x7E, 0x24, 0x7E, 0xA5, 0x66, 0x00]
        case "→": return [0x00, 0x08, 0x04, 0xFE, 0x04, 0x08, 0x00, 0x00]
        default: return nil
        }
    }

    private static func draw_char(_ buf: inout [UInt32], _ mos_font: [UInt8], _ ch: Unicode.Scalar, _ x0: Int, _ y0: Int, _ color: UInt32) {
        let glyph: ArraySlice<UInt8>
        if let g = symbol_glyph(ch) {
            glyph = g[...]
        } else {
            let c = Int(ch.value)
            if !(32 ..< 128).contains(c) || mos_font.count < 96 * 8 { return }
            glyph = mos_font[(c - 32) * 8 ..< (c - 32) * 8 + 8]
        }
        for (r, bits) in glyph.enumerated() {
            let y = y0 + r
            if y >= GAME_H + STRIP_H { break }
            for c in 0 ..< 8 where bits & (0x80 >> UInt8(c)) != 0 {
                let x = x0 + c
                if x < WIN_W { buf[y * WIN_W + x] = color }
            }
        }
    }

    private static func draw_text_centered(_ buf: inout [UInt32], _ mos_font: [UInt8], _ text: String, _ cx: Int, _ y0: Int, _ color: UInt32) {
        let scalars = Array(text.unicodeScalars)
        let x0 = Swift.max(cx - scalars.count * 8 / 2, 0)
        for (i, ch) in scalars.enumerated() { draw_char(&buf, mos_font, ch, x0 + i * 8, y0, color) }
    }

    private static func draw_buttons(_ buf: inout [UInt32], _ mos_font: [UInt8], _ btns: [StripButton], _ hover: Int?, _ active: Int?) {
        fill_rect(&buf, 0, GAME_H, WIN_W, STRIP_H, BG)
        fill_rect(&buf, 0, GAME_H, WIN_W, 1, BORDER)
        let pad = 6
        let slot_w = (WIN_W - pad * 2) / Swift.max(btns.count, 1)
        for (i, b) in btns.enumerated() {
            let bx = pad + i * slot_w + 3
            let bw = Swift.max(slot_w - 6, 0)
            let by = GAME_H + 6
            let bh = STRIP_H - 12
            let bg = (i == active || b.active_on) ? BTN_ACTIVE : (i == hover && b.enabled) ? BTN_HOVER : BTN_BG
            fill_rect(&buf, bx, by, bw, bh, bg)
            fill_rect(&buf, bx, by, bw, 14, b.enabled ? CAP_RED : BORDER)
            let fg = b.enabled ? TEXT_WHITE : TEXT_DIM
            let cx = bx + bw / 2
            draw_text_centered(&buf, mos_font, b.key_cap, cx, by + 3, TEXT_WHITE)
            if b.label2.isEmpty {
                draw_text_centered(&buf, mos_font, b.label1, cx, by + 26, fg)
            } else {
                draw_text_centered(&buf, mos_font, b.label1, cx, by + 20, fg)
                draw_text_centered(&buf, mos_font, b.label2, cx, by + 33, fg)
            }
        }
    }
}
