//! Core 6502 machine state and arithmetic/flag helpers for Acornsoft REVS.
//!
//! Mirrors Python's `G` class in `PYTHON/revs/harness.py` so that every
//! transliterated routine reproduces the exact 6502 register and flag semantics.

use crate::code_vars::CodeVars;
use crate::track_symbols::Track;

/// Hardware / MOS call event recorded or handled by the host.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MosEvent {
    Osbyte { a: u8, x: u8, y: u8 },
    Osword { a: u8, x: u8, y: u8, block: [u8; 16] },
    Oswrch { a: u8 },
    SheilaRead { reg: u8 },
    SheilaWrite { reg: u8, val: u8 },
}

/// Unwind payload used by `GameState::jump` (e.g. `JMP MainLoop` from `RestartGame`).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct JumpTarget {
    pub addr: usize,
    pub s: u8,
}

/// Complete state passed to every transliterated REVS routine.
pub struct GameState {
    /// 64K BBC Micro main memory.
    pub m: [u8; 65536],
    /// 64K screen/shadow buffer (matches Python's `g.scr`).
    pub scr: [u8; 65536],
    /// Self-modifying code operands extracted into typed fields.
    pub cv: CodeVars,

    // 6502 registers
    pub a: u8,
    pub x: u8,
    pub y: u8,
    pub s: u8,

    // 6502 processor status flags
    pub c: bool,
    pub z: bool,
    pub n: bool,
    pub v: bool,
    pub i: bool,
    pub d: bool,

    /// Current upper-memory/screen page or bank selector if used.
    pub up: u8,

    /// Loaded track (Silverstone or one of the 5 extra tracks).
    pub track: Track,

    /// Optional log of MOS / SHEILA calls (useful for testing and sound/OS integration).
    pub mos_log: Vec<MosEvent>,
    pub record_mos: bool,

    /// Optional host hooks for polling wait points and OSRDCH.
    pub wait_hook: Option<fn(&mut GameState, usize)>,
    pub osrdch_hook: Option<fn(&mut GameState)>,

    /// Optional BBC Micro hardware / MOS host.
    pub host: Option<Box<crate::machine::BbcHost>>,

    /// Structured scene recorded during each driving-loop pass (for F12 Hi-Res).
    pub scene: crate::scene::Scene,
    pub scene_shown: crate::scene::Scene,

    /// Hardware reads to replay (the routine replay check, src/replay.rs).
    pub replay_mos: Option<std::collections::VecDeque<(u8, Vec<u8>)>>,
    /// Set when a replayed routine made a different MOS call from the recording.
    pub replay_mismatch: Option<String>,
}

impl Default for GameState {
    fn default() -> Self {
        Self::new()
    }
}

impl GameState {
    pub fn new() -> Self {
        Self {
            m: [0u8; 65536],
            scr: [0u8; 65536],
            cv: CodeVars::default(),
            a: 0,
            x: 0,
            y: 0,
            s: 0xFF,
            c: false,
            z: false,
            n: false,
            v: false,
            i: false,
            d: false,
            up: 0,
            track: Track::Silverstone,
            mos_log: Vec::new(),
            record_mos: false,
            wait_hook: None,
            osrdch_hook: None,
            host: None,
            scene: crate::scene::Scene::default(),
            scene_shown: crate::scene::Scene::default(),
            replay_mos: None,
            replay_mismatch: None,
        }
    }

    /// Update N and Z flags from `value` and return `value`.
    #[inline]
    pub fn nz(&mut self, value: u8) -> u8 {
        self.z = value == 0;
        self.n = (value & 0x80) != 0;
        value
    }

    /// 6502 CMP / CPX / CPY: sets C, Z, N for `reg - value`.
    #[inline]
    pub fn cmp(&mut self, reg: u8, value: u8) {
        let t = (reg as i16) - (value as i16);
        self.c = t >= 0;
        self.nz((t & 0xFF) as u8);
    }

    /// 6502 ADC (binary mode): `a + value + C`, updating C, Z, N, V.
    #[inline]
    pub fn adc(&mut self, a: u8, value: u8) -> u8 {
        let t = (a as u16) + (value as u16) + (self.c as u16);
        let r = (t & 0xFF) as u8;
        self.v = ((!(a ^ value) & (a ^ r)) & 0x80) != 0;
        self.c = (t >> 8) != 0;
        self.nz(r)
    }

    /// 6502 SBC (binary mode): `a - value - (1 - C)`, updating C, Z, N, V.
    #[inline]
    pub fn sbc(&mut self, a: u8, value: u8) -> u8 {
        self.adc(a, value ^ 0xFF)
    }

    /// 6502 ADC (NMOS decimal mode): `a + value + C` in BCD with NMOS flag behaviour.
    pub fn adc_decimal(&mut self, a: u8, value: u8) -> u8 {
        let c_in = self.c as u16;
        let mut lo = (a as u16 & 0x0F) + (value as u16 & 0x0F) + c_in;
        if lo > 9 {
            lo += 6;
        }
        let mut t = (a as u16 & 0xF0)
            + (value as u16 & 0xF0)
            + if lo > 15 { 0x10 } else { 0 }
            + (lo & 0x0F);
        self.z = ((a as u16 + value as u16 + c_in) & 0xFF) == 0;
        self.n = ((t >> 7) & 1) != 0;
        self.v = ((!(a as u16 ^ value as u16) & (a as u16 ^ t)) & 0x80) != 0;
        if t > 0x9F {
            t += 0x60;
        }
        self.c = t > 0xFF;
        (t & 0xFF) as u8
    }

    /// 6502 SBC (NMOS decimal mode): `a - value - (1 - C)` in BCD with NMOS flag behaviour.
    pub fn sbc_decimal(&mut self, a: u8, value: u8) -> u8 {
        let carry = self.c as i16;
        self.sbc(a, value);
        let mut lo = (a as i16 & 0x0F) - (value as i16 & 0x0F) - 1 + carry;
        let mut hi = (a as i16 >> 4) - (value as i16 >> 4);
        if lo < 0 {
            lo -= 6;
            hi -= 1;
        }
        if hi < 0 {
            hi -= 6;
        }
        (((hi << 4) | (lo & 0x0F)) & 0xFF) as u8
    }

    /// 6502 ASL: shift left 1 bit, bit 7 -> C, updates N, Z.
    #[inline]
    pub fn asl(&mut self, value: u8) -> u8 {
        self.c = (value >> 7) != 0;
        self.nz(value << 1)
    }

    /// 6502 LSR: shift right 1 bit, bit 0 -> C, updates N (0), Z.
    #[inline]
    pub fn lsr(&mut self, value: u8) -> u8 {
        self.c = (value & 1) != 0;
        self.nz(value >> 1)
    }

    /// 6502 ROL: rotate left through C, updates C, N, Z.
    #[inline]
    pub fn rol(&mut self, value: u8) -> u8 {
        let t = ((value as u16) << 1) | (self.c as u16);
        self.c = (t >> 8) != 0;
        self.nz((t & 0xFF) as u8)
    }

    /// 6502 ROR: rotate right through C, updates C, N, Z.
    #[inline]
    pub fn ror(&mut self, value: u8) -> u8 {
        let t = (value as u16) | ((self.c as u16) << 8);
        self.c = (t & 1) != 0;
        self.nz((t >> 1) as u8)
    }

    /// 6502 BIT: N = bit 7 of `value`, V = bit 6 of `value`, Z = `(a & value) == 0`.
    #[inline]
    pub fn bit(&mut self, a: u8, value: u8) {
        self.n = (value >> 7) != 0;
        self.v = ((value >> 6) & 1) != 0;
        self.z = (a & value) == 0;
    }

    /// 6502 INC / INX / INY: wrapping increment, updates N, Z.
    #[inline]
    pub fn inc(&mut self, value: u8) -> u8 {
        self.nz(value.wrapping_add(1))
    }

    /// 6502 DEC / DEX / DEY: wrapping decrement, updates N, Z.
    #[inline]
    pub fn dec(&mut self, value: u8) -> u8 {
        self.nz(value.wrapping_sub(1))
    }

    /// Save (C, Z, N, V) flags (matches Python's `g.php()`).
    #[inline]
    pub fn php(&self) -> (bool, bool, bool, bool) {
        (self.c, self.z, self.n, self.v)
    }

    /// Restore (C, Z, N, V) flags (matches Python's `g.plp()`).
    #[inline]
    pub fn plp(&mut self, saved: (bool, bool, bool, bool)) {
        (self.c, self.z, self.n, self.v) = saved;
    }

    /// Read a byte from program/track code, accounting for patched track code bytes.
    #[inline]
    pub fn code(&self, addr: usize) -> u8 {
        *self.cv.track_code.get(&addr).unwrap_or(&self.m[addr])
    }

    /// Read a little-endian 16-bit word from program/track code.
    #[inline]
    pub fn code16(&self, addr: usize) -> u16 {
        (self.code(addr) as u16) | ((self.code(addr + 1) as u16) << 8)
    }

    /// Patch a byte in track code (matches Python's `g.patch`).
    #[inline]
    pub fn patch(&mut self, addr: usize, byte: u8) {
        self.cv.track_code.insert(addr, byte);
    }

    /// Simulate a 6502 JSR stack-pointer adjustment around a routine call.
    #[inline]
    pub fn jsr(&mut self, f: fn(&mut GameState)) {
        self.s = self.s.wrapping_sub(2);
        f(self);
        self.s = self.s.wrapping_add(2);
    }

    /// Call `default_fn` via `jsr`, or the patched extra-track routine if `site_addr` was patched.
    #[inline]
    pub fn jsr_site(&mut self, site_addr: usize, default_fn: fn(&mut GameState)) {
        if self.track != Track::Silverstone && self.code(site_addr) == 0x20 {
            let target = self.code16(site_addr + 1) as usize;
            if let Some(track_fn) = crate::game::extra_tracks::routine_at(self.track, target) {
                self.jsr(track_fn);
                return;
            }
        }
        self.jsr(default_fn);
    }

    /// The next recorded MOS call's results (the routine replay check).
    fn replay_take(&mut self, kind: u8, what: &str) -> Vec<u8> {
        let next = self.replay_mos.as_mut().and_then(|q| q.pop_front());
        match next {
            Some((k, v)) if k == kind => v,
            other => {
                self.replay_mismatch.get_or_insert(format!(
                    "{what} where Python made {}",
                    other.map_or("no call".to_string(), |(k, _)| format!("call kind {k}"))
                ));
                Vec::new()
            }
        }
    }

    /// BBC MOS OSBYTE call (`A`, `X`, `Y`).
    pub fn osbyte(&mut self) {
        if self.record_mos {
            self.mos_log.push(MosEvent::Osbyte {
                a: self.a,
                x: self.x,
                y: self.y,
            });
        }
        if self.replay_mos.is_some() {
            let r = self.replay_take(2, "osbyte");
            if r.len() == 3 {
                self.x = r[0];
                self.y = r[1];
                self.c = r[2] != 0;
            }
            return;
        }
        if let Some(mut h) = self.host.take() {
            h.osbyte(self);
            self.host = Some(h);
            crate::machine::host_advance(self, 80);
        }
    }

    /// BBC MOS OSWORD call (`A`, parameter block at `(Y << 8) | X`).
    pub fn osword(&mut self) {
        if self.record_mos {
            let addr = ((self.y as usize) << 8) | (self.x as usize);
            let mut block = [0u8; 16];
            for (idx, b) in block.iter_mut().enumerate() {
                *b = self.m[(addr + idx) & 0xFFFF];
            }
            self.mos_log.push(MosEvent::Osword {
                a: self.a,
                x: self.x,
                y: self.y,
                block,
            });
        }
        if self.replay_mos.is_some() {
            let r = self.replay_take(3, "osword");
            if r.first() != Some(&self.a) {
                self.replay_mismatch.get_or_insert(format!("OSWORD {} where Python made {:?}", self.a, r.first()));
            }
            let addr = ((self.y as usize) << 8) | (self.x as usize);
            for (i, &b) in r.iter().skip(1).enumerate() {
                self.m[(addr + i) & 0xFFFF] = b;
            }
            return;
        }
        if let Some(mut h) = self.host.take() {
            h.osword(self);
            self.host = Some(h);
            crate::machine::host_advance(self, 200);
        }
    }

    /// BBC MOS OSWRCH call (write character in `A`).
    pub fn oswrch(&mut self) {
        if self.record_mos {
            self.mos_log.push(MosEvent::Oswrch { a: self.a });
        }
        if self.replay_mos.is_some() {
            let r = self.replay_take(4, "oswrch");
            if r.first() != Some(&self.a) {
                self.replay_mismatch.get_or_insert(format!("OSWRCH {} where Python wrote {:?}", self.a, r.first()));
            }
            return;
        }
        if let Some(mut h) = self.host.take() {
            h.oswrch(self);
            self.host = Some(h);
            crate::machine::host_advance(self, 300);
        }
    }

    /// Read a hardware register in SHEILA (`&FE00 + reg`).
    pub fn sheila(&mut self, reg: u8) -> u8 {
        if self.record_mos {
            self.mos_log.push(MosEvent::SheilaRead { reg });
        }
        if self.replay_mos.is_some() {
            return self.replay_take(1, "sheila").first().copied().unwrap_or(0);
        }
        if let Some(mut h) = self.host.take() {
            let v = h.sheila_read(self, reg);
            self.host = Some(h);
            return v;
        }
        0
    }

    /// Write a hardware register in SHEILA (`&FE00 + reg`).
    pub fn sheila_write(&mut self, reg: u8, val: u8) {
        if self.record_mos {
            self.mos_log.push(MosEvent::SheilaWrite { reg, val });
        }
        if self.replay_mos.is_some() {
            let r = self.replay_take(5, "sheila write");
            if r != [reg, val] {
                self.replay_mismatch.get_or_insert(format!("SHEILA write {reg:02X}={val:02X} where Python wrote {r:02X?}"));
            }
            return;
        }
        if let Some(mut h) = self.host.take() {
            h.sheila_write(self, reg, val);
            self.host = Some(h);
        }
    }

    /// Yield/poll point matching Python's `yield addr`.
    #[inline]
    pub fn wait(&mut self, addr: usize) {
        if let Some(f) = self.wait_hook {
            f(self, addr);
        } else if self.host.is_some() {
            crate::machine::host_wait(self, addr);
        }
    }

    /// BBC MOS OSRDCH call (wait for key, returning character in `A` and Escape in `C`).
    #[inline]
    pub fn osrdch(&mut self) {
        if let Some(f) = self.osrdch_hook {
            f(self);
        } else if self.host.is_some() {
            crate::machine::host_osrdch(self);
        } else {
            self.c = false;
            self.a = 0;
        }
    }

    /// Non-returning jump (e.g. `JMP MainLoop`) that unwinds the Rust call stack.
    pub fn jump(&mut self, addr: usize, s: u8) -> ! {
        self.s = s;
        std::panic::panic_any(JumpTarget { addr, s });
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_adc_sbc_flags() {
        let mut g = GameState::new();
        g.c = false;
        assert_eq!(g.adc(0x50, 0x50), 0xA0);
        assert!(!g.c);
        assert!(g.v);
        assert!(g.n);
        assert!(!g.z);

        g.c = true;
        assert_eq!(g.adc(0xFF, 0x00), 0x00);
        assert!(g.c);
        assert!(!g.v);
        assert!(!g.n);
        assert!(g.z);

        g.c = true;
        assert_eq!(g.sbc(0x50, 0x20), 0x30);
        assert!(g.c);
        assert!(!g.v);
        assert!(!g.n);
        assert!(!g.z);

        g.c = true;
        assert_eq!(g.sbc(0x80, 0x01), 0x7F);
        assert!(g.c);
        assert!(g.v);
        assert!(!g.n);
        assert!(!g.z);
    }

    #[test]
    fn test_decimal_mode() {
        let mut g = GameState::new();
        g.c = false;
        assert_eq!(g.adc_decimal(0x19, 0x01), 0x20);
        assert!(!g.c);

        g.c = false;
        assert_eq!(g.adc_decimal(0x99, 0x01), 0x00);
        assert!(g.c);
        assert!(!g.z); // NMOS 6502 Z reflects binary sum 0x99 + 0x01 = 0x9A != 0

        g.c = true;
        assert_eq!(g.sbc_decimal(0x20, 0x01), 0x19);
        assert!(g.c);

        g.c = true;
        assert_eq!(g.sbc_decimal(0x00, 0x01), 0x99);
        assert!(!g.c);
    }

    #[test]
    fn test_shifts_rotates_cmp_bit() {
        let mut g = GameState::new();
        assert_eq!(g.asl(0x81), 0x02);
        assert!(g.c);
        assert!(!g.n);
        assert!(!g.z);

        assert_eq!(g.lsr(0x01), 0x00);
        assert!(g.c);
        assert!(g.z);
        assert!(!g.n);

        g.c = true;
        assert_eq!(g.rol(0x80), 0x01);
        assert!(g.c);

        g.c = true;
        assert_eq!(g.ror(0x02), 0x81);
        assert!(!g.c);
        assert!(g.n);

        g.cmp(0x10, 0x20);
        assert!(!g.c);
        assert!(g.n);
        assert!(!g.z);

        g.bit(0x0F, 0xC0);
        assert!(g.n);
        assert!(g.v);
        assert!(g.z);
    }
}
