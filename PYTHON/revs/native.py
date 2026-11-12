"""
The native runner: the game with no 6502 in it.

Every routine is Python (proved one by one against the original by
tools/verify.py), and once the boot has run, the oracle's 6502 core executes
no instructions at all: only the harness's own traps (resume a parked
routine, spend time, leave an interrupt) and the MOS stubs. So the native
runner keeps the oracle's BBC model (the VIA timers, the video ULA and 6845,
the MOS calls, the sound) and puts Platform where the 6502 core was.

Platform has the core's interface but no instruction set. It holds the
registers that the MOS calls and the interrupts pass values through, the
cycle clock, and the BBC's interrupt frames on the stack (IRQ pushes the
return address and P; RTI and RTS take them off). Stepping it calls the
Python for the address in PC, which is a converted routine's entry or one
of the harness's and MOS's addresses above &FF00; anything else raises. The
clock is the oracle's: each Python routine spends its measured 6502 time
(Machine.spend), and the timers, frames and screen interrupts fall where
they would on the BBC.

Proved by tools/native_check.py: the scripted session of tools/verify.py
played on the oracle (Python routines, 6502 core) and here gives the same
memory, registers, clock, screen writes and sound, frame for frame.
"""

from __future__ import annotations

from pathlib import Path

from .oracle.machine import Machine, boot_revs


class Platform:
    """Where the 6502 core stood: registers, flags, clock, stack frames."""

    def __init__(self, mem: bytearray, io_read, io_write, trap):
        self.mem = mem
        self.trap = trap
        self.a = self.x = self.y = 0
        self.s = 0xFF
        self.pc = 0
        self.c = self.z = self.i = self.d = self.v = self.n = 0
        self.i = 1
        self.cyc = 0
        self.evt = 0
        # Which addresses have Python to call (set by boot_native)
        self.known = lambda pc: False

    # -- running ------------------------------------------------------------

    def _dispatch(self):
        pc = self.pc
        if not self.known(pc):
            raise RuntimeError(f"no Python at &{pc:04X} (the native runner runs no 6502 code)")
        self.pc = (pc + 1) & 0xFFFF         # (as the core leaves PC past a trap)
        self.trap(pc)

    def run(self, until: int) -> int:
        """Call the Python at PC until the clock reaches `until`, or until
        something stops it (as the core's run does)."""
        self.evt = until
        while self.cyc < self.evt:
            self._dispatch()
        return self.cyc

    def step(self):
        self._dispatch()

    def stop(self):
        self.evt = 0

    # -- registers ----------------------------------------------------------

    def _p(self) -> int:
        return ((self.n << 7) | (self.v << 6) | 0x20 | (self.d << 3) | (self.i << 2)
                | (self.z << 1) | self.c)

    def _set_p(self, t: int):
        self.c, self.z, self.i = t & 1, (t >> 1) & 1, (t >> 2) & 1
        self.d, self.v, self.n = (t >> 3) & 1, (t >> 6) & 1, (t >> 7) & 1

    def get(self) -> dict:
        return dict(a=self.a, x=self.x, y=self.y, s=self.s, pc=self.pc, p=self._p(),
                    cyc=self.cyc, fi=self.i)

    def set(self, **kw):
        if "a" in kw:
            self.a = kw["a"] & 0xFF
        if "x" in kw:
            self.x = kw["x"] & 0xFF
        if "y" in kw:
            self.y = kw["y"] & 0xFF
        if "s" in kw:
            self.s = kw["s"] & 0xFF
        if "pc" in kw:
            self.pc = kw["pc"] & 0xFFFF
        if "cyc" in kw:
            self.cyc = kw["cyc"]
        if "p" in kw:
            self._set_p(kw["p"])
        if "c" in kw:
            self.c = 1 if kw["c"] else 0

    # -- the BBC's stack frames ---------------------------------------------

    def _push(self, v: int):
        self.mem[0x100 + self.s] = v
        self.s = (self.s - 1) & 0xFF

    def _pull(self) -> int:
        self.s = (self.s + 1) & 0xFF
        return self.mem[0x100 + self.s]

    def irq(self, vector: int):
        """Take an interrupt: push PC and P, mask interrupts, go to vector."""
        self._push(self.pc >> 8)
        self._push(self.pc & 0xFF)
        self._push(self._p())
        self.i = 1
        self.pc = vector
        self.cyc += 7

    def rts(self):
        t = self._pull()
        self.pc = ((t | (self._pull() << 8)) + 1) & 0xFFFF
        self.cyc += 6

    def rti(self):
        self._set_p(self._pull())
        t = self._pull()
        self.pc = t | (self._pull() << 8)
        self.cyc += 6


def boot_native(reference_dir: Path, font: bytes | None = None, track: str = "Silverstone") -> Machine:
    """Load the game and track as boot_revs does, on the Platform. Install
    the harness with Harness(mc, native=True).boot() before running it."""
    mc = boot_revs(reference_dir, font, cpu=Platform, track=track)
    mc.cpu.known = lambda pc: pc >= 0xFF00 or pc in mc.hooks
    return mc
