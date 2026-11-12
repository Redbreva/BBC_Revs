"""
Proves computer assisted steering (CAS) against the Revs+ original.

CAS comes from the Superior Software release and Revs+, whose game file is
the Acornsoft one with about a kilobyte changed and everything else where it
was. So this boots the Revs+ original (REFERENCE/.../4-reference-binaries/
revsplus) on the oracle, swaps in only ProcessDrivingKeys (which, with
extras.CAS on, follows the Revs+ steering code and carries AssistSteering,
AssistSteeringKeys, SetSteeringLimit and GetSteeringAssist) and
ProcessShiftedKeys (which reads the two extra SHIFT keys), and
MovePlayerOnTrack (with extras.REVSPLUS_DRIFT on, the Revs+ drift change),
and checks every
call of them against the original while the rest of the game runs as the
Revs+ 6502 code. The session drives with CAS off, then on, on the keyboard
and on the joystick, forwards and backwards.

    ../.venv/bin/python tools/verify_cas.py

Ends with the calls checked and the failures (there must be none), and how
often each part of the CAS code was reached (each must be).
"""
import os
import sys
from collections import Counter
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from revs import extras, game  # noqa: E402,F401  (registers the converted routines)
from revs.game import keyboard  # noqa: E402
from revs.harness import Harness, ROUTINES  # noqa: E402
from revs.oracle.machine import boot_revs  # noqa: E402
from revs import symbols as sym  # noqa: E402

REF = ROOT.parent / "REFERENCE"
ONLY = {"ProcessDrivingKeys", "ProcessShiftedKeys", "MovePlayerOnTrack"}
SPACE, KEY_1, T, S, A, Q, TAB, L, SEMI, R = 99, 49, 36, 82, 66, 17, 97, 87, 88, 52
SHIFT, F1, F2, F3, F6 = 1, 114, 115, 116, 118

# Count how often each part of the CAS code runs (in the checked Python)
reached = Counter()


def counting(name, fn, outcome=None):
    def wrapped(g):
        r = fn(g)
        reached[name + (f" -> {r}" if outcome and r else "")] += 1
        return r
    return wrapped


keyboard._assist_steering = counting("AssistSteering", keyboard._assist_steering, True)
keyboard._assist = counting("asst5 (assist applied)", keyboard._assist)
keyboard._set_steering_limit = counting("SetSteeringLimit", keyboard._set_steering_limit)
_keys = keyboard._assist_steering_keys


def assist_keys(g):
    before = reached["asst5 (assist applied)"]
    if g.m[sym.directionFacing] & 0x80 and g.m[sym.configAssist] & 0x80:
        reached["AssistSteeringKeys (facing backwards, CAS on)"] += 1
    _keys(g)
    reached["AssistSteeringKeys" + (" (assist applied)" if reached["asst5 (assist applied)"] > before
                                    else "")] += 1


keyboard._assist_steering_keys = assist_keys

class Drift:
    """extras.REVSPLUS_DRIFT, counting the drifts it is asked about (it is
    read only when the car is sliding enough to drift), and how many came in
    a section's first three segments (where the Revs+ change applies)."""
    def __init__(self, on=True):
        self.on = on

    def __bool__(self):
        reached["drift (Revs+ check made)"] += 1
        if mc.mem[sym.objSectionSegmt + mc.mem[sym.currentPlayer]] < 3:
            reached["drift in a section's first three segments"] += 1
        return self.on


extras.CAS = True
extras.REVSPLUS_DRIFT = Drift(os.environ.get("REVS_NO_DRIFT") is None)
mc = boot_revs(REF / "revs-source-code-bbc-micro",
               font=(REF / "fonts" / "mos_font.bin").read_bytes(), variant="revsplus")
for _ in range(100):                        # the boot, as the original, and the first menu
    mc.run_frame()
h = Harness(mc, verify=True, sample=1, only=ONLY)
h.install()


def run(n):
    for _ in range(n):
        mc.run_frame()


def press(*keys, frames=8):
    mc.keys_down.update(keys)
    run(frames)
    mc.keys_down.difference_update(keys)
    run(8)


def type_in(text):
    for ch in text:
        for _ in range(600):
            if mc.waiting_for_key:
                break
            run(1)
        mc.key_buffer.append(ord(ch))
        run(6)
    run(30)


def wait_for(condition, frames=6000):
    for _ in range(frames):
        if condition():
            return True
        run(1)
    return False


def start_engine():
    for _ in range(8):
        if mc.mem[sym.gearNumber] == 1:
            break
        press(TAB if mc.mem[sym.gearNumber] > 1 else Q, frames=6)
    mc.keys_down.add(T)
    wait_for(lambda: mc.mem[sym.engineStatus], 600)
    run(10)
    mc.keys_down.discard(T)


def pull_away(gears=3):
    start_engine()
    mc.keys_down.add(S); run(40)
    for _ in range(gears):
        press(Q, frames=6); run(80)


def weave():
    """Left and right, with and without SPACE, and let go between."""
    for keys, frames in (((L,), 30), ((), 40), ((SEMI,), 45), ((), 40), ((L, SPACE), 20),
                         ((), 30), ((SEMI, SPACE), 25), ((L, SEMI), 10), ((), 60)):
        mc.keys_down.update(keys); run(frames); mc.keys_down.difference_update(keys)


def state(tag):
    print(f"{tag}: speed {mc.mem[sym.playerSpeedHi]}, gear {mc.mem[sym.gearNumber]}, "
          f"CAS {'on' if mc.mem[sym.configAssist] & 0x80 else 'off'}, "
          f"{'on track' if not mc.ula_ctrl & 2 else 'in menus'}")


# Practice: out onto the track
press(KEY_1); run(50)
press(SPACE); run(60)
type_in("20\r")
type_in("20\r")
press(SPACE); run(200)

# CAS off: the Revs+ steering without assistance (its self-centring limit)
pull_away()
weave()
state("keyboard, CAS off")

# CAS on (SHIFT-f6): steering at speed, and at low speed
press(SHIFT, F6, frames=10)
weave()
mc.keys_down.discard(S)
mc.keys_down.add(A); run(120); mc.keys_down.discard(A)
weave()
state("keyboard, CAS on")

# Drifting: flat out, hard lock one way and the other with SPACE, over many
# sections (the Revs+ drift change is in a section's first three segments)
pull_away(4)
for _ in range(10):
    for keys in ((L, SPACE), (SEMI, SPACE)):
        mc.keys_down.update(keys); run(35); mc.keys_down.difference_update(keys)
mc.keys_down.discard(S); run(60)
state("drifting")

# Facing backwards: CAS only assists a car facing forwards. A spin that
# leaves the car facing back down the track is too chancy to script, so the
# game's own flag for it (bit 7 of directionFacing) is held set while
# steering, as the original would see it after a spin
mc.keys_down.add(S); run(60)
for keys in ((L,), (), (SEMI,), ()):
    mc.keys_down.update(keys)
    for _ in range(30):
        mc.mem[sym.directionFacing] |= 0x80
        run(1)
    mc.keys_down.difference_update(keys)
mc.keys_down.discard(S); run(60)
state("facing backwards")

# The joystick (SHIFT-f2), with CAS on: hardly steering, and steering
press(SHIFT, F2, frames=10)
start_engine()
mc.adc[2] = 0xFFFF; run(40)
for x in (0x7A00, 0x8600, 0x3000, 0xD000, 0x6000, 0x8000):
    mc.adc[1] = x; run(40)
    mc.keys_down.add(SPACE); run(20); mc.keys_down.discard(SPACE)
mc.adc[2] = 0x8000
# CAS off again (SHIFT-f3), still on the joystick
press(SHIFT, F3, frames=10)
mc.adc[1] = 0x3000; run(40)
mc.adc[1] = 0x8000; run(20)
press(SHIFT, F1, frames=10)
state("joystick, CAS on then off")

print()
failing = 0
for e in ROUTINES.values():
    if e.name in ONLY:
        print(f"{'ok  ' if not e.failures else 'FAIL'} {e.name:20} {e.calls:6} calls checked")
        for f in e.failures[:5]:
            print("     ", f)
        failing += bool(e.failures)
print("\nCAS code reached (in the checked calls):")
for name in sorted(reached):
    print(f"  {reached[name]:6}  {name}")
needed = ["drift in a section's first three segments", "AssistSteeringKeys (facing backwards, CAS on)", "AssistSteering -> keys11", "AssistSteering -> keys7", "AssistSteering -> keys10",
          "AssistSteeringKeys", "AssistSteeringKeys (assist applied)", "SetSteeringLimit"]
missing = [n for n in needed if not reached[n]]
print(f"\n{len(ONLY)} routines: {len(ONLY) - failing} verified, {failing} failing; "
      + ("every part of the CAS code reached" if not missing else f"NOT reached: {', '.join(missing)}"))
sys.exit(1 if failing or missing else 0)
