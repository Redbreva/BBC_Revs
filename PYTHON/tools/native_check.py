"""
Proves the native runner (revs/native.py) against the oracle.

Plays the scripted session of tools/verify.py twice: on the oracle with the
Python routines in (--hybrid: the routines are each proved against the
original by verify.py) and on the native runner (--native: no 6502 core).
Every frame, the clock, the registers, all of memory (the oracle's trap bytes
read as the game's own), the screen writes and the sound must be the same.

    ../.venv/bin/python tools/native_check.py
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def play(mode: str, trace: Path, extra=()):
    r = subprocess.run([PY, str(ROOT / "tools" / "verify.py"), f"--{mode}", f"--trace={trace}", *extra],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise SystemExit(f"the {mode} session failed")
    return [ln for ln in r.stdout.splitlines() if ":" in ln and not ln[:4] in ("ok  ", "via ", "----", "FAIL")]


with tempfile.TemporaryDirectory() as tmp:
    a, b = Path(tmp, "oracle.txt"), Path(tmp, "native.txt")
    states_a = play("hybrid", a)
    states_b = play("native", b)
    la, lb = a.read_text().splitlines(), b.read_text().splitlines()
    print(f"oracle: {len(la)} frames; native: {len(lb)} frames")
    for i, (x, y) in enumerate(zip(la, lb)):
        if x != y:
            fx, fy = dict(f.split("=") for f in x.split()[1:]), dict(f.split("=") for f in y.split()[1:])
            what = ", ".join(f"{k} {fx[k]} / {fy.get(k)}" for k in fx if fx[k] != fy.get(k))
            print(f"FIRST DIFFERENCE at trace line {i + 1} (frame {x.split()[0]}): {what}")
            frame = int(x.split()[0])
            if "mem" in what and i == int(x.split()[0]) - 1:
                play("hybrid", a, [f"--dump-at={frame}"])
                play("native", b, [f"--dump-at={frame}"])
                ma = Path(f"{a}.{frame}.bin").read_bytes()
                mb = Path(f"{b}.{frame}.bin").read_bytes()
                diffs = [k for k in range(0x10000) if ma[k] != mb[k]]
                print("  memory differs at", ", ".join(f"&{k:04X} (&{ma[k]:02X} / &{mb[k]:02X})"
                                                        for k in diffs[:12]),
                      f"... {len(diffs)} bytes" if len(diffs) > 12 else "")
            raise SystemExit(1)
    if len(la) != len(lb):
        raise SystemExit(f"DIFFERENT LENGTHS: oracle {len(la)} frames, native {len(lb)}")
    if states_a != states_b:
        raise SystemExit("the sessions' state reports differ:\n" + "\n".join(states_a) + "\n--\n"
                         + "\n".join(states_b))
    print("\n".join(states_b))
    print(f"\nSAME: {len(la)} frames, identical clock, registers, memory, screen writes and sound")
