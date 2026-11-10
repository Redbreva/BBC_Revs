"""
NMOS 6502 core used as the *reference oracle* for the Revs conversion.

This is not part of the converted game: it exists so the original Acornsoft
binary can be run, and so every transliterated Python routine can be checked
against the real 6502 code it replaces.

The core is generated as a set of closures (one per opcode) sharing the
registers as cell variables, which is the fastest shape for CPython.

Flags are held as:
    nz   Z is set when (nz & 0xFF) == 0, N is set when (nz & 0x180) != 0
    fc   carry (0/1)      fv   overflow (0/1)
    fd   decimal (0/1)    fi   interrupt disable (0/1)
"""

from __future__ import annotations

# (mnemonic, mode, cycles) for every documented NMOS opcode
OPS = {
    0x69: ("ADC", "imm", 2), 0x65: ("ADC", "zp", 3), 0x75: ("ADC", "zpx", 4),
    0x6D: ("ADC", "abs", 4), 0x7D: ("ADC", "abx", 4), 0x79: ("ADC", "aby", 4),
    0x61: ("ADC", "izx", 6), 0x71: ("ADC", "izy", 5),
    0x29: ("AND", "imm", 2), 0x25: ("AND", "zp", 3), 0x35: ("AND", "zpx", 4),
    0x2D: ("AND", "abs", 4), 0x3D: ("AND", "abx", 4), 0x39: ("AND", "aby", 4),
    0x21: ("AND", "izx", 6), 0x31: ("AND", "izy", 5),
    0x0A: ("ASL", "acc", 2), 0x06: ("ASL", "zp", 5), 0x16: ("ASL", "zpx", 6),
    0x0E: ("ASL", "abs", 6), 0x1E: ("ASL", "abx", 7),
    0x90: ("BCC", "rel", 2), 0xB0: ("BCS", "rel", 2), 0xF0: ("BEQ", "rel", 2),
    0x30: ("BMI", "rel", 2), 0xD0: ("BNE", "rel", 2), 0x10: ("BPL", "rel", 2),
    0x50: ("BVC", "rel", 2), 0x70: ("BVS", "rel", 2),
    0x24: ("BIT", "zp", 3), 0x2C: ("BIT", "abs", 4),
    0x00: ("BRK", "imp", 7),
    0x18: ("CLC", "imp", 2), 0xD8: ("CLD", "imp", 2), 0x58: ("CLI", "imp", 2),
    0xB8: ("CLV", "imp", 2),
    0xC9: ("CMP", "imm", 2), 0xC5: ("CMP", "zp", 3), 0xD5: ("CMP", "zpx", 4),
    0xCD: ("CMP", "abs", 4), 0xDD: ("CMP", "abx", 4), 0xD9: ("CMP", "aby", 4),
    0xC1: ("CMP", "izx", 6), 0xD1: ("CMP", "izy", 5),
    0xE0: ("CPX", "imm", 2), 0xE4: ("CPX", "zp", 3), 0xEC: ("CPX", "abs", 4),
    0xC0: ("CPY", "imm", 2), 0xC4: ("CPY", "zp", 3), 0xCC: ("CPY", "abs", 4),
    0xC6: ("DEC", "zp", 5), 0xD6: ("DEC", "zpx", 6), 0xCE: ("DEC", "abs", 6),
    0xDE: ("DEC", "abx", 7),
    0xCA: ("DEX", "imp", 2), 0x88: ("DEY", "imp", 2),
    0x49: ("EOR", "imm", 2), 0x45: ("EOR", "zp", 3), 0x55: ("EOR", "zpx", 4),
    0x4D: ("EOR", "abs", 4), 0x5D: ("EOR", "abx", 4), 0x59: ("EOR", "aby", 4),
    0x41: ("EOR", "izx", 6), 0x51: ("EOR", "izy", 5),
    0xE6: ("INC", "zp", 5), 0xF6: ("INC", "zpx", 6), 0xEE: ("INC", "abs", 6),
    0xFE: ("INC", "abx", 7),
    0xE8: ("INX", "imp", 2), 0xC8: ("INY", "imp", 2),
    0x4C: ("JMP", "abs", 3), 0x6C: ("JMP", "ind", 5), 0x20: ("JSR", "abs", 6),
    0xA9: ("LDA", "imm", 2), 0xA5: ("LDA", "zp", 3), 0xB5: ("LDA", "zpx", 4),
    0xAD: ("LDA", "abs", 4), 0xBD: ("LDA", "abx", 4), 0xB9: ("LDA", "aby", 4),
    0xA1: ("LDA", "izx", 6), 0xB1: ("LDA", "izy", 5),
    0xA2: ("LDX", "imm", 2), 0xA6: ("LDX", "zp", 3), 0xB6: ("LDX", "zpy", 4),
    0xAE: ("LDX", "abs", 4), 0xBE: ("LDX", "aby", 4),
    0xA0: ("LDY", "imm", 2), 0xA4: ("LDY", "zp", 3), 0xB4: ("LDY", "zpx", 4),
    0xAC: ("LDY", "abs", 4), 0xBC: ("LDY", "abx", 4),
    0x4A: ("LSR", "acc", 2), 0x46: ("LSR", "zp", 5), 0x56: ("LSR", "zpx", 6),
    0x4E: ("LSR", "abs", 6), 0x5E: ("LSR", "abx", 7),
    0xEA: ("NOP", "imp", 2),
    0x09: ("ORA", "imm", 2), 0x05: ("ORA", "zp", 3), 0x15: ("ORA", "zpx", 4),
    0x0D: ("ORA", "abs", 4), 0x1D: ("ORA", "abx", 4), 0x19: ("ORA", "aby", 4),
    0x01: ("ORA", "izx", 6), 0x11: ("ORA", "izy", 5),
    0x48: ("PHA", "imp", 3), 0x08: ("PHP", "imp", 3), 0x68: ("PLA", "imp", 4),
    0x28: ("PLP", "imp", 4),
    0x2A: ("ROL", "acc", 2), 0x26: ("ROL", "zp", 5), 0x36: ("ROL", "zpx", 6),
    0x2E: ("ROL", "abs", 6), 0x3E: ("ROL", "abx", 7),
    0x6A: ("ROR", "acc", 2), 0x66: ("ROR", "zp", 5), 0x76: ("ROR", "zpx", 6),
    0x6E: ("ROR", "abs", 6), 0x7E: ("ROR", "abx", 7),
    0x40: ("RTI", "imp", 6), 0x60: ("RTS", "imp", 6),
    0xE9: ("SBC", "imm", 2), 0xE5: ("SBC", "zp", 3), 0xF5: ("SBC", "zpx", 4),
    0xED: ("SBC", "abs", 4), 0xFD: ("SBC", "abx", 4), 0xF9: ("SBC", "aby", 4),
    0xE1: ("SBC", "izx", 6), 0xF1: ("SBC", "izy", 5),
    0x38: ("SEC", "imp", 2), 0xF8: ("SED", "imp", 2), 0x78: ("SEI", "imp", 2),
    0x85: ("STA", "zp", 3), 0x95: ("STA", "zpx", 4), 0x8D: ("STA", "abs", 4),
    0x9D: ("STA", "abx", 5), 0x99: ("STA", "aby", 5), 0x81: ("STA", "izx", 6),
    0x91: ("STA", "izy", 6),
    0x86: ("STX", "zp", 3), 0x96: ("STX", "zpy", 4), 0x8E: ("STX", "abs", 4),
    0x84: ("STY", "zp", 3), 0x94: ("STY", "zpx", 4), 0x8C: ("STY", "abs", 4),
    0xAA: ("TAX", "imp", 2), 0xA8: ("TAY", "imp", 2), 0xBA: ("TSX", "imp", 2),
    0x8A: ("TXA", "imp", 2), 0x9A: ("TXS", "imp", 2), 0x98: ("TYA", "imp", 2),
}

TRAP_OPCODE = 0x02          # an undocumented opcode we use to call back into Python

READ_OPS = {"ADC", "AND", "BIT", "CMP", "CPX", "CPY", "EOR", "LDA", "LDX", "LDY",
            "ORA", "SBC"}
RMW_OPS = {"ASL", "LSR", "ROL", "ROR", "INC", "DEC"}
STORE_OPS = {"STA": "a", "STX": "x", "STY": "y"}

GET_P = "((0x80 if nz & 0x180 else 0) | (fv << 6) | 0x20 | (fd << 3) | (fi << 2) | (0 if nz & 0xFF else 2) | fc)"
SET_P = ("fc = t & 1; fi = (t >> 2) & 1; fd = (t >> 3) & 1; fv = (t >> 6) & 1; "
         "nz = ((t & 0x80) << 1) | (0 if t & 2 else 1)")


def _addr(mode: str, penalty: bool) -> list[str]:
    """Code that leaves the effective address in `ea` and advances pc."""
    if mode == "zp":
        return ["ea = m[pc]", "pc += 1"]
    if mode == "zpx":
        return ["ea = (m[pc] + x) & 0xFF", "pc += 1"]
    if mode == "zpy":
        return ["ea = (m[pc] + y) & 0xFF", "pc += 1"]
    if mode == "abs":
        return ["ea = m[pc] | (m[pc + 1] << 8)", "pc += 2"]
    if mode in ("abx", "aby"):
        r = mode[2]
        out = ["t = m[pc] | (m[pc + 1] << 8)", f"ea = (t + {r}) & 0xFFFF", "pc += 2"]
        if penalty:
            out.append("if (t ^ ea) & 0xFF00: cyc += 1")
        return out
    if mode == "izx":
        return ["t = (m[pc] + x) & 0xFF", "ea = m[t] | (m[(t + 1) & 0xFF] << 8)", "pc += 1"]
    if mode == "izy":
        out = ["t = m[pc]", "t = m[t] | (m[(t + 1) & 0xFF] << 8)",
               "ea = (t + y) & 0xFFFF", "pc += 1"]
        if penalty:
            out.insert(3, "if (t ^ ((t + y) & 0xFFFF)) & 0xFF00: cyc += 1")
        return out
    raise ValueError(mode)


def _read(mode: str) -> list[str]:
    """Code that leaves the operand value in `v`."""
    if mode == "imm":
        return ["v = m[pc]", "pc += 1"]
    out = _addr(mode, True)
    if mode in ("zp", "zpx", "zpy"):
        out.append("v = m[ea]")
    else:
        out.append("v = m[ea] if ea < 0xFE00 else io_read(ea)")
    return out


def _write(mode: str, expr: str) -> list[str]:
    if mode in ("zp", "zpx", "zpy"):
        return [f"m[ea] = {expr}"]
    return [f"if ea < 0x8000: m[ea] = {expr}", f"elif ea >= 0xFE00: io_write(ea, {expr})"]


ADC_BODY = """
if fd:
    lo = (a & 15) + (v & 15) + fc
    if lo > 9: lo += 6
    t = (a & 0xF0) + (v & 0xF0) + (0x10 if lo > 15 else 0) + (lo & 15)
    nzb = (a + v + fc) & 0xFF
    fv = 1 if (~(a ^ v) & (a ^ t) & 0x80) else 0
    nz = ((t & 0x80) << 1) | (1 if nzb else 0)
    if t > 0x9F: t += 0x60
    fc = 1 if t > 0xFF else 0
    a = t & 0xFF
else:
    t = a + v + fc
    fv = 1 if (~(a ^ v) & (a ^ t) & 0x80) else 0
    fc = t >> 8
    a = nz = t & 0xFF
"""

SBC_BODY = """
if fd:
    t = a - v - 1 + fc
    lo = (a & 15) - (v & 15) - 1 + fc
    hi = (a >> 4) - (v >> 4)
    if lo < 0:
        lo -= 6
        hi -= 1
    if hi < 0: hi -= 6
    fv = 1 if ((a ^ v) & (a ^ t) & 0x80) else 0
    fc = 0 if t < 0 else 1
    nz = t & 0xFF
    a = ((hi << 4) | (lo & 15)) & 0xFF
else:
    t = a + (v ^ 0xFF) + fc
    fv = 1 if ((a ^ v) & (a ^ t) & 0x80) else 0
    fc = t >> 8
    a = nz = t & 0xFF
"""

BRANCH = {"BCC": "not fc", "BCS": "fc", "BEQ": "not nz & 0xFF", "BNE": "nz & 0xFF",
          "BMI": "nz & 0x180", "BPL": "not nz & 0x180", "BVC": "not fv", "BVS": "fv"}


def _body(mn: str, mode: str) -> list[str]:
    if mn in BRANCH:
        return ["t = m[pc]", "pc += 1", f"if {BRANCH[mn]}:",
                "    ea = (pc + t - 256 if t & 0x80 else pc + t) & 0xFFFF",
                "    cyc += 2 if (ea ^ pc) & 0xFF00 else 1", "    pc = ea"]
    if mn in ("LDA", "LDX", "LDY"):
        return _read(mode) + [f"{mn[2].lower()} = nz = v"]
    if mn in STORE_OPS:
        return _addr(mode, False) + _write(mode, STORE_OPS[mn])
    if mn == "ADC":
        return _read(mode) + ADC_BODY.strip().split("\n")
    if mn == "SBC":
        return _read(mode) + SBC_BODY.strip().split("\n")
    if mn in ("AND", "ORA", "EOR"):
        op = {"AND": "&", "ORA": "|", "EOR": "^"}[mn]
        return _read(mode) + [f"a = nz = a {op} v"]
    if mn in ("CMP", "CPX", "CPY"):
        r = {"CMP": "a", "CPX": "x", "CPY": "y"}[mn]
        return _read(mode) + [f"t = {r} - v", "fc = 0 if t < 0 else 1", "nz = t & 0xFF"]
    if mn == "BIT":
        return _read(mode) + ["fv = (v >> 6) & 1", "nz = ((v & 0x80) << 1) | (1 if a & v else 0)"]
    if mn in RMW_OPS:
        calc = {
            "ASL": ["fc = v >> 7", "v = nz = (v << 1) & 0xFF"],
            "LSR": ["fc = v & 1", "v = nz = v >> 1"],
            "ROL": ["t = (v << 1) | fc", "fc = t >> 8", "v = nz = t & 0xFF"],
            "ROR": ["t = v | (fc << 8)", "fc = t & 1", "v = nz = t >> 1"],
            "INC": ["v = nz = (v + 1) & 0xFF"],
            "DEC": ["v = nz = (v - 1) & 0xFF"],
        }[mn]
        if mode == "acc":
            return ["v = a"] + calc + ["a = v"]
        out = _addr(mode, False)
        if mode in ("zp", "zpx"):
            out.append("v = m[ea]")
        else:
            out.append("v = m[ea] if ea < 0xFE00 else io_read(ea)")
        return out + calc + _write(mode, "v")
    simple = {
        "CLC": ["fc = 0"], "SEC": ["fc = 1"], "CLD": ["fd = 0"], "SED": ["fd = 1"],
        "CLV": ["fv = 0"], "SEI": ["fi = 1"], "CLI": ["fi = 0", "evt = 0"],
        "NOP": ["pass"],
        "TAX": ["x = nz = a"], "TAY": ["y = nz = a"], "TXA": ["a = nz = x"],
        "TYA": ["a = nz = y"], "TSX": ["x = nz = s"], "TXS": ["s = x"],
        "INX": ["x = nz = (x + 1) & 0xFF"], "INY": ["y = nz = (y + 1) & 0xFF"],
        "DEX": ["x = nz = (x - 1) & 0xFF"], "DEY": ["y = nz = (y - 1) & 0xFF"],
        "PHA": ["m[0x100 + s] = a", "s = (s - 1) & 0xFF"],
        "PLA": ["s = (s + 1) & 0xFF", "a = nz = m[0x100 + s]"],
        "PHP": [f"m[0x100 + s] = {GET_P} | 0x10", "s = (s - 1) & 0xFF"],
        "PLP": ["s = (s + 1) & 0xFF", "t = m[0x100 + s]", SET_P, "evt = 0"],
        "RTS": ["s = (s + 1) & 0xFF", "t = m[0x100 + s]", "s = (s + 1) & 0xFF",
                "pc = ((t | (m[0x100 + s] << 8)) + 1) & 0xFFFF"],
        "RTI": ["s = (s + 1) & 0xFF", "t = m[0x100 + s]", SET_P,
                "s = (s + 1) & 0xFF", "t = m[0x100 + s]", "s = (s + 1) & 0xFF",
                "pc = t | (m[0x100 + s] << 8)", "evt = 0"],
        "BRK": ["raise RuntimeError('BRK at &%04X' % (pc - 1))"],
    }
    if mn in simple:
        return simple[mn]
    if mn == "JMP" and mode == "abs":
        return ["pc = m[pc] | (m[pc + 1] << 8)"]
    if mn == "JMP":
        return ["t = m[pc] | (m[pc + 1] << 8)",
                "pc = m[t] | (m[(t & 0xFF00) | ((t + 1) & 0xFF)] << 8)"]
    if mn == "JSR":
        return ["t = pc + 1", "m[0x100 + s] = t >> 8", "s = (s - 1) & 0xFF",
                "m[0x100 + s] = t & 0xFF", "s = (s - 1) & 0xFF",
                "pc = m[pc] | (m[pc + 1] << 8)"]
    raise ValueError(mn)


def _generate() -> str:
    src = ["def make(m, io_read, io_write, trap):",
           "    a = x = y = 0; s = 0xFF; pc = 0; nz = 1; fc = fv = fd = 0; fi = 1",
           "    cyc = 0; evt = 0",
           "    NL = 'nonlocal a, x, y, s, pc, nz, fc, fv, fd, fi, cyc, evt'"]
    for op in range(256):
        if op in OPS:
            mn, mode, cycles = OPS[op]
            body = _body(mn, mode)
        elif op == TRAP_OPCODE:
            cycles, body = 0, ["trap(pc - 1)"]
        else:
            cycles, body = 0, [f"raise RuntimeError('illegal opcode &{op:02X} at &%04X' % (pc - 1))"]
        src.append(f"    def op_{op:02X}():")
        src.append("        nonlocal a, x, y, s, pc, nz, fc, fv, fd, fi, cyc, evt")
        if cycles:
            src.append(f"        cyc += {cycles}")
        src.extend("        " + line for line in body)
    src.append("    ops = [" + ", ".join(f"op_{op:02X}" for op in range(256)) + "]")
    src.append(f"""
    def run(until):
        '''Execute instructions until the cycle counter reaches `until`, or
        until something (CLI, PLP, RTI, an I/O write, a trap) zeroes `evt`.'''
        nonlocal pc, evt
        evt = until
        while cyc < evt:
            op = m[pc]
            pc += 1
            ops[op]()
        return cyc

    def step():
        nonlocal pc
        op = m[pc]
        pc += 1
        ops[op]()

    def stop():
        nonlocal evt
        evt = 0

    def get():
        return dict(a=a, x=x, y=y, s=s, pc=pc, p={GET_P}, cyc=cyc, fi=fi)

    def set_regs(**kw):
        nonlocal a, x, y, s, pc, nz, fc, fv, fd, fi, cyc
        if 'a' in kw: a = kw['a'] & 0xFF
        if 'x' in kw: x = kw['x'] & 0xFF
        if 'y' in kw: y = kw['y'] & 0xFF
        if 's' in kw: s = kw['s'] & 0xFF
        if 'pc' in kw: pc = kw['pc'] & 0xFFFF
        if 'cyc' in kw: cyc = kw['cyc']
        if 'p' in kw:
            t = kw['p']
            {SET_P}
        if 'c' in kw: fc = 1 if kw['c'] else 0

    def irq(vector):
        '''Take an interrupt: push PC and P, set I, jump through `vector`.'''
        nonlocal s, pc, fi, cyc
        m[0x100 + s] = pc >> 8; s = (s - 1) & 0xFF
        m[0x100 + s] = pc & 0xFF; s = (s - 1) & 0xFF
        m[0x100 + s] = {GET_P}; s = (s - 1) & 0xFF
        fi = 1
        pc = vector
        cyc += 7

    def rts():
        nonlocal s, pc, cyc
        s = (s + 1) & 0xFF; t = m[0x100 + s]
        s = (s + 1) & 0xFF
        pc = ((t | (m[0x100 + s] << 8)) + 1) & 0xFFFF
        cyc += 6

    def rti():
        nonlocal s, pc, nz, fc, fv, fd, fi, cyc
        s = (s + 1) & 0xFF; t = m[0x100 + s]
        {SET_P}
        s = (s + 1) & 0xFF; t = m[0x100 + s]
        s = (s + 1) & 0xFF
        pc = t | (m[0x100 + s] << 8)
        cyc += 6

    return run, step, stop, get, set_regs, irq, rts, rti
""")
    return "\n".join(src)


class CPU:
    """Thin wrapper around the generated closures."""

    def __init__(self, mem: bytearray, io_read, io_write, trap):
        ns: dict = {}
        exec(compile(_generate(), "<cpu6502-generated>", "exec"), ns)
        (self.run, self.step, self.stop, self.get, self.set, self.irq,
         self.rts, self.rti) = ns["make"](mem, io_read, io_write, trap)
        self.mem = mem

    @property
    def cyc(self) -> int:
        return self.get()["cyc"]

    @property
    def pc(self) -> int:
        return self.get()["pc"]
