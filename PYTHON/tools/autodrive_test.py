"""
Tries the self-driver (revs/autodrive.py) headless: practice on a track, the
self-driver at the wheel, and a report of how far it got round.

    ../.venv/bin/python tools/autodrive_test.py [--track=NAME] [--level=Novice|Competent|Pro]
                                              [--seconds=N] [--every=N] [--png=PREFIX]

Prints, every N seconds of game time, the section and segment the car is in,
its speed against the target, gear, revs and steering, and at the end how
many sections it passed, how many fence crashes and how long the lap took
(the time to come back round to the section it started in).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from revs import extras, game, symbols as S  # noqa: E402,F401
from revs.autodrive import AutoDriver, PLAYER  # noqa: E402
from revs.harness import Harness  # noqa: E402
from revs.native import boot_native  # noqa: E402

REF = ROOT.parent / "REFERENCE"
opts = dict(a.lstrip("-").split("=", 1) for a in sys.argv[1:] if "=" in a)
TRACK = opts.get("track", "Silverstone")
LEVEL = opts.get("level", "Competent")
SECONDS = int(opts.get("seconds", "150"))
EVERY = int(opts.get("every", "5"))
PNG = opts.get("png")
FRONT, REAR = opts.get("wings", "20/20").split("/")     # wing settings, 0 to 40
FROM, TO = float(opts.get("from", "-1")), float(opts.get("to", "-1"))   # a close look: every 0.2s
SPACE, KEY_1 = 99, 49

extras.RETURN_AS_SPACE = extras.CAS = extras.REVSPLUS_DRIFT = True
mc = boot_native(REF / "revs-source-code-bbc-micro" / "4-reference-binaries" / "acornsoft",
                 font=(REF / "fonts" / "mos_font.bin").read_bytes(), track=TRACK)
extras.apply(mc)
Harness(mc, native=True).boot()
frame = {}
mc.on_frame = lambda m, start, log: frame.update(start=start, log=log)


def run(n):
    for _ in range(n):
        mc.run_frame()


def press(key, frames=8):
    mc.keys_down.add(key); run(frames); mc.keys_down.discard(key); run(8)


def type_in(text):
    for ch in text:
        for _ in range(600):
            if mc.waiting_for_key:
                break
            run(1)
        mc.key_buffer.append(ord(ch))
        run(6)
    run(30)


run(100)
press(KEY_1); run(50); press(SPACE); run(60)        # practice
type_in(f"{REAR}\r"); type_in(f"{FRONT}\r")         # wings (the game asks rear, then front)
press(SPACE); run(200)                              # out onto the track

driver = AutoDriver(mc, LEVEL)
m = mc.mem
start_section = m[S.objTrackSection + PLAYER]
sections = mc.mem[S.trackSectionCount] // 8
passed, last, crashes, was_crashed, lap_time = 0, start_section, 0, False, None
furthest = 0
# Laps: forward progress along the circuit, segment by segment (the
# player's segment number, objectSegment), so a lap is the track's length
# driven; any other jump is the game putting the car back after an off,
# which is not counted, and the lap it happens in is marked (*)
length = m[S.trackLength] | (m[S.trackLength + 1] << 8)


def segment():
    return m[S.objectSegmentLo + PLAYER] | (m[S.objectSegmentHi + PLAYER] << 8)


last_seg, progress, resets, lap_resets = segment(), 0, 0, 0
laps, lap_start = [], 0.0          # (time, had a reset)
for f in range(SECONDS * 50):
    mc.keys_down = driver.update(mc)
    mc.run_frame()
    sec = m[S.objTrackSection + PLAYER]
    if sec != last:
        step = ((sec - last) // 8) % sections
        passed += step if step < sections // 2 else step - sections
        last = sec
        furthest = max(furthest, passed)
        if passed >= sections and lap_time is None:
            lap_time = f / 50
    seg = segment()
    step = (seg - last_seg) % length if length else 0
    if step and step <= 12 and not m[S.directionFacing] & 0x80:
        progress += step
        if progress >= length:
            progress -= length
            laps.append((f / 50 - lap_start, lap_resets))
            lap_start, lap_resets = f / 50, 0
    elif step:
        if not (length - step <= 12):          # (a small step back is not a reset)
            resets += 1
            lap_resets += 1
    last_seg = seg
    crashed = bool(m[S.crashedIntoFence])
    if crashed and not was_crashed:
        crashes += 1
    was_crashed = crashed
    close = FROM <= f / 50 <= TO and f % 10 == 0
    if close:
        st = driver.state
        yaw = st.get("yaw")
        print(f"  {f / 50:6.1f}s sec {sec // 8:2} seg {m[S.objSectionSegmt + PLAYER]:3} "
              f"car speed {st.get('speed', 0):3} target {st.get('target', '-'):>3} "
              f"grass {'L' if m[S.leftSurface] == 0xFF else '-'}{'R' if m[S.rightSurface] == 0xFF else '-'} "
              f"gear {m[S.gearNumber]} aim {'-' if yaw is None else round(yaw):>6} "
              f"steer {driver.steer:+.2f} wheel {m[S.steeringHi]:3}:{m[S.steeringLo]:3} "
              f"yaw {m[S.playerYawAngleHi]:3} facing {m[S.directionFacing]:02X} "
              f"past {m[S.playerPastSegment]:02X}")
    if f % (EVERY * 50) == 0:
        st = driver.state
        print(f"{f / 50:5.0f}s section {sec // 8:2} seg {m[S.objSectionSegmt + PLAYER]:3} "
              f"speed {m[S.playerSpeedHi]:3} target {st.get('target', '-'):>3} "
              f"gear {m[S.gearNumber]} revs {m[S.revCount]:3} steer {driver.steer:+.2f} "
              f"passed {passed:3}{' CRASHED' if crashed else ''}")
    if PNG and f % (EVERY * 50) == 0 and "start" in frame:
        import pygame
        from revs.oracle import video
        pygame.image.save(video.render(mc, frame["start"], frame["log"], None),
                          f"{PNG}_{f // 50:04}.png")

print(f"\n{TRACK} {LEVEL} wings {FRONT}/{REAR} (front/rear, as set: "
      f"{mc.mem[S.frontWingSetting]}/{mc.mem[S.rearWingSetting]}): furthest {furthest} of "
      f"{sections} sections; ended at {passed} in {SECONDS}s, "
      f"laps {', '.join('%.1fs%s' % (t, '*' if r else '') for t, r in laps) or 'none'} "
      f"(* had an off), {resets} offs, "
      f"{crashes} fence crashes, lap {'%.1fs' % lap_time if lap_time else 'not completed'}")
