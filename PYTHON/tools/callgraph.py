"""
Lists the original subroutines in a sensible order for conversion: leaf
routines (which call nothing unconverted) first.

    ../.venv/bin/python tools/callgraph.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SRC = (ROOT.parent / "REFERENCE" / "revs-source-code-bbc-micro" / "1-source-files"
       / "main-sources" / "revs-source.asm").read_text().splitlines()

from revs import game  # noqa: E402,F401
from revs.harness import ROUTINES  # noqa: E402

converted = {re.split(r"[+-]\d+$", e.name)[0] for e in ROUTINES.values()}

subs: dict[str, dict] = {}
owner: dict[str, str] = {}              # every label -> the subroutine it is in
blocks: list[tuple[str, str, str | None]] = []   # (name, kind, last instruction) in source order
cur = None
kind = None
name = None
last = None
cond: list[bool] = []                   # IF / ELIF / ELSE: is this build's code active?


def active_for(expr: str) -> bool:
    return "_ACORNSOFT" in expr or "_4TRACKS" in expr


for i, line in enumerate(SRC):
    m = re.match(r"\\       Name: (\w+)", line)
    if m:
        if name is not None:
            blocks.append((name, kind, last))
        name = m.group(1)
        kind = SRC[i + 1].split(":")[1].strip() if i + 1 < len(SRC) else ""
        cur = subs.setdefault(name, dict(calls=set(), size=0, line=i + 1)) if kind == "Subroutine" else None
        last = None
        continue
    code = line.split("\\")[0]
    m = re.match(r"^ *(IF|ELIF|ELSE|ENDIF)\b(.*)", code)
    if m:
        word, expr = m.group(1), m.group(2)
        if word == "IF":
            cond.append(active_for(expr))
        elif word == "ELIF":
            cond[-1] = (not cond[-1]) and active_for(expr)
        elif word == "ELSE":
            cond[-1] = not cond[-1]
        else:
            cond.pop()
        continue
    if not all(cond):
        continue
    m = re.match(r"^\.(\w+)", code)
    if m and name is not None:
        owner[m.group(1)] = name
        continue
    if cur is None:
        continue
    m = re.match(r"^ +([A-Z]{3})\b(.*)", code)
    if not m:
        continue
    cur["size"] += 1
    op, arg = m.group(1), m.group(2).strip()
    last = op
    if op in ("JSR", "JMP") or (op[0] == "B" and op not in ("BIT", "BRK")):
        t = re.match(r"\(?(\w+)", arg)
        if t:
            cur["calls"].add(t.group(1))
if name is not None:
    blocks.append((name, kind, last))

# A routine part whose last instruction is not RTS, RTI or JMP runs on into
# the next block in memory (mistake 4 in AGENTS.md), which counts as a call.
# A branch that is always taken also counts, which errs on the safe side.
fall: dict[str, set] = {}
for (n, k, op), (nxt, _, _) in zip(blocks, blocks[1:]):
    if k == "Subroutine" and op not in (None, "RTS", "RTI", "JMP") and n in subs:
        subs[n]["calls"].add(nxt)
        fall.setdefault(n, set()).add(nxt)

# Jumps and branches to a label inside another routine call that routine
for s in subs.values():
    s["calls"] = {owner.get(c, c) for c in s["calls"]}

# Routines that only exist in the Superior Software or Revs+ releases are not in
# this build's symbol table: leave them out
from revs import symbols  # noqa: E402
subs = {n: s for n, s in subs.items() if hasattr(symbols, n)}
for s in subs.values():
    s["calls"] = {c for c in s["calls"] if c in subs}
for name, s in subs.items():
    s["calls"].discard(name)

ready = [(s["size"], n) for n, s in subs.items()
         if n not in converted and not (s["calls"] - converted)]
print(f"{len(converted & set(subs))} converted, {len(ready)} ready to convert (all callees done):")
for size, n in sorted(ready):
    print(f"  {size:4d} instr  line {subs[n]['line']:5d}  {n}")
if "-v" in sys.argv:
    print("\nWaiting only on routines they fall through into:")
    for n, s in sorted(subs.items()):
        if n not in converted and n in fall and (s["calls"] - converted) <= fall[n]:
            print(f"  {n} -> {', '.join(sorted(fall[n] - converted))}")
