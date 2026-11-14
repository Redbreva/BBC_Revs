pub mod audio;
pub mod autodrive;
pub mod code_vars;
pub mod game;
pub mod gamedata;
pub mod hires;
pub mod key_strip;
pub mod loader;
pub mod machine;
pub mod picture;
pub mod scene;
pub mod state;
pub mod symbols;
pub mod track_map;
pub mod track_symbols;
pub mod video;

use std::time::{Duration, Instant};

use minifb::{Key, KeyRepeat, MouseButton, MouseMode, Window, WindowOptions};

use crate::audio::BbcAudio;
use crate::gamedata::{track_from_name, GameData};
use crate::machine::{run_revs, FrameCallback};
use crate::track_symbols::Track;
use crate::video::{
    render_teletext_to_window, render_to_window, BBC_H, BBC_W, TT_H, TT_W, WIN_H, WIN_W,
};

fn key_to_inkey(k: Key, shift: bool) -> Option<u8> {
    if shift {
        match k {
            Key::Key0 => return Some(33),
            Key::Key1 => return Some(114),
            Key::Key2 => return Some(115),
            Key::Key3 => return Some(116),
            Key::Key4 => return Some(21),
            Key::Key5 => return Some(117),
            Key::Key6 => return Some(118),
            Key::Key7 => return Some(23),
            Key::Key8 => return Some(119),
            Key::Key9 => return Some(120),
            Key::Right => return Some(122),
            _ => {}
        }
    }
    match k {
        Key::Space => Some(99),
        Key::Enter | Key::NumPadEnter => Some(74),
        Key::Tab => Some(97),
        Key::Escape => Some(113),
        Key::Backspace | Key::Delete => Some(90),
        Key::LeftShift | Key::RightShift => Some(1),
        Key::LeftCtrl | Key::RightCtrl => Some(2),
        Key::Key1 | Key::NumPad1 => Some(49),
        Key::Key2 | Key::NumPad2 => Some(50),
        Key::Key3 | Key::NumPad3 => Some(18),
        Key::Key4 | Key::NumPad4 => Some(19),
        Key::Key5 | Key::NumPad5 => Some(20),
        Key::Key6 | Key::NumPad6 => Some(53),
        Key::Key7 | Key::NumPad7 => Some(37),
        Key::Key8 | Key::NumPad8 => Some(22),
        Key::Key9 | Key::NumPad9 => Some(39),
        Key::Key0 | Key::NumPad0 => Some(40),
        Key::A => Some(66),
        Key::B => Some(101),
        Key::C => Some(83),
        Key::D => Some(51),
        Key::E => Some(35),
        Key::F => Some(68),
        Key::G => Some(84),
        Key::H => Some(85),
        Key::I => Some(38),
        Key::J => Some(70),
        Key::K => Some(71),
        Key::L => Some(87),
        Key::M => Some(102),
        Key::N => Some(86),
        Key::O => Some(55),
        Key::P => Some(56),
        Key::Q => Some(17),
        Key::R => Some(52),
        Key::S => Some(82),
        Key::T => Some(36),
        Key::U => Some(54),
        Key::V => Some(100),
        Key::W => Some(34),
        Key::X => Some(67),
        Key::Y => Some(69),
        Key::Z => Some(98),
        Key::Semicolon => Some(88),
        Key::Apostrophe => Some(73),
        Key::Comma => Some(103),
        Key::Period | Key::NumPadDot => Some(104),
        Key::Slash => Some(105),
        Key::F10 => Some(33),
        Key::F1 => Some(114),
        Key::F2 => Some(115),
        Key::F3 => Some(116),
        Key::F4 => Some(21),
        Key::F5 => Some(117),
        Key::F6 => Some(118),
        Key::F7 => Some(23),
        Key::End => Some(106),
        Key::PageDown => Some(122),
        // Modern arrow aliases
        Key::Up => Some(82),
        Key::Down => Some(66),
        Key::Left => Some(87),
        Key::Right => Some(88),
        _ => None,
    }
}

fn key_to_ascii(k: Key, shift: bool) -> Option<u8> {
    match k {
        Key::Enter | Key::NumPadEnter => Some(b'\r'),
        Key::Space => Some(b' '),
        Key::Backspace | Key::Delete => Some(127),
        Key::Escape => Some(27),
        Key::Key0 | Key::NumPad0 => Some(b'0'),
        Key::Key1 | Key::NumPad1 => Some(b'1'),
        Key::Key2 | Key::NumPad2 => Some(b'2'),
        Key::Key3 | Key::NumPad3 => Some(b'3'),
        Key::Key4 | Key::NumPad4 => Some(b'4'),
        Key::Key5 | Key::NumPad5 => Some(b'5'),
        Key::Key6 | Key::NumPad6 => Some(b'6'),
        Key::Key7 | Key::NumPad7 => Some(b'7'),
        Key::Key8 | Key::NumPad8 => Some(b'8'),
        Key::Key9 | Key::NumPad9 => Some(b'9'),
        Key::A => Some(if shift { b'A' } else { b'a' }),
        Key::B => Some(if shift { b'B' } else { b'b' }),
        Key::C => Some(if shift { b'C' } else { b'c' }),
        Key::D => Some(if shift { b'D' } else { b'd' }),
        Key::E => Some(if shift { b'E' } else { b'e' }),
        Key::F => Some(if shift { b'F' } else { b'f' }),
        Key::G => Some(if shift { b'G' } else { b'g' }),
        Key::H => Some(if shift { b'H' } else { b'h' }),
        Key::I => Some(if shift { b'I' } else { b'i' }),
        Key::J => Some(if shift { b'J' } else { b'j' }),
        Key::K => Some(if shift { b'K' } else { b'k' }),
        Key::L => Some(if shift { b'L' } else { b'l' }),
        Key::M => Some(if shift { b'M' } else { b'm' }),
        Key::N => Some(if shift { b'N' } else { b'n' }),
        Key::O => Some(if shift { b'O' } else { b'o' }),
        Key::P => Some(if shift { b'P' } else { b'p' }),
        Key::Q => Some(if shift { b'Q' } else { b'q' }),
        Key::R => Some(if shift { b'R' } else { b'r' }),
        Key::S => Some(if shift { b'S' } else { b's' }),
        Key::T => Some(if shift { b'T' } else { b't' }),
        Key::U => Some(if shift { b'U' } else { b'u' }),
        Key::V => Some(if shift { b'V' } else { b'v' }),
        Key::W => Some(if shift { b'W' } else { b'w' }),
        Key::X => Some(if shift { b'X' } else { b'x' }),
        Key::Y => Some(if shift { b'Y' } else { b'y' }),
        Key::Z => Some(if shift { b'Z' } else { b'z' }),
        Key::Period | Key::NumPadDot => Some(b'.'),
        Key::Comma => Some(b','),
        Key::Minus => Some(b'-'),
        Key::Slash => Some(b'/'),
        _ => None,
    }
}

fn run_loader(
    window: &mut Window,
    data: &GameData,
    tt_scratch: &mut [u32; TT_W * TT_H],
    win_buf: &mut [u32],
    max_frames: Option<u64>,
) -> Option<(Track, u64)> {
    let mut scr = [0u8; 65536];
    let frame_period = Duration::from_millis(20);
    let mut frames_elapsed = 0u64;

    // 1. PLUSCRN title screen (up to 150 frames, or skip on key press)
    loader::loading_screen(&mut scr, &data.pluscrn);
    render_teletext_to_window(&scr, &data.teletext_font, tt_scratch, win_buf);
    key_strip::render_strip(win_buf, &data.mos_font, &scr, None, None, false, None, false);
    for _ in 0..loader::LOADING_FRAMES {
        if window.update_with_buffer(win_buf, WIN_W, WIN_H).is_err() || !window.is_open() {
            return None;
        }
        frames_elapsed += 1;
        if let Some(limit) = max_frames {
            if frames_elapsed >= limit {
                return Some((Track::Silverstone, frames_elapsed));
            }
        }
        if !window.get_keys_pressed(KeyRepeat::No).is_empty() {
            break;
        }
        std::thread::sleep(frame_period);
    }

    // 2. Mode 7 Track Selection menu
    let mut chosen: Option<usize> = None;
    let mut w = loader::menu(&mut scr);
    render_teletext_to_window(w.scr_ref(), &data.teletext_font, tt_scratch, win_buf);
    key_strip::render_strip(win_buf, &data.mos_font, w.scr_ref(), None, None, false, None, false);

    loop {
        if window.update_with_buffer(win_buf, WIN_W, WIN_H).is_err() || !window.is_open() {
            return None;
        }
        frames_elapsed += 1;
        if let Some(limit) = max_frames {
            if frames_elapsed >= limit {
                let t = chosen.map(|n| loader::TRACKS[n - 1]).unwrap_or(Track::Silverstone);
                return Some((t, frames_elapsed));
            }
        }
        for k in window.get_keys_pressed(KeyRepeat::No) {
            let num = match k {
                Key::Key1 | Key::NumPad1 => Some(1),
                Key::Key2 | Key::NumPad2 => Some(2),
                Key::Key3 | Key::NumPad3 => Some(3),
                Key::Key4 | Key::NumPad4 => Some(4),
                Key::Key5 | Key::NumPad5 => Some(5),
                Key::Key6 | Key::NumPad6 => Some(6),
                _ => None,
            };
            if let Some(n) = num {
                chosen = Some(n);
                w = loader::menu(w.into_scr());
                loader::choose(&mut w, n);
                render_teletext_to_window(w.scr_ref(), &data.teletext_font, tt_scratch, win_buf);
                key_strip::render_strip(win_buf, &data.mos_font, w.scr_ref(), None, None, false, None, false);
            } else if matches!(k, Key::Space | Key::Enter | Key::NumPadEnter) {
                if let Some(n) = chosen {
                    while window.is_open()
                        && (window.is_key_down(Key::Space)
                            || window.is_key_down(Key::Enter)
                            || window.is_key_down(Key::NumPadEnter))
                    {
                        let _ = window.update_with_buffer(win_buf, WIN_W, WIN_H);
                        std::thread::sleep(frame_period);
                    }
                    return Some((loader::TRACKS[n - 1], frames_elapsed));
                }
            }
        }
        std::thread::sleep(frame_period);
    }
}

fn main() {
    let mut track_arg: Option<Track> = None;
    let mut max_frames: Option<u64> = std::env::var("REVS_FRAMES")
        .ok()
        .and_then(|s| s.parse().ok());
    let mut sound_enabled = true;

    let mut args = std::env::args().skip(1);
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--track" => {
                if let Some(name) = args.next() {
                    track_arg = Some(track_from_name(&name).unwrap_or_else(|| {
                        eprintln!("Unknown track '{name}', using Silverstone");
                        Track::Silverstone
                    }));
                }
            }
            "--frames" => {
                if let Some(n) = args.next() {
                    max_frames = n.parse().ok();
                }
            }
            "--no-sound" => {
                sound_enabled = false;
            }
            "--help" | "-h" => {
                println!(
                    "Acornsoft REVS (Rust conversion)\n\
                     Usage: acornsoft_revs [--track <name>] [--frames <n>] [--no-sound]"
                );
                return;
            }
            _ => {}
        }
    }

    let mut data = GameData::load_or_prompt(track_arg.unwrap_or(Track::Silverstone)).unwrap_or_else(|e| {
        eprintln!("{e}");
        std::process::exit(1);
    });

    let mut window = Window::new(
        "Acornsoft Revs (BBC Model B, 1985)",
        WIN_W,
        WIN_H,
        WindowOptions {
            resize: true,
            ..WindowOptions::default()
        },
    )
    .expect("Failed to open window");
    window.set_target_fps(50);

    let mut bmp_scratch = vec![0u32; BBC_W * BBC_H];
    let mut tt_scratch = vec![0u32; TT_W * TT_H];
    let mut win_buf = vec![0u32; WIN_W * WIN_H];

    let track = if let Some(t) = track_arg {
        t
    } else {
        let Some((chosen_track, loader_frames)) = run_loader(
            &mut window,
            &data,
            (&mut tt_scratch[..]).try_into().unwrap(),
            &mut win_buf,
            max_frames,
        ) else {
            return;
        };
        if let Some(limit) = max_frames {
            if loader_frames >= limit {
                return;
            }
            max_frames = Some(limit - loader_frames);
        }
        if chosen_track != Track::Silverstone {
            if let Err(e) = data.reload_track(chosen_track) {
                eprintln!("{e}");
                std::process::exit(1);
            }
        }
        chosen_track
    };

    let audio = if sound_enabled {
        Some(BbcAudio::start())
    } else {
        None
    };

    let teletext_font = data.teletext_font.clone();
    let mos_font = data.mos_font.clone();
    let mut prev_mouse_down = false;
    let mut strip_inject: Option<(Vec<u8>, u8, usize)> = None;
    let mut was_waiting = false;
    let mut suppress_enter_space = false;
    let mut suppress_enter_in_buffer = false;
    let mut show_map = false;
    let mut hires_mode = false;
    let mut auto_driver: Option<autodrive::AutoDriver> = None;
    let mut disable_joystick = false;
    let mut track_map = track_map::TrackMap::new();
    let hires_renderer = hires::HiResRenderer::new();
    let frame_period = Duration::from_millis(20);
    let mut next_tick = Instant::now() + frame_period;

    let on_frame: FrameCallback = Box::new(move |g, h, snap| {
        let on_track = (snap.end_ula_ctrl & 0x02) == 0;
        if let Some(ref au) = audio {
            let events: Vec<_> = h.sound_log.drain(..).collect();
            au.push_events(&events);
            let hires_audio = hires_mode && on_track;
            let running = (g.m[symbols::engineStatus] & 0x80) != 0;
            let rpm = if running {
                g.m[symbols::revCount] as f64 * 1000.0 / 16.89
            } else {
                0.0
            };
            let throttle = if running && g.m[symbols::throttleBrakeState] == 1 {
                g.m[symbols::throttleBrake] as f64 / 255.0
            } else {
                0.0
            };
            au.set_hires(hires_audio, rpm, throttle);
        } else {
            h.sound_log.clear();
        }

        if hires_mode && on_track {
            hires_renderer.render(g, &mos_font, &mut win_buf);
        } else {
            render_to_window(
                g,
                snap,
                &teletext_font,
                (&mut bmp_scratch[..]).try_into().unwrap(),
                (&mut tt_scratch[..]).try_into().unwrap(),
                &mut win_buf,
            );
        }
        if show_map && on_track {
            track_map.draw(&mut win_buf, &g.m);
        }

        let auto_level = auto_driver.as_ref().map(|d| d.level);
        let btns = key_strip::buttons(&g.m, show_map, auto_level, hires_mode);
        let hover = window
            .get_mouse_pos(MouseMode::Discard)
            .and_then(|(mx, my)| key_strip::button_at(mx, my, btns.len()));
        let mouse_down = window.get_mouse_down(MouseButton::Left);
        if mouse_down && !prev_mouse_down {
            if let Some(idx) = hover {
                if btns[idx].enabled {
                    match btns[idx].action {
                        Some("map") => show_map = !show_map,
                        Some("hires") => hires_mode = !hires_mode,
                        Some("autodrive") => {
                            let next = autodrive::AutoLevel::next(auto_level);
                            if next.is_none() && auto_driver.is_some() {
                                disable_joystick = true;
                            }
                            auto_driver = next.map(autodrive::AutoDriver::new);
                        }
                        _ if !btns[idx].inkeys.is_empty() => {
                            strip_inject = Some((btns[idx].inkeys.to_vec(), 5, idx));
                        }
                        _ => {}
                    }
                }
            }
        }
        prev_mouse_down = mouse_down;
        let active = strip_inject.as_ref().map(|(_, _, idx)| *idx);
        key_strip::render_strip(
            &mut win_buf,
            &mos_font,
            &g.m,
            hover,
            active,
            show_map,
            auto_driver.as_ref().map(|d| d.level),
            hires_mode,
        );

        if window.update_with_buffer(&win_buf, WIN_W, WIN_H).is_err() || !window.is_open() {
            return false;
        }

        if let Some(limit) = max_frames {
            if snap.frame_num >= limit {
                return false;
            }
        }

        let keys = window.get_keys();
        let shift = keys
            .iter()
            .any(|k| matches!(k, Key::LeftShift | Key::RightShift));
        let in_mode7 = (snap.end_ula_ctrl & 0x02) != 0;

        let enter_held = keys
            .iter()
            .any(|k| matches!(k, Key::Enter | Key::NumPadEnter));
        if was_waiting && !h.waiting_for_key {
            suppress_enter_space = true;
        }
        if !was_waiting && h.waiting_for_key && enter_held {
            suppress_enter_in_buffer = true;
        }
        was_waiting = h.waiting_for_key;
        if !enter_held {
            suppress_enter_space = false;
            suppress_enter_in_buffer = false;
        }

        h.keys_down.clear();
        for &k in &keys {
            if let Some(inkey) = key_to_inkey(k, shift) {
                h.keys_down.insert(inkey);
            }
            // Allow Return/Enter to act as Space on Practice/Competition & WaitForSpace menus
            if in_mode7
                && !h.waiting_for_key
                && !suppress_enter_space
                && matches!(k, Key::Enter | Key::NumPadEnter)
            {
                h.keys_down.insert(99);
            }
        }
        if let Some((ref iks, ref mut rem, _)) = strip_inject {
            for &ik in iks {
                h.keys_down.insert(ik);
            }
            *rem -= 1;
            if *rem == 0 {
                strip_inject = None;
            }
        }

        // Always drain get_keys_pressed every frame so key events from before
        // waiting_for_key became true cannot leak into key_buffer.
        let pressed_now = window.get_keys_pressed(KeyRepeat::Yes);
        if h.waiting_for_key {
            for k in pressed_now {
                if suppress_enter_in_buffer && matches!(k, Key::Enter | Key::NumPadEnter) {
                    continue;
                }
                if let Some(ch) = key_to_ascii(k, shift) {
                    h.key_buffer.push_back(ch);
                }
            }
        } else {
            h.key_buffer.clear();
            for k in pressed_now {
                match k {
                    Key::M if on_track => show_map = !show_map,
                    Key::F12 => hires_mode = !hires_mode,
                    Key::D if on_track => {
                        let next = autodrive::AutoLevel::next(auto_driver.as_ref().map(|d| d.level));
                        if next.is_none() && auto_driver.is_some() {
                            disable_joystick = true;
                        }
                        auto_driver = next.map(autodrive::AutoDriver::new);
                    }
                    _ => {}
                }
            }
        }

        if let Some(ref mut driver) = auto_driver {
            for ik in driver.update(g, h, on_track) {
                h.keys_down.insert(ik);
            }
        } else if disable_joystick {
            h.adc[1] = 0x8000;
            h.adc[2] = 0x8000;
            h.fire_buttons = 0;
            if on_track && (g.m[symbols::configJoystick] & 0x80) != 0 {
                h.keys_down.insert(1);
                h.keys_down.insert(114);
            } else {
                disable_joystick = false;
            }
        }

        let now = Instant::now();
        if next_tick > now {
            std::thread::sleep(next_tick - now);
        }
        next_tick += frame_period;
        if next_tick + frame_period * 4 < Instant::now() {
            next_tick = Instant::now() + frame_period;
        }
        true
    });

    let prev_hook = std::panic::take_hook();
    std::panic::set_hook(Box::new(move |info| {
        if info.payload().is::<crate::state::JumpTarget>() {
            return;
        }
        prev_hook(info);
    }));

    run_revs(track, &data, Some(on_frame));
}
