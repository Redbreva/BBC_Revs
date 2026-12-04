// BBC screen memory to a 32-bit 0x00RRGGBB picture (RUST/src/video.rs,
// from PYTHON/revs/oracle/video.py): the video ULA, the 6845 CRTC and the
// SAA5050 mode 7 character generator.

public let BBC_W = 320
public let BBC_H = 256
public let PICTURE_LINES = 208

public let TT_CELL_W = 12
public let TT_CELL_H = 20
public let TT_W = 40 * TT_CELL_W // 480
public let TT_H = 25 * TT_CELL_H // 500

public let WIN_W = 960
public let GAME_H = 585 // round(720 * 208 / 256)
public let STRIP_H = 64
public let WIN_H = GAME_H + STRIP_H

private let RGB: [UInt32] = [
    0x0000_0000, 0x00FF_0000, 0x0000_FF00, 0x00FF_FF00,
    0x0000_00FF, 0x00FF_00FF, 0x0000_FFFF, 0x00FF_FFFF,
]

@inline(__always) private func slot_for_pixel(_ byte: UInt8, _ k: Int) -> Int {
    let s = ((Int(byte) << k) | ((1 << k) - 1)) & 0xFF
    return ((s >> 4) & 8) | ((s >> 3) & 4) | ((s >> 2) & 2) | ((s >> 1) & 1)
}

func render_bitmap(_ g: GameState, _ snap: FrameSnapshot, _ picture_separate: Bool, _ out: inout [UInt32]) {
    for i in out.indices { out[i] = 0 }
    var ctrl = snap.start_ula_ctrl
    var palette = snap.start_palette
    let crtc = snap.crtc
    let rows = Int(crtc[6])
    let bytes_per_row = Int(crtc[1])
    let addr0 = ((Int(crtc[12]) << 8) | Int(crtc[13])) * 8
    let n = Int(crtc[3] >> 4)
    let sync_lines = n == 0 ? 16 : n
    let picture_top = (Int(crtc[4]) + 1 - Int(crtc[7])) * 8 + Int(crtc[5])
    let top_line = picture_top - sync_lines
    let y_offset = picture_top - 40

    // The bitmap bands from the picture buffer, the rest from memory.
    let mem: (Int) -> UInt8
    if picture_separate {
        mem = { a in in_bitmap(a) ? g.scr[a] : g.m[a] }
    } else {
        mem = { a in g.scr[a] }
    }

    var li = 0
    let nlog = snap.video_log.count
    var ppb = ctrl & 0x10 != 0 ? 8 : 2 << Int((ctrl >> 2) & 3)

    for line in 0 ..< rows * 8 {
        let cyc = UInt64(Swift.max(0, Int(snap.start_cycle) + (top_line + line) * Int(CYCLES_PER_LINE)))
        while li < nlog && snap.video_log[li].0 <= cyc {
            let (_, reg, v) = snap.video_log[li]
            if reg == 0 {
                ctrl = v
                ppb = ctrl & 0x10 != 0 ? 8 : 2 << Int((ctrl >> 2) & 3)
            } else {
                palette[Int(v >> 4)] = (v & 15) ^ 7
            }
            li += 1
        }
        let y = line + y_offset
        if y < 0 || y >= BBC_H { continue }
        let a = addr0 + (line >> 3) * bytes_per_row * 8 + (line & 7)
        let rep = 8 / ppb
        let rowBase = y * BBC_W
        let cols = Swift.min(bytes_per_row, BBC_W / 8)
        for col in 0 ..< cols {
            let raw_addr = a + col * 8
            let addr = raw_addr < 0x8000 ? raw_addr : (raw_addr &- 0x2800) & 0xFFFF
            let b = mem(addr)
            var x = col * 8
            for k in 0 ..< ppb {
                let rgb = RGB[Int(palette[slot_for_pixel(b, k)] & 7)]
                for _ in 0 ..< rep {
                    out[rowBase + x] = rgb
                    x += 1
                }
            }
        }
    }
}

private func draw_tt_glyph(_ font: [UInt8], _ code: UInt8, _ fg: UInt32, _ bg: UInt32, _ part: Int,
                           _ out: inout [UInt32], _ stride: Int, _ x0: Int, _ y0: Int) {
    for py in 0 ..< TT_CELL_H {
        for px in 0 ..< TT_CELL_W { out[(y0 + py) * stride + (x0 + px)] = bg }
    }
    if !(32 ..< 128).contains(code) || font.count < 96 * 10 { return }
    let base = Int(code - 32) * 10
    func on(_ c: Int, _ r: Int) -> Bool {
        (0 ..< 10).contains(r) && (0 ..< 6).contains(c) && font[base + r] & UInt8(32 >> c) != 0
    }
    let big_h = part == 0 ? TT_CELL_H : TT_CELL_H * 2
    let sy = big_h / 20
    let y_off = part == 2 ? TT_CELL_H : 0
    for r in 0 ..< 10 {
        for c in 0 ..< 6 {
            for dy in 0 ..< 2 {
                for dx in 0 ..< 2 {
                    let sx = dx != 0 ? 1 : -1
                    let sr = dy != 0 ? 1 : -1
                    let lit = on(c, r) || (on(c + sx, r) && on(c, r + sr) && !on(c + sx, r + sr))
                    if lit {
                        let px = c * 2 + dx
                        let big_y0 = (r * 2 + dy) * sy
                        for yy in big_y0 ..< big_y0 + sy where yy >= y_off && yy < y_off + TT_CELL_H {
                            out[(y0 + yy - y_off) * stride + (x0 + px)] = fg
                        }
                    }
                }
            }
        }
    }
}

private func draw_tt_mosaic(_ code: UInt8, _ fg: UInt32, _ bg: UInt32, _ separated: Bool,
                            _ out: inout [UInt32], _ stride: Int, _ x0: Int, _ y0: Int) {
    for py in 0 ..< TT_CELL_H {
        for px in 0 ..< TT_CELL_W { out[(y0 + py) * stride + (x0 + px)] = bg }
    }
    let bits = (code & 0x1F) | ((code & 0x40) >> 1)
    let ys = [0, 6, 14, 20]
    for i in 0 ..< 6 where bits & UInt8(1 << i) != 0 {
        let rx0 = (i & 1) * 6
        let ry0 = ys[i >> 1]
        let ry1 = ys[(i >> 1) + 1]
        let (px0, px1, py0, py1) = separated ? (rx0 + 2, rx0 + 6, ry0, Swift.max(0, ry1 - 2)) : (rx0, rx0 + 6, ry0, ry1)
        if py0 < py1 && px0 < px1 {
            for py in py0 ..< py1 {
                for px in px0 ..< px1 { out[(y0 + py) * stride + (x0 + px)] = fg }
            }
        }
    }
}

func render_teletext(_ scr: Mem, _ font: [UInt8], _ out: inout [UInt32]) {
    var double_rows = [Bool](repeating: false, count: 25)
    for y in 0 ..< 25 {
        var fg = RGB[7]
        var bg = RGB[0]
        var graphics = false
        var separated = false
        var double = false
        var hold = false
        var held: UInt8 = 32
        var row_has_double = false
        let bottom = double_rows[y]
        for x in 0 ..< 40 {
            let c = scr[0x7C00 + y * 40 + x] & 0x7F
            let x0 = x * TT_CELL_W
            let y0 = y * TT_CELL_H
            if c < 32 {
                if c == 12 { double = false }
                else if c == 29 { bg = fg }
                else if c == 28 { bg = RGB[0] }
                else if c == 30 { hold = true }
                else if c == 25 { separated = false }
                else if c == 26 { separated = true }
                let shown: UInt8 = hold && graphics ? held : 32
                if shown != 32 {
                    draw_tt_mosaic(shown, fg, bg, separated, &out, TT_W, x0, y0)
                } else {
                    draw_tt_glyph(font, 32, fg, bg, 0, &out, TT_W, x0, y0)
                }
                if (1 ... 7).contains(c) {
                    fg = RGB[Int(c)]
                    graphics = false
                    held = 32
                } else if (17 ... 23).contains(c) {
                    fg = RGB[Int(c - 16)]
                    graphics = true
                } else if c == 13 {
                    double = true
                    row_has_double = true
                } else if c == 31 {
                    hold = false
                }
            } else if graphics && c & 0x20 != 0 {
                held = c
                draw_tt_mosaic(c, fg, bg, separated, &out, TT_W, x0, y0)
            } else {
                let (ch, part): (UInt8, Int) = double ? (c, bottom ? 2 : 1) : bottom ? (32, 0) : (c, 0)
                draw_tt_glyph(font, ch, fg, bg, part, &out, TT_W, x0, y0)
            }
        }
        if row_has_double && !bottom && y + 1 < 25 { double_rows[y + 1] = true }
    }
}

/// A mode 7 screen into the top WIN_W x GAME_H of `win`, centred at 4:3.
public func render_teletext_to_window(_ scr: Mem, _ font: [UInt8], _ tt: inout [UInt32], _ win: inout [UInt32]) {
    render_teletext(scr, font, &tt)
    for i in 0 ..< WIN_W * GAME_H { win[i] = 0 }
    let dst_w = (GAME_H * 4) / 3 // 780
    let x_off = (WIN_W - dst_w) / 2
    for dy in 0 ..< GAME_H {
        let sy = (dy * TT_H) / GAME_H
        for dx in 0 ..< dst_w {
            win[dy * WIN_W + x_off + dx] = tt[sy * TT_W + (dx * TT_W) / dst_w]
        }
    }
}

/// A frame (mode 7, or the custom mode 4/5 screen) into the top WIN_W x GAME_H of `win`.
public func render_to_window(_ g: GameState, _ snap: FrameSnapshot, _ teletext_font: [UInt8],
                             _ bmp: inout [UInt32], _ tt: inout [UInt32], _ win: inout [UInt32]) {
    if snap.end_ula_ctrl & 0x02 != 0 {
        render_teletext_to_window(g.scr, teletext_font, &tt, &win)
    } else {
        render_bitmap(g, snap, true, &bmp)
        let crtc = snap.crtc
        let top = ((Int(crtc[4]) + 1 - Int(crtc[7])) * 8 + Int(crtc[5]) - 40).clamp(0, BBC_H - 1)
        let lines = (Int(crtc[6]) * 8).clamp(1, BBC_H - top)
        for dy in 0 ..< GAME_H {
            let sy = top + (dy * lines) / GAME_H
            for dx in 0 ..< WIN_W {
                win[dy * WIN_W + dx] = bmp[sy * BBC_W + (dx * BBC_W) / WIN_W]
            }
        }
    }
}
