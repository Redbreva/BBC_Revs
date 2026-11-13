"""
The BBC Micro sound system as Revs uses it: the MOS SOUND and ENVELOPE
commands (OSWORD 7 and 8) driving an SN76489 (three square-wave channels and
one noise channel), played through the pygame mixer.

The game makes its sounds exactly as on the BBC (same OSWORD blocks); this
module is the "machine" on the other end of those calls.
"""

from __future__ import annotations

from array import array

import pygame

RATE = 22050
MASTER = 0.22


def _signed(v: int) -> int:
    return v - 256 if v & 0x80 else v


class _Channel:
    def __init__(self):
        self.queue: list[tuple[int, int, int]] = []     # (amplitude, pitch, duration)
        self.playing = False
        self.level = 0              # 0 (silent) .. 15 (loud), what the chip is given
        self.pitch = 0
        self.ticks_left = 0         # in 1/100 s; -1 = for ever
        self.env = None             # the 13 envelope parameters, or None
        self.env_amp = 0            # 0..126
        self.env_phase = 0          # 0 attack, 1 decay, 2 sustain, 3 release
        self.env_wait = 0
        self.env_section = 0
        self.env_steps = 0
        self.base_pitch = 0


class BBCSound:
    def __init__(self, enabled: bool = True):
        self.enabled = enabled and pygame.mixer.get_init() is not None
        self.ch = [_Channel() for _ in range(4)]
        self.envelopes: dict[int, list[int]] = {}
        self.cache: dict = {}
        self.current = [None] * 4
        self.mix = [pygame.mixer.Channel(i) for i in range(4)] if self.enabled else []
        self.muted: set[int] = set()        # channels kept silent (the Hi-Res engine replaces 0-2)

    def mute(self, channels: set[int]):
        """Keep these channels silent (the game still drives them), and
        let the others sound again."""
        self.muted = set(channels)
        for n in range(4):
            if n not in self.muted:
                self.current[n] = None      # (so it plays again if it should)
            self._update(n)

    # -------------------------------------------------------------- MOS calls

    def __call__(self, kind: str, data):
        if kind == "sound":
            self.sound(*data)
        elif kind == "envelope":
            self.envelope(data)
        elif kind == "flush":
            self.flush(data)
        elif kind == "tick":
            self.tick()

    def envelope(self, p: list[int]):
        self.envelopes[p[0]] = p[1:14]

    def sound(self, chan_word: int, amplitude: int, pitch: int, duration: int):
        n = chan_word & 3
        c = self.ch[n]
        amplitude = _signed(amplitude & 0xFF)   # the MOS only looks at the low byte
        if chan_word & 0x10:                    # flush: play this note at once
            c.queue.clear()
            c.playing = False
        if len(c.queue) < 5:
            c.queue.append((amplitude, pitch & 0xFF, duration & 0xFF))
        if not c.playing:
            self._next(n)
            self._update(n)

    def flush(self, n: int):
        c = self.ch[n]
        c.queue.clear()
        c.playing = False
        c.level = 0
        self._update(n)

    def _next(self, n: int):
        c = self.ch[n]
        if not c.queue:
            return
        amplitude, pitch, duration = c.queue.pop(0)
        c.playing = True
        c.pitch = c.base_pitch = pitch
        c.ticks_left = -1 if duration == 255 else duration * 5
        if amplitude > 0 and amplitude in self.envelopes:
            c.env = self.envelopes[amplitude]
            c.env_amp = 0
            c.env_phase = 0
            c.env_wait = 0
            c.env_section = 0
            c.env_steps = 0
            c.level = 0
        else:
            c.env = None
            c.level = min(15, max(0, -amplitude))
        if n == 1:
            self._update(0)                     # the noise channel can follow channel 1

    def tick(self):
        """One MOS centisecond interrupt."""
        for n, c in enumerate(self.ch):
            if not c.playing:
                continue
            if c.env:
                self._envelope_step(c)
            if c.ticks_left > 0:
                c.ticks_left -= 1
                if c.ticks_left == 0:
                    if c.queue:
                        self._next(n)
                    elif c.env:
                        c.env_phase = 3         # release; the note lingers
                        c.ticks_left = -2
                    else:
                        c.playing = False
                        c.level = 0
            self._update(n)
        if self.ch[0].playing:
            self._update(0)

    def _envelope_step(self, c: _Channel):
        e = c.env
        step_len = (e[0] & 0x7F) or 1
        c.env_wait += 1
        if c.env_wait < step_len:
            return
        c.env_wait = 0
        # Pitch: three sections of (change per step, number of steps)
        if c.env_section < 3:
            c.pitch = (c.pitch + _signed(e[1 + c.env_section])) & 0xFF
            c.env_steps += 1
            while c.env_section < 3 and c.env_steps >= e[4 + c.env_section]:
                c.env_section += 1
                c.env_steps = 0
            if c.env_section == 3 and not e[0] & 0x80:      # auto-repeat
                c.env_section = 0
                c.pitch = c.base_pitch
                while c.env_section < 3 and e[4 + c.env_section] == 0:
                    c.env_section += 1
        # Amplitude: attack, decay, sustain, release
        aa, ad, as_, ar = (_signed(v) for v in e[7:11])
        ala, ald = e[11], e[12]
        if c.env_phase == 0:
            c.env_amp += aa
            if (aa > 0 and c.env_amp >= ala) or (aa <= 0 and c.env_amp <= ala):
                c.env_amp = ala
                c.env_phase = 1
        elif c.env_phase == 1:
            c.env_amp += ad
            if (ad < 0 and c.env_amp <= ald) or (ad > 0 and c.env_amp >= ald) or ad == 0:
                if ad != 0:
                    c.env_amp = ald
                c.env_phase = 2
        elif c.env_phase == 2:
            c.env_amp += as_
        else:
            c.env_amp += ar
        c.env_amp = max(0, min(126, c.env_amp))
        c.level = c.env_amp >> 3

    # ------------------------------------------------------------ chip output

    def _tone(self, divider: int, duty: float = 0.5, slow: int = 1) -> pygame.mixer.Sound:
        """A looping pulse wave at the chip's frequency for `divider`, divided
        by `slow` (15 for periodic noise, which is one pulse per 15 shifts)."""
        key = ("t", divider, slow)
        s = self.cache.get(key)
        if s is None:
            freq = 4000000 / (32 * divider) / slow
            cycles = max(1, round(freq * 0.05))
            n = max(2, round(cycles * RATE / freq))
            step = cycles / n
            s = pygame.mixer.Sound(buffer=array(
                "h", [9000 if (i * step) % 1.0 < duty else -9000 for i in range(n)]).tobytes())
            self.cache[key] = s
        return s

    def _noise(self, shift_hz: float, white: bool) -> pygame.mixer.Sound:
        key = ("n", round(shift_hz), white)
        s = self.cache.get(key)
        if s is None:
            lfsr, out, acc, bit = 0x4000, array("h"), 0.0, 1
            for _ in range(RATE):
                acc += shift_hz / RATE
                while acc >= 1.0:
                    acc -= 1.0
                    bit = lfsr & 1
                    fb = (lfsr ^ (lfsr >> 1)) & 1 if white else bit
                    lfsr = (lfsr >> 1) | (fb << 14)
                out.append(9000 if bit else -9000)
            s = pygame.mixer.Sound(buffer=out.tobytes())
            self.cache[key] = s
        return s

    def _divider(self, pitch: int) -> int:
        freq = 261.626 * 2 ** ((pitch - 53) / 48)
        return max(1, min(1023, round(4000000 / (32 * freq))))

    def _update(self, n: int):
        if not self.enabled:
            return
        c = self.ch[n]
        if c.level <= 0 or not c.playing or n in self.muted:
            if self.current[n] is not None:
                self.mix[n].stop()
                self.current[n] = None
            return
        if n == 0:
            rate = c.pitch & 3
            white = bool(c.pitch & 4)
            if rate == 3 and not white:
                # Periodic noise clocked by channel 1's tone generator: one
                # pulse every 15 shifts. This is the Revs engine note.
                d = self._divider(self.ch[1].pitch)
                key = ("t", d, 15)
                snd = self._tone(d, duty=1 / 15, slow=15)
            else:
                if rate == 3:
                    shift = 4000000 / (32 * self._divider(self.ch[1].pitch))
                else:
                    shift = 4000000 / 512 / (1 << rate)
                key = ("n", round(shift), white)
                snd = self._noise(shift, white)
        else:
            d = self._divider(c.pitch)
            key = ("t", d, 1)
            snd = self._tone(d)
        if self.current[n] != key:
            self.mix[n].play(snd, loops=-1)
            self.current[n] = key
        self.mix[n].set_volume(MASTER * 10 ** (-(15 - c.level) / 10))

    def silence(self):
        for n in range(4):
            self.flush(n)
