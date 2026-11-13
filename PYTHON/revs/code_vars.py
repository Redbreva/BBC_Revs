"""
The values the original keeps inside its own instructions.

The 6502 game modifies its own code: a routine writes an operand (a table
address, a branch offset, a pointer) or a whole opcode (INY, DEY or NOP; RTS
to switch a routine off) into another routine, which then runs it. The
Python reads and writes those values here, by name, as `g.cv.<name>` (g.v
is the overflow flag), and the code itself is never written.

There are two stores with the same names:

  * Plain (the game, and every run with no original 6502 code running): each
    value is a Python attribute. It starts as the byte the original's code
    holds at that place, read once on first use (the code is never written,
    so that byte is the original's starting value).
  * Mirrored (tools/verify.py checking routines, and a Harness with only=,
    where the rest of the game runs as the original 6502 code): each value
    is read and written at the code address the original keeps it in, so
    the original and the Python see one another's changes and verify can
    compare all of memory as before.

tools/equiv_check.py proves the plain store plays exactly as release 1.10,
which wrote the code.

FIELDS gives each value's code address and size (bytes; two-byte values are
little-endian, as the 6502 operands are). DRAW_BYTE_OPS are the opcodes of
the STA (P),Y or STA (R),Y in each of the 40 DRAW_BYTE copies, which
DrawTrackView turns into RTS to stop a line early: `g.cv.draw_byte_op[i]`.
ENTRY_FIELDS are the first bytes of converted routines (where the harness
keeps its trap on the oracle), read and written past any trap.
"""

from __future__ import annotations

from . import symbols as S

# name -> (code address, size)
FIELDS = {
    # MapSegmentsToLines: the table its STA writes to (leftSegment or rightSegment)
    "segment_table": (S.maps5 + 1, 2),
    # GetTyreDashEdge sets these for FillAfterObject: the zero-page pointer it
    # stores through, its fill-or-copy branch offset, and the byte for black
    "tyre_edge_pointer": (S.edge7 + 1, 1),
    "tyre_edge_branch": (S.edge11 + 1, 1),
    "tyre_edge_black": (S.edge6 + 1, 1),
    # FillAfterObject: the dash data block its loop reads
    "tyre_edge_block": (S.edge9 + 1, 2),
    # DrawDashboardLine: its two step instructions (INX, DEX, INY or DEY)
    "dash_line_short_step": (S.dlin2, 1),
    "dash_line_step": (S.dlin8, 1),
    # DrawVergeByteLeft and DrawVergeByteRight: the Y step on entry and on
    # exit (NOP, INY or DEY), and the verge table they write to
    "verge_left_step_in": (S.verl1, 1),
    "verge_right_step_in": (S.verb1, 1),
    "verge_left_step_out": (S.verl5, 1),
    "verge_right_step_out": (S.verb5, 1),
    "verge_left_table": (S.verl2 + 1, 2),
    "verge_right_table": (S.verb2 + 1, 2),
    # DrawSteepToLeft's strl10: a copy of verge_left_step_in
    "steep_left_step": (S.strl11, 1),
    # The edge routines' entry branch offsets (from the jump tables)
    "steep_right_entry": (S.stlr1 + 1, 1),
    "steep_left_entry": (S.strl1 + 1, 1),
    "shallow_right_entry": (S.shlr1 + 1, 1),
    "shallow_left_entry": (S.shrl1 + 1, 1),
    # DrawGrassLeft and DrawGrassRight: switched off (RTS) or on (CPX)
    "grass_left_op": (S.DrawGrassLeft, 1),
    "grass_right_op": (S.DrawGrassRight, 1),
    # DrawTrackBytes' byte3: CPX #44 (go round again) or RTS (stop)
    "track_bytes_end_op": (S.byte3, 1),
    # DrawTrackView: the low bytes of the STA and JSR addresses it re-points
    # at DRAW_BYTE copies (the high bytes never change)
    "view3": (S.view3 + 1, 1),
    "view4": (S.view4 + 1, 1),
    "view6": (S.view6 + 1, 1),
    "view8": (S.view8 + 1, 1),
    "view9": (S.view9 + 1, 1),
    "view13": (S.view13 + 1, 1),
    "view14": (S.view14 + 1, 1),
    "view15": (S.view15 + 1, 1),
    "view17": (S.view17 + 1, 1),
    "view20": (S.view20 + 1, 1),
    "view21": (S.view21 + 1, 1),
    "view22": (S.view22 + 1, 1),
    # DrawObject: the dash data block its draw27 loop reads
    "object_fill_block": (S.draw27 + 1, 2),
    # The extra tracks' hooks, while driving: GetSectionAngles' LDA #7 (7, or
    # 135, per section: HookSectionFrom), and DrawObject's LDX #n (the
    # horizon line objects are cut off at: HookFixHorizon, HookFlattenHills;
    # the extra tracks make that instruction LDX # when they load)
    "section_angles_limit": (S.gsec11 + 7, 1),
    "object_horizon_line": (S.dobj4 - 1, 1),
    # MoveCode (the boot): LDA (P),Y, rewritten to LDA #0 for the last block
    "move_code_op": (S.move2, 1),
    "move_code_operand": (S.move2 + 1, 1),
}
ENTRY_FIELDS = {"grass_left_op", "grass_right_op"}
# Used only by the boot code, whose memory is reused once it has run
BOOT_FIELDS = {"move_code_op", "move_code_operand"}


def draw_byte_addr(i: int) -> int:
    """Copy i of DRAW_BYTE in DrawTrackBytes (three runs at fixed addresses)."""
    if i < 16:
        return S.DrawTrackBytes + 17 * i
    if i < 26:
        return S.byte1 + 17 * (i - 16)
    return S.byte2 + 17 * (i - 26)


DRAW_BYTE_OPS = [draw_byte_addr(i) + 15 for i in range(40)]
DRAW_BYTE_INDEX = {addr: i for i, addr in enumerate(DRAW_BYTE_OPS)}


def _read(mc, addr: int, size: int, entry: bool) -> int:
    m = mc.mem
    if entry:
        h = getattr(mc, "harness", None)
        if h is not None and addr in h.planted and addr in h.saved:
            from .harness import TRAP_OPCODE
            if m[addr] == TRAP_OPCODE:
                return h.saved[addr]
    return m[addr] if size == 1 else m[addr] | (m[addr + 1] << 8)


class PlainVars:
    """Each value a Python attribute, starting from the original's byte.

    track_code holds the changes an extra track makes to the main game's
    code when it loads (ModifyGameCode, through g.patch): {address: byte}.
    g.code reads through it, so the routines see the track's version of
    their code while the code itself stays as the original's."""

    def __init__(self, mc):
        object.__setattr__(self, "_mc", mc)
        object.__setattr__(self, "track_code", {})

    def __getattr__(self, name):            # (only for a value not yet set)
        if name == "draw_byte_op":
            v = bytearray(self._mc.mem[a] for a in DRAW_BYTE_OPS)
        elif name in FIELDS:
            addr, size = FIELDS[name]
            v = _read(self._mc, addr, size, name in ENTRY_FIELDS)
            tc = self.track_code
            if addr in tc or addr + size - 1 in tc:
                raise RuntimeError(f"{name}: a track changed its code byte at load")
        else:
            raise AttributeError(name)
        object.__setattr__(self, name, v)
        return v

    def __setattr__(self, name, value):
        if name not in FIELDS:
            raise AttributeError(f"no code value called {name}")
        object.__setattr__(self, name, value)


class _MirroredOps:
    """draw_byte_op, mirrored: the opcodes in the code."""

    def __init__(self, mem):
        self.mem = mem

    def __getitem__(self, i):
        return self.mem[DRAW_BYTE_OPS[i]]

    def __setitem__(self, i, value):
        self.mem[DRAW_BYTE_OPS[i]] = value


def _mirrored_class():
    def prop(name, addr, size):
        entry = name in ENTRY_FIELDS

        def get(self):
            return _read(self._mc, addr, size, entry)

        def put(self, value):
            mc = self._mc
            if entry:
                h = getattr(mc, "harness", None)
                if h is not None and addr in h.planted and addr in h.saved:
                    from .harness import TRAP_OPCODE
                    if mc.mem[addr] == TRAP_OPCODE:
                        h.saved[addr] = value
                        return
            mc.mem[addr] = value & 0xFF
            if size == 2:
                mc.mem[addr + 1] = value >> 8
        return property(get, put)

    ns = {name: prop(name, addr, size) for name, (addr, size) in FIELDS.items()}

    def __init__(self, mc):
        self._mc = mc
        self.draw_byte_op = _MirroredOps(mc.mem)
    ns["__init__"] = __init__
    ns["__slots__"] = ("_mc", "draw_byte_op")
    ns["__doc__"] = "Each value read and written at its code address, as the original keeps it."
    return type("MirroredVars", (), ns)


MirroredVars = _mirrored_class()


def carried(store) -> dict[int, int]:
    """{code address: byte} for each value a plain store has set, outside
    the boot code (whose memory is something else once it has run).

    CopyDashData parks the code from &7B00 to &7FFF in the tail ends of the
    dash data blocks on the way to the menus. The original's code carries
    its written values with it, and they matter: back on the track, the
    first frames' DrawTrackView draws those stale tails (in screen lines
    that are never displayed) until the buffer is drawn over. So the parked
    copy takes these values in place of the code's own bytes, as 1.10's
    did (a mirrored store has them in the code already)."""
    if not isinstance(store, PlainVars):
        return {}
    have = vars(store)
    out = {}
    for name, (addr, size) in FIELDS.items():
        if name in have and name not in BOOT_FIELDS:
            v = have[name]
            out[addr] = v & 0xFF
            if size == 2:
                out[addr + 1] = v >> 8
    if "draw_byte_op" in have:
        out.update(zip(DRAW_BYTE_OPS, have["draw_byte_op"]))
    return out


def make(mc, mirrored: bool):
    """The store for this machine (kept on it, so values last as long as the
    game does)."""
    cls = MirroredVars if mirrored else PlainVars
    v = getattr(mc, "code_vars", None)
    if not isinstance(v, cls):
        v = mc.code_vars = cls(mc)
    return v
