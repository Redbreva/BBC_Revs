pub mod audio;
pub mod autodrive;
pub mod code_vars;
pub mod extras;
pub mod game;
#[cfg(target_os = "macos")]
pub mod gc_pad;
pub mod gamedata;
pub mod hires;
pub mod key_strip;
pub mod loader;
pub mod mac_window;
pub mod pad;
pub mod machine;
pub mod fullscreen;
pub mod picture;
pub mod replay;
pub mod scene;
pub mod state;
pub mod symbols;
pub mod track_map;
pub mod track_symbols;
pub mod video;

use std::cell::{Cell, RefCell};
use std::rc::Rc;
use std::time::{Duration, Instant};

use minifb::{Key, KeyRepeat, MouseButton, MouseMode, ScaleMode, Window, WindowOptions};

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

/// Measures the starter: in practice at Silverstone, holds T until the
/// engine catches, notes how many frames that took, switches the engine
/// off (engineStatus) and does it again, `n` times; prints the spread.
fn start_test(n: usize) {
    std::panic::set_hook(Box::new(|_| {}));
    let data = GameData::load(Track::Silverstone).expect("game data");
    let frames: Rc<RefCell<Vec<u64>>> = Rc::new(RefCell::new(Vec::new()));
    let out = frames.clone();
    let mut since = 0u64;
    let cb: FrameCallback = Box::new(move |g, h, snap| {
        let f = snap.frame_num;
        let press = |h: &mut machine::BbcHost, k: u8, on: bool| {
            if on {
                h.keys_down.insert(k);
            } else {
                h.keys_down.remove(&k);
            }
        };
        match f {
            10 | 20 | 70 => press(h, if f == 10 { 49 } else { 99 }, true),
            15 | 25 | 75 => press(h, if f == 15 { 49 } else { 99 }, false),
            40 | 55 => h.key_buffer.push_back(b'\r'),
            _ => {}
        }
        if f >= 100 {
            h.keys_down.insert(36);
            since += 1;
            if g.m[symbols::engineStatus] & 0x80 != 0 {
                out.borrow_mut().push(since);
                g.m[symbols::engineStatus] = 0;
                since = 0;
            }
        }
        out.borrow().len() < n
    });
    run_revs(Track::Silverstone, &data, Some(cb));
    report_starts(&frames.borrow());
}

fn report_starts(v: &[u64]) {
    let mut s = v.to_vec();
    s.sort_unstable();
    let mean = s.iter().sum::<u64>() as f64 / s.len().max(1) as f64;
    let pct = |p: f64| s[((s.len() - 1) as f64 * p) as usize];
    println!(
        "{} starts: frames to catch mean {:.1}, median {}, 90% {}, max {}",
        s.len(), mean, pct(0.5), pct(0.9), s[s.len() - 1]
    );
}

/// Shows what the game reads from the controller, through the Mac's own
/// controller support and through gilrs, for `secs` seconds (in a small
/// window: the Mac hands controllers to an app with a window).
fn pad_probe(secs: u64) {
    let mut window = Window::new("Controller probe", 320, 120, WindowOptions::default())
        .expect("window");
    window.set_target_fps(50);
    let buf = vec![0u32; 320 * 120];
    let mut gilrs = gilrs::Gilrs::new().ok();
    let end = Instant::now() + Duration::from_secs(secs);
    let mut last = String::new();
    println!("press buttons and move the sticks for {secs} seconds...");
    while Instant::now() < end && window.is_open() {
        let _ = window.update_with_buffer(&buf, 320, 120);
        #[cfg(target_os = "macos")]
        let mac = gc_pad::read().map(|r| {
            format!(
                "steer {:+.2} throttle {:.2} brake {:.2} A {} Y {} menu {} R1 {} L1 {}",
                r.steer, r.throttle, r.brake, r.fire as u8, r.starter as u8, r.start as u8,
                r.r1 as u8, r.l1 as u8
            )
        });
        #[cfg(not(target_os = "macos"))]
        let mac: Option<String> = None;
        let mut gil = 0;
        if let Some(g) = gilrs.as_mut() {
            while g.next_event().is_some() {
                gil += 1;
            }
        }
        let line = format!("mac: {}", mac.unwrap_or_else(|| "no controller".into()));
        if line != last || gil > 0 {
            println!("{line}   gilrs events: {gil}");
            last = line;
        }
    }
}

/// The mouse in the frame buffer's pixels: the window shows the buffer
/// scaled to fit, keeping its proportions and centred (minifb's
/// AspectRatioStretch), so the window's points are mapped back through that.
fn mouse_in_buffer(window: &Window) -> Option<(f32, f32)> {
    // Read against the drawing view itself where we can (see mac_window.rs:
    // minifb's own figures go stale after full screen)
    let (mx, my, ww, wh) = match mac_window::mouse_in_view(window) {
        Some((x, y, w, h)) => (x, y, w as usize, h as usize),
        None => {
            let (mx, my) = window.get_mouse_pos(MouseMode::Pass)?;
            let (ww, wh) = window.get_size();
            (mx, my, ww, wh)
        }
    };
    if ww == 0 || wh == 0 {
        return None;
    }
    let (ww, wh) = (ww as f32, wh as f32);
    let (bw, bh) = (WIN_W as f32, WIN_H as f32);
    let k = (ww / bw).min(wh / bh);
    let (ox, oy) = ((ww - bw * k) / 2.0, (wh - bh * k) / 2.0);
    let (x, y) = ((mx - ox) / k, (my - oy) / k);
    if x < 0.0 || y < 0.0 || x >= bw || y >= bh {
        return None;
    }
    Some((x, y))
}

/// The key strip in the Revs+ loader: every button greyed out but Full
/// Screen, which hovers and clicks as in the game.
fn loader_strip(window: &mut Window, win_buf: &mut [u32], mos_font: &[u8], ctl: bool, prev_down: &mut bool) {
    let empty = [0u8; 65536];
    let count = key_strip::buttons(&empty, false, None, false, false, false).len();
    let hover = mouse_in_buffer(window).and_then(|(mx, my)| key_strip::button_at(mx, my, count));
    let down = window.get_mouse_down(MouseButton::Left);
    let full = fullscreen::is_on(window);
    let fs = key_strip::render_loader_strip(win_buf, mos_font, &empty, hover, full, ctl);
    if down && !*prev_down && hover == Some(fs) {
        fullscreen::toggle(window);
    }
    *prev_down = down;
    let hover = hover.filter(|&i| i == fs);
    key_strip::render_loader_strip(win_buf, mos_font, &empty, hover, full, ctl);
}

fn run_loader(
    window: &mut Window,
    data: &GameData,
    tt_scratch: &mut [u32; TT_W * TT_H],
    win_buf: &mut [u32],
    max_frames: Option<u64>,
    loading_screen: bool,
    pad: &RefCell<pad::Pad>,
) -> Option<(Track, u64)> {
    let mut scr = [0u8; 65536];
    let frame_period = Duration::from_millis(20);
    let mut frames_elapsed = 0u64;
    // The controller is looked for here too, so the strip's Use Joystick
    // button shows it before a track is chosen
    let mut ctl = pad.borrow_mut().poll_connected();
    let mut prev_down = false;
    loader_strip(window, win_buf, &data.mos_font, ctl, &mut prev_down);

    // 1. PLUSCRN title screen (up to 150 frames, or skip on key press)
    loader::loading_screen(&mut scr, &data.pluscrn);
    render_teletext_to_window(&scr, &data.teletext_font, tt_scratch, win_buf);
    for _ in 0..if loading_screen { loader::LOADING_FRAMES } else { 0 } {
        mac_window::fit_view(window);
        if window.update_with_buffer(win_buf, WIN_W, WIN_H).is_err() || !window.is_open() {
            return None;
        }
        frames_elapsed += 1;
        if let Some(limit) = max_frames {
            if frames_elapsed >= limit {
                return Some((Track::Silverstone, frames_elapsed));
            }
        }
        ctl = pad.borrow_mut().poll_connected();
        loader_strip(window, win_buf, &data.mos_font, ctl, &mut prev_down);
        if !window.get_keys_pressed(KeyRepeat::No).is_empty() {
            break;
        }
        std::thread::sleep(frame_period);
    }

    // 2. Mode 7 Track Selection menu
    let mut chosen: Option<usize> = None;
    let mut w = loader::menu(&mut scr);
    render_teletext_to_window(w.scr_ref(), &data.teletext_font, tt_scratch, win_buf);

    loop {
        mac_window::fit_view(window);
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
        ctl = pad.borrow_mut().poll_connected();
        loader_strip(window, win_buf, &data.mos_font, ctl, &mut prev_down);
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
            "--start-test" => {
                start_test(args.next().and_then(|s| s.parse().ok()).unwrap_or(200));
                return;
            }
            "--pad-probe" => {
                pad_probe(args.next().and_then(|s| s.parse().ok()).unwrap_or(20));
                return;
            }
            "--replay" => {
                replay::run(&args.next().expect("--replay FILE"));
                return;
            }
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

    // The post-1.00 changes, on for play (the replay check runs them off)
    extras::set_all(true);

    let mut data = GameData::load_or_prompt(track_arg.unwrap_or(Track::Silverstone)).unwrap_or_else(|e| {
        eprintln!("{e}");
        std::process::exit(1);
    });

    let window = Rc::new(RefCell::new(
        Window::new(
            "Acornsoft REVS",
            WIN_W,
            WIN_H,
            WindowOptions {
                resize: true,
                // keep the picture's proportions when resized or full screen
                scale_mode: ScaleMode::AspectRatioStretch,
                ..WindowOptions::default()
            },
        )
        .expect("Failed to open window"),
    ));
    window.borrow_mut().set_target_fps(50);
    fullscreen::allow(&window.borrow());
    mac_window::lock_aspect(&window.borrow(), WIN_W, WIN_H);

    let prev_hook = std::panic::take_hook();
    std::panic::set_hook(Box::new(move |info| {
        if info.payload().is::<crate::state::JumpTarget>() {
            return;
        }
        prev_hook(info);
    }));

    // What the window keeps from one track to the next
    let show_map_kept = Rc::new(Cell::new(false));
    let hires_kept = Rc::new(Cell::new(false));
    // The game controller, kept from one track to the next
    let pad = Rc::new(RefCell::new(pad::Pad::new()));
    let mut first = true;
    loop {
    let mut bmp_scratch = vec![0u32; BBC_W * BBC_H];
    let mut tt_scratch = vec![0u32; TT_W * TT_H];
    let mut win_buf = vec![0u32; WIN_W * WIN_H];

    let track = if let (Some(t), true) = (track_arg, first) {
        t
    } else {
        let Some((chosen_track, loader_frames)) = run_loader(
            &mut window.borrow_mut(),
            &data,
            (&mut tt_scratch[..]).try_into().unwrap(),
            &mut win_buf,
            max_frames,
            first,
            &pad,
        ) else {
            return;
        };
        if let Some(limit) = max_frames {
            if loader_frames >= limit {
                return;
            }
            max_frames = Some(limit - loader_frames);
        }
        if let Err(e) = data.reload_track(chosen_track) {
            eprintln!("{e}");
            std::process::exit(1);
        }
        chosen_track
    };
    first = false;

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
    let mut show_map = show_map_kept.get();
    let mut hires_mode = hires_kept.get();
    let mut auto_driver: Option<autodrive::AutoDriver> = None;
    let pad_rc = pad.clone();
    let mut track_map = track_map::TrackMap::new();
    let hires_renderer = hires::HiResRenderer::new();
    let frame_period = Duration::from_millis(20);
    let mut next_tick = Instant::now() + frame_period;
    let change_track = Rc::new(Cell::new(false));
    let (win_rc, change_flag) = (window.clone(), change_track.clone());
    let (map_out, hires_out) = (show_map_kept.clone(), hires_kept.clone());
    let mut prev_cmd_keys: Vec<Key> = Vec::new();

    let on_frame: FrameCallback = Box::new(move |g, h, snap| {
        let mut window = win_rc.borrow_mut();
        let on_track = (snap.end_ula_ctrl & 0x02) == 0;
        mac_window::fit_view(&window);
        if let Some(ref au) = audio {
            let events: Vec<_> = h.sound_log.drain(..).collect();
            au.push_events(&events);
            let running = (g.m[symbols::engineStatus] & 0x80) != 0;
            let hires_audio = hires_mode && on_track;
            // The Hi-Res starter motor in place of the BBC's (on the same
            // muted channels): while the engine is off and the starter key,
            // T (INKEY 36, also the controller's Triangle), is held, with the
            // game on the track and not paused, as ProcessEngineStart sees it
            let starter = !running
                && h.keys_down.contains(&36)
                && g.m[symbols::configPause] & 0x80 == 0;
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
            let paused = g.m[symbols::configPause] & 0x80 != 0;
            au.set_hires(hires_audio, paused, rpm, throttle, starter);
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
        let full = fullscreen::is_on(&window);
        let joystick = pad_rc.borrow().connected;
        let btns = key_strip::buttons(&g.m, show_map, auto_level, hires_mode, full, joystick);
        let hover = mouse_in_buffer(&window)
            .and_then(|(mx, my)| key_strip::button_at(mx, my, btns.len()));
        let mouse_down = window.get_mouse_down(MouseButton::Left);
        if mouse_down && !prev_mouse_down {
            if let Some(idx) = hover {
                if btns[idx].enabled {
                    match btns[idx].action {
                        Some("map") => show_map = !show_map,
                        Some("hires") => hires_mode = !hires_mode,
                        Some("fullscreen") => fullscreen::toggle(&window),
                        Some("tracks") => {
                            change_flag.set(true);
                            return false;
                        }
                        Some("autodrive") => {
                            let next = autodrive::AutoLevel::next(auto_level);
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
            full,
            joystick,
        );
        map_out.set(show_map);
        hires_out.set(hires_mode);

        if window.update_with_buffer(&win_buf, WIN_W, WIN_H).is_err() || !window.is_open() {
            return false;
        }

        if let Some(limit) = max_frames {
            if snap.frame_num >= limit {
                return false;
            }
        }

        let mut keys = window.get_keys();
        let shift = keys
            .iter()
            .any(|k| matches!(k, Key::LeftShift | Key::RightShift));
        // The Mac's own shortcuts: Cmd-T (change track), Cmd-F (full
        // screen), Cmd-Q (quit); with Cmd down no key reaches the game
        if keys.iter().any(|k| matches!(k, Key::LeftSuper | Key::RightSuper)) {
            let mut leave = None;
            for &k in &keys {
                if prev_cmd_keys.contains(&k) {
                    continue;
                }
                match k {
                    Key::T => leave = Some(true),
                    Key::Q => leave = Some(false),
                    Key::F => fullscreen::toggle(&window),
                    _ => {}
                }
            }
            prev_cmd_keys = keys.clone();
            if let Some(tracks) = leave {
                change_flag.set(tracks);
                return false;
            }
            keys.clear();
            let _ = window.get_keys_pressed(KeyRepeat::Yes);
        } else {
            prev_cmd_keys.clear();
        }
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
                    // P: pause or resume on the track, as the strip's button
                    // (SHIFT+COPY to pause, DELETE to resume)
                    Key::P if on_track && !shift => {
                        let btns = key_strip::buttons(&g.m, false, None, false, false, false);
                        if let Some(idx) = btns.iter().position(|b| b.key_cap == "P") {
                            strip_inject = Some((btns[idx].inkeys.to_vec(), 5, idx));
                        }
                    }
                    // C: computer assisted steering on or off, as the strip's
                    // button (SHIFT-f6 on, SHIFT-f3 off, as the BBC keys)
                    Key::C if on_track && !shift => {
                        let btns = key_strip::buttons(&g.m, false, None, false, false, false);
                        if let Some(idx) = btns.iter().position(|b| b.key_cap == "C") {
                            strip_inject = Some((btns[idx].inkeys.to_vec(), 5, idx));
                        }
                    }
                    Key::F12 => hires_mode = !hires_mode,
                    Key::D if on_track => {
                        let next = autodrive::AutoLevel::next(auto_driver.as_ref().map(|d| d.level));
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
        } else {
            // The self-driver drives as a controller would, in place of the pad
            for ik in pad_rc.borrow_mut().update(g, h, on_track) {
                h.keys_down.insert(ik);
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

    run_revs(track, &data, Some(on_frame));
    if !change_track.get() || !window.borrow().is_open() {
        return;
    }
    }
}
