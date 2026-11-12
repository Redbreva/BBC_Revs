"""
Plays a session on one build of the game and writes what it did, frame by
frame, for tools/equiv_check.py to compare with another build.

    equiv_trace.py --tree=DIR --out=FILE [--session=verify|random] [--track=NAME]
                   [--seed=N] [--frames=N] [--dump-at=N]

DIR is a build's PYTHON folder (this one, or the frozen reference). Its code
is loaded and played on the native runner. Every frame writes one line:

    frame cyc=<clock> at=<where the game was when the frame ended: PC and
    registers> picture=<hash of the rendered frame> sound=<hash of the new
    sound> state=<hash of the game's workspace>

(The clock at a frame's end is always a frame on; "at" is what shows timing:
a routine that takes a cycle longer is somewhere else when the frame ends.)

With --dump-at=N, FILE.state gets the workspace at frame N, variable by
variable (JSON), so a difference can be named. The workspace is every variable
the source lays out with SKIP (the game's RAM, as opposed to its code and
tables), read through the build's revs/state_map.py if it has one (a build
that moves things says where they are now), else at the build's symbol
addresses. Screen memory is compared through the picture, not byte by byte.

Sessions:
  verify  tools/verify.py's scripted session (exact game, switches off)
  random  the game as main.py plays it (its switches on), fed random keys,
          joystick and typing from a seeded generator
"""
import hashlib
import json
import os
import random
import re
import runpy
import sys
from pathlib import Path

args = dict(a.lstrip("-").split("=", 1) for a in sys.argv[1:] if "=" in a)
TREE = Path(args["tree"]).resolve()
OUT = Path(args["out"])
SESSION = args.get("session", "verify")
TRACK = args.get("track", "Silverstone")
SEED = int(args.get("seed", "1"))
FRAMES = int(args.get("frames", "20000"))
DUMP_AT = int(args["dump-at"]) if "dump-at" in args else None
REF = Path(__file__).resolve().parent.parent.parent / "REFERENCE"

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, str(TREE))

import pygame  # noqa: E402
from revs import symbols as S  # noqa: E402
from revs.oracle import video  # noqa: E402
from revs.oracle.machine import Machine  # noqa: E402


def workspace() -> list[tuple[str, int]]:
    """(name, size) for every variable the source lays out with SKIP, in the
    Acornsoft release, that this build has a symbol for."""
    src = (REF / "revs-source-code-bbc-micro" / "1-source-files" / "main-sources"
           / "revs-source.asm").read_text().splitlines()
    out, pending, skip_release = [], [], []
    for line in src:
        code = line.split("\\")[0].rstrip()
        m = re.match(r"^ *(IF|ELIF|ELSE|ENDIF)\b(.*)", code)
        if m:
            kw, cond = m.groups()
            if kw == "IF":
                skip_release.append(("_SUPERIOR" in cond or "_REVSPLUS" in cond)
                                    and "_ACORNSOFT" not in cond)
            elif kw == "ELIF" and skip_release:
                skip_release[-1] = "_ACORNSOFT" not in cond
            elif kw == "ENDIF" and skip_release:
                skip_release.pop()
            continue
        if any(skip_release) or not code.strip():
            continue
        m = re.match(r"^\.(\w+)", code)
        if m:
            pending.append(m.group(1))
            continue
        m = re.match(r"^ SKIP (\d+)(?: \* (\d+))?", code)
        if m:
            size = int(m.group(1)) * int(m.group(2) or 1)
            for name in pending:
                if isinstance(getattr(S, name, None), int):
                    out.append((name, size))
        pending = []
    seen, unique = set(), []
    for name, size in out:
        if name not in seen:
            seen.add(name)
            unique.append((name, size))
    return unique


NAMES = workspace()
try:
    from revs import state_map
    read_state = state_map.read_state
except ImportError:
    def read_state(mc, names):
        return b"".join(bytes(mc.mem[getattr(S, n):getattr(S, n) + size]) for n, size in names)

teletext = video.Teletext((REF / "fonts" / "teletext_font.bin").read_bytes())
trace = OUT.open("w")
sounds_seen: dict[int, int] = {}
frames_written = 0


def record(mc, start, log):
    global frames_written
    surf = video.render(mc, start, log, teletext)
    picture = hashlib.sha1(pygame.image.tobytes(surf, "RGB")).hexdigest()[:16]
    seen = sounds_seen.get(id(mc), 0)
    new = mc.sound_log[seen:]
    sounds_seen[id(mc)] = len(mc.sound_log)
    state = read_state(mc, NAMES)
    if DUMP_AT is not None and frames_written + 1 == DUMP_AT:
        named, i = {}, 0
        for name, size in NAMES:
            named[name] = state[i:i + size].hex()
            i += size
        OUT.with_name(OUT.name + ".state").write_text(json.dumps(named))
    r = mc.cpu.get()
    trace.write(f"{mc.frames} cyc={r['cyc']} at={r['pc']:04X}:{r['a']}:{r['x']}:{r['y']}:{r['s']} "
                f"picture={picture} "
                f"sound={hashlib.sha1(repr(new).encode()).hexdigest()[:16]} "
                f"state={hashlib.sha1(state).hexdigest()[:16]}\n")
    frames_written += 1


_run_frame = Machine.run_frame


def run_frame(self):
    user, got = self.on_frame, {}

    def hook(m, start, log):
        got["frame"] = (start, log)
        if user:
            user(m, start, log)
    self.on_frame = hook
    try:
        _run_frame(self)
    finally:
        self.on_frame = user
    if "frame" in got:
        record(self, *got["frame"])


Machine.run_frame = run_frame


def random_session():
    """The game as main.py plays it, with random input."""
    from revs import extras, game  # noqa: F401
    from revs.harness import Harness
    from revs.native import boot_native
    extras.RETURN_AS_SPACE = extras.CAS = extras.REVSPLUS_DRIFT = True
    mc = boot_native(REF / "revs-source-code-bbc-micro" / "4-reference-binaries" / "acornsoft",
                     font=(REF / "fonts" / "mos_font.bin").read_bytes(), track=TRACK)
    extras.apply(mc)
    Harness(mc, native=True).boot()
    rng = random.Random(SEED)
    # Positive INKEY numbers: driving keys, the menus' keys, and the SHIFT
    # keys (pit stop, retire, CAS, pause and resume, restart)
    driving = [82, 66, 87, 88, 17, 97, 36, 99]          # S A L ; Q TAB T SPACE
    shifted = [33, 114, 115, 116, 118, 23, 106, 122]    # f0 f1 f2 f3 f6 f7 COPY right
    held: set[int] = set()
    for _ in range(FRAMES):
        r = rng.random()
        if r < 0.10:
            held ^= {rng.choice(driving)}
        elif r < 0.12:
            held = set()
        elif r < 0.125:
            held |= {1, rng.choice(shifted)}            # SHIFT and a function key
        elif r < 0.13:
            held |= {90}                                 # DELETE (resume)
        elif r < 0.16 and mc.waiting_for_key:
            mc.key_buffer.append(ord(rng.choice("0123456789\r")))
        elif r < 0.18 and mc.ula_ctrl & 2:
            held ^= {rng.choice([49, 50, 18, 99, 74])}   # 1 2 3 SPACE RETURN in the menus
        if 1 in held and rng.random() < 0.3:
            held -= {1, *shifted}
        mc.keys_down = set(held)
        if rng.random() < 0.05:
            mc.adc[1] = rng.randrange(0x10000)
            mc.adc[2] = rng.randrange(0x10000)
            mc.fire_buttons = 1 if rng.random() < 0.2 else 0
        mc.run_frame()


if SESSION == "verify":
    sys.argv = [str(TREE / "tools" / "verify.py"), "--native"] + (
        [f"--track={TRACK}"] if TRACK != "Silverstone" else [])
    try:
        runpy.run_path(str(TREE / "tools" / "verify.py"), run_name="__main__")
    except SystemExit as e:
        if e.code not in (0, None):
            raise
elif SESSION == "random":
    random_session()
else:
    raise SystemExit(f"unknown session {SESSION}")
trace.close()
print(f"{frames_written} frames, {len(NAMES)} workspace variables "
      f"({sum(n for _, n in NAMES)} bytes)")
