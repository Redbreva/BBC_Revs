"""
A realistic engine note for the F12 Hi-Res mode: a 2-litre four-cylinder
racing engine with an open megaphone exhaust, as fitted to a 1980s Formula 3
car.

How it is made
    A four-stroke four fires four times every two turns of the crank. Each
    firing sends a pressure pulse down the exhaust, which rings at the pipe's
    own resonant frequencies and dies away. The sound of the engine is that
    ringing, repeated at the firing rate: the pitch you hear is the firing
    frequency (rpm / 30) and the tone is the resonances.

    For each of a set of engine speeds we build one engine cycle (two
    revolutions) of that sound, as a wavetable: four pulses, slightly unequal
    as real cylinders are, each a thump plus a few decaying resonances. There
    is one set of tables for the engine on load and one for the overrun. At
    run time we read the tables at the speed of the engine, blend between
    neighbouring speeds and between load and overrun, add induction noise
    that breathes with the firing, vary each firing a little at random, and
    push the result gently into saturation.

Use
    engine = EngineSound()
    engine.update(rpm, throttle)      # every frame; throttle 0.0 to 1.0
    engine.stop()

    The game's rev counter converts as rpm = revCount * 1000 / 16.89.

Pure Python and pygame only. No part of this is used by the BBC-authentic
mode, whose sound is the BBC's own (revs/bbc_sound.py).
"""

from __future__ import annotations

import math
import random
from array import array

import pygame

RATE = 22050
CHUNK = 1536                        # samples generated at a time (70 ms)
MIN_RPM, MAX_RPM = 700.0, 11000.0
BANDS = 26                          # engine speeds with their own wavetable

# The exhaust and body resonances: frequency (Hz), level on load, level on the
# overrun, and how fast each dies away (per second)
RESONANCES = (
    (95.0, 0.90, 1.00, 60.0),
    (210.0, 1.00, 0.70, 95.0),
    (430.0, 0.80, 0.34, 150.0),
    (880.0, 0.62, 0.16, 260.0),
    (1750.0, 0.40, 0.07, 420.0),
    (3100.0, 0.22, 0.03, 700.0),
)
# The four cylinders are never identical: strength and timing of each firing
CYLINDERS = ((1.00, 0.000), (0.84, 0.012), (0.95, -0.006), (0.78, 0.009))


def _band_rpm(i: int) -> float:
    return MIN_RPM * (MAX_RPM / MIN_RPM) ** (i / (BANDS - 1))


def _make_table(rpm: float, load: bool) -> list[float]:
    """One engine cycle (two crank revolutions) at this speed."""
    cycle = 120.0 / rpm                         # seconds
    n = max(64, int(round(cycle * RATE)))
    firing = cycle / 4
    table = [0.0] * n
    brightness = min(1.0, rpm / 6500.0)         # the pipe rasps more at speed
    for cyl, (strength, late) in enumerate(CYLINDERS):
        t0 = (cyl + late) * firing
        for back in range(3):                   # tails from earlier cycles ring on
            start = t0 - back * cycle
            for f, on_level, off_level, decay in RESONANCES:
                level = (on_level if load else off_level) * strength
                if f > 600.0:
                    level *= 0.35 + 0.65 * brightness if load else 0.5
                if level * math.exp(-decay * back * cycle) < 0.002:
                    continue
                w = 2.0 * math.pi * f
                for i in range(n):
                    t = i / RATE - start
                    if t < 0.0:
                        continue
                    e = math.exp(-decay * t)
                    if e < 0.001:
                        break
                    table[i] += level * e * math.sin(w * t)
        # the thump of the pulse itself: a short push and a longer pull back
        width = firing * (0.30 if load else 0.45)
        for i in range(n):
            t = (i / RATE - t0) % cycle
            if t < width:
                table[i] += strength * (1.1 if load else 0.7) * math.sin(math.pi * t / width) ** 2
            elif t < width * 2.4:
                u = (t - width) / (width * 1.4)
                table[i] -= strength * 0.45 * math.sin(math.pi * u)
    mean = sum(table) / n
    peak = max(abs(v - mean) for v in table) or 1.0
    return [(v - mean) / peak for v in table]


def _make_noise(seconds: float = 1.5) -> list[float]:
    """Induction and mechanical hiss: white noise with the top rolled off and
    the bottom removed."""
    rng = random.Random(7)
    out, low, slow = [], 0.0, 0.0
    for _ in range(int(seconds * RATE)):
        x = rng.uniform(-1.0, 1.0)
        low += 0.35 * (x - low)                 # roll off the top
        slow += 0.02 * (low - slow)             # track the bottom ...
        out.append(low - slow)                  # ... and take it away
    peak = max(abs(v) for v in out)
    return [v / peak for v in out]


class EngineSynth:
    """Generates the samples. Knows nothing about pygame."""

    def __init__(self):
        self.on = [_make_table(_band_rpm(i), True) for i in range(BANDS)]
        self.off = [_make_table(_band_rpm(i), False) for i in range(BANDS)]
        self.noise = _make_noise()
        self.phase = 0.0                        # position in the engine cycle, 0..1
        self.noise_pos = 0
        self.rpm = 0.0
        self.throttle = 0.0
        self.firing_gain = [1.0, 1.0, 1.0, 1.0]
        self.rng = random.Random(11)
        self.volume = 0.0

    def render(self, rpm: float, throttle: float, n: int = CHUNK, starter: bool = False) -> array:
        """The next n samples, moving smoothly to this rpm and throttle, with
        the starter motor (StarterSynth) while starter is set."""
        out = array("h")
        if not hasattr(self, "starter"):
            self.starter = StarterSynth()
        crank = self.starter.render(starter, n)
        running = rpm > 150.0
        rpm = max(MIN_RPM * 0.6, min(MAX_RPM, rpm))
        throttle = max(0.0, min(1.0, throttle))
        rpm0, thr0 = (self.rpm or rpm), self.throttle
        vol0, vol1 = self.volume, (1.0 if running else 0.0)
        on, off, noise = self.on, self.off, self.noise
        nn = len(noise)
        phase, npos = self.phase, self.noise_pos
        gains = self.firing_gain
        rng = self.rng
        span = math.log(MAX_RPM / MIN_RPM)
        tanh = math.tanh
        for i in range(n):
            f = (i + 1) / n
            r = rpm0 + (rpm - rpm0) * f
            th = thr0 + (throttle - thr0) * f
            vol = vol0 + (vol1 - vol0) * f
            # which two wavetables, and how much of each
            b = (math.log(max(r, MIN_RPM) / MIN_RPM) / span) * (BANDS - 1)
            b0 = int(b)
            if b0 >= BANDS - 1:
                b0, bf = BANDS - 2, 1.0
            else:
                bf = b - b0
            p_old = phase
            phase += r / (120.0 * RATE)
            if phase >= 1.0:
                phase -= 1.0
            q = int(phase * 4.0)
            if q != int(p_old * 4.0):           # a new firing: no two are alike
                gains[q] = 1.0 + rng.uniform(-0.09, 0.09) * (1.3 - th)
            t0, t1 = on[b0], on[b0 + 1]
            u0, u1 = off[b0], off[b0 + 1]
            loaded = t0[int(phase * len(t0))] * (1.0 - bf) + t1[int(phase * len(t1))] * bf
            coast = u0[int(phase * len(u0))] * (1.0 - bf) + u1[int(phase * len(u1))] * bf
            s = (loaded * th + coast * (1.0 - th) * 0.55) * gains[q]
            # induction roar breathes with each firing, and grows with revs and load
            npos += 1
            if npos >= nn:
                npos = 0
            breath = 0.55 + 0.45 * math.sin(phase * 8.0 * math.pi)
            s += noise[npos] * breath * (0.05 + 0.22 * th) * (0.35 + 0.65 * min(1.0, r / 7000.0))
            # level: quieter at idle and on the overrun; then a soft limit for bite
            level = (0.34 + 0.66 * th) * (0.55 + 0.45 * min(1.0, r / 6000.0))
            s = tanh(s * level * (1.5 + 1.3 * th)) * vol + crank[i]
            out.append(int(max(-1.0, min(1.0, s)) * 21000))
        self.phase, self.noise_pos = phase, npos
        self.rpm, self.throttle, self.volume = rpm, throttle, vol1
        return out


class StarterSynth:
    """The starter motor, for the Hi-Res mode: what is heard while the
    starter turns the engine over, until it catches.

    A starter is a small, fast electric motor whose pinion meshes with the
    flywheel's ring gear (about 13 to 1), turning the crank at about 250
    rpm. What you hear:
      * the solenoid's clack as the pinion is thrown in (and a lighter one
        as it comes out);
      * the motor spinning up, and the high whine of the pinion's teeth on
        the ring gear, with the buzz of the motor's commutator above it;
      * the compressions: a four-stroke four compresses twice every turn,
        and each one loads the starter, which slows and growls, then
        speeds up again as the piston passes the top; the rhythmic
        "rrr-rrr-rrr" of an engine turning over;
      * a puff from the exhaust as each compression is released.
    Each compression is a little different, as real ones are."""

    CRANK_RPM = 250.0
    RING_RATIO = 13.0                   # ring gear teeth / pinion teeth
    PINION_TEETH = 9
    COMMUTATOR = 24                     # commutator segments
    SPIN_UP, SPIN_DOWN = 0.12, 0.07     # seconds

    def __init__(self, rate: int = RATE):
        self.rate = rate
        self.spin = 0.0                 # 0 stopped .. 1 at full cranking speed
        self.crank = 0.0                # crank position, turns (0..1)
        self.mesh = 0.0                 # gear mesh phase (cycles)
        self.comm = 0.0                 # commutator phase (cycles)
        self.engaged = False
        self.clack = 0.0                # the solenoid's click, decaying
        self.clack_level = 0.0
        self.clack_t = 0.0              # seconds since the click
        self.puff = 0.0                 # the exhaust puff, decaying
        self.puff_phase = 0.0
        self.strength = 1.0             # this compression's strength
        self.rng = random.Random(7)
        self.hp = 0.0                   # (one-pole state for the noise)

    def render(self, active: bool, n: int = CHUNK) -> list[float]:
        """The next n samples (-1..1), the starter engaged while active."""
        out = []
        rate = self.rate
        rng = self.rng
        two_pi = 2.0 * math.pi
        if active and not self.engaged:
            self.clack, self.clack_level, self.clack_t = 1.0, 1.0, 0.0
        elif self.engaged and not active:
            self.clack, self.clack_level, self.clack_t = 1.0, 0.55, 0.0
        self.engaged = active
        rise = 1.0 / (self.SPIN_UP * rate)
        fall = 1.0 / (self.SPIN_DOWN * rate)
        click_decay = math.exp(-1.0 / (0.012 * rate))
        puff_decay = math.exp(-1.0 / (0.07 * rate))
        for _ in range(n):
            # spin up while engaged, run down when released
            if active:
                self.spin = min(1.0, self.spin + rise * (1.15 - self.spin))
            else:
                self.spin = max(0.0, self.spin - fall)
            # two compressions a turn: the load builds towards top dead
            # centre and lets go after it
            c = (self.crank * 2.0) % 1.0
            load = max(0.0, math.sin(math.pi * c)) ** 3 * self.strength
            speed = self.spin * (1.0 - 0.38 * load)
            c_old = c
            self.crank = (self.crank + speed * self.CRANK_RPM / 60.0 / rate) % 1.0
            c = (self.crank * 2.0) % 1.0
            if c < c_old:                   # a compression begins: no two alike
                self.strength = 1.0 + rng.uniform(-0.15, 0.12)
            if c_old < 0.55 <= c and self.spin > 0.3:
                self.puff = 1.0             # released past the top: a puff
            motor_hz = speed * self.CRANK_RPM / 60.0 * self.RING_RATIO
            self.mesh = (self.mesh + motor_hz * self.PINION_TEETH / rate) % 1.0
            self.comm = (self.comm + motor_hz * self.COMMUTATOR / rate) % 1.0
            m = two_pi * self.mesh
            whine = math.sin(m) + 0.45 * math.sin(2 * m + 0.3) + 0.2 * math.sin(3 * m + 1.1)
            buzz = 1.0 if self.comm < 0.5 else -1.0
            # noise: brushes and gear rattle, brighter under load
            white = rng.uniform(-1.0, 1.0)
            self.hp = 0.6 * self.hp + 0.4 * white
            rattle = white - self.hp
            level = self.spin * (0.55 + 0.6 * load)
            s = level * (0.30 * whine + 0.06 * buzz + 0.16 * rattle)
            # a low growl as the motor strains on each compression
            s += self.spin * load * 0.35 * math.sin(two_pi * self.crank * 2.0 * 6.0)
            if self.puff > 0.002:
                self.puff_phase += 82.0 / rate
                s += self.puff * (0.45 * math.sin(two_pi * self.puff_phase) + 0.25 * self.hp)
                self.puff *= puff_decay
            if self.clack > 0.002:
                # a sharp click and the solenoid's metallic ring
                self.clack_t += 1.0 / rate
                s += self.clack * self.clack_level * (0.7 * white + 0.5 * math.sin(two_pi * 1900.0 * self.clack_t))
                self.clack *= click_decay
            out.append(math.tanh(s * 1.4) * 0.6)
        return out


class EngineSound:
    """Plays the synth through the pygame mixer, a chunk at a time."""

    def __init__(self, channel: int = 5):
        self.synth = EngineSynth()
        self.enabled = pygame.mixer.get_init() is not None
        if self.enabled:
            pygame.mixer.set_num_channels(max(8, pygame.mixer.get_num_channels()))
            self.channel = pygame.mixer.Channel(channel)
        self.rpm = 0.0
        self.throttle = 0.0
        self.starter = False

    def _chunk(self) -> pygame.mixer.Sound:
        return pygame.mixer.Sound(buffer=self.synth.render(self.rpm, self.throttle,
                                                           starter=self.starter).tobytes())

    def update(self, rpm: float, throttle: float, starter: bool = False):
        """Call every frame (starter: the starter motor is turning the
        engine over). Keeps one chunk playing and one queued."""
        self.rpm, self.throttle, self.starter = rpm, throttle, starter
        if not self.enabled:
            return
        if not self.channel.get_busy():
            self.channel.play(self._chunk())
        if self.channel.get_queue() is None:
            self.channel.queue(self._chunk())

    def stop(self):
        if self.enabled:
            self.channel.stop()


def write_demo(path, seconds: float = 14.0):
    """A WAV file of the engine being started, blipped, run up through the
    gears and shut off, for listening to without the game."""
    import wave
    synth = EngineSynth()
    script = [  # (seconds, rpm at the end of the step, throttle)
        (1.2, 1100, 0.10), (0.35, 4200, 1.0), (0.6, 1300, 0.0), (0.35, 5200, 1.0), (0.8, 1200, 0.0),
        (0.8, 1150, 0.10),
        (1.6, 9000, 1.0), (0.12, 6100, 0.0), (1.7, 9200, 1.0), (0.12, 6900, 0.0),
        (1.9, 9300, 1.0), (0.12, 7500, 0.0), (2.0, 9400, 1.0),
        (1.6, 4200, 0.0), (0.8, 1200, 0.0), (0.4, 0, 0.0),
    ]
    frames = array("h")
    # the starter: a short try that does not catch, a pause, then a longer
    # one that does
    for seconds, on in ((0.9, True), (0.5, False), (1.6, True)):
        for _ in range(max(1, int(seconds * RATE / CHUNK))):
            frames.extend(synth.render(0.0, 0.0, starter=on))
    rpm = 1100.0
    for duration, target, throttle in script:
        chunks = max(1, int(duration * RATE / CHUNK))
        start = rpm
        for k in range(chunks):
            rpm = start + (target - start) * (k + 1) / chunks
            frames.extend(synth.render(rpm, throttle))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(frames.tobytes())
    return len(frames) / RATE


if __name__ == "__main__":
    from pathlib import Path
    out = Path(__file__).resolve().parent / "assets" / "engine_demo.wav"
    print(f"wrote {out} ({write_demo(out):.1f} s)")
