"""
Proves the converted routines against the original 6502 code.

Plays a scripted session of the ORIGINAL game (menus, pits, start the engine,
drive off through the gears, steer, brake) and, every time the game calls a
routine that has been converted, runs both versions from the same state and
compares memory, registers and flags.

    ../.venv/bin/python tools/verify.py

With --hybrid the same session is played with the Python routines swapped in
(no comparison), as a check that the mixed game still drives. --native plays
it on the native runner (revs/native.py: no 6502 core). --trace=FILE writes a
line per frame (clock, registers, and digests of memory, the screen writes and
the sound) for tools/native_check.py, and --dump-at=N saves memory at frame N.
By default the first 400 calls of each routine are checked and then one in 25;
--full checks every call.
"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from revs import game  # noqa: E402,F401  (registers the converted routines)
from revs.harness import Harness, ROUTINES  # noqa: E402
from revs.oracle.machine import boot_revs  # noqa: E402
from revs.native import boot_native  # noqa: E402

from revs import symbols as sym  # noqa: E402

FONT = ROOT.parent / "REFERENCE" / "fonts" / "mos_font.bin"
NATIVE = "--native" in sys.argv   # the native runner: Python routines, no 6502 core
HYBRID = "--hybrid" in sys.argv or NATIVE
TRACE = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--trace=")), None)
DUMP_AT = next((int(a.split("=", 1)[1]) for a in sys.argv if a.startswith("--dump-at=")), None)
FULL = "--full" in sys.argv       # check every single call (slow)
# --track=Name: play on one of the extra tracks (BrandsHatch, DoningtonPark,
# OultonPark, Snetterton, Nurburgring) instead of Silverstone
TRACK = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--track=")), "Silverstone")
# --only=A,B: swap in just these routines (for finding where a failure starts;
# a run with it proves only those)
ONLY = next((set(a.split("=", 1)[1].split(",")) for a in sys.argv if a.startswith("--only=")), None)
SPACE, KEY_1, KEY_2, T, S, A, Q, TAB, L, SEMI = 99, 49, 50, 36, 82, 66, 17, 97, 87, 88
SHIFT, RIGHT, F1, F2 = 1, 122, 114, 115
COPY, DELETE = 106, 90

mc = None
h = None
last_frame = None


trace_file = open(TRACE, "w") if TRACE else None
sounds_seen = 0


def _memory_as_game() -> bytes:
    """Memory with the harness's trap bytes (oracle only) read as the game's
    own bytes, so the oracle and the native runner can be compared (and the
    picture buffer after it, when the picture is kept apart)."""
    mem = bytearray(mc.mem)
    scr = getattr(mc, "scr", mc.mem)
    if scr is not mc.mem:                   # the picture kept apart (revs/picture.py)
        mem += scr
    if h is not None and not h.native:
        from revs.oracle.cpu6502 import TRAP_OPCODE
        for addr in h.planted:
            if mem[addr] == TRAP_OPCODE:
                mem[addr] = h.saved[addr]
    return bytes(mem)


def _keep(m, start, log):
    global last_frame, sounds_seen
    last_frame = (start, log)
    if trace_file or DUMP_AT is not None:
        import hashlib
        mem = _memory_as_game()
        if trace_file:
            r = m.cpu.get()
            if len(m.sound_log) < sounds_seen:      # (a fresh machine)
                sounds_seen = 0
            new_sounds = m.sound_log[sounds_seen:]
            sounds_seen = len(m.sound_log)
            trace_file.write(
                f"{m.frames} cyc={r['cyc']} a={r['a']} x={r['x']} y={r['y']} s={r['s']} "
                f"p={r['p']:02X} pc={r['pc']:04X} "
                f"mem={hashlib.sha1(mem).hexdigest()[:16]} "
                f"screen={hashlib.sha1(repr((start, log)).encode()).hexdigest()[:16]} "
                f"sound={hashlib.sha1(repr(new_sounds).encode()).hexdigest()[:16]}\n")
        if DUMP_AT is not None and m.frames == DUMP_AT:
            Path(f"{TRACE or 'dump'}.{DUMP_AT}.bin").write_bytes(mem)


def boot():
    """Load the original game, with the harness on from its first
    instruction: the boot code is checked (or, with --hybrid, run as
    Python) and the other routines are trapped from MainLoop on."""
    global mc, h
    boot_fn = boot_native if NATIVE else boot_revs
    mc = boot_fn(ROOT.parent / "REFERENCE" / "revs-source-code-bbc-micro",
                 font=FONT.read_bytes() if FONT.exists() else bytes(768), track=TRACK)
    mc.on_frame = _keep
    h = Harness(mc, verify=not HYBRID, sample=1 if FULL else 25, native=NATIVE, only=ONLY)
    h.boot()
    run(100)                    # the boot, and the first menu


def run(n):
    for _ in range(n):
        mc.run_frame()


def press(key, frames=8):
    mc.keys_down.add(key)
    run(frames)
    mc.keys_down.discard(key)
    run(8)


def choose(key):
    """Pick a menu option, then SPACE to continue."""
    press(key); run(50)
    press(SPACE); run(60)


def type_in(text):
    for ch in text:
        for _ in range(600):            # wait until the game is asking for a key
            if mc.waiting_for_key:
                break
            run(1)
        mc.key_buffer.append(ord(ch))
        run(6)
    run(30)


def drive(seconds_of_steering=True):
    """Start the engine, pull away through the gears, steer and brake."""
    mc.keys_down.add(T); run(60); mc.keys_down.discard(T)
    mc.keys_down.add(S); run(40)
    press(Q, 6)
    for i in range(12):
        run(50)
        if i in (1, 3, 5):
            press(Q, 6)
        if i == 6:
            press(L, 20)
        if i == 8:
            press(SEMI, 30)
    mc.keys_down.discard(S)
    mc.keys_down.add(A); run(150); mc.keys_down.discard(A)
    press(TAB, 6)
    run(50)


def start_engine():
    """Change to neutral (gear number 1; 0 is reverse), then hold T until the
    engine runs (it catches at random, so a fixed-length press does not
    always start it)."""
    for _ in range(8):
        if mc.mem[sym.gearNumber] == 1:
            break
        press(TAB if mc.mem[sym.gearNumber] > 1 else Q, 6)
    mc.keys_down.add(T)
    wait_for(lambda: mc.mem[sym.engineStatus], 600)
    run(10)
    mc.keys_down.discard(T)


def wait_for(condition, frames=6000):
    for _ in range(frames):
        if condition():
            return True
        run(1)
    return False


def leave_track():
    """Set the game's own leave-the-track countdown, and wait for the menus."""
    mc.mem[sym.leaveTrackTimer] = 2
    wait_for(lambda: mc.ula_ctrl & 2)
    run(50)


def run_down_qualifying():
    """Set the game's own clock to the last minute of qualifying (the
    one-minute warning), then past it, so the game ends qualifying itself."""
    q = mc.mem[sym.qualifyingTime]          # minutes, less one (4 for 5 minutes)
    mc.mem[sym.clockMinutes] = q
    run(100)
    mc.mem[sym.clockMinutes] = q + 1        # (BCD, and q is at most 25)
    wait_for(lambda: mc.ula_ctrl & 2)
    run(50)


def space_until(text):
    """Press SPACE through the tables until a screen containing `text`."""
    for _ in range(12):
        if text in mc.mode7_text():
            return
        press(SPACE); run(100)


def check_moving_code():
    """In the menus, the code that moves (&7B00-&7FFF) is parked in the dash
    data blocks: no trap byte may have been carried into the parked copy, or
    left in the mode 7 screen that now uses that memory."""
    if not mc.ula_ctrl & 2:
        return
    from revs.oracle.cpu6502 import TRAP_OPCODE
    for run, parked in h.moving.items():
        if mc.mem[parked] != h.saved[run] or mc.mem[run] == TRAP_OPCODE:
            raise SystemExit(f"moving code: &{run:04X} parked at &{parked:04X} holds "
                             f"&{mc.mem[parked]:02X} (want &{h.saved[run]:02X}), "
                             f"screen byte &{mc.mem[run]:02X}")


def check_screen_phase():
    """On the track, the first palette switch (blue sky) comes at screen line
    28 (29 to 31 for a frame now and then). If the screen interrupts have
    slipped, it stays much later and program code shows in the sky.
    Checked with --hybrid only: that is the mixed game as the window runs it.
    In verify mode the original is stepped with interrupts held off, which
    can itself move the screen interrupts (it does not affect the
    comparisons)."""
    if not HYBRID or mc.ula_ctrl & 2 or not last_frame:
        return
    from revs.oracle.video import CYCLES_PER_LINE
    (start, _), log = last_frame
    if log:
        line = round((log[0][0] - start) / CYCLES_PER_LINE)
        if line > 34:
            raise SystemExit(f"screen interrupts out of step: first palette switch at line {line}, not 28")


def state(tag):
    check_moving_code()
    check_screen_phase()
    print(f"{tag}: speed {mc.mem[sym.playerSpeedHi]}, gear {mc.mem[sym.gearNumber]}, "
          f"engine {'on' if mc.mem[sym.engineStatus] else 'off'}, "
          f"{'on track' if not mc.ula_ctrl & 2 else 'in menus'}")
    if "--screens" in sys.argv and mc.ula_ctrl & 2:
        print("\n".join("    | " + row for row in mc.mode7_text().split("\n") if row.strip()))


# Session 1: practice
boot()
choose(KEY_1)
type_in("20\r")                 # rear wing
type_in("20\r")                 # front wing
press(SPACE); run(200)          # out onto the track
drive()
state("practice")
# A wild stint: flat out, then full lock until the car is over the verge
start_engine()                  # (the practice drive may have stalled in gear)
mc.keys_down.add(S); run(40)    # revs up first, or it stalls pulling away
press(Q, 6); run(80)            # first gear
press(Q, 6); run(80)
press(Q, 6); run(80)
# While steering hard, bumpyGrassHeight is held at zero, as if the car had
# only just reached the grass: ApplyVergeJump needs the car drifting on its
# first frame on the grass, and since the timing changes of 12 November 2026
# the car reaches the grass a moment before it starts to drift (it was not
# reached at all, even by --full)
mc.keys_down.add(L)
for _ in range(200):
    mc.mem[sym.bumpyGrassHeight] = 0
    run(1)
mc.keys_down.discard(L)
mc.keys_down.add(SEMI); run(250); mc.keys_down.discard(SEMI)
mc.keys_down.discard(S); run(100)
state("after wild stint")
# A gentler stint: up to speed, a short twitch of the wheel, then straight
# on across the grass, so the car spins out off the track (CheckForCrash's
# spin-out, which squeals the tyres) rather than hitting the fence.
# On the way the car is dropped from a height (the game's own height and
# gravity variables), so it lands hard and bounces (ApplyBounce); a bounce
# off the verge is too rare to rely on.
start_engine()
mc.keys_down.add(S); run(40)
press(Q, 6); run(80)
press(Q, 6); run(80)
mc.mem[sym.heightAboveTrack] = 30
mc.mem[sym.yGravityDelta] = 0
press(Q, 6); run(80)
mc.keys_down.add(SEMI); run(40); mc.keys_down.discard(SEMI)
run(400)
mc.keys_down.discard(S); run(50)
state("after spin-out")
# A stint on the BBC's analogue joystick (SHIFT+f2), fed as revs/pad.py
# feeds a controller: axis 1 steers, axis 2 is throttle (high) and brake
# (low), and the fire button changes gear (up only at full throttle). The
# engine is started first, as the gears then move on the fire button.
def fire():
    mc.fire_buttons = 1; run(6); mc.fire_buttons = 0; run(40)


start_engine()
# Hold SHIFT+f2 until the game takes it (it reads the SHIFT keys only in parts
# of the main loop, which on some tracks were not reached in ten frames)
mc.keys_down.update((SHIFT, F2))
joystick = wait_for(lambda: mc.mem[sym.configJoystick] & 0x80, 200)
mc.keys_down.difference_update((SHIFT, F2)); run(10)
print(f"joystick mode: {'yes' if joystick else 'NO'}")
mc.adc[2] = 0xFFFF; run(40)                 # full throttle
fire(); run(60)                             # up into first
fire(); run(60)                             # and second
mc.adc[1] = 0x3000; run(40)                 # steer one way
mc.keys_down.add(SPACE); run(30)            # with SPACE: the finer steering
mc.adc[1] = 0xD000; run(30)                 # and the other way
mc.keys_down.discard(SPACE)
mc.adc[1] = 0x8000; run(30)
mc.adc[2] = 0x0001; run(60)                 # brake
fire(); run(30)                             # change down
mc.adc[2] = 0x8000; run(30)
mc.keys_down.update((SHIFT, F1)); run(10); mc.keys_down.difference_update((SHIFT, F1)); run(10)
state("after joystick stint")
# Pause with SHIFT+COPY; ProcessShiftedKeys then waits in its pause loop
# until DELETE is pressed
mc.keys_down.update((SHIFT, COPY)); run(10); mc.keys_down.difference_update((SHIFT, COPY))
run(60)
print(f"paused: {'yes' if mc.mem[sym.configPause] & 0x80 else 'NO'}")
press(DELETE); run(20)
# SHIFT and right arrow restart the game from the main menu, which runs
# InitialiseDrivers and PrintHeaderChecks with the harness installed
mc.keys_down.update((SHIFT, RIGHT)); run(20); mc.keys_down.difference_update((SHIFT, RIGHT))
wait_for(lambda: mc.ula_ctrl & 2)
run(100)
state("restarted")
# SHIFT and right arrow again, in the main menu this time: CheckRestartKeys
# restarts from inside GetMenuOption's wait (TXS : JMP MainLoop)
mc.keys_down.update((SHIFT, RIGHT)); run(20); mc.keys_down.difference_update((SHIFT, RIGHT))
run(100)
state("restarted from the menu")

# Session 2: a Novice competition - qualifying, the grid, then the race
def to_grid(qualify):
    """Boot, enter a Novice competition and get to the grid (from pole)."""
    boot()
    choose(KEY_2)
    choose(KEY_1)                   # Novice
    choose(KEY_1)                   # 5 minutes of qualifying
    type_in("MARK\r")              # driver name
    type_in("12\r")
    type_in("30\r")
    press(SPACE); run(200)
    if qualify:
        drive()
    if qualify:
        run_down_qualifying()       # the game's clock: warning, then time up
    else:
        leave_track()               # test shortcut: call time on qualifying now
    # A fast qualifying lap for the player (the game's own BCD lap time
    # bytes), so they start the race from pole with the whole field behind
    p = mc.mem[sym.currentPlayer]
    mc.mem[sym.bestLapMinutes + p], mc.mem[sym.bestLapSeconds + p], mc.mem[sym.bestLapTenths + p] = 0, 0x30, 0
    space_until("START RACE")
    state("after qualifying")
    choose(KEY_2)                   # start race
    space_until("NUMBER OF LAPS")   # past the grid positions
    choose(KEY_1)                   # 5 laps
    space_until("WING SETTINGS")    # past the "DRIVER: name" screen
    type_in("20\r")
    type_in("20\r")
    press(SPACE)
    wait_for(lambda: not mc.ula_ctrl & 2)
    run(500)                        # on the grid, waiting for the lights
    state("on grid")


def pushed_off():
    """Has a car been pushed off the track (status &91)?"""
    return any(mc.mem[sym.carStatus + i] == 0x91 for i in range(20))


def race_start(brake_after):
    """Lead away from pole at the green light, then brake hard with the pack
    right behind, so the car following runs into us. After a bad enough
    collision in a race, ProcessContact pushes that car off the track
    (PushCarOffTrack). Whether it happens depends on timing."""
    start_engine()
    mc.keys_down.add(S)
    wait_for(lambda: mc.mem[sym.raceStarting] < 41, 1500)
    press(Q, 6); run(150)
    press(Q, 6); run(brake_after)
    mc.keys_down.discard(S)
    mc.keys_down.add(A); run(200); mc.keys_down.discard(A)
    run(300)
    state("race")
    return pushed_off()


to_grid(True)
collided = race_start(100)
leave_track()                   # test shortcut: end the race early
# Big points totals (the game's own BCD bytes) for two drivers, so the points
# table prints them with Print4DigitBCD: 100 points goes through
# Print234DigitBCD, and 10100 is sent there by PrintDriverTable directly
mc.mem[sym.totalPointsHi + 5] = 0x01
mc.mem[sym.totalPointsTop + 6] = 0x01
mc.mem[sym.totalPointsHi + 6] = 0x01
for _ in range(6):              # results tables
    press(SPACE); run(150)
state("after race")

# Session 3: only if no car was pushed off in the race, try the race start
# again (fresh, skipping the qualifying drive), with other brake timings
for brake_after in (250, 175, 50):
    if collided:
        break
    to_grid(False)
    collided = race_start(brake_after)
print(f"collision in a race: {'yes' if collided else 'NO (PushCarOffTrack not reached)'}")

print(h.report())
if HYBRID:
    sys.exit(0)
total = len(ROUTINES)
failed = sum(1 for e in ROUTINES.values() if e.failures)
unused = sum(1 for e in ROUTINES.values() if not e.calls and not e.inner)
print(f"\n{total} converted entry points: {total - failed - unused} verified, "
      f"{failed} failing, {unused} not reached by this session")
if not failed:
    costs = {k: v for e in ROUTINES.values() if e.calls or e.cycles for k, v in e.costs().items()}
    saved = json.loads((ROOT / "revs" / "cycle_costs.json").read_text())
    if TRACK != "Silverstone":
        # An extra track's run adds its own routines' costs, and leaves the
        # main game's as measured on Silverstone
        saved.update({k: v for k, v in costs.items() if f"({TRACK})" in k})
        costs = saved
    else:
        # and Silverstone's keeps the extra tracks' routines' costs
        costs.update({k: v for k, v in saved.items() if "(" in k})
    (ROOT / "revs" / "cycle_costs.json").write_text(json.dumps(costs, indent=1, sort_keys=True))
if TRACK != "Silverstone":
    sys.exit(1 if failed else 0)        # (CONVERSION_STATUS.md is Silverstone's)

# Progress list: every subroutine in the original source, and whether its
# Python conversion has been proved against the 6502 by this session
import re  # noqa: E402

src = (ROOT.parent / "REFERENCE" / "revs-source-code-bbc-micro" / "1-source-files"
       / "main-sources" / "revs-source.asm").read_text()
subs: dict[str, str] = {}
for m in re.finditer(r"\\       Name: (\w+)(?: \(Part \d+ of \d+\))?\n\\       Type: Subroutine\n"
                     r"\\   Category: ([^\n]+)", src):
    if hasattr(sym, m.group(1)):        # (routines of other releases are not in this build)
        subs.setdefault(m.group(1), m.group(2).strip())
state: dict[str, str] = {}
for e in ROUTINES.values():
    base = re.split(r"[+-]\d+$", e.name)[0]
    s = "failing" if e.failures else ("verified" if e.calls or e.inner else "converted, not yet exercised")
    if state.get(base) != "failing":
        state[base] = s if state.get(base) in (None, "verified") else state[base]
done = sum(1 for n in subs if state.get(n) == "verified")
lines = ["# Revs conversion status", "",
         "Generated by `tools/verify.py`. Do not edit by hand.", "",
         f"**{done} of {len(subs)} subroutines converted to Python and verified against the 6502.**",
         "", "| Category | Routine | Status |", "|---|---|---|"]
for name, cat in sorted(subs.items(), key=lambda kv: (kv[1], kv[0])):
    lines.append(f"| {cat} | `{name}` | {state.get(name, '6502 (not converted)')} |")
(ROOT / "CONVERSION_STATUS.md").write_text("\n".join(lines) + "\n")
print(f"{done} of {len(subs)} subroutines verified; see CONVERSION_STATUS.md")
sys.exit(1 if failed else 0)
