//! BBC Micro Model B hardware & MOS host for native Rust REVS.
//!
//! Mirrors `PYTHON/revs/oracle/machine.py`:
//! - System VIA & User VIA (timers 1 & 2, IFR, IER, ACR)
//! - 6845 CRTC & Video ULA (with cycle-stamped `video_log` for mid-frame splits)
//! - MOS: OSBYTE, OSWORD, OSWRCH (Mode 7 VDU), OSRDCH, and IRQ1V dispatch

use std::collections::{HashSet, VecDeque};
use std::panic::{catch_unwind, resume_unwind, AssertUnwindSafe};

use crate::game::screen_mode::ScreenHandler;
use crate::game::setup::Entry;
use crate::gamedata::GameData;
use crate::state::{GameState, JumpTarget};
use crate::symbols as S;
use crate::track_symbols::Track;

pub const CYCLES_PER_LINE: u64 = 128;
pub const LINES_PER_FRAME: u64 = 312;
pub const CYCLES_PER_FRAME: u64 = CYCLES_PER_LINE * LINES_PER_FRAME;

pub const MOS_IRQ: usize = 0xFF00;
pub const MOS_RESET: usize = 0xFF10;
pub const QUIT_TARGET: usize = 0xFFFE;

const VDU_PARAMS: [u8; 32] = [
    0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 5, 0, 0, 1, 9, 8, 5, 0, 0, 4, 4, 0, 2,
];

#[derive(Debug, Clone)]
pub enum SoundEvent {
    Sound([u16; 4]),
    Envelope([u8; 14]),
    Flush(u8),
    Tick,
}

#[derive(Debug, Clone)]
pub struct FrameSnapshot {
    pub frame_num: u64,
    pub start_cycle: u64,
    pub start_ula_ctrl: u8,
    pub start_palette: [u8; 16],
    pub end_ula_ctrl: u8,
    pub crtc: [u8; 18],
    pub video_log: Vec<(u64, u8, u8)>,
}

pub type FrameCallback = Box<dyn FnMut(&mut GameState, &mut BbcHost, &FrameSnapshot) -> bool>;

/// 6522 VIA (timers 1 & 2, IFR, IER, ACR).
#[derive(Debug, Clone)]
pub struct Via {
    pub ifr: u8,
    pub ier: u8,
    pub acr: u8,
    pub t1_latch: u16,
    pub t1_at: Option<u64>,
    pub t1_period_start: u64,
    pub t1_count: u16,
    pub t2_latch_lo: u8,
    pub t2_value: u16,
    pub t2_cycle: u64,
}

impl Default for Via {
    fn default() -> Self {
        Self::new()
    }
}

impl Via {
    pub fn new() -> Self {
        Self {
            ifr: 0,
            ier: 0,
            acr: 0,
            t1_latch: 0xFFFF,
            t1_at: None,
            t1_period_start: 0,
            t1_count: 0xFFFF,
            t2_latch_lo: 0,
            t2_value: 0xFFFF,
            t2_cycle: 0,
        }
    }

    #[inline]
    pub fn irq(&self) -> bool {
        (self.ifr & self.ier & 0x7F) != 0
    }

    fn t1_now(&self, now: u64) -> u16 {
        let elapsed = (now.saturating_sub(self.t1_period_start)) / 2;
        self.t1_count.wrapping_sub(elapsed as u16)
    }

    fn t2_now(&self, now: u64) -> u16 {
        let elapsed = (now.saturating_sub(self.t2_cycle)) / 2;
        self.t2_value.wrapping_sub(elapsed as u16)
    }

    pub fn start_t1(&mut self, now: u64) {
        self.t1_count = self.t1_latch;
        self.t1_period_start = now;
        self.t1_at = Some(now + ((self.t1_latch as u64) + 2) * 2);
    }

    pub fn expire_t1(&mut self) {
        self.ifr |= 0x40;
        if let Some(when) = self.t1_at {
            if (self.acr & 0x40) != 0 {
                self.t1_count = self.t1_latch;
                self.t1_period_start = when;
                self.t1_at = Some(when + ((self.t1_latch as u64) + 2) * 2);
            } else {
                self.t1_at = None;
            }
        }
    }

    pub fn read(&mut self, reg: u8, now: u64) -> u8 {
        match reg {
            4 => {
                self.ifr &= !0x40;
                (self.t1_now(now) & 0xFF) as u8
            }
            5 => (self.t1_now(now) >> 8) as u8,
            6 => (self.t1_latch & 0xFF) as u8,
            7 => (self.t1_latch >> 8) as u8,
            8 => {
                self.ifr &= !0x20;
                (self.t2_now(now) & 0xFF) as u8
            }
            9 => (self.t2_now(now) >> 8) as u8,
            11 => self.acr,
            13 => self.ifr | if self.irq() { 0x80 } else { 0 },
            14 => self.ier | 0x80,
            _ => 0xFF,
        }
    }

    pub fn write(&mut self, reg: u8, v: u8, now: u64) {
        match reg {
            4 | 6 => {
                self.t1_latch = (self.t1_latch & 0xFF00) | (v as u16);
            }
            5 => {
                self.t1_latch = (self.t1_latch & 0x00FF) | ((v as u16) << 8);
                self.ifr &= !0x40;
                self.start_t1(now);
            }
            7 => {
                self.t1_latch = (self.t1_latch & 0x00FF) | ((v as u16) << 8);
                self.ifr &= !0x40;
            }
            8 => {
                self.t2_latch_lo = v;
            }
            9 => {
                self.t2_value = ((v as u16) << 8) | (self.t2_latch_lo as u16);
                self.t2_cycle = now;
                self.ifr &= !0x20;
            }
            11 => {
                self.acr = v;
            }
            13 => {
                self.ifr &= !v & 0x7F;
            }
            14 => {
                if (v & 0x80) != 0 {
                    self.ier |= v & 0x7F;
                } else {
                    self.ier &= !v & 0x7F;
                }
            }
            _ => {}
        }
    }
}

pub struct BbcHost {
    pub sysvia: Via,
    pub uservia: Via,
    pub cyc: u64,

    // Video state
    pub crtc: [u8; 18],
    pub crtc_reg: u8,
    pub ula_ctrl: u8,
    pub palette: [u8; 16],
    pub video_log: Vec<(u64, u8, u8)>,
    pub frame_start_cycle: u64,
    pub frame_start_ula: u8,
    pub frame_start_palette: [u8; 16],
    pub next_vsync: u64,
    pub frames: u64,

    // Input & MOS state
    pub keys_down: HashSet<u8>,
    pub key_buffer: VecDeque<u8>,
    pub vdu_queue: Vec<u8>,
    pub vdu_need: usize,
    pub cx: usize,
    pub cy: usize,
    pub screen_mode: u8,
    pub adc: [u16; 5],
    pub fire_buttons: u8,
    pub font: Vec<u8>,
    pub sound_log: Vec<SoundEvent>,
    pub waiting_for_key: bool,
    pub quit_requested: bool,
    pub on_frame: Option<FrameCallback>,
    /// The screen interrupt handler's last wait (0: its start), for costing
    pub handler_prev: usize,
}

impl BbcHost {
    pub fn new(font: Vec<u8>) -> Self {
        let mut sysvia = Via::new();
        sysvia.acr = 0x60;
        sysvia.ier = 0x42;
        sysvia.t1_latch = 9998;
        sysvia.start_t1(0);

        let mut host = Self {
            sysvia,
            uservia: Via::new(),
            cyc: 0,
            crtc: [0u8; 18],
            crtc_reg: 0,
            ula_ctrl: 0x4B,
            palette: [0u8; 16],
            video_log: Vec::new(),
            frame_start_cycle: 0,
            frame_start_ula: 0x4B,
            frame_start_palette: [0u8; 16],
            next_vsync: CYCLES_PER_FRAME,
            frames: 0,
            keys_down: HashSet::new(),
            key_buffer: VecDeque::new(),
            vdu_queue: Vec::new(),
            vdu_need: 0,
            cx: 0,
            cy: 0,
            screen_mode: 7,
            adc: [0x8000; 5],
            fire_buttons: 0,
            font,
            sound_log: Vec::new(),
            waiting_for_key: false,
            quit_requested: false,
            on_frame: None,
            handler_prev: 0,
        };
        host.crtc[..14].copy_from_slice(&[63, 40, 51, 0x24, 30, 2, 25, 27, 0x93, 18, 0x72, 0x13, 0x28, 0x00]);
        host
    }

    pub fn set_ula_ctrl(&mut self, v: u8) {
        self.ula_ctrl = v;
        self.video_log.push((self.cyc, 0, v));
    }

    pub fn sheila_read(&mut self, _g: &mut GameState, reg: u8) -> u8 {
        if (0x40..0x60).contains(&reg) {
            self.sysvia.read(reg & 15, self.cyc)
        } else if (0x60..0x80).contains(&reg) {
            self.uservia.read(reg & 15, self.cyc)
        } else if reg == 0x01 {
            if (self.crtc_reg as usize) < 18 {
                self.crtc[self.crtc_reg as usize]
            } else {
                0
            }
        } else {
            0xFF
        }
    }

    pub fn sheila_write(&mut self, _g: &mut GameState, reg: u8, v: u8) {
        if (0x40..0x60).contains(&reg) {
            self.sysvia.write(reg & 15, v, self.cyc);
        } else if (0x60..0x80).contains(&reg) {
            self.uservia.write(reg & 15, v, self.cyc);
        } else if reg == 0x00 {
            self.crtc_reg = v & 31;
        } else if reg == 0x01 {
            if (self.crtc_reg as usize) < 18 {
                self.crtc[self.crtc_reg as usize] = v;
            }
        } else if reg == 0x20 {
            self.set_ula_ctrl(v);
        } else if reg == 0x21 {
            self.palette[(v >> 4) as usize] = (v & 15) ^ 7;
            self.video_log.push((self.cyc, 1, v));
        }
    }

    pub fn osbyte(&mut self, g: &mut GameState) {
        match g.a {
            129 => {
                if g.y == 0xFF {
                    let key = 256usize.wrapping_sub(g.x as usize) as u8;
                    let held = self.keys_down.contains(&key);
                    g.x = if held { 0xFF } else { 0 };
                    g.y = if held { 0xFF } else { 0 };
                } else if let Some(ch) = self.key_buffer.pop_front() {
                    g.x = ch;
                    g.y = 0;
                    g.c = false;
                } else {
                    g.x = 0xFF;
                    g.y = 0xFF;
                    g.c = true;
                }
            }
            128 => {
                if g.x == 0 {
                    g.x = self.fire_buttons;
                    g.y = 1;
                } else if (g.x as usize) <= 4 {
                    let v = self.adc[g.x as usize];
                    g.x = (v & 0xFF) as u8;
                    g.y = (v >> 8) as u8;
                }
            }
            154 => {
                self.set_ula_ctrl(g.x);
            }
            21 => {
                if g.x == 0 {
                    self.key_buffer.clear();
                } else if (4..=7).contains(&g.x) {
                    self.sound_log.push(SoundEvent::Flush(g.x - 4));
                }
            }
            2 | 4 | 126 | 140 | 190 | 200 => {}
            other => panic!("unimplemented OSBYTE {other} X={} Y={}", g.x, g.y),
        }
    }

    pub fn osword(&mut self, g: &mut GameState) {
        let block = ((g.y as usize) << 8) | (g.x as usize);
        match g.a {
            7 => {
                let mut data = [0u16; 4];
                for (i, slot) in data.iter_mut().enumerate() {
                    let addr = (block + i * 2) & 0xFFFF;
                    *slot = (g.m[addr] as u16) | ((g.m[(addr + 1) & 0xFFFF] as u16) << 8);
                }
                self.sound_log.push(SoundEvent::Sound(data));
            }
            8 => {
                let mut data = [0u8; 14];
                for (i, slot) in data.iter_mut().enumerate() {
                    *slot = g.m[(block + i) & 0xFFFF];
                }
                self.sound_log.push(SoundEvent::Envelope(data));
            }
            10 => {
                let ch = g.m[block];
                if ch >= 32 {
                    let idx = ((ch - 32) as usize) * 8;
                    if idx + 8 <= self.font.len() {
                        for i in 0..8 {
                            g.m[(block + 1 + i) & 0xFFFF] = self.font[idx + i];
                        }
                    }
                }
            }
            other => panic!("unimplemented OSWORD {other}"),
        }
    }

    pub fn oswrch(&mut self, g: &mut GameState) {
        self.vdu(g, g.a);
    }

    fn mode7(&mut self, g: &mut GameState) {
        self.screen_mode = 7;
        self.set_ula_ctrl(0x4B);
        self.crtc[..14].copy_from_slice(&[63, 40, 51, 0x24, 30, 2, 25, 27, 0x93, 18, 0x72, 0x13, 0x28, 0x00]);
        for i in 0x7C00..0x8000 {
            g.scr[i] = 32;
        }
        self.cx = 0;
        self.cy = 0;
    }

    pub fn vdu(&mut self, g: &mut GameState, c: u8) {
        if self.vdu_need > 0 {
            self.vdu_queue.push(c);
            self.vdu_need -= 1;
            if self.vdu_need == 0 {
                let cmd = self.vdu_queue[0];
                let params: Vec<u8> = self.vdu_queue[1..].to_vec();
                self.vdu_queue.clear();
                self.vdu_command(g, cmd, &params);
            }
            return;
        }
        if c < 32 {
            let n = VDU_PARAMS[c as usize] as usize;
            if n > 0 {
                self.vdu_queue.push(c);
                self.vdu_need = n;
            } else {
                self.vdu_command(g, c, &[]);
            }
        } else if c == 127 {
            self.vdu_left();
            self.vdu_poke(g, 32);
        } else {
            let mapped = match c {
                35 => 95,
                95 => 96,
                96 => 35,
                _ => c,
            };
            self.vdu_poke(g, mapped);
            self.cx += 1;
            if self.cx > 39 {
                self.cx = 0;
                self.vdu_down(g);
            }
        }
    }

    fn vdu_poke(&self, g: &mut GameState, c: u8) {
        g.scr[0x7C00 + self.cy * 40 + self.cx] = c;
    }

    fn vdu_left(&mut self) {
        if self.cx > 0 {
            self.cx -= 1;
        } else {
            self.cx = 39;
            if self.cy > 0 {
                self.cy -= 1;
            }
        }
    }

    fn vdu_down(&mut self, g: &mut GameState) {
        self.cy += 1;
        if self.cy > 24 {
            self.cy = 24;
            g.scr.copy_within(0x7C28..0x7C28 + 24 * 40, 0x7C00);
            for i in (0x7C00 + 24 * 40)..(0x7C00 + 25 * 40) {
                g.scr[i] = 32;
            }
        }
    }

    fn vdu_command(&mut self, g: &mut GameState, c: u8, p: &[u8]) {
        match c {
            8 => self.vdu_left(),
            9 => {
                self.cx += 1;
                if self.cx > 39 {
                    self.cx = 0;
                    self.vdu_down(g);
                }
            }
            10 => self.vdu_down(g),
            11 => {
                if self.cy > 0 {
                    self.cy -= 1;
                }
            }
            12 => {
                for i in 0x7C00..(0x7C00 + 1000) {
                    g.scr[i] = 32;
                }
                self.cx = 0;
                self.cy = 0;
            }
            13 => {
                self.cx = 0;
            }
            22 => {
                if (p[0] & 127) != 7 {
                    panic!("unexpected MODE {}", p[0]);
                }
                self.mode7(g);
            }
            30 => {
                self.cx = 0;
                self.cy = 0;
            }
            31 => {
                self.cx = (p[0] as usize).min(39);
                self.cy = (p[1] as usize).min(24);
            }
            _ => {}
        }
    }

    fn mos_irq(&mut self, g: &mut GameState) {
        if (self.sysvia.ifr & 0x02) != 0 {
            self.sysvia.ifr &= !0x02;
        }
        if (self.sysvia.ifr & 0x40) != 0 {
            self.sysvia.ifr &= !0x40;
            self.sound_log.push(SoundEvent::Tick);
        }
        let sv_mask = self.sysvia.ifr & self.sysvia.ier;
        self.sysvia.ifr &= !sv_mask;
        let uv_mask = self.uservia.ifr & self.uservia.ier;
        self.uservia.ifr &= !uv_mask;
        g.a = g.m[0xFC];
        self.cyc += 60;
    }

    /// Advance simulated time by up to `max_step` cycles, stopping at the next
    /// timer/vsync event, expiring timers, emitting frames, and returning whether
    /// an IRQ should be dispatched now.
    fn step_cycles(&mut self, _g: &mut GameState, max_step: u64) -> Option<FrameSnapshot> {
        let mut target = self.cyc + max_step;
        if self.next_vsync < target {
            target = self.next_vsync;
        }
        if let Some(t) = self.sysvia.t1_at {
            if t < target {
                target = t;
            }
        }
        if let Some(t) = self.uservia.t1_at {
            if t < target {
                target = t;
            }
        }
        self.cyc = target.max(self.cyc);

        if let Some(t) = self.sysvia.t1_at {
            if t <= self.cyc {
                self.sysvia.expire_t1();
            }
        }
        if let Some(t) = self.uservia.t1_at {
            if t <= self.cyc {
                self.uservia.expire_t1();
            }
        }

        if self.cyc >= self.next_vsync {
            self.sysvia.ifr |= 0x02;
            let log = std::mem::take(&mut self.video_log);
            let snap = FrameSnapshot {
                frame_num: self.frames,
                start_cycle: self.frame_start_cycle,
                start_ula_ctrl: self.frame_start_ula,
                start_palette: self.frame_start_palette,
                end_ula_ctrl: self.ula_ctrl,
                crtc: self.crtc,
                video_log: log,
            };
            self.frame_start_cycle = self.next_vsync;
            self.frame_start_ula = self.ula_ctrl;
            self.frame_start_palette = self.palette;
            self.next_vsync += if (self.crtc[8] & 1) != 0 {
                40000
            } else {
                CYCLES_PER_FRAME
            };
            self.frames += 1;
            Some(snap)
        } else {
            None
        }
    }
}

/// The screen interrupt handler's stretches, costed by path as the Python
/// game costs them (cycle_costs.json, measured against the original):
/// (previous wait, this wait), 0 for the handler's start, END for its
/// return and JUMP for its jump on to the MOS handler.
const HANDLER_END: usize = 1;
const HANDLER_JUMP: usize = 2;

fn handler_cost(prev: usize, next: usize) -> u64 {
    const END: usize = HANDLER_END;
    const JUMP: usize = HANDLER_JUMP;
    match (prev, next) {
        (0x4E7E, 0x4E86) => 10,
        (0x4E86, 0x4E86) => 13,
        (0x4E86, 0x4F01) => 16,
        (0x4E9D, 0x4EA3) => 8,
        (0x4EA3, 0x4EA3) => 9,
        (0x4EA3, 0x4F01) => 42,
        (0x4EC8, 0x4EC8) => 13,
        (0x4EC8, 0x4F01) => 20,
        (0x4EDB, 0x4EDB) => 13,
        (0x4EDB, 0x4F01) => 16,
        (0x4EEC, 0x4EEC) => 13,
        (0x4EEC, 0x4EFA) => 79,
        (0x4EFA, 0x4F01) => 8,
        (0x4F01, END) => 29,
        (0, 0x4E7E) => 28,
        (0, 0x4E9D) => 34,
        (0, 0x4EC8) => 40,
        (0, 0x4EDB) => 44,
        (0, 0x4EEC) => 46,
        (0, 0x4F01) => 49,
        (0, END) => 49,
        (0, JUMP) => 14,
        _ => 16,
    }
}

fn dispatch_irq(g: &mut GameState) {
    let irq_vec = (g.m[S::IRQ1V] as usize) | ((g.m[S::IRQ1V + 1] as usize) << 8);
    g.m[0xFC] = g.a;
    let saved = (g.a, g.x, g.y, g.c, g.z, g.n, g.v, g.d, g.i);
    g.i = true;

    if let Some(mut h) = g.host.take() {
        h.cyc += 19;
        h.handler_prev = 0;
        g.host = Some(h);
    }

    if irq_vec == S::ScreenHandler {
        let res = catch_unwind(AssertUnwindSafe(|| {
            ScreenHandler(g);
        }));
        match res {
            Ok(()) => handler_last_stretch(g, HANDLER_END),
            Err(payload) => {
                if let Some(jt) = payload.downcast_ref::<JumpTarget>() {
                    if jt.addr == MOS_IRQ {
                        handler_last_stretch(g, HANDLER_JUMP);
                        if let Some(mut h) = g.host.take() {
                            h.mos_irq(g);
                            g.host = Some(h);
                        }
                    } else {
                        resume_unwind(payload);
                    }
                } else {
                    resume_unwind(payload);
                }
            }
        }
    } else if let Some(mut h) = g.host.take() {
        h.mos_irq(g);
        g.host = Some(h);
    }

    (g.a, g.x, g.y, g.c, g.z, g.n, g.v, g.d, g.i) = saved;
}

/// The handler's last stretch (to its return, or its jump to the MOS),
/// spent with interrupts held off, as the Python game spends it.
fn handler_last_stretch(g: &mut GameState, to: usize) {
    if let Some(mut h) = g.host.take() {
        let cost = handler_cost(h.handler_prev, to);
        if let Some(snap) = h.step_cycles(g, cost) {
            if let Some(mut cb) = h.on_frame.take() {
                if !cb(g, &mut h, &snap) {
                    h.quit_requested = true;
                }
                h.on_frame = Some(cb);
            }
        }
        g.host = Some(h);
    }
}

pub fn host_advance(g: &mut GameState, mut cycles: u64) {
    while cycles > 0 {
        let Some(mut h) = g.host.take() else {
            return;
        };
        let prev_cyc = h.cyc;
        let snap = h.step_cycles(g, cycles);
        let used = h.cyc.saturating_sub(prev_cyc);
        cycles = cycles.saturating_sub(used.max(1));
        let irq_pending = (h.sysvia.irq() || h.uservia.irq()) && !g.i;

        if let Some(ref frame_snap) = snap {
            if let Some(mut cb) = h.on_frame.take() {
                let keep_going = cb(g, &mut h, frame_snap);
                h.on_frame = Some(cb);
                if !keep_going {
                    h.quit_requested = true;
                }
            }
        }
        let quit = h.quit_requested;
        g.host = Some(h);

        if quit {
            g.jump(QUIT_TARGET, g.s);
        }
        if irq_pending {
            dispatch_irq(g);
        }
    }
}

pub fn host_wait(g: &mut GameState, addr: usize) {
    // Long-loop waits spend the real BBC Micro pass duration from cycle_costs.json
    // so driving physics, engine starter turnover (sheila 0x68), and timers run at
    // authentic speed instead of hundreds of passes per frame.
    match addr {
        S::main5 => {
            host_advance(g, 172_678);
            return;
        }
        S::main7 => {
            host_advance(g, 74_039);
            return;
        }
        S::fini1 => {
            host_advance(g, 10_141);
            return;
        }
        _ => {}
    }
    let inside_handler = addr >= S::ScreenHandler && addr < S::ScreenHandler + 0x200;

    let Some(mut h) = g.host.take() else {
        return;
    };
    let step = if inside_handler {
        let cost = handler_cost(h.handler_prev, addr);
        h.handler_prev = addr;
        cost
    } else {
        400
    };
    let snap = h.step_cycles(g, step);
    let irq_pending = (h.sysvia.irq() || h.uservia.irq()) && !g.i;

    if let Some(ref frame_snap) = snap {
        if let Some(mut cb) = h.on_frame.take() {
            let keep_going = cb(g, &mut h, frame_snap);
            h.on_frame = Some(cb);
            if !keep_going {
                h.quit_requested = true;
            }
        }
    }
    let quit = h.quit_requested;
    g.host = Some(h);

    if quit {
        g.jump(QUIT_TARGET, g.s);
    }
    if irq_pending {
        dispatch_irq(g);
    }
}

pub fn host_osrdch(g: &mut GameState) {
    loop {
        let Some(mut h) = g.host.take() else {
            g.a = 0;
            g.c = false;
            return;
        };
        if let Some(ch) = h.key_buffer.pop_front() {
            h.waiting_for_key = false;
            g.host = Some(h);
            g.a = ch;
            g.c = ch == 27;
            return;
        }
        h.waiting_for_key = true;
        let snap = h.step_cycles(g, 400);
        let irq_pending = (h.sysvia.irq() || h.uservia.irq()) && !g.i;
        if let Some(ref frame_snap) = snap {
            if let Some(mut cb) = h.on_frame.take() {
                let keep_going = cb(g, &mut h, frame_snap);
                h.on_frame = Some(cb);
                if !keep_going {
                    h.quit_requested = true;
                }
            }
        }
        let quit = h.quit_requested;
        g.host = Some(h);
        if quit {
            g.jump(QUIT_TARGET, g.s);
        }
        if irq_pending {
            dispatch_irq(g);
        }
    }
}

/// Load Acornsoft REVS + `track` into a fresh `GameState` with `BbcHost`.
pub fn boot_machine(track: Track, data: &GameData, on_frame: Option<FrameCallback>) -> GameState {
    let mut g = GameState::new();
    g.track = track;
    g.m[0x1200..0x1200 + data.revs2.len()].copy_from_slice(&data.revs2);
    g.m[0x70DB..0x70DB + data.track_bin.len()].copy_from_slice(&data.track_bin);
    crate::extras::apply(&mut g.m);
    g.m[0xFFFC] = (MOS_RESET & 0xFF) as u8;
    g.m[0xFFFD] = (MOS_RESET >> 8) as u8;
    g.m[S::IRQ1V] = (MOS_IRQ & 0xFF) as u8;
    g.m[S::IRQ1V + 1] = (MOS_IRQ >> 8) as u8;
    let mut host = BbcHost::new(data.mos_font.clone());
    host.on_frame = on_frame;
    g.host = Some(Box::new(host));
    g
}

/// Boot and run the game until `on_frame` returns `false` (or `MOS_RESET` / `QUIT_TARGET`).
pub fn run_revs(track: Track, data: &GameData, on_frame: Option<FrameCallback>) {
    let mut g = boot_machine(track, data, on_frame);
    let res = catch_unwind(AssertUnwindSafe(|| {
        Entry(&mut g);
    }));
    match res {
        Ok(()) => {}
        Err(payload) => {
            if let Some(jt) = payload.downcast_ref::<JumpTarget>() {
                if jt.addr == QUIT_TARGET {
                    return;
                }
                if jt.addr == MOS_RESET {
                    panic!("machine reset requested (checksum failure?)");
                }
            }
            resume_unwind(payload);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::gamedata::GameData;

    #[test]
    fn test_headless_boot_menu_and_practice_drive() {
        let data = GameData::load(Track::Silverstone)
            .or_else(|_| {
                GameData::load_from_dir(
                    std::path::Path::new("../PYTHON/Data"),
                    Track::Silverstone,
                )
            })
            .expect("GameData::load Silverstone");
        let cb: FrameCallback = Box::new(|g, h, snap| {
            match snap.frame_num {
                10 => {
                    h.keys_down.insert(49); // '1' (INKEY -49)
                }
                15 => {
                    h.keys_down.remove(&49);
                }
                20 => {
                    h.keys_down.insert(99); // SPACE (INKEY -99)
                }
                25 => {
                    h.keys_down.remove(&99);
                }
                40 => {
                    h.key_buffer.push_back(b'\r'); // rear wing default
                }
                55 => {
                    h.key_buffer.push_back(b'\r'); // front wing default
                }
                70 => {
                    h.keys_down.insert(99); // SPACE after wing settings
                }
                75 => {
                    h.keys_down.remove(&99);
                }
                90 => {
                    h.keys_down.insert(36); // 'T' starter
                }
                110 => {
                    h.keys_down.remove(&36);
                }
                _ => {}
            }
            if snap.frame_num >= 120 {
                let dash_row1 = g.scr[0x7240..0x7380].iter().filter(|&&b| b != 0).count();
                let dash_row2 = g.scr[0x7380..0x74C0].iter().filter(|&&b| b != 0).count();
                assert!(dash_row1 > 150, "expected upper dashboard in scr[7240..7380], got {dash_row1}/320");
                assert!(dash_row2 > 150, "expected upper dashboard in scr[7380..74C0], got {dash_row2}/320");
                let mut text = String::new();
                for y in 0..25 {
                    let row = &g.scr[0x7C00 + y * 40..0x7C00 + y * 40 + 40];
                    let s: String = row
                        .iter()
                        .map(|&b| {
                            if (32..127).contains(&b) {
                                b as char
                            } else if b >= 128 {
                                '~'
                            } else {
                                ' '
                            }
                        })
                        .collect();
                    text.push_str(s.trim_end());
                    text.push('\n');
                }
                // Verify we reached the custom screen mode (bit 1 of ula_ctrl cleared)
                assert_eq!(
                    snap.end_ula_ctrl & 0x02,
                    0,
                    "Expected custom screen mode by frame 80, got ula_ctrl=0x{:02X}\nScreen:\n{}",
                    snap.end_ula_ctrl,
                    text
                );
                assert!(
                    !snap.video_log.is_empty(),
                    "Expected mid-frame ULA/palette splits in video_log"
                );
                return false;
            }
            true
        });
        run_revs(Track::Silverstone, &data, Some(cb));
    }
}
