"""
Proves this build plays exactly as the frozen reference, release 1.10.

Release 1.10 is proved against the original game (tools/verify.py on every
track, tools/verify_cas.py, tools/native_check.py). From the memory map work
on, the code may keep things in other places than the original, so it can no
longer be compared with the 6502 byte for byte; instead every change is
proved to behave as 1.10 does, which keeps the chain back to the original.

Both builds play the same sessions on the native runner (tools/equiv_trace.py)
and, every frame, must agree on:

  * the clock, and where the game was when each frame ended (its PC and
    registers), so the timing, and the random numbers the game takes from the
    hardware timer, are the same;
  * the picture, pixel for pixel as rendered;
  * the sound;
  * the game's workspace, variable by variable (through the build's
    revs/state_map.py if it has moved any).

The sessions: tools/verify.py's scripted session on each of the six tracks,
and random-input sessions (keys, joystick and typing from a seeded generator)
with the game as the window plays it (its switches on).

    ../.venv/bin/python tools/equiv_check.py            all sessions (long)
    ../.venv/bin/python tools/equiv_check.py --quick    Silverstone, and one random session
    ... --quick --track=NAME                            the same on another track
    ... --tree=DIR                                      check another copy of the PYTHON folder

The reference is a git worktree of tag v1.10 at ../../.equiv-reference
(outside the repository's files, and git-ignored), made on the first run; its
REFERENCE folder is a link to this one's.
"""
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
# The build to check: this one, or (--tree=DIR) another PYTHON folder
ROOT = next((Path(a.split("=", 1)[1]).resolve() for a in sys.argv if a.startswith("--tree=")),
            REPO / "PYTHON")
REF_TAG = "v1.10"
REF_REPO = REPO / ".equiv-reference"
REF_TREE = REF_REPO / "PYTHON"
TRACER = REPO / "PYTHON" / "tools" / "equiv_trace.py"
PY = sys.executable
TRACKS = ["Silverstone", "BrandsHatch", "DoningtonPark", "OultonPark", "Snetterton", "Nurburgring"]

QUICK = "--quick" in sys.argv
QUICK_TRACK = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--track=")), "Silverstone")
if QUICK:
    SESSIONS = [{"session": "verify", "track": QUICK_TRACK},
                {"session": "random", "track": QUICK_TRACK, "seed": "1", "frames": "5000"}]
else:
    SESSIONS = ([{"session": "verify", "track": t} for t in TRACKS]
                + [{"session": "random", "track": t, "seed": str(i + 1), "frames": "20000"}
                   for i, t in enumerate(TRACKS)])


def ensure_reference():
    want = subprocess.run(["git", "rev-parse", f"{REF_TAG}^{{commit}}"], cwd=REPO,
                          capture_output=True, text=True, check=True).stdout.strip()
    if not REF_REPO.exists():
        subprocess.run(["git", "worktree", "add", "--detach", str(REF_REPO), REF_TAG], cwd=REPO,
                       check=True, capture_output=True)
    have = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REF_REPO,
                          capture_output=True, text=True, check=True).stdout.strip()
    if have != want:
        raise SystemExit(f"{REF_REPO} is at {have[:7]}, not {REF_TAG} ({want[:7]})")
    link = REF_REPO / "REFERENCE"
    if not link.exists():
        link.symlink_to(REPO / "REFERENCE", target_is_directory=True)


def trace(tree: Path, s: dict, out: Path, dump_at=None) -> list[str]:
    cmd = [PY, "-I", str(TRACER), f"--tree={tree}", f"--out={out}"]
    cmd += [f"--{k}={v}" for k, v in s.items()]
    if dump_at:
        cmd.append(f"--dump-at={dump_at}")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"{tree.parent.name} {s}: the session failed\n{r.stdout[-2000:]}"
                           f"{r.stderr[-2000:]}")
    return out.read_text().splitlines()


def name(s: dict) -> str:
    return " ".join(f"{k}={v}" for k, v in s.items())


def compare(s: dict, tmp: Path) -> str:
    a, b = tmp / f"ref-{abs(hash(name(s)))}.txt", tmp / f"new-{abs(hash(name(s)))}.txt"
    la, lb = trace(REF_TREE, s, a), trace(ROOT, s, b)
    for i, (x, y) in enumerate(zip(la, lb)):
        if x != y:
            fx = dict(f.split("=") for f in x.split()[1:])
            fy = dict(f.split("=") for f in y.split()[1:])
            what = [k for k in fx if fx[k] != fy.get(k)]
            out = f"DIFFERENT {name(s)}: first at frame {i + 1}: {', '.join(what)}"
            if "state" in what:
                trace(REF_TREE, s, a, dump_at=i + 1)
                trace(ROOT, s, b, dump_at=i + 1)
                sa = json.loads(Path(f"{a}.state").read_text())
                sb = json.loads(Path(f"{b}.state").read_text())
                diffs = [f"{k} {sa[k]} / {sb.get(k)}" for k in sa if sa[k] != sb.get(k)]
                out += "\n    " + "\n    ".join(diffs[:15])
            return out
    if len(la) != len(lb):
        return f"DIFFERENT {name(s)}: {len(la)} frames / {len(lb)}"
    return f"SAME      {name(s)}: {len(la)} frames"


ensure_reference()
with tempfile.TemporaryDirectory() as tmp:
    with ThreadPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) // 2)) as pool:
        results = list(pool.map(lambda s: compare(s, Path(tmp)), SESSIONS))
for r in results:
    print(r)
same = sum(r.startswith("SAME") for r in results)
print(f"\n{same} of {len(results)} sessions the same as {REF_TAG}: clock, picture, sound and "
      f"workspace, every frame")
sys.exit(0 if same == len(results) else 1)
