//! Authentic 1985 BBC Micro SN76489 Sound Chip Synthesiser for REVS.
//!
//! Generates authentic square-wave & LFSR noise waveforms in memory matching
//! BBC Model B Revs (`MakeSound`, `UpdateEngineSound` in Mark Moxon's disassembly):
//! - Formula 3 Engine Note across 28 discrete RPM bands (1,100 RPM idle throb up to
//!   8,600 RPM redline scream, with seamless channel cross-updating).
//! - Tyre Skid Squeal (SN76489 high-frequency modulated square + noise).
//! - Silverstone Kerb Rumble & Grass Verge Rumble.
//! - Starter Motor ('T' key), Gear Shift, Wheel-to-Wheel Shunt, Starting Grid Lights,
//!   and Lap Timer Chime.

use std::collections::HashMap;
use std::f64::consts::PI;

#[cfg(target_os = "macos")]
extern "C" {
    fn revs_audio_register(sound_id: i32, wav_data: *const u8, wav_len: i32, looping: i32);
    fn revs_audio_play(sound_id: i32, volume: f32);
    fn revs_audio_set_volume(sound_id: i32, volume: f32);
    fn revs_audio_is_playing(sound_id: i32) -> i32;
    fn revs_audio_stop(sound_id: i32);
}

pub struct BBCSoundSystem {
    pub enabled: bool,
    pub volume: f32,
    pub hires_mode: bool,
    sound_ids: HashMap<&'static str, i32>,
    current_band_idx: i32,
    skid_cooldown: f64,
    kerb_cooldown: f64,
}

impl BBCSoundSystem {
    pub const SAMPLE_RATE: u32 = 22050;
    pub const NUM_RPM_BANDS: usize = 28;
    pub const HIRES_RPM_OFFSET: i32 = 38;

    pub fn new(enabled: bool) -> Self {
        let mut sys = Self {
            enabled,
            volume: 0.65,
            hires_mode: false,
            sound_ids: HashMap::new(),
            current_band_idx: -1,
            skid_cooldown: 0.0,
            kerb_cooldown: 0.0,
        };
        if enabled {
            sys.build_all_sounds();
        }
        sys
    }

    fn register(&mut self, name: &'static str, id: i32, wav_bytes: &[u8], looping: bool) {
        self.sound_ids.insert(name, id);
        #[cfg(target_os = "macos")]
        unsafe {
            revs_audio_register(
                id,
                wav_bytes.as_ptr(),
                wav_bytes.len() as i32,
                if looping { 1 } else { 0 },
            );
        }
    }

    fn build_all_sounds(&mut self) {
        // 28 Engine RPM bands (ids 0..27 for BBC Mode, ids 38..65 for Hi-Res Mode), looping
        // Note: In Hi-Res Mode, the acoustic pitch ceiling is capped at 7,000 RPM equivalent
        // and scaled smoothly from idle (1,100 RPM) up to redline (8,600 RPM).
        for i in 0..Self::NUM_RPM_BANDS {
            let frac = i as f64 / (Self::NUM_RPM_BANDS - 1).max(1) as f64;
            let rpm_bbc = 1100.0 + frac * 7500.0;
            let rpm_hires = 1100.0 + frac * (7000.0 - 1100.0);

            let wav_bbc = Self::synth_engine_loop_bbc(rpm_bbc);
            let id_bbc = i as i32;
            #[cfg(target_os = "macos")]
            unsafe {
                revs_audio_register(id_bbc, wav_bbc.as_ptr(), wav_bbc.len() as i32, 1);
            }

            let wav_hires = Self::synth_engine_loop_hires(rpm_hires, rpm_bbc);
            let id_hires = Self::HIRES_RPM_OFFSET + i as i32;
            #[cfg(target_os = "macos")]
            unsafe {
                revs_audio_register(id_hires, wav_hires.as_ptr(), wav_hires.len() as i32, 1);
            }
        }

        // Procedural SFX (ids 28..37)
        let sfx_starter = Self::synth_sweep(140.0, 290.0, 0.26, 0.32, 16.0, 45.0, 0.35);
        self.register("starter", 28, &sfx_starter, false);

        let sfx_shift = Self::synth_noise(0.045, 0.22, 9, false);
        self.register("shift", 29, &sfx_shift, false);

        let sfx_skid = Self::synth_sweep(1420.0, 1180.0, 0.09, 0.22, 38.0, 90.0, 0.45);
        self.register("skid", 30, &sfx_skid, false);

        let sfx_kerb = Self::synth_sweep(95.0, 75.0, 0.055, 0.28, 0.0, 0.0, 0.40);
        self.register("kerb", 31, &sfx_kerb, false);

        let sfx_grass = Self::synth_noise(0.065, 0.22, 14, false);
        self.register("grass", 32, &sfx_grass, false);

        let sfx_collision = Self::synth_noise(0.32, 0.46, 7, true);
        self.register("collision", 33, &sfx_collision, false);

        let sfx_beep = Self::synth_sweep(1046.5, 1046.5, 0.07, 0.26, 0.0, 0.0, 0.0);
        self.register("beep", 34, &sfx_beep, false);

        let sfx_start_red = Self::synth_sweep(523.25, 523.25, 0.18, 0.30, 0.0, 0.0, 0.0);
        self.register("start_red", 35, &sfx_start_red, false);

        let sfx_start_go = Self::synth_sweep(1046.5, 1046.5, 0.38, 0.34, 0.0, 0.0, 0.0);
        self.register("start_go", 36, &sfx_start_go, false);

        let sfx_lap_chime = Self::synth_sweep(784.0, 1568.0, 0.24, 0.28, 0.0, 0.0, 0.0);
        self.register("lap_chime", 37, &sfx_lap_chime, false);
    }

    pub fn play(&mut self, name: &str) {
        if !self.enabled {
            return;
        }
        if name == "skid" {
            if self.skid_cooldown > 0.0 {
                return;
            }
            self.skid_cooldown = 0.075;
        } else if name == "kerb" || name == "grass" {
            if self.kerb_cooldown > 0.0 {
                return;
            }
            self.kerb_cooldown = 0.05;
        }

        if let Some(&id) = self.sound_ids.get(name) {
            #[cfg(target_os = "macos")]
            unsafe {
                revs_audio_play(id, self.volume);
            }
        }
    }

    pub fn set_hires_mode(&mut self, enabled: bool) {
        if self.hires_mode != enabled {
            let old_id = self.active_engine_sound_id();
            self.hires_mode = enabled;
            #[cfg(target_os = "macos")]
            unsafe {
                if self.current_band_idx >= 0 {
                    if old_id >= 0 {
                        revs_audio_stop(old_id);
                    }
                    let new_id = self.active_engine_sound_id();
                    revs_audio_play(new_id, self.volume);
                }
            }
        }
    }

    #[inline]
    fn active_engine_sound_id(&self) -> i32 {
        if self.current_band_idx < 0 {
            -1
        } else if self.hires_mode {
            Self::HIRES_RPM_OFFSET + self.current_band_idx
        } else {
            self.current_band_idx
        }
    }

    pub fn update_engine_sound(&mut self, engine_running: bool, rpm: f64, throttle: f64, dt: f64) {
        self.skid_cooldown = (self.skid_cooldown - dt).max(0.0);
        self.kerb_cooldown = (self.kerb_cooldown - dt).max(0.0);

        if !self.enabled || !engine_running || rpm < 200.0 {
            self.stop_engine();
            return;
        }

        let norm = ((rpm - 1100.0) / 7500.0).clamp(0.0, 1.0);
        let band_idx = (norm * (Self::NUM_RPM_BANDS - 1) as f64).round() as i32;
        let vol = self.volume * (0.55 + 0.45 * throttle as f32);

        #[cfg(target_os = "macos")]
        unsafe {
            if band_idx != self.current_band_idx {
                let old_id = self.active_engine_sound_id();
                if old_id >= 0 {
                    revs_audio_stop(old_id);
                }
                self.current_band_idx = band_idx;
                let new_id = self.active_engine_sound_id();
                revs_audio_play(new_id, vol);
            } else {
                let id = self.active_engine_sound_id();
                if revs_audio_is_playing(id) == 0 {
                    revs_audio_play(id, vol);
                } else {
                    revs_audio_set_volume(id, vol);
                }
            }
        }
    }

    pub fn stop_engine(&mut self) {
        let id = self.active_engine_sound_id();
        if id >= 0 {
            #[cfg(target_os = "macos")]
            unsafe {
                revs_audio_stop(id);
            }
            self.current_band_idx = -1;
        }
    }

    fn pcm_to_wav(samples: &[i16]) -> Vec<u8> {
        let data_size = (samples.len() * 2) as u32;
        let file_size = 36 + data_size;
        let mut buf = Vec::with_capacity(44 + samples.len() * 2);
        buf.extend_from_slice(b"RIFF");
        buf.extend_from_slice(&file_size.to_le_bytes());
        buf.extend_from_slice(b"WAVE");
        buf.extend_from_slice(b"fmt ");
        buf.extend_from_slice(&16u32.to_le_bytes());
        buf.extend_from_slice(&1u16.to_le_bytes()); // PCM
        buf.extend_from_slice(&1u16.to_le_bytes()); // 1 channel (mono)
        buf.extend_from_slice(&Self::SAMPLE_RATE.to_le_bytes());
        buf.extend_from_slice(&(Self::SAMPLE_RATE * 2).to_le_bytes());
        buf.extend_from_slice(&2u16.to_le_bytes()); // block align
        buf.extend_from_slice(&16u16.to_le_bytes()); // 16-bit
        buf.extend_from_slice(b"data");
        buf.extend_from_slice(&data_size.to_le_bytes());
        for &s in samples {
            buf.extend_from_slice(&s.to_le_bytes());
        }
        buf
    }

    fn synth_engine_loop_hires(rpm: f64, actual_rpm: f64) -> Vec<u8> {
        let base_freq = 36.0_f64.max((rpm / 60.0) * 2.0);
        let crank_freq = rpm / 60.0;
        let cycles = 6.max((base_freq * 0.22).round() as i32);
        let num_samples = 256.max(((cycles as f64 / base_freq) * Self::SAMPLE_RATE as f64).round() as usize);
        let mut samples = Vec::with_capacity(num_samples);
        let dt = 1.0 / Self::SAMPLE_RATE as f64;

        let mut rng_state: u64 = (rpm as u64).wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);

        for i in 0..num_samples {
            let t = i as f64 * dt;
            let phase_fire = (i as f64 * cycles as f64) / num_samples as f64;
            let p_rad = 2.0 * PI * phase_fire;

            // 4 distinct cylinder pulses with slight individual timing and amplitude imbalance
            let cyl_idx = ((phase_fire * 2.0) as usize) % 4;
            let cyl_amp = [1.00, 0.95, 1.04, 0.97][cyl_idx];

            // Asymmetric combustion pulse: sharp shockwave front followed by resonant pipe decay
            let tau = p_rad % PI;
            let pulse = (-2.2 * tau).exp() * tau.sin() * cyl_amp;

            // F3 acoustic harmonics:
            // 1st order: primary firing pulse
            let h1 = p_rad.sin() * 0.55;
            // 2nd order: 16-valve breathing & 4-into-2 exhaust manifold merge
            let h2 = (p_rad * 2.0 + 0.40).sin() * 0.42;
            // 3rd order: exhaust collector pipe reflection
            let h3 = (p_rad * 3.0 + 0.85).sin() * 0.30;
            // 4th & 6th orders: high-RPM metallic bite
            let h4 = (p_rad * 4.0 + 1.25).sin() * 0.20;
            let h6 = (p_rad * 6.0 + 0.35).sin() * 0.12;

            // Crankshaft & camshaft mechanical rotation (half-speed 4-stroke cycle whir)
            let p_crank = 2.0 * PI * crank_freq * t;
            let cam_whir = p_crank.sin() * 0.14 + (p_crank * 0.5).sin() * 0.10;

            // 380 Hz Helmholtz intake resonance (deep induction honk)
            let intake_res = (2.0 * PI * 380.0 * t).sin() * (-2.0 * (p_rad % PI)).exp() * 0.22;

            // Exhaust gas turbulence / raw flow rasp
            rng_state = rng_state.wrapping_mul(6364136223846793005).wrapping_add(1);
            let n_u = (rng_state >> 32) as f64 / 4294967296.0;
            let turb = (n_u - 0.5) * 0.14;

            let raw = pulse * 0.75 + h1 + h2 + h3 + h4 + h6 + cam_whir + intake_res + turb;

            // Megaphone exhaust waveshaping (warm tape/tube saturation, rasp without chip buzz)
            let mut dist = (raw * 1.6).tanh();

            // Staccato ignition cut rev-limiter when car is actually at redline (8,400+ RPM)
            if actual_rpm >= 8400.0 && ((i / 140) % 2 == 0) {
                dist *= 0.12;
            }

            let s = (dist * 0.58 * 32767.0).clamp(-32767.0, 32767.0) as i16;
            samples.push(s);
        }
        Self::pcm_to_wav(&samples)
    }

    fn synth_engine_loop_bbc(rpm: f64) -> Vec<u8> {
        let base_freq = 36.0_f64.max((rpm / 60.0) * 2.0);
        let cycles = 6.max((base_freq * 0.18).round() as i32);
        let num_samples = 256.max(((cycles as f64 / base_freq) * Self::SAMPLE_RATE as f64).round() as usize);
        let mut samples = Vec::with_capacity(num_samples);
        let mut noise_val = 1.0_f64;
        let duty = if rpm < 4500.0 { 0.36 } else { 0.44 };

        // Deterministic pseudo-random seed based on RPM
        let mut rng_state: u64 = (rpm as u64).wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);

        for i in 0..num_samples {
            let phase1 = (i as f64 * cycles as f64) / num_samples as f64;
            let p1 = phase1 % 1.0;
            let sq1 = if p1 < duty { 1.0 } else { -1.0 };

            let p2 = (phase1 * 2.0) % 1.0;
            let sq2 = if p2 < 0.5 { 1.0 } else { -1.0 };

            let p_sub = (phase1 * 0.5) % 1.0;
            let sq_sub = if p_sub < 0.4 { 1.0 } else { -1.0 };

            if i % 6 == 0 {
                rng_state = rng_state.wrapping_mul(6364136223846793005).wrapping_add(1);
                noise_val = if (rng_state >> 32) & 1 == 1 { 1.0 } else { -1.0 };
            }

            let sig = if rpm >= 8400.0 && ((i / 180) % 2 == 0) {
                noise_val * 0.25
            } else {
                sq1 * 0.52 + sq2 * 0.26 + sq_sub * 0.14 + noise_val * 0.08
            };

            let s = (sig * 0.22 * 32767.0).clamp(-32767.0, 32767.0) as i16;
            samples.push(s);
        }
        Self::pcm_to_wav(&samples)
    }

    fn synth_sweep(
        f_start: f64,
        f_end: f64,
        duration: f64,
        volume: f64,
        mod_hz: f64,
        mod_depth: f64,
        noise_mix: f64,
    ) -> Vec<u8> {
        let num = (Self::SAMPLE_RATE as f64 * duration) as usize;
        let mut samples = Vec::with_capacity(num);
        let mut phase = 0.0_f64;
        let mut noise_val = 1.0_f64;
        let mut rng_state: u64 = 1985u64;

        for i in 0..num {
            let t = i as f64 / num.max(1) as f64;
            let env = 1.0 - t * 0.80;
            let mut freq = f_start + (f_end - f_start) * t;
            if mod_hz > 0.0 {
                freq += (2.0 * PI * mod_hz * (i as f64 / Self::SAMPLE_RATE as f64)).sin() * mod_depth;
            }
            phase += freq / Self::SAMPLE_RATE as f64;
            let sq = if (phase % 1.0) < 0.5 { 1.0 } else { -1.0 };

            let sig = if noise_mix > 0.0 {
                if i % 5 == 0 {
                    rng_state = rng_state.wrapping_mul(6364136223846793005).wrapping_add(1);
                    noise_val = if (rng_state >> 32) & 1 == 1 { 1.0 } else { -1.0 };
                }
                sq * (1.0 - noise_mix) + noise_val * noise_mix
            } else {
                sq
            };

            let s = (sig * env * volume * 32767.0).clamp(-32767.0, 32767.0) as i16;
            samples.push(s);
        }
        Self::pcm_to_wav(&samples)
    }

    fn synth_noise(duration: f64, volume: f64, hold_ratio: usize, pitch_drop: bool) -> Vec<u8> {
        let num = (Self::SAMPLE_RATE as f64 * duration) as usize;
        let mut samples = Vec::with_capacity(num);
        let mut val = 1.0_f64;
        let mut rng_state: u64 = 6502u64;

        for i in 0..num {
            let t = i as f64 / num.max(1) as f64;
            let step = hold_ratio + if pitch_drop { (t * 20.0) as usize } else { 0 };
            if i % step.max(1) == 0 {
                rng_state = rng_state.wrapping_mul(6364136223846793005).wrapping_add(1);
                val = if (rng_state >> 32) & 1 == 1 { 1.0 } else { -1.0 };
            }
            let env = (1.0 - t).powf(1.3);
            let s = (val * env * volume * 32767.0).clamp(-32767.0, 32767.0) as i16;
            samples.push(s);
        }
        Self::pcm_to_wav(&samples)
    }
}
