# Hi-Res assets (made ahead of the Hi-Res mode)

These were built early, at Mark's request, so the look and the sound could be approved before the
Hi-Res (F12) mode is started. **Nothing here is used by the game yet**, and nothing here changes the
BBC-authentic mode.

**Status: Mark approved both the dashboard look and the engine sound on 10 November 2026**, from
the preview app. Use them as they are when the Hi-Res stage starts.

## What is here

| File | What it is |
|---|---|
| `make_dashboard.py` | Draws the dashboard artwork. Takes about a minute and a half. |
| `assets/dash_base.png` | 1920 x 1248. Everything under the rev needle: tyres, suspension, mirrors, body, instrument panel, dial faces, switches, gear lever. Transparent where the track shows. |
| `assets/dash_glass.png` | Same size. What sits over the needle: hub caps and the shine on the glass. |
| `assets/dash_lamp.png` | Same size, transparent but for the red lamp above the rev counter, lit. Laid over `dash_base.png` (where the lamp is dark) while computer assisted steering is on. |
| `assets/wheel.png` | The steering wheel alone, square, centred on its hub, pointing straight ahead. |
| `assets/layout.json` | Where the moving parts go, in the original's coordinates. |
| `engine_sound.py` | The engine note synthesiser (`EngineSound`), and a demo WAV writer. |
| `assets/engine_demo.wav` | 14 seconds: start, two blips, up through the gears, lift off, stop. |
| `preview.py` | A window to look at the dashboard and listen to the engine. Not the game. |

```bash
../.venv/bin/python hires/preview.py          # look and listen (keys are listed in the file)
afplay hires/assets/engine_demo.wav           # just listen
../.venv/bin/python hires/make_dashboard.py   # redraw the artwork
../.venv/bin/python hires/engine_sound.py     # rewrite the demo WAV
```

## The dashboard

It is a set of **static bitmaps**, as Mark asked: the game will never redraw them, only draw the
moving parts over them. The artwork is drawn by code (`make_dashboard.py`) rather than painted, so
it can be adjusted and regenerated; no image from anywhere else is used.

It is laid out **exactly over the original BBC dashboard**, in the original's coordinate system
(320 x 208 "view units": BBC mode 4 pixels, with y = 0 at the top of the BBC picture, which is 16
lines below the top of a standard 256-line frame). One view unit is 6 image pixels. So:

* the rev counter is where the original's is (centre 160, 175, radius 33), and its needle moves
  exactly as the original's: a full turn is 12,000 of the game's rpm (`revCount / 16.89`
  thousand), 152 needle steps to the turn,
  `clock angle = ((max(revCount, 30) * 0.75 - 76) mod 152) * 360 / 152` degrees
  (with the engine off the Hi-Res needle drops below 30: zero when stopped, a flicker while
  cranking). Since 14 November 2026 (Mark's request) the face is marked for a real 1980s Formula 3
  engine, a restricted 2-litre four making about 170 bhp at 6,000 rpm and revving to about
  6,500: the game's revs are shown at `DIAL_SCALE` (0.8) of their value, 0 to 7 thousand with the
  red from 6,000. Set with Mark from where the needle sits flat out on a straight (revCount about
  137), which reads 6,500, the middle of the red; the self-driver changes up at about 5,250
  (revCount 111), just past twelve o'clock, and idle reads about 1,900. The engine sound still follows the game's own rpm.
* the steering wheel is a separate image so it can be rotated about its hub (160, 232), which is
  below the bottom of the picture, as in the original where only the top of the rim shows;
* the gear lever knob is where the original's gear indicator is (280, 194), with a blank white top
  for the gear letter or number;
* the mirror housings are where the original's are, and `layout.json` gives the rectangle of each
  mirror's glass, for the live rear view;
* the two small dials (oil, water) are decoration with fixed needles, as in the original.

Drawing order in the Hi-Res mode: track view, `dash_base.png`, `dash_lamp.png` (CAS on), rev needle, `dash_glass.png`, gear
character, mirror contents, then the rotated `wheel.png`.

Not yet drawn, because they depend on decisions for the Hi-Res mode itself: the front tyres turning
with the steering and their tread animation, and what the mirrors show.

## The engine sound

**The starter motor** (`StarterSynth`, 14 November 2026): in the Hi-Res mode it replaces the BBC's
starter (which plays on the engine channels, muted there) while the engine is off and T (or the
controller's Triangle) is held on the track. The solenoid's clack, the motor spinning up with the
pinion's whine on the ring gear (13 to 1, the crank at about 250 rpm) and the commutator's buzz,
the crank slowing and growling at each of two compressions a turn, a puff after each, and a lighter
clack on release. Measured: the level rises and falls every 140 ms or so, and it sits between the
idling engine and full throttle. `EngineSynth.render(..., starter=True)` mixes it in; the Rust
version has the same synth (`StarterSynth` in `RUST/src/hires.rs`). The demo WAV now begins with a
start that does not catch and one that does.

`EngineSound.update(rpm, throttle)` is called every frame (throttle 0.0 to 1.0). The game's rev
counter converts as `rpm = revCount * 1000 / 16.89`.

It models a 2-litre four-cylinder racing engine with an open exhaust: four slightly unequal firing
pulses per engine cycle, each ringing the exhaust's resonances, with separate tables on load and on
the overrun, induction noise that breathes with the firing, a little random variation in every
firing, and soft saturation. It is pure Python, uses about 2% of one core, and plays through the
pygame mixer in 70 ms chunks.

Checked by measurement (the energy is at the firing frequency and its harmonics, it is much quieter
off the throttle, it does not clip) and approved by Mark by ear.

This replaces the approach in `docs/DUAL_MODE_ENGINE_AUDIO_PLAN.md` (pre-rendered loops for a set of rev
bands), which steps in pitch. The plan's goals still stand: BBC sound with F12 off, this with F12 on.
