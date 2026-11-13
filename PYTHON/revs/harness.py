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

from . import code_vars, picture, symbols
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

# Return addresses verify gives the original when it checks a call made from
# Python (which pushed none): reaching one of these with the stack pointer
# back where it belongs means the original has returned, one level up or two
SENTINELS = (0xFF40, 0xFF50)

# A trap a Python interrupt handler leaves through, once its time has passed:
# it does the RTI (or the JMP to the next handler)
IRQ_EXIT = 0xFF60

# The oracle's cycles for RTS and RTI (the idle loop and IRQ_EXIT end with one)
RTS_CYCLES = RTI_CYCLES = 6


# Places the game jumps to after resetting the stack pointer (RestartGame
# does LDX startingStack : TXS : JMP MainLoop). A Python routine does that
# with g.jump(), which abandons every Python routine between it and the 6502.
JUMP_TARGETS: set[int] = {symbols.MainLoop}

COPY_DASH = symbols.CopyDashData
ENTRY = symbols.Entry                   # the first instruction of the game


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


def _wait_name(v) -> str:
    return "start" if v is None else (v if isinstance(v, str) else f"{v:04X}")


def _wait_value(s: str):
    return None if s == "start" else (s if s in ("end", "jump") else int(s, 16))


class Entry:
    def __init__(self, fn, name: str, offset: int, ignore: str, waits: tuple = (),
                 timed: bool = False, interrupt: int | None = None, boot: bool = False,
                 addr: int | None = None):
        self.fn = fn
        # Boot code: run once, before the code is in place, so never trapped
        # by install() (see Harness.boot)
        self.boot = boot
        # A timed routine's stretches are costed by path, (previous wait,
        # this wait), with "end" and "jump" for its last stretch: the first
        # pass and later passes round a loop cost different amounts, and its
        # hardware writes must land on the original's cycles (ScreenHandler)
        self.timed = timed
        # An interrupt handler: entered by an interrupt, not a JSR, and left
        # by RTI, or by JMP (vector) to the next handler, where `interrupt`
        # is the address of that vector (see Harness._irq_exit)
        self.interrupt = interrupt
        # Its own wait points (not those of routines it calls): only these
        # count towards handing a long call over (see _check_waiting)
        self.own_waits = set(waits)
        self.name = name + (f"{offset:+d}" if offset else "")
        self.addr = (getattr(symbols, name) if addr is None else addr) + offset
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
        # (for a timed routine, wait_cycles[(previous, W)])
        self.wait_cycles: dict = {}
        self.wait_measured: dict = {}       # key -> [total, count]
        prefix = self.name + "@"
        for k, v in COSTS.items():
            if k.startswith(prefix):
                key = k[len(prefix):]
                if ">" in key:
                    a, b = key.split(">")
                    self.wait_cycles[(_wait_value(a), _wait_value(b))] = v
                else:
                    self.wait_cycles[int(key, 16)] = v

    def wait_cost(self, prev, w) -> int:
        """The time of the stretch that ends at wait w (prev: the wait it
        started at, None at the start)."""
        return self.wait_cycles.get((prev, w) if self.timed else w, 8)

    def end_cost(self, prev, how: str = "end") -> int:
        """The time of the last stretch, from wait prev to the return
        ("end") or the jump ("jump")."""
        if self.timed:
            return self.wait_cycles.get((prev, how), self.cycles)
        return self.cycles

    def note(self, prev, w, elapsed: int):
        """A measured stretch, from prev to w (a wait, "end" or "jump")."""
        if not self.timed:
            if not isinstance(w, int):
                return
            key = w
        else:
            key = (prev, w)
        t = self.wait_measured.setdefault(key, [0, 0])
        t[0] += elapsed
        t[1] += 1
        self.wait_cycles[key] = t[0] // t[1]

    def costs(self) -> dict[str, int]:
        out = {self.name: self.cycles}
        for w, c in self.wait_cycles.items():
            if isinstance(w, tuple):
                out[f"{self.name}@{_wait_name(w[0])}>{_wait_name(w[1])}"] = c
            else:
                out[f"{self.name}@{w:04X}"] = c
        return out


def routine(name: str | None = None, offset: int = 0, ignore: str = "", waits: tuple = (),
            timed: bool = False, interrupt: int | None = None, boot: bool = False):
    """Register a converted routine. `offset` selects an alternative entry
    point (e.g. MakeSound-3). `ignore` lists registers/flags (from "a x y c z
    n v") whose exit values are scratch in the original and not reproduced.

    A routine that returns past its caller (StopDrawingEdge removes its
    caller's return address; DrawVergeByteLeft branches to it) sets g.up to
    the number of extra return addresses it drops. A Python routine that
    calls one with JSR must then return at once, with g.up one less.

    A routine that waits is a generator (see WAIT_POINTS); `waits` lists the
    addresses it yields at, other than OSRDCH. Callers run it with
    `yield from`, and so are waiting routines themselves.

    `timed` costs its stretches by path (see Entry); `interrupt` marks an
    interrupt handler, giving the address of the vector it passes
    interrupts on through. Its Python ends with a plain return where the
    original has RTI (the harness does the RTI: the flags come back from
    the stack), and does JMP (vector) with g.jump(target, g.s).

    `boot` marks the boot code (Entry to SetupGame), which is not trapped
    where it runs: see Harness.boot."""
    WAIT_POINTS.update(waits)

    def deco(fn):
        e = Entry(fn, name or fn.__name__, offset, ignore, waits, timed, interrupt, boot)
        ROUTINES[e.addr] = e
        if e.waits:
            def waiting(g):
                if g.replay is not None:
                    e.inner += 1
                    return (yield from _costed(e, fn(g)))
                h = getattr(g.mc, "harness", None)
                if h is None:
                    return (yield from fn(g))
                return (yield from h.python_wait(e, g))

            def counted_wait(g):
                return _WaitingCall(waiting(g), e.name)
            counted_wait.__name__, counted_wait.__doc__ = fn.__name__, fn.__doc__
            return counted_wait

        counted = _counted(e)
        counted.__name__, counted.__doc__ = fn.__name__, fn.__doc__
        counted.entry = e
        return counted
    return deco


def _counted(e: "Entry"):
    """How Python code calls entry e. While the calling routine is being
    checked (g.replay is set) the call is proved as part of its comparison,
    and counted as "via callers". Otherwise the harness runs it, checking it
    in verify mode just as it checks a call from the 6502 (see
    Harness.python_call)."""
    fn = e.fn

    def counted(g):
        if g.replay is not None:
            e.inner += 1
            if e.addr == COPY_DASH:
                g.mc.harness.replayed_copy(g)
            fn(g)
            return
        h = getattr(g.mc, "harness", None)
        if h is None:
            fn(g)
        else:
            h.python_call(e, g)
    e.call = counted
    return counted


# -- The extra tracks' own code ------------------------------------------------
# Each extra track file brings code of its own, assembled at trackData (&5300)
# with the track's data, so the same routine sits at a different address in
# each track (revs/track_symbols.py), and some differ in their code between
# tracks. They are registered per track with @track_routine, and the loaded
# track's are put into ROUTINES by select_track (called when a Harness is made).

TRACK_ROUTINES: dict[str, dict[str, object]] = {}   # track -> name -> function
_track_active: dict[str, "Entry"] = {}             # name -> the loaded track's entry
_track_entries: dict[str, dict[str, "Entry"]] = {}  # track -> name -> its entry


def track_routine(name: str, *tracks: str, ignore: str = ""):
    """Register fn as the routine `name` in the given tracks' files. Returns
    a function that calls the loaded track's version of `name` (as a JSR
    from other Python code would)."""
    def deco(fn):
        for t in tracks:
            TRACK_ROUTINES.setdefault(t, {})[name] = (fn, ignore)

        def call(g):
            e = _track_active.get(name)
            if e is None:
                raise RuntimeError(f"{name}: not in the loaded track ({getattr(g.mc, 'track', '?')})")
            e.call(g)
        call.__name__, call.__doc__ = name, fn.__doc__
        return call
    return deco


def select_track(track: str):
    """Put the given track's own routines into ROUTINES (taking out any other
    track's), at their addresses in that track's file."""
    from .track_symbols import TRACKS
    for name, e in list(_track_active.items()):
        if ROUTINES.get(e.addr) is e:
            del ROUTINES[e.addr]
    _track_active.clear()
    entries = _track_entries.setdefault(track, {})
    for name, (fn, ignore) in TRACK_ROUTINES.get(track, {}).items():
        e = entries.get(name)
        if e is None:                       # (made once, so its counts last across boots)
            e = Entry(fn, name, 0, ignore, addr=TRACKS[track][name])
            e.name = f"{name} ({track})"
            e.cycles = COSTS.get(e.name, 0)
            _counted(e)
            entries[name] = e
        ROUTINES[e.addr] = e
        _track_active[name] = e


def routine_at(addr: int):
    """The Python routine registered at a code address, as a function to call
    (for code that a track has re-pointed at its own routines)."""
    e = ROUTINES.get(addr)
    if e is None:
        raise RuntimeError(f"no converted routine at &{addr:04X}")
    return e.call


class Mismatch(Exception):
    pass


class G:
    """What a converted routine sees: registers, flags, memory, the machine."""

    __slots__ = ("m", "a", "x", "y", "s", "up", "c", "z", "n", "v", "i", "mc", "replay", "io_log",
                 "cv", "scr")

    def __init__(self, mc):
        self.mc = mc
        self.m = mc.mem
        self.cv = getattr(mc, "code_vars", None)     # the values the original keeps in its code
        self.scr = getattr(mc, "scr", mc.mem)        # the picture (revs/picture.py)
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
        """The game's own byte at a code address (not a harness trap), as
        the loaded track has changed it (revs/code_vars.py: track_code)."""
        tc = getattr(self.cv, "track_code", None)
        if tc and addr in tc:
            return tc[addr]
        h = getattr(self.mc, "harness", None)
        if h is not None and addr in h.planted and self.m[addr] == TRAP_OPCODE:
            return h.saved[addr]
        return self.m[addr]

    def jsr_site(self, addr: int, original, original_addr: int | None = None):
        """The JSR at code address addr, which an extra track may have
        re-pointed at its own code (revs/game/extra_tracks.py): call
        `original` while it still points there, else the track's routine."""
        target = self.code16(addr + 1)
        if self.code(addr) != 0x20:
            raise RuntimeError(f"&{addr:04X}: not a JSR (&{self.code(addr):02X})")
        want = original.entry.addr if original_addr is None else original_addr
        self.jsr(original if target == want else routine_at(target))

    def code16(self, addr: int) -> int:
        """The game's own two-byte operand at a code address."""
        return self.code(addr) | (self.code(addr + 1) << 8)

    def patch(self, addr: int, byte: int):
        """Change a byte of code, as an extra track does when it loads. In
        the game this goes in the track's table of changes (code_vars
        track_code) and the code is left alone; with the store mirrored the
        byte is written into the code, keeping any harness trap there."""
        tc = getattr(self.cv, "track_code", None)
        if tc is not None:
            tc[addr] = byte
            return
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

    def jsr_wait(self, fn):
        """g.jsr for a waiting routine: `yield from g.jsr_wait(fn)`."""
        self.s = (self.s - 2) & 0xFF
        try:
            return (yield from fn(self))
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


def _where(v) -> str:
    if v is None:
        return "returns"
    if isinstance(v, tuple):
        return f"jumps to &{v[1]:04X} with S=&{v[2]:02X}"
    return f"waits at &{v:04X}"


class _Regs:
    """Registers that always match (for memory-only comparisons)."""

    def __init__(self, r):
        p = r["p"]
        self.a, self.x, self.y = r["a"], r["x"], r["y"]
        self.c, self.z, self.v, self.n = p & 1, (p >> 1) & 1, (p >> 6) & 1, (p >> 7) & 1
        self.i = (p >> 2) & 1


def _costed(e, it, prev=None):
    """Run a waiting routine called from Python, turning each of its own
    waits into ("spend", W, cycles) with the time measured for that routine
    at W, so the routine driving the caller lets the right time pass (the
    caller's own measurements do not cover waits inside its callees)."""
    it = iter(it)
    while True:
        try:
            w = next(it)
        except StopIteration as stop:
            return stop.value
        if isinstance(w, int):
            cost = e.wait_cost(prev, w)
            prev = w
            yield ("spend", w, cost)
        else:
            prev = w[1]
            yield w


def _rti_flags(g, p: int):
    """The flags RTI takes off the stack."""
    g.c, g.z, g.i = p & 1, (p >> 1) & 1, (p >> 2) & 1
    g.v, g.n = (p >> 6) & 1, (p >> 7) & 1


def _same_memory(mem, want: bytes, s_low: int) -> bool:
    """Memory equals `want` outside the stack the original used (page 1 from
    s_low up), compared in slices (a byte-by-byte scan is only needed when
    something differs)."""
    cut = 0x100 + s_low
    return mem[:cut] == want[:cut] and mem[0x200:] == want[0x200:]


def _describe(addr: int) -> str:
    for back in range(0, 64):
        if addr - back in NAMES:
            return f"&{addr:04X} ({NAMES[addr - back]}{'+' + str(back) if back else ''})"
    return f"&{addr:04X}"


class Harness:
    def __init__(self, mc, verify: bool = False, sample: int = 1, native: bool = False,
                 only: set[str] | None = None):
        self.mc = mc
        self.verify = verify
        select_track(getattr(mc, "track", "Silverstone"))
        # The values the original keeps in its own code (revs/code_vars.py):
        # kept at their code addresses while original 6502 code runs beside
        # the Python (verify, only=), else as Python values
        code_vars.make(mc, mirrored=verify or only is not None)
        # Likewise the picture (revs/picture.py): the memory itself, or a
        # buffer of its own once the boot is done
        picture.make(mc, mirrored=verify or only is not None)
        # Swap in just these routines (by name), the rest running as the
        # original: for proving changes on another release of the game, whose
        # other code differs (tools/verify_cas.py), never to skip a failure
        self.only = only
        # On the native Platform (revs/native.py) the routines are called by
        # address, so no trap bytes are written into the game's memory; the
        # bookkeeping of which entries are live (moving code) is the same
        self.native = native
        if native and verify:
            raise ValueError("verify needs the oracle's 6502 core")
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
        # Python interrupt handlers on their way out: (time the interrupted
        # code still had to spend, what to do at IRQ_EXIT)
        self.irq_saved: list[int] = []
        self.irq_exits: list = []

    def install(self):
        mem = self.mc.mem
        self.mc.harness = self
        picture.separate(self.mc)           # (the boot is done: plain buffer only)
        parked = _dash_data_copy_map(mem)
        in_menus = bool(self.mc.ula_ctrl & 2)
        for addr, e in ROUTINES.items():
            if e.boot or (self.only is not None and e.name not in self.only):
                continue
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
        mem[IRQ_EXIT] = TRAP_OPCODE
        self.mc.hooks[IRQ_EXIT] = self._irq_exit_trap

    def boot(self):
        """Use instead of install(), straight after boot_revs, before the
        CPU has run: the boot code runs as Python (checked in verify), and
        the other routines' traps go in once it has reached MainLoop. The
        boot code moves the code into place, so until then their addresses
        hold other things (and after it, Entry's &1200 is the middle of
        BuildPlayerCar), so only Entry is trapped, and only until it runs."""
        mem = self.mc.mem
        self.mc.harness = self
        self.boot_byte = mem[ENTRY]
        if not self.native:
            mem[ENTRY] = TRAP_OPCODE
        self.mc.hooks[ENTRY] = self._boot_hook

    def _boot_hook(self, addr: int):
        mc, cpu = self.mc, self.mc.cpu
        mc.mem[ENTRY] = self.boot_byte
        del mc.hooks[ENTRY]
        cpu.set(pc=ENTRY)                   # (the trap has moved past it)
        e = ROUTINES[ENTRY]
        if self.verify:
            self._check_boot(e)
            return
        r = cpu.get()
        g = G(mc)
        g.load(r)
        g.up = 0
        e.calls += 1
        try:
            e.fn(g)
        except Jump as j:
            self.install()
            self._jump(e, g, r, j)
            return
        raise RuntimeError("Entry returned (the boot code ends by falling into MainLoop)")

    def _check_boot(self, e):
        """Verify the boot: the original single-stepped from Entry until it
        reaches MainLoop, then the Python from the same state, which must
        jump to MainLoop with the same stack pointer, registers and memory.
        Then carry on from the original's state, with the traps in."""
        mc, cpu, mem = self.mc, self.mc.cpu, self.mc.mem
        r0 = cpu.get()
        before = bytes(mem)
        vdu0 = _vdu_state(mc)
        log: list = []
        real = mc.trap, mc.io_read, mc.io_write
        self._record(mc, log)
        steps = 0
        s_low = r0["s"]
        try:
            while True:
                cpu.step()
                steps += 1
                r = cpu.get()
                if r["s"] < s_low:
                    s_low = r["s"]
                if r["pc"] == symbols.MainLoop:
                    break
                if steps > 5_000_000:
                    raise RuntimeError("Entry: the original boot did not reach MainLoop")
        finally:
            mc.trap, mc.io_read, mc.io_write = real
        r1 = cpu.get()
        after = bytes(mem)
        vdu1 = _vdu_state(mc)

        mem[:] = before
        _set_vdu_state(mc, vdu0)
        g = G(mc)
        g.load(r0)
        g.up = 0
        g.replay = list(log)
        problems: list[str] = []
        try:
            try:
                e.fn(g)
                problems.append("returned, but the original went on into MainLoop")
            except Jump as j:
                if (j.pc, j.s) != (symbols.MainLoop, r1["s"]):
                    problems.append(f"{j} but the original reached MainLoop with S=&{r1['s']:02X}")
            if g.replay:
                problems.append(f"missing call {g.replay[0][0]}{g.replay[0][1]}")
        except Mismatch as ex:
            problems.append(str(ex))
        g.replay = None
        self._compare(e, g, r1, after, s_low, problems)
        elapsed = r1["cyc"] - r0["cyc"]
        e.calls += 1
        e.measured += elapsed
        e.cycles = e.measured // e.calls
        if problems:
            e.failures.append("the boot: " + "; ".join(problems))

        # Carry on from the original's state, spending its time the
        # interruptible way, with the traps in from here
        mem[:] = after
        _set_vdu_state(mc, vdu1)
        self.install()
        cpu.set(cyc=r0["cyc"])
        m_ret = symbols.MainLoop - 1
        s = r1["s"]
        mem[0x100 + s] = m_ret >> 8
        mem[0x100 + ((s - 1) & 0xFF)] = m_ret & 0xFF
        cpu.set(s=(s - 2) & 0xFF)
        self.mc.spend(elapsed)

    def _set_traps(self, on: bool):
        mem = self.mc.mem
        self._pick_up_patches()
        saved = self.saved
        if self.code_in_place or not self.moving:
            addrs = saved
        else:
            addrs = [a for a in saved if a not in self.moving]   # (mode 7 screen now)
        if on:
            if not self.native:
                for addr in addrs:
                    mem[addr] = TRAP_OPCODE
            self.planted.update(addrs)
        else:
            if not self.native:
                for addr in addrs:
                    mem[addr] = saved[addr]
            self.planted.difference_update(addrs)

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
        copy = addr == symbols.CopyDashData and self.moving
        to_menus = copy and self.mc.cpu.get()["a"] & 0x80
        if to_menus:
            self._code_leaving()
        (self._verify if self.verify else self._run)(addr)
        if copy and not to_menus:
            self._code_arrived()

    def _code_leaving(self):
        """CopyDashData is about to copy the moving code back to its parked
        place (A bit 7 set): take the traps out of it first."""
        if self.code_in_place:
            for run in self.moving:
                if not self.native:
                    self.mc.mem[run] = self.saved[run]
                self.planted.discard(run)
            self.code_in_place = False

    def _code_arrived(self):
        """CopyDashData has just copied the moving code into place: plant its
        traps."""
        mem = self.mc.mem
        self.code_in_place = True
        for run in self.moving:
            if mem[run] not in (self.saved[run], TRAP_OPCODE):
                raise RuntimeError(f"moved code at &{run:04X} is &{mem[run]:02X}, "
                                   f"expected &{self.saved[run]:02X}")
            if not self.native:
                mem[run] = TRAP_OPCODE
            self.planted.add(run)

    def _watch(self, r):
        """An original being stepped (traps out) has reached CopyDashData:
        note where the moving code is going, so the traps go back in the
        right places when the stepping ends."""
        if self.moving:
            self.code_in_place = not r["a"] & 0x80

    def replayed_copy(self, g):
        """CopyDashData called from Python inside a check. The original ran
        with every trap out, so the Python copies without them too."""
        if g.a & 0x80:
            for run in self.moving:
                if g.m[run] == TRAP_OPCODE:
                    g.m[run] = self.saved[run]

    # -- normal running: Python replaces the 6502 routine -------------------

    def _run(self, addr: int):
        e, g, cpu = ROUTINES[addr], self.g, self.mc.cpu
        r = cpu.get()
        if e.interrupt is not None:
            self._irq_enter()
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

    def _jump(self, e, g, r, j: Jump, prev=None):
        """A Python routine has done TXS : JMP: set the registers and the new
        stack pointer, and go there once the routine's time has passed."""
        cpu, mem = self.mc.cpu, self.mc.mem
        cycles = e.end_cost(prev, "jump") if e.waits else e.cycles
        cpu.set(a=g.a, x=g.x, y=g.y, p=g.flags(r["p"]), s=j.s)
        if e.interrupt is not None:
            self._irq_leave(("pc", j.pc), cycles)
            return
        mem[0x100 + j.s] = (j.pc - 1) >> 8      # for the idle loop's RTS
        mem[0x100 + ((j.s - 1) & 0xFF)] = (j.pc - 1) & 0xFF
        cpu.set(s=(j.s - 2) & 0xFF)
        self.mc.spend(cycles)

    def _finish(self, e, g, r, prev=None):
        """Hand a finished Python routine's registers back and return to its
        caller, spending the routine's 6502 time."""
        cpu = self.mc.cpu
        cycles = e.end_cost(prev) if e.waits else e.cycles
        cpu.set(a=g.a, x=g.x, y=g.y, p=g.flags(r["p"]))
        if e.interrupt is not None:
            cpu.set(s=r["s"])
            self._irq_leave(("rti",), cycles - RTI_CYCLES)
            return
        if g.up:
            cpu.set(s=(r["s"] + 2 * g.up) & 0xFF)          # drop the caller's return address
        if cycles > 150 or e.waits:
            self.mc.spend(cycles)                   # stays interruptible
        else:
            # (the measured cost includes the RTS, and so does this RTS)
            cpu.set(cyc=r["cyc"] + max(0, cycles - RTS_CYCLES))
            cpu.rts()

    # -- interrupt handlers ---------------------------------------------------

    def _irq_enter(self):
        """A Python interrupt handler starts. If the interrupt came while
        Python time was being spent (the idle loop), the rest of that time
        is put aside: the handler spends its own, with interrupts masked,
        and the interrupted code gets its time back when the handler leaves."""
        self.irq_saved.append(self.mc.idle_cycles)
        self.mc.idle_cycles = 0

    def _irq_leave(self, action: tuple, cycles: int):
        """Leave a Python interrupt handler, with the CPU's registers (and
        stack pointer) set as they are just before its RTI or JMP: spend the
        rest of its time, then at IRQ_EXIT do the RTI (action ("rti",)) or
        go to the next handler (("pc", address))."""
        cpu, mem = self.mc.cpu, self.mc.mem
        s = cpu.get()["s"]
        mem[0x100 + s] = (IRQ_EXIT - 1) >> 8
        mem[0x100 + ((s - 1) & 0xFF)] = (IRQ_EXIT - 1) & 0xFF
        cpu.set(s=(s - 2) & 0xFF)
        self.irq_exits.append(action)
        self.mc.spend(max(0, cycles))

    def _irq_exit_trap(self, addr: int):
        action = self.irq_exits.pop()
        self.mc.idle_cycles += self.irq_saved.pop()
        if action[0] == "rti":
            self.mc.cpu.rti()
        else:
            self.mc.cpu.set(pc=action[1])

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

    def _drive(self, e, it, g, r, prev=None):
        """Run a waiting routine on to its next wait (park it there) or to
        its end (return to its caller). prev: the wait it is parked at."""
        try:
            w = next(it)
        except StopIteration:
            self._finish(e, g, r, prev)
            return
        except Jump as j:
            self._jump(e, g, r, j, prev)
            return
        if isinstance(w, tuple):                # ("spend", W, cycles) from a check
            cycles = w[2]                       # of a call made from Python
            prev = w[1]
        else:
            cycles = e.wait_cost(prev, w)
            prev = w
        # While it waits, interrupts are masked or not as its own SEI/CLI left them
        cpu = self.mc.cpu
        cpu.set(p=(cpu.get()["p"] & ~0x04) | (g.i << 2))
        self._park(("run", e, it, g, r, prev), cycles)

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
                if r["pc"] == COPY_DASH:
                    self._watch(r)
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
        if not _same_memory(mem, after, s_low):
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
        chain = None
        if e.interrupt is not None:
            # Entered by an interrupt: P, then the return address (not less
            # one), are on the stack, and RTI takes all three. The other way
            # out is JMP (vector) to the next handler, with the stack as it was
            self._irq_enter()
            lo, hi = 0x100 + ((s0 + 2) & 0xFF), 0x100 + ((s0 + 3) & 0xFF)
            ret = (mem[lo] | (mem[hi] << 8), (s0 + 3) & 0xFF)
            chain = mem[e.interrupt] | (mem[e.interrupt + 1] << 8)
        else:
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
        waits = own = 0
        prev = None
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
                    if r["pc"] == COPY_DASH:
                        self._watch(r)
                    if r["pc"] in JUMP_TARGETS or (r["pc"] == chain and r["s"] == s0):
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
                        if e.interrupt is not None:
                            # (the harness's RTI: the flags come off the stack)
                            _rti_flags(g, mem[0x100 + ((s0 + 1) & 0xFF)])
                    except Jump as j:
                        got = ("jump", j.pc, j.s)
                    if isinstance(got, tuple) and got[0] == "spend":
                        got = got[1]                # (a wait inside a callee)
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
                if not _same_memory(mem, end, s_low):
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
                e.note(prev, "end" if w is None else "jump", elapsed)
                break
            waits += 1
            if w in e.own_waits or not e.own_waits:
                own += 1
            e.note(prev, w, elapsed)
            prev = w
            if self.sample > 1 and own >= 400:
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
                yield ("handover", ("run", e, it, g, r0, w), elapsed)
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
        if e.interrupt is not None:
            # (the CPU has r1's registers, with the clock wound back)
            self._irq_leave(("pc", ret[0] if w is None else w[1]), elapsed)
            return
        m_ret = (ret[0] if w is None else w[1]) - 1     # (or where it jumped to)
        s = r1["s"]
        mem[0x100 + s] = m_ret >> 8                 # put the return address back
        mem[0x100 + ((s - 1) & 0xFF)] = m_ret & 0xFF
        cpu.set(s=(s - 2) & 0xFF)
        self.mc.spend(elapsed)

    # -- calls made from Python ---------------------------------------------

    def _due(self, e) -> bool:
        """Is this call of e due a check (its first 400, then one in `sample`)?"""
        if e.calls < 400 or not (e.calls + e.skipped) % self.sample:
            return True
        e.skipped += 1
        return False

    def python_call(self, e, g):
        """A converted routine called by a Python routine that is not itself
        being checked: run it, checking it if it is due, as for a call from
        the 6502."""
        copy = e.addr == COPY_DASH and self.moving
        to_menus = copy and g.a & 0x80
        if to_menus:
            self._code_leaving()
        if self.verify and self._due(e):
            self._check_python_call(e, g)
        else:
            if not self.verify:
                e.calls += 1
            e.fn(g)
        if copy and not to_menus:
            self._code_arrived()

    def python_wait(self, e, g):
        """The same for a waiting routine (a generator)."""
        if self.verify and self._due(e):
            return (yield from self._check_python_wait(e, g))
        if not self.verify:
            e.calls += 1
        return (yield from _costed(e, e.fn(g)))

    def _entry_state(self, e, g):
        """Set the CPU up to run the original as the Python call would: the
        registers and stack pointer from g, and return addresses of its own
        (SENTINELS) where a JSR would have put the caller's. Returns what is
        needed to put everything back."""
        cpu, mem = self.mc.cpu, self.mc.mem
        c_out = cpu.get()
        s0 = g.s
        slots = [0x100 + ((s0 + k) & 0xFF) for k in (1, 2, 3, 4)]
        kept = [mem[a] for a in slots]
        for k, sent in enumerate(SENTINELS):
            mem[slots[2 * k]] = (sent - 1) & 0xFF
            mem[slots[2 * k + 1]] = (sent - 1) >> 8
        cpu.set(a=g.a, x=g.x, y=g.y, s=s0, p=g.flags(c_out["p"]), pc=e.addr)
        rets = [(SENTINELS[0], (s0 + 2) & 0xFF), (SENTINELS[1], (s0 + 4) & 0xFF)]
        return c_out, slots, kept, rets

    def _leave_state(self, c_out, slots, kept, g, r1):
        """Back to the Python caller: its stack bytes and CPU as they were, and
        g holding the original's registers."""
        mem = self.mc.mem
        for a, v in zip(slots, kept):
            mem[a] = v
        s = g.s
        g.load(r1)
        g.s = s
        self.mc.cpu.set(a=c_out["a"], x=c_out["x"], y=c_out["y"], s=c_out["s"],
                        p=c_out["p"], pc=c_out["pc"])

    def _compare(self, e, g, r1, after, s_low, problems, at=""):
        want = G(self.mc)
        want.load(r1)
        for name in ("a", "x", "y", "c", "z", "n", "v", "i"):
            if name not in e.ignore and getattr(g, name) != getattr(want, name):
                problems.append(f"{name.upper()}={getattr(g, name)} but original {getattr(want, name)}")
        mem = self.mc.mem
        if not _same_memory(mem, after, s_low):
            diffs = [i for i in range(0x10000)
                     if mem[i] != after[i] and not 0x100 + s_low <= i < 0x200
                     and i not in self.planted]
            for i in diffs[:6]:
                problems.append(f"{at}{_describe(i)} = &{mem[i]:02X} but original &{after[i]:02X}")
            if len(diffs) > 6:
                problems.append(f"... and {len(diffs) - 6} more bytes")

    def _check_python_call(self, e, g):
        """Check a call made from Python, as _verify checks one from the 6502:
        the original from g's state, then the Python, then compare. The
        caller carries on from the original's result."""
        mc, cpu, mem = self.mc, self.mc.cpu, self.mc.mem
        s0, up0 = g.s, g.up
        c_out, slots, kept, rets = self._entry_state(e, g)
        r0 = cpu.get()
        before = bytes(mem)
        vdu0 = _vdu_state(mc)

        # 1. The original
        self._set_traps(False)
        log: list = []
        real = mc.trap, mc.io_read, mc.io_write
        self._record(mc, log)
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
                    break
                if r["pc"] == COPY_DASH:
                    self._watch(r)
                if r["pc"] in JUMP_TARGETS:
                    went_up = "jump"
                    break
                if steps > 2_000_000:
                    raise RuntimeError(f"{e.name}: original did not return")
        finally:
            mc.trap, mc.io_read, mc.io_write = real
            self._set_traps(True)
        r1 = cpu.get()
        after = bytes(mem)
        vdu1 = _vdu_state(mc)

        # 2. The Python, from the same state
        mem[:] = before
        _set_vdu_state(mc, vdu0)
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
                    problems.append(f"returned but the original jumped to &{r1['pc']:04X}")
                elif went_up != "jump":
                    problems.append(f"{jumped} but the original returned")
                elif (jumped.pc, jumped.s) != (r1["pc"], r1["s"]):
                    problems.append(f"{jumped} but the original jumped to &{r1['pc']:04X} "
                                    f"with S=&{r1['s']:02X}")
            elif g.up != went_up:
                problems.append(f"returned {g.up} levels up but original {went_up}")
            if g.replay:
                problems.append(f"missing call {g.replay[0][0]}{g.replay[0][1]}")
        except Mismatch as ex:
            problems.append(str(ex))
        finally:
            g.replay = None
        self._compare(e, g, r1, after, s_low, problems)
        e.calls += 1
        e.measured += r1["cyc"] - r0["cyc"]
        e.cycles = e.measured // e.calls
        if problems and len(e.failures) < 5:
            e.failures.append(f"call {e.calls}, from Python (A={r0['a']} X={r0['x']} "
                              f"Y={r0['y']}): " + "; ".join(problems))

        # 3. Carry on from the original's result
        mem[:] = after
        _set_vdu_state(mc, vdu1)
        self._leave_state(c_out, slots, kept, g, r1)
        cpu.set(cyc=c_out["cyc"])
        if went_up == "jump":
            raise Jump(r1["pc"], r1["s"])
        g.up = up0 + went_up

    def _check_python_wait(self, e, g):
        """Check a waiting routine called from Python, as _check_waiting
        does for one called from the 6502: the original and the Python a
        stretch at a time, compared at each wait. At each wait this yields
        ("spend", W, cycles) to the routine driving the Python caller, with
        the CPU in the original's state, so time passes below the original's
        stack."""
        mc, cpu, mem = self.mc, self.mc.cpu, self.mc.mem
        s0 = g.s
        c_out, slots, kept, rets = self._entry_state(e, g)
        ret = rets[0]
        r0 = cpu.get()
        real = mc.trap, mc.io_read, mc.io_write
        problems: list[str] = []
        g.up = 0
        it = iter(e.fn(g))
        start, start_vdu = bytes(mem), _vdu_state(mc)
        seg_cyc = r0["cyc"]
        waits = own = 0
        prev = None
        s_low = s0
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
                    if r["pc"] == COPY_DASH:
                        self._watch(r)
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
                    if isinstance(got, tuple) and got[0] == "spend":
                        got = got[1]                # (a wait inside a callee)
                    if got != w:
                        problems.append(f"after {waits} waits the Python {_where(got)} "
                                        f"but the original {_where(w)}")
                    if g.replay:
                        problems.append(f"missing call {g.replay[0][0]}{g.replay[0][1]}")
                except Mismatch as ex:
                    problems.append(str(ex))
                finally:
                    g.replay = None
                at = f"at wait {waits + 1} (&{w:04X}): " if isinstance(w, int) else ""
                if isinstance(w, int):
                    # (registers are only compared at the end)
                    self._compare(e, _Regs(r1), r1, end, s_low, problems, at)
                else:
                    self._compare(e, g, r1, end, s_low, problems, at)
                mem[:] = end
                _set_vdu_state(mc, end_vdu)

            cpu.set(cyc=seg_cyc)
            if not isinstance(w, int):
                e.note(prev, "end" if w is None else "jump", elapsed)
                break
            waits += 1
            if w in e.own_waits or not e.own_waits:
                own += 1
            e.note(prev, w, elapsed)
            prev = w
            if self.sample > 1 and own >= 400:
                # A long call: hand the rest to the Python (see _check_waiting)
                e.calls += 1
                if problems and len(e.failures) < 5:
                    e.failures.append(f"call {e.calls}, from Python (A={r0['a']} X={r0['x']} "
                                      f"Y={r0['y']}): " + "; ".join(problems))
                yield ("spend", w, elapsed)
                for a, v in zip(slots, kept):
                    mem[a] = v
                cpu.set(s=c_out["s"])
                return (yield from _costed(e, it, w))
            yield ("spend", w, elapsed)         # (parked: time passes)
            cpu.set(pc=w, a=r1["a"], x=r1["x"], y=r1["y"], p=r1["p"], s=r1["s"])
            start, start_vdu = bytes(mem), _vdu_state(mc)
            seg_cyc = cpu.cyc

        e.calls += 1
        e.measured += elapsed
        e.cycles = e.measured // e.calls
        if problems and len(e.failures) < 5:
            e.failures.append(f"call {e.calls}, from Python (A={r0['a']} X={r0['x']} "
                              f"Y={r0['y']}): " + "; ".join(problems))
        self._leave_state(c_out, slots, kept, g, r1)
        if w is not None:
            raise Jump(w[1], w[2])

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
