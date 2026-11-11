"""
The conversion harness.

Every converted routine is a Python function with the same name as the 6502
routine it replaces, registered with @routine. It receives one argument, `g`,
which carries what the 6502 routine could see:

    g.m             the 64K memory map (bytearray), same addresses as the BBC
    g.a g.x g.y     the registers on entry, and the values to return in them
    g.c g.z g.n g.v the flags (0 or 1), same meaning
    g.osbyte() ...  the handful of MOS calls and hardware reads Revs makes

Two ways of running:

  * install(machine)          each converted routine replaces the 6502 code
                              when the original program calls it
  * install(machine, verify)  each call runs BOTH: first the original 6502
                              code, then the Python routine from the same
                              starting state. Any difference in memory,
                              registers or flags is recorded as a failure.
                              The game then carries on from the 6502 result.

That second mode is how a conversion is proved correct.
"""

from __future__ import annotations

import inspect
import json
import sys
from pathlib import Path

from . import symbols
from .oracle.cpu6502 import TRAP_OPCODE

ROUTINES: dict[int, "Entry"] = {}

# Average 6502 cycles each routine takes, measured by tools/verify.py. Charged
# when a Python routine stands in, so the game keeps the BBC's pacing.
_COSTS_FILE = Path(__file__).with_name("cycle_costs.json")
COSTS: dict[str, int] = json.loads(_COSTS_FILE.read_text()) if _COSTS_FILE.exists() else {}
NAMES = {v: k for k, v in sorted(vars(symbols).items(), reverse=True)
         if isinstance(v, int) and not k.startswith("_")}


# Converted routines whose first byte the game itself rewrites
PATCHED_ENTRIES = (symbols.DrawGrassLeft, symbols.DrawGrassRight)

# Routines that wait (for a key, for vsync, ...) are Python generators. Each
# `yield W` is a place where the original waits: W is the 6502 address it
# waits at (the head of its polling loop, or OSRDCH, which spins until a key
# arrives). In the game the harness parks the routine there and lets time
# pass; in verify it runs the original and the Python a stretch at a time,
# comparing them at each W, and letting real time pass in between.
OSRDCH = 0xFFE0
WAIT_POINTS: set[int] = {OSRDCH}
RESUME = 0xFF30                 # a trap the parked routine's time ends at


# Places the game jumps to after resetting the stack pointer (RestartGame
# does LDX startingStack : TXS : JMP MainLoop). A Python routine does that
# with g.jump(), which abandons every Python routine between it and the 6502.
JUMP_TARGETS: set[int] = {symbols.MainLoop}


class Jump(Exception):
    """Raised by g.jump(): leave for 6502 address pc with the stack pointer
    set to s, as TXS : JMP pc does."""

    def __init__(self, pc: int, s: int):
        super().__init__(f"jump to &{pc:04X} with S=&{s:02X}")
        self.pc, self.s = pc, s


class _WaitingCall:
    """What calling a waiting routine returns: it must be run with
    `yield from` (a plain call would silently do nothing)."""

    __slots__ = ("gen", "name", "started")

    def __init__(self, gen, name):
        self.gen, self.name, self.started = gen, name, False

    def __iter__(self):
        self.started = True
        return self.gen

    def __del__(self):
        if not self.started:
            print(f"ERROR: {self.name} (a waiting routine) was called without 'yield from'",
                  file=sys.stderr)


class Entry:
    def __init__(self, fn, name: str, offset: int, ignore: str):
        self.fn = fn
        self.name = name + (f"{offset:+d}" if offset else "")
        self.addr = getattr(symbols, name) + offset
        self.ignore = set(ignore.split())
        self.calls = 0
        self.failures: list[str] = []
        self.cycles = COSTS.get(self.name, 0)
        self.measured = 0
        self.skipped = 0
        self.inner = 0                  # calls made by other converted routines
        self.waits = inspect.isgeneratorfunction(fn)
        # For a waiting routine: `cycles` is its last stretch (after the last
        # wait), and wait_cycles[W] the average stretch that ends at wait W
        self.wait_cycles: dict[int, int] = {}
        self.wait_measured: dict[int, list] = {}
        prefix = self.name + "@"
        for k, v in COSTS.items():
            if k.startswith(prefix):
                self.wait_cycles[int(k[len(prefix):], 16)] = v

    def costs(self) -> dict[str, int]:
        out = {self.name: self.cycles}
        for w, c in self.wait_cycles.items():
            out[f"{self.name}@{w:04X}"] = c
        return out


def routine(name: str | None = None, offset: int = 0, ignore: str = "", waits: tuple = ()):
    """Register a converted routine. `offset` selects an alternative entry
    point (e.g. MakeSound-3). `ignore` lists registers/flags (from "a x y c z
    n v") whose exit values are scratch in the original and not reproduced.

    A routine that returns past its caller (StopDrawingEdge removes its
    caller's return address; DrawVergeByteLeft branches to it) sets g.up to
    the number of extra return addresses it drops. A Python routine that
    calls one with JSR must then return at once, with g.up one less.

    A routine that waits is a generator (see WAIT_POINTS); `waits` lists the
    addresses it yields at, other than OSRDCH. Callers run it with
    `yield from`, and so are waiting routines themselves."""
    WAIT_POINTS.update(waits)

    def deco(fn):
        e = Entry(fn, name or fn.__name__, offset, ignore)
        ROUTINES[e.addr] = e
        if e.waits:
            def waiting(g):
                if g.replay is not None:
                    e.inner += 1
                return (yield from fn(g))

            def counted_wait(g):
                return _WaitingCall(waiting(g), e.name)
            counted_wait.__name__, counted_wait.__doc__ = fn.__name__, fn.__doc__
            return counted_wait

        def counted(g):
            # Calls from other converted routines come straight here; they are
            # proved as part of the calling routine's comparison, so they only
            # count when that call is being checked (g.replay is set then, and
            # not in the unchecked runs between samples)
            if g.replay is not None:
                e.inner += 1
            fn(g)
        counted.__name__, counted.__doc__ = fn.__name__, fn.__doc__
        return counted
    return deco


class Mismatch(Exception):
    pass


class G:
    """What a converted routine sees: registers, flags, memory, the machine."""

    __slots__ = ("m", "a", "x", "y", "s", "up", "c", "z", "n", "v", "i", "mc", "replay", "io_log")

    def __init__(self, mc):
        self.mc = mc
        self.m = mc.mem
        self.a = self.x = self.y = 0
        self.s = 0xFF               # the stack pointer on entry (read only)
        self.up = 0                 # extra return addresses dropped (see routine)
        self.c = self.z = self.n = self.v = 0
        self.i = 0                  # the interrupt disable flag (SEI sets, CLI clears)
        self.replay = None          # in verify mode: the original's MOS/IO calls
        self.io_log = None

    # -- flag helpers ------------------------------------------------------

    def nz(self, value: int) -> int:
        """Set N and Z as a load or transfer of `value` would."""
        self.z = 1 if value & 0xFF == 0 else 0
        self.n = (value >> 7) & 1
        return value

    def cmp(self, reg: int, value: int):
        """Set C, Z and N as CMP/CPX/CPY reg, value would."""
        t = reg - value
        self.c = 0 if t < 0 else 1
        self.nz(t & 0xFF)

    # -- 6502 arithmetic, with the flags it leaves ---------------------------

    def adc(self, a: int, value: int) -> int:
        """a + value + C (binary mode), setting C, V, N and Z."""
        t = a + value + self.c
        self.v = 1 if (~(a ^ value) & (a ^ t) & 0x80) else 0
        self.c = t >> 8
        return self.nz(t & 0xFF)

    def sbc(self, a: int, value: int) -> int:
        """a - value - (1 - C) (binary mode), setting C, V, N and Z."""
        return self.adc(a, value ^ 0xFF)

    def adc_decimal(self, a: int, value: int) -> int:
        """a + value + C in decimal mode, with the NMOS 6502's flag behaviour."""
        lo = (a & 15) + (value & 15) + self.c
        if lo > 9:
            lo += 6
        t = (a & 0xF0) + (value & 0xF0) + (0x10 if lo > 15 else 0) + (lo & 15)
        self.z = 1 if (a + value + self.c) & 0xFF == 0 else 0
        self.n = (t >> 7) & 1
        self.v = 1 if (~(a ^ value) & (a ^ t) & 0x80) else 0
        if t > 0x9F:
            t += 0x60
        self.c = 1 if t > 0xFF else 0
        return t & 0xFF

    def sbc_decimal(self, a: int, value: int) -> int:
        """a - value - (1 - C) in decimal mode, with the NMOS 6502's flags
        (which are those of the binary subtraction)."""
        carry = self.c
        self.sbc(a, value)                  # sets C, V, N, Z as the NMOS does
        lo = (a & 15) - (value & 15) - 1 + carry
        hi = (a >> 4) - (value >> 4)
        if lo < 0:
            lo -= 6
            hi -= 1
        if hi < 0:
            hi -= 6
        return ((hi << 4) | (lo & 15)) & 0xFF

    def asl(self, value: int) -> int:
        self.c = value >> 7
        return self.nz((value << 1) & 0xFF)

    def lsr(self, value: int) -> int:
        self.c = value & 1
        return self.nz(value >> 1)

    def rol(self, value: int) -> int:
        t = (value << 1) | self.c
        self.c = t >> 8
        return self.nz(t & 0xFF)

    def ror(self, value: int) -> int:
        t = value | (self.c << 8)
        self.c = t & 1
        return self.nz(t >> 1)

    def bit(self, a: int, value: int):
        self.n = value >> 7
        self.v = (value >> 6) & 1
        self.z = 0 if a & value else 1

    def code(self, addr: int) -> int:
        """The game's own byte at a code address (not a harness trap)."""
        h = getattr(self.mc, "harness", None)
        if h is not None and addr in h.planted and self.m[addr] == TRAP_OPCODE:
            return h.saved[addr]
        return self.m[addr]

    def patch(self, addr: int, byte: int):
        """Write a byte into code, as self-modifying code does, keeping any
        harness trap at that address."""
        h = getattr(self.mc, "harness", None)
        if h is not None and addr in h.planted and self.m[addr] == TRAP_OPCODE:
            h.saved[addr] = byte
        else:
            self.m[addr] = byte

    def jsr(self, fn):
        """Call another converted routine as a JSR would: g.s is two lower
        while it runs (for routines that read the stack pointer). Plain
        function calls are for fall-throughs and tail jumps, which push
        nothing."""
        self.s = (self.s - 2) & 0xFF
        try:
            fn(self)
        finally:
            self.s = (self.s + 2) & 0xFF

    def jump(self, pc: int, s: int):
        """TXS : JMP pc, with the new stack pointer s (pc must be in
        JUMP_TARGETS). Nothing after this in any Python routine runs."""
        raise Jump(pc, s)

    def php(self) -> tuple:
        """The flags, as PHP would save them."""
        return (self.c, self.z, self.n, self.v)

    def plp(self, saved: tuple):
        self.c, self.z, self.n, self.v = saved

    def inc(self, value: int) -> int:
        return self.nz((value + 1) & 0xFF)

    def dec(self, value: int) -> int:
        return self.nz((value - 1) & 0xFF)

    # -- registers <-> CPU -------------------------------------------------

    def load(self, r: dict):
        self.a, self.x, self.y, self.s = r["a"], r["x"], r["y"], r["s"]
        p = r["p"]
        self.c, self.z, self.v, self.n = p & 1, (p >> 1) & 1, (p >> 6) & 1, (p >> 7) & 1
        self.i = (p >> 2) & 1

    def flags(self, p: int) -> int:
        return ((p & 0x38) | self.c | (self.z << 1) | (self.i << 2) | (self.v << 6)
                | (self.n << 7))

    # -- MOS and hardware --------------------------------------------------

    def _os(self, kind: str, args: tuple, do):
        if self.replay is not None:
            if not self.replay:
                raise Mismatch(f"extra {kind}{args} (original made no such call)")
            k, a, result = self.replay.pop(0)
            if (k, a) != (kind, args):
                raise Mismatch(f"{kind}{args} but original did {k}{a}")
            return result
        result = do()
        if self.io_log is not None:
            self.io_log.append((kind, args, result))
        return result

    # _no_mos_time: the oracle's MOS stubs add the MOS's own running time to
    # the cycle count. When a Python routine makes the call, that time is
    # already in the routine's measured cost (spent in the interruptible way
    # when it returns), so it is not added again here: added inside the
    # routine it was counted twice and, worse, in one uninterruptible lump
    # (a run of characters through PrintCharacter's OSWORD 10 took thousands
    # of cycles at once, the screen interrupts missed a section, and the
    # sky palette switch stayed 24 lines late from then on).

    def osbyte(self):
        """OSBYTE with A, X, Y; results come back in X, Y and C."""
        def do():
            cpu = self.mc.cpu
            cyc = cpu.cyc
            cpu.set(a=self.a, x=self.x, y=self.y, c=self.c)
            self.mc._osbyte(self.a, self.x, self.y)
            r = cpu.get()
            cpu.set(cyc=cyc)                # (see _no_mos_time)
            return r["x"], r["y"], r["p"] & 1
        self.x, self.y, self.c = self._os("osbyte", (self.a, self.x, self.y), do)

    def osword(self):
        """OSWORD with A and the parameter block at (Y X)."""
        block = self.x | (self.y << 8)
        n = {7: 8, 8: 14, 10: 1}.get(self.a, 0)
        args = (self.a, block, bytes(self.m[block:block + n]))

        def do():
            cyc = self.mc.cpu.cyc
            self.mc._osword(self.a, block)
            self.mc.cpu.set(cyc=cyc)        # (see _no_mos_time)
            return bytes(self.m[block:block + 9]) if self.a == 10 else None
        result = self._os("osword", args, do)
        if result is not None:
            self.m[block:block + 9] = result

    def oswrch(self):
        self._os("oswrch", (self.a,), lambda: self.mc.vdu(self.a))
        if self.replay is not None:
            # The character's effect on the mode 7 screen and the cursor is
            # part of the routine's result, so the replayed call draws it too
            # (verify puts the VDU state back to where the original started)
            self.mc.vdu(self.a)

    def osrdch(self):
        """OSRDCH: wait for a key (a generator: `yield from g.osrdch()`),
        returning it in A, with C set for ESCAPE."""
        mc = self.mc

        def read():
            if mc.key_buffer:
                mc.waiting_for_key = False
                ch = mc.key_buffer.pop(0)
                return ch, 1 if ch == 27 else 0
            mc.waiting_for_key = True
            return None
        while True:
            yield OSRDCH
            result = self._os("osrdch", (), read)
            if result is not None:
                self.a, self.c = result
                return

    def sheila(self, reg: int) -> int:
        """Read a hardware register at SHEILA+reg."""
        return self._os("sheila", (reg,), lambda: self.mc.io_read(0xFE00 + reg))

    def sheila_write(self, reg: int, value: int):
        """Write a hardware register at SHEILA+reg (replayed in verify: the
        original's write has already reached the hardware)."""
        self._os("sheila_write", (reg, value & 0xFF), lambda: self.mc.io_write(0xFE00 + reg, value & 0xFF))


def _dash_data_copy_map(mem) -> dict[int, int]:
    """The addresses CopyDashData copies between, worked out as it does:
    {screen-memory address: dash data block address}."""
    p = mem[symbols.dashDataAddress] | (mem[symbols.dashDataAddress + 1] << 8)
    r = mem[symbols.dashDataAddress + 2] | (mem[symbols.dashDataAddress + 3] << 8)
    pairs = {}
    for x in range(41):
        y, v = 79, 0
        while True:
            pairs[(r + y) & 0xFFFF] = (p + y) & 0xFFFF
            v += 1
            y = (y - 1) & 0xFF
            if y == mem[symbols.dashDataOffset + x]:
                break
        r = (r - v) & 0xFFFF
        p = (p + 0x80) & 0xFFFF
    return pairs


def _vdu_state(mc) -> tuple:
    """The MOS text driver's state outside memory (cursor, part-sent command)."""
    return mc.cx, mc.cy, mc.vdu_need, list(mc.vdu_queue)


def _set_vdu_state(mc, state: tuple):
    mc.cx, mc.cy, mc.vdu_need = state[:3]
    mc.vdu_queue[:] = state[3]


def _describe(addr: int) -> str:
    for back in range(0, 64):
        if addr - back in NAMES:
            return f"&{addr:04X} ({NAMES[addr - back]}{'+' + str(back) if back else ''})"
    return f"&{addr:04X}"


class Harness:
    def __init__(self, mc, verify: bool = False, sample: int = 1):
        self.mc = mc
        self.verify = verify
        # In verify mode, check the first 400 calls of each routine and then
        # one call in every `sample`; the rest just run the Python routine
        self.sample = sample
        self.saved: dict[int, int] = {}     # trap address -> the byte it replaces
        self.planted: set[int] = set()      # trap addresses that hold a trap now
        # Code from &7B00 to &7FFF is only in place while driving: CopyDashData
        # copies it there from the tail ends of the dash data blocks on the way
        # to the track (A bit 7 clear), and back again on the way to the menus
        # (A bit 7 set), where mode 7 then uses that memory as its screen.
        # Traps in that code are planted after it arrives and taken out before
        # it is copied back, so the parked copy never picks up a trap byte and
        # the mode 7 screen is never written to.
        self.moving: dict[int, int] = {}    # run address -> parked address
        self.g = G(mc)
        # Waiting routines (and, in verify, their checks) parked while time
        # passes: each resumes when the CPU reaches the RESUME trap
        self.parked: list = []

    def install(self):
        mem = self.mc.mem
        self.mc.harness = self
        parked = _dash_data_copy_map(mem)
        in_menus = bool(self.mc.ula_ctrl & 2)
        for addr, e in ROUTINES.items():
            self.mc.hooks[addr] = self._hook
            if addr in parked:
                self.moving[addr] = parked[addr]
                # In the menus the code is parked; on the track it is in place
                self.saved[addr] = mem[parked[addr]] if in_menus else mem[addr]
            else:
                self.saved[addr] = mem[addr]
        self.code_in_place = not in_menus
        self._set_traps(True)
        mem[RESUME] = TRAP_OPCODE
        self.mc.hooks[RESUME] = self._resume

    def _set_traps(self, on: bool):
        mem = self.mc.mem
        self._pick_up_patches()
        for addr, byte in self.saved.items():
            if addr in self.moving and not self.code_in_place:
                continue                    # that memory is the mode 7 screen now
            mem[addr] = TRAP_OPCODE if on else byte
            if on:
                self.planted.add(addr)
            else:
                self.planted.discard(addr)

    def _pick_up_patches(self):
        """The game writes RTS or CPX into the first byte of DrawGrassLeft
        and DrawGrassRight to turn them off and on. A byte written there
        over a trap is the routine's real first byte from now on."""
        mem = self.mc.mem
        for addr in PATCHED_ENTRIES:
            if addr in self.saved and mem[addr] != TRAP_OPCODE:
                self.saved[addr] = mem[addr]
                self.planted.discard(addr)

    def _hook(self, addr: int):
        copy = addr == symbols.CopyDashData
        to_menus = copy and self.mc.cpu.get()["a"] & 0x80
        if to_menus and self.code_in_place:
            # Take the traps out of the code before it is copied back
            for run in self.moving:
                self.mc.mem[run] = self.saved[run]
                self.planted.discard(run)
            self.code_in_place = False
        (self._verify if self.verify else self._run)(addr)
        if copy and not to_menus:
            # The code has just been copied into place: plant its traps
            mem = self.mc.mem
            self.code_in_place = True
            for run in self.moving:
                if mem[run] not in (self.saved[run], TRAP_OPCODE):
                    raise RuntimeError(f"moved code at &{run:04X} is &{mem[run]:02X}, "
                                       f"expected &{self.saved[run]:02X}")
                mem[run] = TRAP_OPCODE
                self.planted.add(run)

    # -- normal running: Python replaces the 6502 routine -------------------

    def _run(self, addr: int):
        e, g, cpu = ROUTINES[addr], self.g, self.mc.cpu
        r = cpu.get()
        if e.waits:
            g = G(self.mc)                  # its own: other routines run while it waits
            g.load(r)
            g.up = 0
            e.calls += 1
            self._drive(e, iter(e.fn(g)), g, r)
            return
        g.load(r)
        g.up = 0
        e.calls += 1
        try:
            e.fn(g)
        except Jump as j:
            self._jump(e, g, r, j)
            return
        self._finish(e, g, r)

    def _jump(self, e, g, r, j: Jump):
        """A Python routine has done TXS : JMP: set the registers and the new
        stack pointer, and go there once the routine's time has passed."""
        cpu, mem = self.mc.cpu, self.mc.mem
        cpu.set(a=g.a, x=g.x, y=g.y, p=g.flags(r["p"]), s=j.s)
        mem[0x100 + j.s] = (j.pc - 1) >> 8      # for the idle loop's RTS
        mem[0x100 + ((j.s - 1) & 0xFF)] = (j.pc - 1) & 0xFF
        cpu.set(s=(j.s - 2) & 0xFF)
        self.mc.spend(e.cycles)

    def _finish(self, e, g, r):
        """Hand a finished Python routine's registers back and return to its
        caller, spending the routine's 6502 time."""
        cpu = self.mc.cpu
        cpu.set(a=g.a, x=g.x, y=g.y, p=g.flags(r["p"]))
        if g.up:
            cpu.set(s=(r["s"] + 2 * g.up) & 0xFF)          # drop the caller's return address
        if e.cycles > 150 or e.waits:
            self.mc.spend(e.cycles)                 # stays interruptible
        else:
            cpu.set(cyc=r["cyc"] + e.cycles)
            cpu.rts()

    def _park(self, item, cycles: int):
        """Let `cycles` of time pass (interrupts and all), then resume `item`
        at the RESUME trap: its address goes on the stack for the idle loop's
        RTS to return to."""
        cpu, mem = self.mc.cpu, self.mc.mem
        s = cpu.get()["s"]
        mem[0x100 + s] = (RESUME - 1) >> 8
        mem[0x100 + ((s - 1) & 0xFF)] = (RESUME - 1) & 0xFF
        cpu.set(s=(s - 2) & 0xFF)
        self.parked.append(item)
        self.mc.spend(cycles)

    def _resume(self, addr: int):
        item = self.parked.pop()
        if item[0] == "check":
            self._drive_check(item[1])
        else:
            self._drive(*item[1:])

    def _drive(self, e, it, g, r):
        """Run a waiting routine on to its next wait (park it there) or to
        its end (return to its caller)."""
        try:
            w = next(it)
        except StopIteration:
            self._finish(e, g, r)
            return
        except Jump as j:
            self._jump(e, g, r, j)
            return
        # While it waits, interrupts are masked or not as its own SEI/CLI left them
        cpu = self.mc.cpu
        cpu.set(p=(cpu.get()["p"] & ~0x04) | (g.i << 2))
        self._park(("run", e, it, g, r), e.wait_cycles.get(w, 8))

    # -- verification: run both and compare ---------------------------------

    def _verify(self, addr: int):
        e, mc, cpu, mem = ROUTINES[addr], self.mc, self.mc.cpu, self.mc.mem
        if e.calls >= 400 and (e.calls + e.skipped) % self.sample:
            e.skipped += 1
            e.calls -= 1                        # _run counts it; keep 'calls' = checked
            self._run(addr)
            return
        if e.waits:
            self._drive_check(self._check_waiting(addr))
            return
        r0 = cpu.get()
        before = bytes(mem)
        vdu0 = _vdu_state(mc)
        s0 = r0["s"]
        # Where it returns to, and the stack then: normally, or (for a routine
        # that drops its caller's return address) to its caller's caller
        rets = []
        for up in (0, 1):
            lo, hi = 0x100 + ((s0 + 1 + 2 * up) & 0xFF), 0x100 + ((s0 + 2 + 2 * up) & 0xFF)
            rets.append(((mem[lo] | (mem[hi] << 8)) + 1, (s0 + 2 + 2 * up) & 0xFF))

        # 1. The original, single-stepped, with its MOS and hardware calls logged
        self._set_traps(False)
        g = G(mc)
        log: list = []
        real_trap, real_io, real_write = mc.trap, mc.io_read, mc.io_write
        self._record(mc, log)
        cpu.set(pc=addr)
        steps = 0
        s_low = s0
        try:
            while True:
                cpu.step()
                steps += 1
                r = cpu.get()
                if r["s"] < s_low:
                    s_low = r["s"]
                if (r["pc"], r["s"]) in rets:
                    went_up = rets.index((r["pc"], r["s"]))
                    ret = rets[went_up][0]
                    break
                if r["pc"] in JUMP_TARGETS:
                    went_up = "jump"
                    ret = r["pc"]
                    break
                if steps > 2_000_000:
                    raise RuntimeError(f"{e.name}: original did not return")
        finally:
            mc.trap, mc.io_read, mc.io_write = real_trap, real_io, real_write
            self._set_traps(True)
        r1 = cpu.get()
        after = bytes(mem)
        vdu1 = _vdu_state(mc)

        # 2. The Python routine from the same starting state
        mem[:] = before
        _set_vdu_state(mc, vdu0)
        g.load(r0)
        g.up = 0
        g.replay = list(log)
        problems: list[str] = []
        try:
            try:
                e.fn(g)
                jumped = None
            except Jump as j:
                jumped = j
            if went_up == "jump" or jumped:
                if not jumped:
                    problems.append(f"returned but the original jumped to &{ret:04X}")
                elif went_up != "jump":
                    problems.append(f"{jumped} but the original returned")
                elif (jumped.pc, jumped.s) != (ret, r1["s"]):
                    problems.append(f"{jumped} but the original jumped to &{ret:04X} "
                                    f"with S=&{r1['s']:02X}")
            elif g.up != went_up:
                problems.append(f"returned {g.up} levels up but original {went_up}")
            if g.replay:
                problems.append(f"missing call {g.replay[0][0]}{g.replay[0][1]}")
        except Mismatch as ex:
            problems.append(str(ex))
        want = G(mc)
        want.load(r1)
        for name in ("a", "x", "y", "c", "z", "n", "v", "i"):
            if name not in e.ignore and getattr(g, name) != getattr(want, name):
                problems.append(f"{name.upper()}={getattr(g, name)} but original {getattr(want, name)}")
        if bytes(mem) != after:
            # (the stack below where the original's stack pointer went is
            # scratch; the rest of page 1 holds data, positionNumber for one)
            diffs = [i for i in range(0x10000)
                     if mem[i] != after[i] and not 0x100 + s_low <= i < 0x200
                     and i not in self.planted]
            for i in diffs[:6]:
                problems.append(f"{_describe(i)} = &{mem[i]:02X} but original &{after[i]:02X}")
            if len(diffs) > 6:
                problems.append(f"... and {len(diffs) - 6} more bytes")
        e.calls += 1
        e.measured += r1["cyc"] - r0["cyc"]
        e.cycles = e.measured // e.calls
        if problems and len(e.failures) < 5:
            e.failures.append(f"call {e.calls} (A={r0['a']} X={r0['x']} Y={r0['y']}): "
                              + "; ".join(problems))

        # 3. Carry on from the original's result. The original was stepped with
        # interrupts held off, so wind the clock back and spend that time
        # again in the normal, interruptible way.
        mem[:] = after
        _set_vdu_state(mc, vdu1)
        self._set_traps(True)
        elapsed = r1["cyc"] - r0["cyc"]
        if elapsed > 150:
            cpu.set(cyc=r0["cyc"])
            m_ret = ret - 1
            s = r1["s"]
            mem[0x100 + s] = m_ret >> 8             # put the return address back
            mem[0x100 + ((s - 1) & 0xFF)] = m_ret & 0xFF
            cpu.set(s=s - 2)
            self.mc.spend(elapsed)

    def _drive_check(self, check):
        try:
            cycles = next(check)
        except StopIteration:
            return
        if isinstance(cycles, tuple):           # ("handover", run item, cycles)
            self._park(cycles[1], cycles[2])
            return
        self._park(("check", check), cycles)

    def _check_waiting(self, addr: int):
        """Verify a waiting routine (a generator itself: it yields the time to
        let pass at each wait). The original is single-stepped, as for any
        routine, until it reaches a wait point; then the Python runs from the
        same starting state to its matching yield, and memory is compared;
        then real time passes (interrupts, frames, keys) and both carry on
        from the original's state."""
        e, mc, cpu, mem = ROUTINES[addr], self.mc, self.mc.cpu, self.mc.mem
        r0 = cpu.get()
        vdu0 = _vdu_state(mc)
        s0 = r0["s"]
        lo, hi = 0x100 + ((s0 + 1) & 0xFF), 0x100 + ((s0 + 2) & 0xFF)
        ret = ((mem[lo] | (mem[hi] << 8)) + 1, (s0 + 2) & 0xFF)
        real = mc.trap, mc.io_read, mc.io_write
        problems: list[str] = []
        g = G(mc)
        g.load(r0)
        g.up = 0
        it = iter(e.fn(g))
        start, start_vdu = bytes(mem), vdu0     # where both start this stretch
        seg_cyc = r0["cyc"]
        waits = 0
        s_low = s0
        cpu.set(pc=addr)
        while True:
            # 1. The original, to its next wait or its end
            self._set_traps(False)
            log: list = []
            self._record(mc, log)
            steps = 0
            try:
                while True:
                    cpu.step()
                    steps += 1
                    r = cpu.get()
                    if r["s"] < s_low:
                        s_low = r["s"]
                    if (r["pc"], r["s"]) == ret:
                        w = None
                        break
                    if r["pc"] in JUMP_TARGETS:
                        w = ("jump", r["pc"], r["s"])
                        break
                    if r["pc"] in WAIT_POINTS:
                        w = r["pc"]
                        break
                    if steps > 2_000_000:
                        raise RuntimeError(f"{e.name}: original did not reach a wait or return")
            finally:
                mc.trap, mc.io_read, mc.io_write = real
                self._set_traps(True)
            r1 = cpu.get()
            end, end_vdu = bytes(mem), _vdu_state(mc)
            elapsed = r1["cyc"] - seg_cyc

            # 2. The Python, from the same state, to the same place
            if not problems:
                mem[:] = start
                _set_vdu_state(mc, start_vdu)
                g.replay = log
                try:
                    try:
                        got = next(it)
                    except StopIteration:
                        got = None
                    except Jump as j:
                        got = ("jump", j.pc, j.s)
                    if got != w:
                        def where(v):
                            if v is None:
                                return "returns"
                            if isinstance(v, tuple):
                                return f"jumps to &{v[1]:04X} with S=&{v[2]:02X}"
                            return f"waits at &{v:04X}"
                        problems.append(f"after {waits} waits the Python {where(got)} "
                                        f"but the original {where(w)}")
                    if g.replay:
                        problems.append(f"missing call {g.replay[0][0]}{g.replay[0][1]}")
                except Mismatch as ex:
                    problems.append(str(ex))
                if w is None or isinstance(w, tuple):
                    want = G(mc)
                    want.load(r1)
                    for name in ("a", "x", "y", "c", "z", "n", "v", "i"):
                        if name not in e.ignore and getattr(g, name) != getattr(want, name):
                            problems.append(f"{name.upper()}={getattr(g, name)} but original "
                                            f"{getattr(want, name)}")
                if bytes(mem) != end:
                    diffs = [i for i in range(0x10000)
                             if mem[i] != end[i] and not 0x100 + s_low <= i < 0x200
                             and i not in self.planted]
                    at = f"at wait {waits + 1} (&{w:04X}): " if isinstance(w, int) else ""
                    for i in diffs[:6]:
                        problems.append(f"{at}{_describe(i)} = &{mem[i]:02X} but original &{end[i]:02X}")
                    if len(diffs) > 6:
                        problems.append(f"... and {len(diffs) - 6} more bytes")
                mem[:] = end
                _set_vdu_state(mc, end_vdu)

            # 3. Carry on from the original's state, spending this stretch's
            # time in the interruptible way (it was stepped with interrupts off)
            cpu.set(cyc=seg_cyc)
            if not isinstance(w, int):
                break
            waits += 1
            e.wait_measured.setdefault(w, []).append(elapsed)
            ms = e.wait_measured[w]
            e.wait_cycles[w] = sum(ms) // len(ms)
            if self.sample > 1 and waits >= 400:
                # A long call (FinishRace runs thousands of passes): like the
                # sampling of calls, check its first 400 stretches and hand
                # the rest to the Python, which carries on as in the game
                # (--full checks every stretch)
                e.calls += 1
                if problems and len(e.failures) < 5:
                    e.failures.append(f"call {e.calls} (A={r0['a']} X={r0['x']} Y={r0['y']}): "
                                      + "; ".join(problems))
                g.replay = None
                cpu.set(s=s0)                   # the original's own stack is dropped
                yield ("handover", ("run", e, it, g, r0), elapsed)
                return
            yield elapsed                       # (parked: time passes)
            cpu.set(pc=w)
            start, start_vdu = bytes(mem), _vdu_state(mc)
            seg_cyc = cpu.cyc

        e.calls += 1
        e.measured += elapsed
        e.cycles = e.measured // e.calls
        if problems and len(e.failures) < 5:
            e.failures.append(f"call {e.calls} (A={r0['a']} X={r0['x']} Y={r0['y']}): "
                              + "; ".join(problems))
        m_ret = (ret[0] if w is None else w[1]) - 1     # (or where it jumped to)
        s = r1["s"]
        mem[0x100 + s] = m_ret >> 8                 # put the return address back
        mem[0x100 + ((s - 1) & 0xFF)] = m_ret & 0xFF
        cpu.set(s=(s - 2) & 0xFF)
        self.mc.spend(elapsed)

    def _record(self, mc, log: list):
        """While the original runs, note every MOS call and hardware read."""
        real_trap, real_io, real_write = mc.trap, mc.io_read, mc.io_write
        from .oracle import machine as M

        def trap(addr: int):
            r = mc.cpu.get()
            m = mc.mem
            if addr == M.OSBYTE:
                real_trap(addr)
                r2 = mc.cpu.get()
                log.append(("osbyte", (r["a"], r["x"], r["y"]), (r2["x"], r2["y"], r2["p"] & 1)))
            elif addr == M.OSWORD:
                block = r["x"] | (r["y"] << 8)
                n = {7: 8, 8: 14, 10: 1}.get(r["a"], 0)
                args = (r["a"], block, bytes(m[block:block + n]))
                real_trap(addr)
                log.append(("osword", args, bytes(m[block:block + 9]) if r["a"] == 10 else None))
            elif addr == M.OSWRCH:
                real_trap(addr)
                log.append(("oswrch", (r["a"],), None))
            elif addr == M.OSRDCH:
                real_trap(addr)
                r2 = mc.cpu.get()
                log.append(("osrdch", (), None if r2["pc"] == M.OSRDCH else (r2["a"], r2["p"] & 1)))
            else:
                real_trap(addr)

        def io_read(addr: int) -> int:
            v = real_io(addr)
            if addr < 0xFF00:
                log.append(("sheila", (addr & 0xFF,), v))
            return v

        def io_write(addr: int, v: int):
            real_write(addr, v)
            if addr < 0xFF00:
                log.append(("sheila_write", (addr & 0xFF, v), None))

        mc.trap, mc.io_read, mc.io_write = trap, io_read, io_write

    # -- reporting ----------------------------------------------------------

    def report(self) -> str:
        lines = []
        for e in sorted(ROUTINES.values(), key=lambda e: e.name):
            status = "FAIL" if e.failures else ("ok  " if e.calls else ("via " if e.inner else "----"))
            lines.append(f"{status} {e.name:<24} {e.calls:>7} checked {e.inner:>7} via callers"
                         f"  ~{e.cycles} cycles")
            lines.extend("       " + f for f in e.failures)
        return "\n".join(lines)
