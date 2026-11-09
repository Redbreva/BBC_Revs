"""
Procedural 1985 BBC Micro SN76489 Sound Chip Synthesiser for Acornsoft REVS.

Generates authentic square-wave & LFSR noise waveforms in memory matching
BBC Model B Revs (`MakeSound`, `UpdateEngineSound` in Mark Moxon's disassembly):
- Formula 3 Engine Note across 32 discrete RPM bands (1,100 RPM idle throb up to
  8,600 RPM redline scream, with seamless channel cross-updating).
- Tyre Skid Squeal (SN76489 high-frequency modulated square + white noise).
- Silverstone Kerb Rumble & Grass Verge Rumble.
- Starter Motor ('T' key), Gear Shift, Wheel-to-Wheel Shunt, Starting Grid Lights,
  and Lap Timer Chime.
"""

from __future__ import annotations
import array
import math
import random
from typing import Dict, List, Optional
import pygame


class BBCSoundSystem:
    """Synthesises and plays BBC Model B SN76489 sound effects for REVS."""

    SAMPLE_RATE = 22050
    NUM_RPM_BANDS = 28

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self.volume: float = 0.65
        self.hires_mode: bool = False
        self.ready = False
        self._sounds: Dict[str, pygame.mixer.Sound] = {}
        self._engine_bands_bbc: List[pygame.mixer.Sound] = []
        self._engine_bands_hires: List[pygame.mixer.Sound] = []
        self._engine_channel: Optional[pygame.mixer.Channel] = None
        self._current_band_idx: int = -1
        self._skid_cooldown: float = 0.0
        self._kerb_cooldown: float = 0.0

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=self.SAMPLE_RATE, size=-16, channels=1, buffer=512)
            pygame.mixer.set_num_channels(8)
            self._engine_channel = pygame.mixer.Channel(0)
            self.ready = True
            self._build_all_sounds()
        except Exception:
            self.ready = False

    def _make_sound(self, samples: array.array) -> pygame.mixer.Sound:
        return pygame.mixer.Sound(buffer=samples.tobytes())

    def _synth_engine_loop_hires(self, rpm: float, actual_rpm: float = 0.0) -> pygame.mixer.Sound:
        """
        Synthesise a realistic, full-throated Formula 3 racing engine loop:
        - Pitch scaled smoothly between 1,100 RPM idle and a comfortable 7,000 RPM ceiling.
        - Asymmetric combustion expansion pressure wave with exponential decay.
        - Physical 4-cylinder firing imbalance (slight pulse-to-pulse variation).
        - Rich 2nd, 3rd, 4th, and 6th acoustic exhaust pipe resonances.
        - 380 Hz Helmholtz intake manifold resonance (throaty induction roar).
        - Half-engine-speed camshaft/valvetrain mechanical whir.
        - Open-pipe acoustic exhaust waveshaping (aggressive rasp & snarl without buzzer edges).
        """
        if actual_rpm <= 0.0:
            actual_rpm = rpm
        base_freq = max(36.0, (rpm / 60.0) * 2.0)
        crank_freq = rpm / 60.0
        cycles = max(6, int(round(base_freq * 0.22)))
        num_samples = max(256, int(round((cycles / base_freq) * self.SAMPLE_RATE)))
        buf = array.array("h", [0] * num_samples)
        rng = random.Random(int(rpm * 37))
        dt = 1.0 / self.SAMPLE_RATE

        for i in range(num_samples):
            t = i * dt
            phase_fire = (i * cycles) / num_samples
            p_rad = 2.0 * math.pi * phase_fire

            # 4 distinct cylinder pulses with slight individual timing and amplitude imbalance
            cyl_idx = int(phase_fire * 2.0) % 4
            cyl_amp = (1.00, 0.95, 1.04, 0.97)[cyl_idx]

            # Asymmetric combustion pulse: sharp shockwave front followed by resonant pipe decay
            tau = p_rad % math.pi
            pulse = math.exp(-2.2 * tau) * math.sin(tau) * cyl_amp

            # F3 acoustic harmonics:
            # 1st order: primary firing pulse
            h1 = math.sin(p_rad) * 0.55
            # 2nd order: 16-valve breathing & 4-into-2 exhaust manifold merge
            h2 = math.sin(p_rad * 2.0 + 0.40) * 0.42
            # 3rd order: exhaust collector pipe reflection
            h3 = math.sin(p_rad * 3.0 + 0.85) * 0.30
            # 4th & 6th orders: high-RPM metallic bite
            h4 = math.sin(p_rad * 4.0 + 1.25) * 0.20
            h6 = math.sin(p_rad * 6.0 + 0.35) * 0.12

            # Crankshaft & camshaft mechanical rotation (half-speed 4-stroke cycle whir)
            p_crank = 2.0 * math.pi * crank_freq * t
            cam_whir = math.sin(p_crank) * 0.14 + math.sin(p_crank * 0.5) * 0.10

            # 380 Hz Helmholtz intake resonance (deep induction honk)
            intake_res = math.sin(2.0 * math.pi * 380.0 * t) * math.exp(-2.0 * (p_rad % math.pi)) * 0.22

            # Exhaust gas turbulence / raw flow rasp
            turb = (rng.random() - 0.5) * 0.14

            raw = pulse * 0.75 + h1 + h2 + h3 + h4 + h6 + cam_whir + intake_res + turb

            # Megaphone exhaust waveshaping (warm tape/tube saturation, rasp without chip buzz)
            dist = math.tanh(raw * 1.6)

            # Staccato ignition cut rev-limiter when actual car engine is at redline (8,400+ RPM)
            if actual_rpm >= 8400.0 and ((i // 140) % 2 == 0):
                dist *= 0.12

            buf[i] = int(max(-32767, min(32767, dist * 0.58 * 32767)))
        return self._make_sound(buf)

    def _synth_engine_loop_bbc(self, rpm: float) -> pygame.mixer.Sound:
        """
        Synthesise a seamless looping SN76489 4-cylinder Formula 3 exhaust pulse
        at the given RPM (combining fundamental firing frequency, 2nd harmonic, and
        subtle LFSR valve noise).
        """
        # 4-cylinder 4-stroke firing frequency = (RPM / 60) * 2
        base_freq = max(36.0, (rpm / 60.0) * 2.0)
        # Choose an exact integer number of cycles (~0.18s) so loop is click-free
        cycles = max(6, int(round(base_freq * 0.18)))
        num_samples = max(256, int(round((cycles / base_freq) * self.SAMPLE_RATE)))
        buf = array.array("h", [0] * num_samples)
        rng = random.Random(int(rpm))
        noise_val = 1.0
        duty = 0.36 if rpm < 4500 else 0.44

        for i in range(num_samples):
            phase1 = (i * cycles) / num_samples
            p1 = phase1 % 1.0
            sq1 = 1.0 if p1 < duty else -1.0
            # Octave harmonic + sub-octave rumble (BBC 3-channel chorded engine trick)
            p2 = (phase1 * 2.0) % 1.0
            sq2 = 1.0 if p2 < 0.5 else -1.0
            p_sub = (phase1 * 0.5) % 1.0
            sq_sub = 1.0 if p_sub < 0.4 else -1.0

            if i % 6 == 0:
                noise_val = 1.0 if rng.random() > 0.5 else -1.0

            # Rev limiter stutter above 8,400 RPM
            if rpm >= 8400 and ((i // 180) % 2 == 0):
                sig = noise_val * 0.25
            else:
                sig = sq1 * 0.52 + sq2 * 0.26 + sq_sub * 0.14 + noise_val * 0.08

            buf[i] = int(max(-32767, min(32767, sig * 0.22 * 32767)))
        return self._make_sound(buf)

    def _synth_sweep(
        self,
        f_start: float,
        f_end: float,
        duration: float,
        volume: float = 0.32,
        mod_hz: float = 0.0,
        mod_depth: float = 0.0,
        noise_mix: float = 0.0,
    ) -> pygame.mixer.Sound:
        num = int(self.SAMPLE_RATE * duration)
        buf = array.array("h", [0] * num)
        phase = 0.0
        rng = random.Random(1985)
        noise_val = 1.0
        for i in range(num):
            t = i / max(1, num - 1)
            env = 1.0 - t * 0.80
            freq = f_start + (f_end - f_start) * t
            if mod_hz > 0.0:
                freq += math.sin(2.0 * math.pi * mod_hz * (i / self.SAMPLE_RATE)) * mod_depth
            phase += freq / self.SAMPLE_RATE
            sq = 1.0 if (phase % 1.0) < 0.5 else -1.0
            if noise_mix > 0.0:
                if i % 5 == 0:
                    noise_val = 1.0 if rng.random() > 0.5 else -1.0
                sig = sq * (1.0 - noise_mix) + noise_val * noise_mix
            else:
                sig = sq
            buf[i] = int(max(-32767, min(32767, sig * env * volume * 32767)))
        return self._make_sound(buf)

    def _synth_noise(
        self,
        duration: float,
        volume: float = 0.35,
        hold_ratio: int = 10,
        pitch_drop: bool = True,
    ) -> pygame.mixer.Sound:
        num = int(self.SAMPLE_RATE * duration)
        buf = array.array("h", [0] * num)
        rng = random.Random(6502)
        val = 1.0
        for i in range(num):
            t = i / max(1, num - 1)
            step = hold_ratio + (int(t * 20) if pitch_drop else 0)
            if i % max(1, step) == 0:
                val = 1.0 if rng.random() > 0.5 else -1.0
            env = (1.0 - t) ** 1.3
            buf[i] = int(val * env * volume * 32767)
        return self._make_sound(buf)

    def _build_all_sounds(self) -> None:
        # 28 Engine RPM bands from 1,100 RPM to 8,600 RPM (both BBC Mode & Hi-Res Mode)
        # Note: In Hi-Res Mode, the acoustic pitch ceiling is capped at 7,000 RPM equivalent
        # and scaled smoothly from idle (1,100 RPM) up to redline (8,600 RPM)
        self._engine_bands_bbc.clear()
        self._engine_bands_hires.clear()
        for i in range(self.NUM_RPM_BANDS):
            frac = i / max(1, self.NUM_RPM_BANDS - 1)
            rpm_bbc = 1100.0 + frac * 7500.0
            # Scale pitch linearly from 1,100 RPM idle up to 7,000 RPM ceiling at redline
            rpm_hires = 1100.0 + frac * (7000.0 - 1100.0)
            self._engine_bands_bbc.append(self._synth_engine_loop_bbc(rpm_bbc))
            self._engine_bands_hires.append(self._synth_engine_loop_hires(rpm_hires, actual_rpm=rpm_bbc))

        self._sounds["starter"] = self._synth_sweep(140.0, 290.0, 0.26, volume=0.32, mod_hz=16.0, mod_depth=45.0, noise_mix=0.35)
        self._sounds["shift"] = self._synth_noise(0.045, volume=0.22, hold_ratio=9, pitch_drop=False)
        self._sounds["skid"] = self._synth_sweep(1420.0, 1180.0, 0.09, volume=0.22, mod_hz=38.0, mod_depth=90.0, noise_mix=0.45)
        self._sounds["kerb"] = self._synth_sweep(95.0, 75.0, 0.055, volume=0.28, noise_mix=0.40)
        self._sounds["grass"] = self._synth_noise(0.065, volume=0.22, hold_ratio=14, pitch_drop=False)
        self._sounds["collision"] = self._synth_noise(0.32, volume=0.46, hold_ratio=7, pitch_drop=True)
        self._sounds["beep"] = self._synth_sweep(1046.5, 1046.5, 0.07, volume=0.26)
        self._sounds["start_red"] = self._synth_sweep(523.25, 523.25, 0.18, volume=0.30)
        self._sounds["start_go"] = self._synth_sweep(1046.5, 1046.5, 0.38, volume=0.34)
        self._sounds["lap_chime"] = self._synth_sweep(784.0, 1568.0, 0.24, volume=0.28)

    def set_hires_mode(self, enabled: bool) -> None:
        """Switch between authentic SN76489 BBC engine audio and Hi-Res acoustic engine audio."""
        if self.hires_mode != enabled:
            self.hires_mode = enabled
            # Cross-update active engine loop to new bank immediately if playing
            if self.ready and self._engine_channel is not None and self._current_band_idx >= 0:
                banks = self._engine_bands_hires if self.hires_mode else self._engine_bands_bbc
                if self._current_band_idx < len(banks):
                    self._engine_channel.play(banks[self._current_band_idx], loops=-1)

    def update_engine_sound(self, engine_running: bool, rpm: float, throttle: float, dt: float) -> None:
        """Update continuous Formula 3 engine audio channel."""
        self._skid_cooldown = max(0.0, self._skid_cooldown - dt)
        self._kerb_cooldown = max(0.0, self._kerb_cooldown - dt)

        if not self.ready or self._engine_channel is None:
            return
        if not self.enabled or not engine_running or rpm < 200.0:
            if self._engine_channel.get_busy():
                self._engine_channel.stop()
            self._current_band_idx = -1
            return

        norm = max(0.0, min(1.0, (rpm - 1100.0) / 7500.0))
        band_idx = int(round(norm * (self.NUM_RPM_BANDS - 1)))
        vol = self.volume * (0.55 + 0.45 * throttle)
        self._engine_channel.set_volume(vol)

        if band_idx != self._current_band_idx or not self._engine_channel.get_busy():
            self._current_band_idx = band_idx
            banks = self._engine_bands_hires if self.hires_mode else self._engine_bands_bbc
            self._engine_channel.play(banks[band_idx], loops=-1)

    def stop_engine(self) -> None:
        if self.ready and self._engine_channel is not None:
            try:
                self._engine_channel.stop()
            except Exception:
                pass
            self._current_band_idx = -1

    def play(self, name: str) -> None:
        if not self.enabled or not self.ready:
            return
        if name == "skid":
            if self._skid_cooldown > 0.0:
                return
            self._skid_cooldown = 0.075
        elif name in ("kerb", "grass"):
            if self._kerb_cooldown > 0.0:
                return
            self._kerb_cooldown = 0.05

        snd = self._sounds.get(name)
        if snd is not None:
            try:
                snd.set_volume(self.volume)
                snd.play()
            except Exception:
                pass
