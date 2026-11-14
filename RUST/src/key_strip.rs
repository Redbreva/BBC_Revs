//! Function-key strip rendered in the bottom 64px of the window,
//! using the BBC MOS 8x8 bitmap font (zero external font dependencies).

use crate::autodrive::AutoLevel;
use crate::symbols as S;
use crate::video::{GAME_H, STRIP_H, WIN_W};

const BG: u32 = 0x0014_1418;
const BORDER: u32 = 0x0032_323C;
const BTN_BG: u32 = 0x0024_242E;
const BTN_HOVER: u32 = 0x0034_3444;
const BTN_ACTIVE: u32 = 0x009E_1818;
const CAP_RED: u32 = 0x00D8_2828;
const TEXT_WHITE: u32 = 0x00EC_ECEC;
const TEXT_DIM: u32 = 0x0078_7884;

pub struct StripButton {
    pub key_cap: &'static str,
    pub label1: &'static str,
    pub label2: &'static str,
    pub inkeys: &'static [u8],
    pub action: Option<&'static str>,
    pub enabled: bool,
    pub active_on: bool,
}

pub fn buttons(
    mem: &[u8; 65536],
    show_map: bool,
    auto_level: Option<AutoLevel>,
    hires: bool,
    full_screen: bool,
    controller: bool,
) -> Vec<StripButton> {
    let cas_on = (mem[S::configAssist] & 0x80) != 0;
    let paused = (mem[S::configPause] & 0x80) != 0;
    let joystick = (mem[S::configJoystick] & 0x80) != 0;
    vec![
        StripButton {
            key_cap: "⇧0",
            label1: "Pit",
            label2: "Stop",
            inkeys: &[1, 33],
            action: None,
            enabled: true,
            active_on: false,
        },
        // Keyboard or joystick: greyed out with no controller
        StripButton {
            key_cap: if joystick { "⇧1" } else { "⇧2" },
            label1: "Use",
            label2: if joystick { "Keyboard" } else { "Joystick" },
            inkeys: if joystick { &[1, 114] } else { &[1, 115] },
            action: None,
            enabled: controller,
            active_on: joystick,
        },
        StripButton {
            key_cap: "C",
            label1: "CAS",
            label2: if cas_on { "Off" } else { "On" },
            inkeys: if cas_on { &[1, 116] } else { &[1, 118] },
            action: None,
            enabled: true,
            active_on: cas_on,
        },
        StripButton {
            key_cap: "⇧7",
            label1: "Retire",
            label2: "",
            inkeys: &[1, 23],
            action: None,
            enabled: true,
            active_on: false,
        },
        StripButton {
            key_cap: "P",
            label1: if paused { "Resume" } else { "Pause" },
            label2: "",
            inkeys: if paused { &[90] } else { &[1, 106] },
            action: None,
            enabled: true,
            active_on: paused,
        },
        StripButton {
            key_cap: "⇧→",
            label1: "Restart",
            label2: "Game",
            inkeys: &[1, 122],
            action: None,
            enabled: true,
            active_on: false,
        },
        StripButton {
            key_cap: "M",
            label1: if show_map { "Hide" } else { "Show" },
            label2: "Map",
            inkeys: &[],
            action: Some("map"),
            enabled: true,
            active_on: show_map,
        },
        StripButton {
            key_cap: "D",
            label1: "Self-Drive",
            label2: auto_level.map_or("Off", |l| l.label()),
            inkeys: &[],
            action: Some("autodrive"),
            enabled: true,
            active_on: auto_level.is_some(),
        },
        StripButton {
            key_cap: "⌘T",
            label1: "Change",
            label2: "Track",
            inkeys: &[],
            action: Some("tracks"),
            enabled: true,
            active_on: false,
        },
        StripButton {
            key_cap: "⌘F",
            label1: if full_screen { "Exit Full" } else { "Full" },
            label2: "Screen",
            inkeys: &[],
            action: Some("fullscreen"),
            enabled: true,
            active_on: full_screen,
        },
        StripButton {
            key_cap: "F12",
            label1: if hires { "BBC" } else { "Hi-Res" },
            label2: "View",
            inkeys: &[],
            action: Some("hires"),
            enabled: true,
            active_on: hires,
        },
    ]
}

fn fill_rect(buf: &mut [u32], x0: usize, y0: usize, w: usize, h: usize, color: u32) {
    let x1 = (x0 + w).min(WIN_W);
    let y1 = (y0 + h).min(GAME_H + STRIP_H);
    for y in y0..y1 {
        let row = &mut buf[y * WIN_W..y * WIN_W + WIN_W];
        for x in x0..x1 {
            row[x] = color;
        }
    }
}

/// The Mac's key symbols, drawn in the style of the BBC font (which has none)
fn symbol_glyph(ch: char) -> Option<[u8; 8]> {
    match ch {
        '⇧' => Some([0x18, 0x24, 0x42, 0xE7, 0x24, 0x24, 0x3C, 0x00]),
        '⌘' => Some([0x66, 0xA5, 0x7E, 0x24, 0x7E, 0xA5, 0x66, 0x00]),
        '→' => Some([0x00, 0x08, 0x04, 0xFE, 0x04, 0x08, 0x00, 0x00]),
        _ => None,
    }
}

fn draw_char(buf: &mut [u32], mos_font: &[u8], ch: char, x0: usize, y0: usize, color: u32) {
    let sym;
    let glyph: &[u8] = if let Some(g) = symbol_glyph(ch) {
        sym = g;
        &sym
    } else {
        let c = ch as u32;
        if !(32..128).contains(&c) || mos_font.len() < 96 * 8 {
            return;
        }
        &mos_font[((c - 32) as usize) * 8..((c - 32) as usize) * 8 + 8]
    };
    for (r, &bits) in glyph.iter().enumerate() {
        let y = y0 + r;
        if y >= GAME_H + STRIP_H {
            break;
        }
        for c in 0..8 {
            if (bits & (0x80 >> c)) != 0 {
                let x = x0 + c;
                if x < WIN_W {
                    buf[y * WIN_W + x] = color;
                }
            }
        }
    }
}

fn draw_text_centered(
    buf: &mut [u32],
    mos_font: &[u8],
    text: &str,
    cx: usize,
    y0: usize,
    color: u32,
) {
    let w = text.chars().count() * 8;
    let x0 = cx.saturating_sub(w / 2);
    for (i, ch) in text.chars().enumerate() {
        draw_char(buf, mos_font, ch, x0 + i * 8, y0, color);
    }
}

pub fn button_at(mx: f32, my: f32, count: usize) -> Option<usize> {
    if my < GAME_H as f32 || my >= (GAME_H + STRIP_H) as f32 || mx < 0.0 || mx >= WIN_W as f32 {
        return None;
    }
    let pad = 6usize;
    let slot_w = (WIN_W - pad * 2) / count.max(1);
    let idx = ((mx as usize).saturating_sub(pad)) / slot_w.max(1);
    if idx < count {
        Some(idx)
    } else {
        None
    }
}

/// The strip in the Revs+ loader (loading screen and track menu): no game is
/// running yet to take the keys, so every button but Full Screen is greyed
/// out. Returns the index of the Full Screen button.
pub fn render_loader_strip(
    buf: &mut [u32],
    mos_font: &[u8],
    mem: &[u8; 65536],
    hover: Option<usize>,
    full_screen: bool,
    controller: bool,
) -> usize {
    let mut btns = buttons(mem, false, None, false, full_screen, controller);
    for b in btns.iter_mut() {
        b.enabled = b.action == Some("fullscreen");
        b.active_on &= b.enabled;
    }
    draw_buttons(buf, mos_font, &btns, hover, None);
    btns.iter().position(|b| b.enabled).unwrap_or(0)
}

pub fn render_strip(
    buf: &mut [u32],
    mos_font: &[u8],
    mem: &[u8; 65536],
    hover: Option<usize>,
    active: Option<usize>,
    show_map: bool,
    auto_level: Option<AutoLevel>,
    hires: bool,
    full_screen: bool,
    controller: bool,
) {
    let btns = buttons(mem, show_map, auto_level, hires, full_screen, controller);
    draw_buttons(buf, mos_font, &btns, hover, active);
}

fn draw_buttons(
    buf: &mut [u32],
    mos_font: &[u8],
    btns: &[StripButton],
    hover: Option<usize>,
    active: Option<usize>,
) {
    fill_rect(buf, 0, GAME_H, WIN_W, STRIP_H, BG);
    fill_rect(buf, 0, GAME_H, WIN_W, 1, BORDER);
    let pad = 6usize;
    let slot_w = (WIN_W - pad * 2) / btns.len().max(1);

    for (i, b) in btns.iter().enumerate() {
        let bx = pad + i * slot_w + 3;
        let bw = slot_w.saturating_sub(6);
        let by = GAME_H + 6;
        let bh = STRIP_H - 12;

        let bg = if Some(i) == active || b.active_on {
            BTN_ACTIVE
        } else if Some(i) == hover && b.enabled {
            BTN_HOVER
        } else {
            BTN_BG
        };
        fill_rect(buf, bx, by, bw, bh, bg);
        fill_rect(buf, bx, by, bw, 14, if b.enabled { CAP_RED } else { BORDER });

        let fg = if b.enabled { TEXT_WHITE } else { TEXT_DIM };
        let cx = bx + bw / 2;
        draw_text_centered(buf, mos_font, b.key_cap, cx, by + 3, TEXT_WHITE);
        if b.label2.is_empty() {
            draw_text_centered(buf, mos_font, b.label1, cx, by + 26, fg);
        } else {
            draw_text_centered(buf, mos_font, b.label1, cx, by + 20, fg);
            draw_text_centered(buf, mos_font, b.label2, cx, by + 33, fg);
        }
    }
}

