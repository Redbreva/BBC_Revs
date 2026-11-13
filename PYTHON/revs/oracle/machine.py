"""
A minimal BBC Micro Model B around the 6502 oracle core: just enough hardware
and MOS for the original Revs binary to run unmodified.

  * 6522 System VIA: vertical sync (CA1) and timer 1
  * 6522 User VIA: timer 1 (drives the custom screen mode) and timer 2
  * Video ULA and 6845 CRTC: register writes are logged with cycle stamps so
    the renderer can reproduce the mid-frame mode and palette switches
  * MOS: OSBYTE, OSWORD, OSWRCH (mode 7 VDU driver), OSRDCH and the default
    IRQ handler are implemented in Python and reached through trap opcodes

Everything here is reference/test equipment, not converted game code.
"""

from __future__ import annotations

from pathlib import Path

from .cpu6502 import CPU, TRAP_OPCODE

CYCLES_PER_LINE = 128               # 2 MHz CPU, 64 us per scanline
LINES_PER_FRAME = 312
CYCLES_PER_FRAME = CYCLES_PER_LINE * LINES_PER_FRAME

OSRDCH, OSWRCH, OSWORD, OSBYTE = 0xFFE0, 0xFFEE, 0xFFF1, 0xFFF4
MOS_IRQ = 0xFF00                    # where IRQ1V points by default
MOS_RESET = 0xFF10
IDLE = 0xFF20                       # trap used to spend time while staying interruptible
IRQ1V = 0x0204

VDU_PARAMS = [0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
              0, 1, 2, 5, 0, 0, 1, 9, 8, 5, 0, 0, 4, 4, 0, 2]


class VIA:
    """The parts of a 6522 that Revs touches: timers 1 and 2, IFR, IER, ACR."""

    def __init__(self, machine: "Machine"):
        self.mc = machine
        self.ifr = 0
        self.ier = 0
        self.acr = 0
        self.t1_latch = 0xFFFF
        self.t1_at = None           # CPU cycle at which timer 1 next expires
        self.t1_period_start = 0
        self.t1_count = 0xFFFF
        self.t2_latch_lo = 0
        self.t2_value = 0xFFFF
        self.t2_cycle = 0

    def irq(self) -> bool:
        return bool(self.ifr & self.ier & 0x7F)

    def _t1_now(self) -> int:
        elapsed = (self.mc.cpu.cyc - self.t1_period_start) // 2
        return (self.t1_count - elapsed) & 0xFFFF

    def _t2_now(self) -> int:
        return (self.t2_value - (self.mc.cpu.cyc - self.t2_cycle) // 2) & 0xFFFF

    def start_t1(self, now: int):
        self.t1_count = self.t1_latch
        self.t1_period_start = now
        self.t1_at = now + (self.t1_latch + 2) * 2

    def expire_t1(self):
        """Timer 1 has reached zero: raise the flag and (if free-running)
        reload from the latches."""
        self.ifr |= 0x40
        when = self.t1_at
        if self.acr & 0x40:
            self.t1_count = self.t1_latch
            self.t1_period_start = when
            self.t1_at = when + (self.t1_latch + 2) * 2
        else:
            self.t1_at = None

    def read(self, reg: int) -> int:
        if reg == 4:
            self.ifr &= ~0x40
            return self._t1_now() & 0xFF
        if reg == 5:
            return self._t1_now() >> 8
        if reg == 6:
            return self.t1_latch & 0xFF
        if reg == 7:
            return self.t1_latch >> 8
        if reg == 8:
            self.ifr &= ~0x20
            return self._t2_now() & 0xFF
        if reg == 9:
            return self._t2_now() >> 8
        if reg == 11:
            return self.acr
        if reg == 13:
            return self.ifr | (0x80 if self.irq() else 0)
        if reg == 14:
            return self.ier | 0x80
        return 0xFF

    def write(self, reg: int, v: int):
        now = self.mc.cpu.cyc
        if reg in (4, 6):
            self.t1_latch = (self.t1_latch & 0xFF00) | v
        elif reg == 5:
            self.t1_latch = (self.t1_latch & 0x00FF) | (v << 8)
            self.ifr &= ~0x40
            self.start_t1(now)
        elif reg == 7:
            self.t1_latch = (self.t1_latch & 0x00FF) | (v << 8)
            self.ifr &= ~0x40
        elif reg == 8:
            self.t2_latch_lo = v
        elif reg == 9:
            self.t2_value = (v << 8) | self.t2_latch_lo
            self.t2_cycle = now
            self.ifr &= ~0x20
        elif reg == 11:
            self.acr = v
        elif reg == 13:
            self.ifr &= ~v & 0x7F
        elif reg == 14:
            if v & 0x80:
                self.ier |= v & 0x7F
            else:
                self.ier &= ~v & 0x7F


class Machine:
    def __init__(self, font: bytes | None = None, cpu=CPU):
        self.mem = bytearray(0x10000)
        # The picture (revs/picture.py): the memory itself, as on the BBC,
        # unless the harness gives the game a picture buffer of its own
        self.scr = self.mem
        # Called through lambdas so the harness can wrap io_read, io_write and trap.
        # `cpu` is the 6502 core, or for the native runner revs.native.Platform,
        # which has the same interface and runs no 6502 code
        self.cpu = cpu(self.mem, lambda a: self.io_read(a), lambda a, v: self.io_write(a, v),
                       lambda a: self.trap(a))
        self.hooks: dict = {}               # address -> Python replacement (harness)
        self.sysvia = VIA(self)
        self.uservia = VIA(self)
        self.font = font                    # 96 * 8 bytes, chars 32..127 (MOS font)

        # Video state
        self.crtc = [0] * 18
        self.crtc_reg = 0
        self.ula_ctrl = 0x4B                # mode 7
        self.palette = [0] * 16             # physical colour for each palette slot
        self.video_log: list[tuple[int, int, int]] = []     # (cycle, reg, value)
        self.frame_start_state = (self.ula_ctrl, tuple(self.palette))
        self.frame_start_cycle = 0
        self.next_vsync = CYCLES_PER_FRAME
        self.frames = 0
        self.on_frame = None                # callback(machine, log) at each vsync

        # MOS state
        self.keys_down: set[int] = set()    # positive INKEY numbers currently held
        self.key_buffer: list[int] = []     # ASCII waiting for OSRDCH
        self.vdu_queue: list[int] = []
        self.vdu_need = 0
        self.cx = self.cy = 0
        self.screen_mode = 7
        self.sound_log: list[tuple] = []
        self.on_sound = None                # callback(kind, data) for OSWORD 7/8, flush
        self.adc = [0x8000] * 5             # joystick channels 1-4 (centred)
        self.fire_buttons = 0
        self.waiting_for_key = False

        self.idle_cycles = 0
        for addr in (OSRDCH, OSWRCH, OSWORD, OSBYTE, MOS_IRQ, MOS_RESET, IDLE):
            self.mem[addr] = TRAP_OPCODE
        self.mem[0xFFFC] = MOS_RESET & 0xFF
        self.mem[0xFFFD] = MOS_RESET >> 8
        self.mem[IRQ1V] = MOS_IRQ & 0xFF
        self.mem[IRQ1V + 1] = MOS_IRQ >> 8

        # The MOS runs System VIA timer 1 at 100 Hz with vsync enabled
        self.sysvia.acr = 0x60
        self.sysvia.ier = 0x42
        self.sysvia.t1_latch = 9998
        self.sysvia.start_t1(0)
        self._mode7()

    # ------------------------------------------------------------------ loading

    def load(self, path: Path, addr: int):
        data = Path(path).read_bytes()
        self.mem[addr:addr + len(data)] = data

    # ---------------------------------------------------------------------- I/O

    def io_read(self, addr: int) -> int:
        if addr >= 0xFF00:
            return self.mem[addr]
        reg = addr & 0xFF
        if 0x40 <= reg < 0x60:
            return self.sysvia.read(reg & 15)
        if 0x60 <= reg < 0x80:
            return self.uservia.read(reg & 15)
        if reg == 0x01:
            return self.crtc[self.crtc_reg] if self.crtc_reg < 18 else 0
        return 0xFF

    def io_write(self, addr: int, v: int):
        if addr >= 0xFF00:
            return
        reg = addr & 0xFF
        if 0x40 <= reg < 0x60:
            self.sysvia.write(reg & 15, v)
            self.cpu.stop()
        elif 0x60 <= reg < 0x80:
            self.uservia.write(reg & 15, v)
            self.cpu.stop()
        elif reg == 0x00:
            self.crtc_reg = v & 31
        elif reg == 0x01:
            if self.crtc_reg < 18:
                self.crtc[self.crtc_reg] = v
        elif reg == 0x20:
            self._ula_ctrl(v)
        elif reg == 0x21:
            self.palette[v >> 4] = (v & 15) ^ 7
            self.video_log.append((self.cpu.cyc, 1, v))

    def _ula_ctrl(self, v: int):
        self.ula_ctrl = v
        self.video_log.append((self.cpu.cyc, 0, v))

    # ------------------------------------------------------------- running time

    def run_frame(self):
        """Run until the next vertical sync, then hand the frame to on_frame."""
        cpu, sv, uv = self.cpu, self.sysvia, self.uservia
        while True:
            target = self.next_vsync
            if sv.t1_at is not None and sv.t1_at < target:
                target = sv.t1_at
            if uv.t1_at is not None and uv.t1_at < target:
                target = uv.t1_at
            if (sv.irq() or uv.irq()) and cpu.get()["fi"]:
                # An interrupt is waiting while interrupts are masked: the 6502
                # takes it as soon as they are unmasked (after RTI or CLI), so
                # go an instruction at a time until then, not to the next event
                target = min(target, cpu.cyc + 1)
            now = cpu.run(target)
            if sv.t1_at is not None and sv.t1_at <= now:
                sv.expire_t1()
            if uv.t1_at is not None and uv.t1_at <= now:
                uv.expire_t1()
            vsync = self.next_vsync <= now
            if vsync:
                sv.ifr |= 0x02
            if (sv.irq() or uv.irq()) and not cpu.get()["fi"]:
                self.mem[0xFC] = cpu.get()["a"]
                cpu.irq(self.mem[IRQ1V] | (self.mem[IRQ1V + 1] << 8))
                cpu.set(cyc=cpu.cyc + 19)       # MOS IRQ entry overhead
            if vsync:
                log = self.video_log
                start = (self.frame_start_cycle, self.frame_start_state)
                self.video_log = []
                self.frame_start_cycle = self.next_vsync
                self.frame_start_state = (self.ula_ctrl, tuple(self.palette))
                # With interlaced sync (6845 R8 bit 0, as in mode 7 and the Revs
                # custom mode) a field is 312.5 lines, i.e. exactly 20 ms
                self.next_vsync += 40000 if self.crtc[8] & 1 else CYCLES_PER_FRAME
                self.frames += 1
                if self.on_frame:
                    self.on_frame(self, start, log)
                return

    # -------------------------------------------------------------------- traps

    def trap(self, addr: int):
        cpu = self.cpu
        if addr == IDLE:
            self._idle()
            cpu.stop()
            return
        hook = self.hooks.get(addr)
        if hook:
            hook(addr)
            cpu.stop()
            return
        r = cpu.get()
        if addr == OSBYTE:
            self._osbyte(r["a"], r["x"], r["y"])
            cpu.rts()
        elif addr == OSWORD:
            self._osword(r["a"], r["x"] | (r["y"] << 8))
            cpu.rts()
        elif addr == OSWRCH:
            self.vdu(r["a"])
            cpu.set(cyc=r["cyc"] + 300)
            cpu.rts()
        elif addr == OSRDCH:
            if self.key_buffer:
                self.waiting_for_key = False
                ch = self.key_buffer.pop(0)
                cpu.set(a=ch, c=(ch == 27))
                cpu.rts()
            else:
                self.waiting_for_key = True
                cpu.set(pc=addr, cyc=r["cyc"] + 400)    # spin until a key arrives
        elif addr == MOS_IRQ:
            self._mos_irq()
        else:
            raise RuntimeError("machine reset requested (checksum failure?)")
        cpu.stop()

    def spend(self, cycles: int):
        """Make the CPU take `cycles` of 6502 time before returning to its
        caller, with interrupts still being serviced on schedule. Used when a
        Python routine stands in for 6502 code: the BBC's interrupt-driven
        screen and the game's pacing both depend on that time passing.
        `cycles` includes the RTS the idle loop ends with (6 cycles): the
        time measured for a routine includes its own RTS, and for a wait it
        is the time until the wait is reached. (Until 12 November 2026 the
        RTS came on top, so every Python routine and every wait ran 6
        cycles long.)"""
        self.idle_cycles += max(0, cycles - 6)
        self.cpu.set(pc=IDLE)

    def _idle(self):
        cpu = self.cpu
        now = cpu.cyc
        nxt = self.next_vsync
        for via in (self.sysvia, self.uservia):
            if via.t1_at is not None and via.t1_at < nxt:
                nxt = via.t1_at
        burn = min(self.idle_cycles, max(2, nxt - now))
        self.idle_cycles -= burn
        if self.idle_cycles > 0:
            cpu.set(pc=IDLE, cyc=now + burn)        # come back here after any interrupt
        else:
            cpu.set(cyc=now + burn)
            cpu.rts()

    def _mos_irq(self):
        """The MOS default interrupt handler: acknowledge whatever is left."""
        sv, uv = self.sysvia, self.uservia
        if sv.ifr & 0x02:
            sv.ifr &= ~0x02
        if sv.ifr & 0x40:
            sv.ifr &= ~0x40
            if self.on_sound:
                self.on_sound("tick", None)
        sv.ifr &= ~(sv.ifr & sv.ier)
        uv.ifr &= ~(uv.ifr & uv.ier)
        self.cpu.set(a=self.mem[0xFC], cyc=self.cpu.cyc + 60)
        self.cpu.rti()

    def _osbyte(self, a: int, x: int, y: int):
        cpu = self.cpu
        if a == 129:
            if y == 0xFF:                       # negative INKEY: is key X held?
                held = (256 - x) in self.keys_down
                cpu.set(x=0xFF if held else 0, y=0xFF if held else 0)
            else:                               # timed INKEY: nothing waiting
                if self.key_buffer:
                    cpu.set(x=self.key_buffer.pop(0), y=0, c=0)
                else:
                    cpu.set(x=0xFF, y=0xFF, c=1)
        elif a == 128:
            if x == 0:
                cpu.set(x=self.fire_buttons, y=1)
            elif x <= 4:
                cpu.set(x=self.adc[x] & 0xFF, y=self.adc[x] >> 8)
        elif a == 154:
            self._ula_ctrl(x)
        elif a == 21:
            if x == 0:
                self.key_buffer.clear()
            elif 4 <= x <= 7 and self.on_sound:
                self.on_sound("flush", x - 4)
        elif a in (2, 4, 126, 140, 190, 200):
            pass
        else:
            raise RuntimeError(f"unimplemented OSBYTE {a} X={x} Y={y}")
        cpu.set(cyc=cpu.cyc + 80)

    def _osword(self, a: int, block: int):
        m = self.mem
        if a == 7:
            data = [m[block + i] | (m[block + i + 1] << 8) for i in range(0, 8, 2)]
            self.sound_log.append(("sound", self.cpu.cyc, data))
            if self.on_sound:
                self.on_sound("sound", data)
        elif a == 8:
            data = list(m[block:block + 14])
            self.sound_log.append(("envelope", self.cpu.cyc, data))
            if self.on_sound:
                self.on_sound("envelope", data)
        elif a == 10:
            ch = m[block]
            if self.font is None:
                raise RuntimeError("OSWORD 10 needs the MOS font")
            i = (ch - 32) * 8
            m[block + 1:block + 9] = self.font[i:i + 8]
        else:
            raise RuntimeError(f"unimplemented OSWORD {a}")
        self.cpu.set(cyc=self.cpu.cyc + 200)

    # --------------------------------------------------------------- VDU driver

    def _mode7(self):
        self.screen_mode = 7
        self._ula_ctrl(0x4B)
        self.crtc[:14] = [63, 40, 51, 0x24, 30, 2, 25, 27, 0x93, 18, 0x72, 0x13, 0x28, 0x00]
        for i in range(0x7C00, 0x8000):
            self.scr[i] = 32
        self.cx = self.cy = 0

    def vdu(self, c: int):
        q = self.vdu_queue
        if self.vdu_need:
            q.append(c)
            self.vdu_need -= 1
            if self.vdu_need == 0:
                self._vdu_command(q[0], q[1:])
                q.clear()
            return
        if c < 32:
            n = VDU_PARAMS[c]
            if n:
                q.append(c)
                self.vdu_need = n
            else:
                self._vdu_command(c, [])
        elif c == 127:
            self._left()
            self._poke(32)
        else:
            # The mode 7 character set swaps three codes relative to ASCII
            self._poke({35: 95, 95: 96, 96: 35}.get(c, c))
            self.cx += 1
            if self.cx > 39:
                self.cx = 0
                self._down()

    def _poke(self, c: int):
        self.scr[0x7C00 + self.cy * 40 + self.cx] = c

    def _left(self):
        self.cx -= 1
        if self.cx < 0:
            self.cx = 39
            self.cy = max(0, self.cy - 1)

    def _down(self):
        self.cy += 1
        if self.cy > 24:
            self.cy = 24
            m = self.scr
            m[0x7C00:0x7C00 + 24 * 40] = m[0x7C28:0x7C28 + 24 * 40]
            for i in range(0x7C00 + 24 * 40, 0x7C00 + 25 * 40):
                m[i] = 32

    def _vdu_command(self, c: int, p: list[int]):
        if c == 8:
            self._left()
        elif c == 9:
            self.cx += 1
            if self.cx > 39:
                self.cx = 0
                self._down()
        elif c == 10:
            self._down()
        elif c == 11:
            self.cy = max(0, self.cy - 1)
        elif c == 12:
            for i in range(0x7C00, 0x7C00 + 1000):
                self.scr[i] = 32
            self.cx = self.cy = 0
        elif c == 13:
            self.cx = 0
        elif c == 22:
            if p[0] & 127 != 7:
                raise RuntimeError(f"unexpected MODE {p[0]}")
            self._mode7()
        elif c == 30:
            self.cx = self.cy = 0
        elif c == 31:
            self.cx, self.cy = min(p[0], 39), min(p[1], 24)
        # everything else (cursor on/off, colours, windows, bell) has no
        # visible effect on the mode 7 screen that Revs builds

    # ---------------------------------------------------------------- debugging

    def mode7_text(self) -> str:
        rows = []
        for y in range(25):
            row = self.scr[0x7C00 + y * 40:0x7C00 + y * 40 + 40]
            rows.append("".join(chr(b) if 32 <= b < 127 else ("~" if b >= 128 else " ")
                                for b in row).rstrip())
        return "\n".join(rows)


def boot_revs(reference_dir: Path, font: bytes | None = None,
              variant: str = "acornsoft", cpu=CPU, track: str = "Silverstone") -> Machine:
    """Load the original game and track exactly as the disc loader does.
    reference_dir is the Revs source folder, or a folder holding Revs2.bin
    and the track files themselves (PYTHON/Data/, see revs/gamedata.py).
    The extra tracks' files are the same in every release that has them, so
    one not in the variant's folder is taken from Revs+'s."""
    mc = Machine(font, cpu)
    bins = Path(reference_dir)
    if not (bins / "Revs2.bin").is_file():
        bins = bins / "4-reference-binaries" / variant
    track_file = bins / f"{track}.bin"
    if not track_file.is_file():
        track_file = bins.parent / "revsplus" / f"{track}.bin"
    mc.track = track
    mc.load(bins / "Revs2.bin", 0x1200)
    mc.load(track_file, 0x70DB)
    mc.cpu.set(pc=0x1200, s=0xFF, p=0x00)
    return mc
