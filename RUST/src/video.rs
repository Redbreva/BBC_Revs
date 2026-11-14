//! Turns BBC screen memory into a 32-bit `0x00RRGGBB` framebuffer,
//! matching `PYTHON/revs/oracle/video.py` (Video ULA, 6845 CRTC, SAA5050 Mode 7).

use crate::machine::{FrameSnapshot, CYCLES_PER_LINE};
use crate::picture::BITMAP_BANDS;
use crate::state::GameState;

pub const BBC_W: usize = 320;
pub const BBC_H: usize = 256;
pub const PICTURE_LINES: usize = 208;

pub const TT_CELL_W: usize = 12;
pub const TT_CELL_H: usize = 20;
pub const TT_W: usize = 40 * TT_CELL_W; // 480
pub const TT_H: usize = 25 * TT_CELL_H; // 500

pub const WIN_W: usize = 960;
pub const GAME_H: usize = 585; // round(720 * 208 / 256)
pub const STRIP_H: usize = 64;
pub const WIN_H: usize = GAME_H + STRIP_H;

const RGB: [u32; 8] = [
    0x0000_0000, // black
    0x00FF_0000, // red
    0x0000_FF00, // green
    0x00FF_FF00, // yellow
    0x0000_00FF, // blue
    0x00FF_00FF, // magenta
    0x0000_FFFF, // cyan
    0x00FF_FFFF, // white
];

#[inline]
fn slot_for_pixel(byte: u8, _ppb: usize, k: usize) -> usize {
    let s = (((byte as usize) << k) | ((1usize << k) - 1)) & 0xFF;
    ((s >> 4) & 8) | ((s >> 3) & 4) | ((s >> 2) & 2) | ((s >> 1) & 1)
}

pub fn render_bitmap(
    g: &GameState,
    snap: &FrameSnapshot,
    picture_separate: bool,
    out_320x256: &mut [u32; BBC_W * BBC_H],
) {
    out_320x256.fill(0);
    let mut ctrl = snap.start_ula_ctrl;
    let mut palette = snap.start_palette;
    let crtc = snap.crtc;
    let rows = crtc[6] as usize;
    let bytes_per_row = crtc[1] as usize;
    let addr0 = (((crtc[12] as usize) << 8) | (crtc[13] as usize)) * 8;
    let sync_lines = {
        let n = (crtc[3] >> 4) as usize;
        if n == 0 { 16 } else { n }
    };
    let picture_top =
        ((crtc[4] as isize + 1 - crtc[7] as isize) * 8) + crtc[5] as isize;
    let top_line = picture_top - sync_lines as isize;
    let y_offset = picture_top - 40;

    let mut mem_view;
    let mem: &[u8; 65536] = if picture_separate {
        mem_view = g.m;
        for &(lo, hi) in &BITMAP_BANDS {
            mem_view[lo..hi].copy_from_slice(&g.scr[lo..hi]);
        }
        &mem_view
    } else {
        &g.scr
    };

    let mut li = 0usize;
    let nlog = snap.video_log.len();
    let mut ppb = if (ctrl & 0x10) != 0 {
        8usize
    } else {
        2usize << ((ctrl >> 2) & 3)
    };

    for line in 0..(rows * 8) {
        let cyc = (snap.start_cycle as isize + (top_line + line as isize) * CYCLES_PER_LINE as isize)
            .max(0) as u64;
        while li < nlog && snap.video_log[li].0 <= cyc {
            let (_, reg, v) = snap.video_log[li];
            if reg == 0 {
                ctrl = v;
                ppb = if (ctrl & 0x10) != 0 {
                    8
                } else {
                    2 << ((ctrl >> 2) & 3)
                };
            } else {
                palette[(v >> 4) as usize] = (v & 15) ^ 7;
            }
            li += 1;
        }

        let y = line as isize + y_offset;
        if !(0..BBC_H as isize).contains(&y) {
            continue;
        }
        let y = y as usize;
        let a = addr0 + (line >> 3) * bytes_per_row * 8 + (line & 7);
        let rep = 8 / ppb;
        let row_out = &mut out_320x256[y * BBC_W..(y + 1) * BBC_W];
        let cols = bytes_per_row.min(BBC_W / 8);
        for col in 0..cols {
            let raw_addr = a + col * 8;
            let addr = if raw_addr < 0x8000 {
                raw_addr
            } else {
                raw_addr.wrapping_sub(0x2800) & 0xFFFF
            };
            let b = mem[addr];
            let mut x = col * 8;
            for k in 0..ppb {
                let s = slot_for_pixel(b, ppb, k);
                let rgb = RGB[(palette[s] & 7) as usize];
                for _ in 0..rep {
                    row_out[x] = rgb;
                    x += 1;
                }
            }
        }
    }
}

fn draw_tt_glyph(
    font: &[u8],
    code: u8,
    fg: u32,
    bg: u32,
    part: u8, // 0 = normal, 1 = top half, 2 = bottom half
    out: &mut [u32],
    stride: usize,
    x0: usize,
    y0: usize,
) {
    for py in 0..TT_CELL_H {
        for px in 0..TT_CELL_W {
            out[(y0 + py) * stride + (x0 + px)] = bg;
        }
    }
    if !(32..128).contains(&code) || font.len() < 96 * 10 {
        return;
    }
    let rows = &font[((code - 32) as usize) * 10..((code - 32) as usize) * 10 + 10];
    let on = |c: isize, r: isize| -> bool {
        (0..10).contains(&r) && (0..6).contains(&c) && (rows[r as usize] & (32 >> c)) != 0
    };

    let big_h = if part == 0 { TT_CELL_H } else { TT_CELL_H * 2 };
    let sy = big_h / 20;
    let y_off = if part == 2 { TT_CELL_H } else { 0 };

    for r in 0..10isize {
        for c in 0..6isize {
            for dy in 0..2isize {
                for dx in 0..2isize {
                    let sx = if dx != 0 { 1 } else { -1 };
                    let sr = if dy != 0 { 1 } else { -1 };
                    let lit = on(c, r) || (on(c + sx, r) && on(c, r + sr) && !on(c + sx, r + sr));
                    if lit {
                        let px = (c * 2 + dx) as usize;
                        let big_y0 = ((r * 2 + dy) as usize) * sy;
                        for yy in big_y0..(big_y0 + sy) {
                            if yy >= y_off && yy < y_off + TT_CELL_H {
                                out[(y0 + yy - y_off) * stride + (x0 + px)] = fg;
                            }
                        }
                    }
                }
            }
        }
    }
}

fn draw_tt_mosaic(
    code: u8,
    fg: u32,
    bg: u32,
    separated: bool,
    out: &mut [u32],
    stride: usize,
    x0: usize,
    y0: usize,
) {
    for py in 0..TT_CELL_H {
        for px in 0..TT_CELL_W {
            out[(y0 + py) * stride + (x0 + px)] = bg;
        }
    }
    let bits = (code & 0x1F) | ((code & 0x40) >> 1);
    let ys = [0usize, 6, 14, 20];
    for i in 0..6usize {
        if (bits & (1 << i)) != 0 {
            let rx0 = (i & 1) * 6;
            let ry0 = ys[i >> 1];
            let ry1 = ys[(i >> 1) + 1];
            let (px0, px1, py0, py1) = if separated {
                (rx0 + 2, rx0 + 6, ry0, ry1.saturating_sub(2))
            } else {
                (rx0, rx0 + 6, ry0, ry1)
            };
            for py in py0..py1 {
                for px in px0..px1 {
                    out[(y0 + py) * stride + (x0 + px)] = fg;
                }
            }
        }
    }
}

pub fn render_teletext(scr: &[u8; 65536], font: &[u8], out_480x500: &mut [u32; TT_W * TT_H]) {
    let mut double_rows = [false; 25];
    for y in 0..25usize {
        let mut fg = RGB[7];
        let mut bg = RGB[0];
        let mut graphics = false;
        let mut separated = false;
        let mut double = false;
        let mut hold = false;
        let mut held = 32u8;
        let mut row_has_double = false;
        let bottom = double_rows[y];

        for x in 0..40usize {
            let c = scr[0x7C00 + y * 40 + x] & 0x7F;
            let x0 = x * TT_CELL_W;
            let y0 = y * TT_CELL_H;

            if c < 32 {
                if c == 12 {
                    double = false;
                } else if c == 29 {
                    bg = fg;
                } else if c == 28 {
                    bg = RGB[0];
                } else if c == 30 {
                    hold = true;
                } else if c == 25 {
                    separated = false;
                } else if c == 26 {
                    separated = true;
                }
                let shown = if hold && graphics { held } else { 32 };
                if shown != 32 {
                    draw_tt_mosaic(shown, fg, bg, separated, out_480x500, TT_W, x0, y0);
                } else {
                    draw_tt_glyph(font, 32, fg, bg, 0, out_480x500, TT_W, x0, y0);
                }
                if (1..=7).contains(&c) {
                    fg = RGB[c as usize];
                    graphics = false;
                    held = 32;
                } else if (17..=23).contains(&c) {
                    fg = RGB[(c - 16) as usize];
                    graphics = true;
                } else if c == 13 {
                    double = true;
                    row_has_double = true;
                } else if c == 31 {
                    hold = false;
                }
            } else if graphics && (c & 0x20) != 0 {
                held = c;
                draw_tt_mosaic(c, fg, bg, separated, out_480x500, TT_W, x0, y0);
            } else {
                let (ch, part) = if double {
                    (c, if bottom { 2 } else { 1 })
                } else if bottom {
                    (32, 0)
                } else {
                    (c, 0)
                };
                draw_tt_glyph(font, ch, fg, bg, part, out_480x500, TT_W, x0, y0);
            }
        }
        if row_has_double && !bottom && y + 1 < 25 {
            double_rows[y + 1] = true;
        }
    }
}

/// Render a Mode 7 teletext screen into the top `WIN_W x GAME_H` area of `win_buf`.
pub fn render_teletext_to_window(
    scr: &[u8; 65536],
    teletext_font: &[u8],
    tt_scratch: &mut [u32; TT_W * TT_H],
    win_buf: &mut [u32],
) {
    render_teletext(scr, teletext_font, tt_scratch);
    // Scale 480x500 centered in WIN_W x GAME_H keeping 4:3-ish aspect (780x585)
    win_buf[..WIN_W * GAME_H].fill(0);
    let dst_w = (GAME_H * 4) / 3; // 780
    let x_off = (WIN_W - dst_w) / 2;
    for dy in 0..GAME_H {
        let sy = (dy * TT_H) / GAME_H;
        let src_row = &tt_scratch[sy * TT_W..(sy + 1) * TT_W];
        let dst_row = &mut win_buf[dy * WIN_W..dy * WIN_W + WIN_W];
        for dx in 0..dst_w {
            let sx = (dx * TT_W) / dst_w;
            dst_row[x_off + dx] = src_row[sx];
        }
    }
}

/// Render a frame (Mode 7 teletext or custom Mode 4/5 bitmap) into the top `WIN_W x GAME_H` area of `win_buf`.
pub fn render_to_window(
    g: &GameState,
    snap: &FrameSnapshot,
    teletext_font: &[u8],
    bmp_scratch: &mut [u32; BBC_W * BBC_H],
    tt_scratch: &mut [u32; TT_W * TT_H],
    win_buf: &mut [u32],
) {
    if (snap.end_ula_ctrl & 0x02) != 0 {
        render_teletext_to_window(&g.scr, teletext_font, tt_scratch, win_buf);
    } else {
        render_bitmap(g, snap, true, bmp_scratch);
        let crtc = snap.crtc;
        let top = ((crtc[4] as isize + 1 - crtc[7] as isize) * 8 + crtc[5] as isize - 40)
            .clamp(0, BBC_H as isize - 1) as usize;
        let lines = (crtc[6] as usize * 8).clamp(1, BBC_H - top);
        for dy in 0..GAME_H {
            let sy = top + (dy * lines) / GAME_H;
            let src_row = &bmp_scratch[sy * BBC_W..(sy + 1) * BBC_W];
            let dst_row = &mut win_buf[dy * WIN_W..(dy + 1) * WIN_W];
            for dx in 0..WIN_W {
                let sx = (dx * BBC_W) / WIN_W;
                dst_row[dx] = src_row[sx];
            }
        }
    }
}
