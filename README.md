# Acornsoft REVS (1985 BBC Model B Edition) — Native macOS Python & Rust Ports

A standalone, zero-knowledge native macOS implementation of **Geoff Crammond's pioneering 1985 Acornsoft Formula 3 simulation *REVS*** for the BBC Micro Model B, built from **Mark Moxon's fully documented 6502 disassembly and source code breakdown** ([revs.bbcelite.com](https://revs.bbcelite.com/)).

> **Status (November 2026): the Python version is an exact, routine-by-routine conversion of the
> 6502 code, complete as of release 1.00.** The first attempt (a Python re-imagining with a drawn
> dashboard, deleted in November 2026 and still in the git history) and the `RUST/` port made from
> it are not accurate. The feature list further down describes that first attempt, not the rebuild.

- **[`PYTHON/`](PYTHON/) — the exact conversion.** Each 6502 routine becomes a Python
  function of the same name, working on the same memory map and screen memory, so the dashboard,
  track, cars and text are the original bytes. Every converted routine is proved against the
  original code by [`PYTHON/tools/verify.py`](PYTHON/tools/verify.py); progress is listed in
  [`PYTHON/CONVERSION_STATUS.md`](PYTHON/CONVERSION_STATUS.md). All 231 routines are converted, and
  the game runs them natively, with no 6502 code.
- **[`RUST/`](RUST/) — a port of the first attempt** (vector cockpit, approximate physics).

**Since 1.00** the code has been free to change as long as the game plays the same, proved frame
for frame against the frozen release 1.10 (`PYTHON/tools/equiv_check.py`): 1.10 added the Revs+
tracks, computer assisted steering and a Mac-friendly window; 1.20 removed the self-modifying
code and gave the picture its own buffer; 1.30 added a track map and a self-driving tutorial;
**2.00 adds the F12 Hi-Res view** with its own cockpit and engine sound
(`PYTHON/revs/hires.py`, drawn from `PYTHON/revs/scene.py`). Controls: [`docs/CONTROLS.md`](docs/CONTROLS.md).

**Continuing the conversion:** read [`AGENTS.md`](AGENTS.md) first. It sets out the method, the batch
loop, the mistakes already made and the order of the remaining work.

### What the rebuild needs
The game runs on the original game's data, which is not in this repository: the game binaries
are copyright Acornsoft, and the fonts come from Acorn's MOS ROM and the SAA5050 teletext chip.
`PYTHON/Play Revs.command` offers to fetch it on the first start (or run
`python3 PYTHON/install_data.py`): about 85 KB is downloaded and ten files (39 KB) are kept in
`PYTHON/Data/` (git-ignored). They come from:

* `Revs2.bin` and `Silverstone.bin`: Mark Moxon's Revs repository
  (<https://github.com/markmoxon/revs-source-code-bbc-micro>), `4-reference-binaries/acornsoft/`.
* `BrandsHatch.bin`, `DoningtonPark.bin`, `Nurburgring.bin`, `OultonPark.bin`, `Snetterton.bin`
  and `PLUSCRN.bin` (the Revs+ loading screen): the same repository, `4-reference-binaries/revsplus/`
  and `1-source-files/images/`.
* `mos_font.bin` and `teletext_font.bin`: built from `os.rom` and `teletext_data.js` in jsbeeb
  (<https://github.com/mattgodbolt/jsbeeb>).

Each source is pinned to one commit, and every file is checked against its SHA-256
(`PYTHON/revs/gamedata.py`) before anything is written, so the game always runs on the exact bytes
the conversion was proved against.

Continuing the conversion needs more: `tools/verify.py` and the other tools read the original
source from `REFERENCE/revs-source-code-bbc-micro/`, a clone of Mark Moxon's repository.
`REFERENCE/` is git-ignored: the original game is copyright Acornsoft and the commentary is
copyright Mark Moxon, so neither is redistributed here. The game also uses `REFERENCE/` if
`PYTHON/Data/` is not there.

---

## Key Features

- **Authentic 1985 BBC Model B 5-Zone Split-Screen Display (`The Custom Screen Mode`)**:
  - **Zone 1 — Top Lap Timer & Status Bar**: Current Lap Time, Best Lap Time, Race Position (`P01/20`), Session Mode, and Current Silverstone Corner Name.
  - **Zone 2 & 3 — 3D Perspective Track & Horizon**: BBC Cyan sky, dynamic pitch/elevation horizon, BBC Green grass, black tarmac, alternating Red & White apex kerbs (`vergeBuffer`), Pit Wall, Start/Finish & Dunlop overhead gantries, all 16 Silverstone trackside road signs (`trackSignData`), and depth-sorted 3D opponent Formula 3 cars.
  - **Zone 4 — Cockpit, Live Wing Mirrors & Rev Counter**: Left and right rectangular **Wing Mirrors** (`DrawCarInMirror`) rendering live rear-view reflections of the track and approaching cars behind you, plus the central **0–9,000 RPM Tachometer (`DrawRevCounter`)**, **Gear Indicator (`R`, `N`, `1`–`5`)**, and **Speedometer (MPH)**.
  - **Zone 5 — Formula 3 Cowling & Rotating Steering Wheel**: Blue/Red/Black cockpit cowling with the rotating steering wheel and its top-dead-centre spoke & red rim-tape marker.
- **Complete 1985 Silverstone Grand Prix Circuit (with Woodcote Chicane)**:
  - All **24 Track Sections** (`revs-silverstone.asm`: Pit Straight, Copse, Maggotts, Becketts, Chapel, Hangar Straight, Stowe, Vale, Club, Abbey, Farm Straight, and the Woodcote Chicane), complete with authentic elevation changes (`yTrackSectionIHi/Lo`) and all 16 road signs.
- **Exact 6502 8-Bit & 16-Bit Wrap-Around Arithmetic (`PYTHON/revs/cpu6502_math.py`)**:
  - Explicitly models the MOS 6502's unsigned 8-bit (`0..255`), signed two's-complement 8-bit (`-128..+127`), and split 16-bit (`Hi:Lo`) arithmetic with Carry (`C`) and Overflow (`V`) flags (for example, `adc8(250, 10, 0) -> (4, Carry=1, Overflow=0)`), preventing Python arbitrary-precision integer drift from breaking 6502 wrap-around logic.
  - Includes an interactive **Mark Moxon Disassembly & 6502 Math Lab (`F10` / Controller `Menu`/`Options`)** to inspect live 6502 driving registers (`revsOnDial`, `playerSpeedHi/Lo`, `steeringHi`, `playerHeading`, `spinYawAngle`, `wingsScaled`) and step through all 24 Silverstone sections.
- **Geoff Crammond's Formula 3 Driving Physics (`ApplyDrivingModel`)**:
  - Ralt RT3 / 2.0-litre Toyota Novamotor Formula 3 engine with starter motor (`T` key), idle throb (`ThrobRevsNoTorque`), 5 forward gears + Neutral + Reverse (`gearRatio`), rev limiter at 8,500 RPM, tunable **Front & Rear Wing angles (`0`–`40`, `ScaleWingSettings`)**, lateral tyre slip & audible skid squeal (`ApplyTyresAndSkids`), oversteer spin yaw (`ApplySpinYaw`), and grass/kerb suspension rumble (`ApplyGrassOrTrack`).
- **Full 20-Car Grid with the Original Pun-Named AI Drivers (`driverNames1`–`driverNames5`)**:
  - Race against all 19 classic AI drivers from the 1985 BBC Micro code: *Davey Rocket*, *Max Throttle*, *Gloria Slap*, *Johnny Turbo*, *Willy Swerve*, *Sid Spoiler*, *Desmond Dash*, *Percy Veer*, *Hugh Jengine*, *Billy Bumper*, *Wilma Cargo*, *Dan Dipstick*, *Colin Corner*, *Terry Tyre*, *Sammy Skid*, *Burt Brake*, *Slim Chance*, *Peter Out*, and *Miles Behind*.
- **Xbox Bluetooth & Sony PS5 DualSense Controller Support + BBC Model B Keyboard**:
  - Full analog stick steering, analog trigger throttle & brake (`RT/R2` & `LT/L2`), bumper gear shifts (`RB/R1` & `LB/L1`), `Y`/`Triangle` engine starter, and haptic rumble on kerbs, grass, skids, and shunts. See [`CONTROLS.md`](CONTROLS.md) for the complete control reference.

---

## Launching on macOS

### Python (exact conversion)
Double-click **`PYTHON/Play Revs.command`**. The first time, it offers to set up a private `.venv`
with `pygame-ce` (from PyPI; needs Python 3), and then to fetch the original game data (see
"What the rebuild needs"). From a terminal:
```bash
cd "PYTHON"
../.venv/bin/python main.py
```
To prove the converted routines against the original 6502 code:
```bash
../.venv/bin/python tools/verify.py
```

### Rust Implementation (High-Performance Standalone)
1. **From Finder:** Open the [`RUST/`](RUST/) folder and double-click **`Acornsoft REVS.app`** or **`Launch Acornsoft REVS.command`**.
2. **From Terminal:**
   ```bash
   cd "RUST"
   cargo run --release
   ```

---

## Driving a Lap of 1985 Silverstone

1. **Starting the Car**:
   - When placed in the pits (Practice / Qualifying) or on the Starting Grid (Race), press **`T`** on the keyboard (or **`Y` on Xbox / `Triangle` on PS5**) to crank the starter motor and fire up the Formula 3 engine.
   - Press **`Q`** (or **`RB` on Xbox / `R1` on PS5**) to shift from Neutral (`N`) into **1st Gear (`1`)**, then apply throttle (**`S`** or **`RT` / `R2`**).
2. **Corner-by-Corner Guide**:
   - **Pit Straight -> Copse (Sections 0–3)**: Accelerate through 1st, 2nd, 3rd, and 4th gear. Brake hard at the `200`/`100` boards on the left, shift down to **3rd gear** (~90–95 mph), clip the right-hand red/white apex kerb at **Copse**, and use the left exit kerb.
   - **Maggotts -> Becketts -> Chapel (Sections 4–8)**: Flat out in 4th/5th down Maggotts Straight through the Dunlop Bridge and gentle left Maggotts sweep. Brake firmly before **Becketts** (`>>` sign), shift down to **2nd or 3rd gear** (~80 mph), hug the right apex, and get on the power early through **Chapel** onto Hangar Straight!
   - **Hangar Straight -> Stowe (Sections 9–13)**: Shift up into **5th gear** (~144–148 mph depending on wing settings). Watch for the `200` and `100` braking boards on the left, brake straight and shift down to **2nd or 3rd gear** (~78 mph) for **Stowe** right-hander.
   - **Vale -> Club (Sections 14–17)**: Accelerate downhill through **Vale** in 4th gear, brake slightly and drop to **3rd gear** (~88 mph) for the fast sweeping right-hander at **Club**.
   - **Abbey -> Farm Straight (Sections 18–20)**: Pull 4th and 5th gear up the hill. **Abbey Curve** is a fast left-hand kink that can be taken flat-out (or with a tiny lift) with balanced wing settings (`20/20`).
   - **Woodcote Chicane (Sections 21–23)**: Heavy braking from 5th gear down to **2nd gear** (~60–65 mph) at the Chicane Warning Sign (`Sign 0`). Flick Left-Right over the red/white kerbs, then accelerate hard through Woodcote exit back onto the Start/Finish straight!

---

## Aerodynamic Wing Setup (`F5` or Main Menu Item 4)

Just like the original BBC Model B game (`GetWingSettings` / `ScaleWingSettings`), you can set both **Front Wing** and **Rear Wing** between **`0`** and **`40`**:
- **Low Wings (`12 / 14`)**: Maximum top speed down Hangar Straight and Farm Straight (~149 mph), but longer braking distances and less cornering grip in Copse, Becketts, and Club.
- **Balanced Default (`20 / 20`)**: Geoff Crammond's standard Silverstone setup (~145 mph top speed with neutral handling balance).
- **High Downforce (`34 / 36`)**: Maximum cornering grip and stability over kerbs, at the cost of ~5 mph on the straights.
- **Wing Balance (`Front vs Rear`)**: Setting Front Wing higher than Rear Wing makes the nose turn in sharper (oversteer tendency); setting Rear Wing higher than Front Wing plants the rear tyres (understeer tendency).

---

## Project Layout

- [`README.md`](README.md) — This overview and Silverstone driving guide (shared across implementations).
- [`docs/`](docs/) — background and guides:
  - [`docs/CONTROLS.md`](docs/CONTROLS.md) — Complete Keyboard, Xbox Bluetooth, and PS5 DualSense controller guide.
  - [`docs/CRAMMOND_6502_TO_PYTHON_CONVERSION_GUIDE.md`](docs/CRAMMOND_6502_TO_PYTHON_CONVERSION_GUIDE.md) — lessons from the earlier Aviator port (background only).
  - [`docs/DUAL_MODE_ENGINE_AUDIO_PLAN.md`](docs/DUAL_MODE_ENGINE_AUDIO_PLAN.md) — the first Hi-Res engine sound plan (replaced; see `PYTHON/hires/README.md`).
  - [`docs/PYTHON_TO_RUST_CONVERSION_GUIDE.md`](docs/PYTHON_TO_RUST_CONVERSION_GUIDE.md) — guide for a later Rust port.
- [`SAVES/`](SAVES/) — Shared saved driver profile, wing setup, and Silverstone lap records (`silverstone_records.json`).
- [`PYTHON/`](PYTHON/) — the exact conversion:
  - [`PYTHON/Play Revs.command`](PYTHON/Play%20Revs.command) — Double-click to play (sets up `.venv` and fetches the game data the first time).
  - [`PYTHON/main.py`](PYTHON/main.py) — Entry point (window, keyboard, sound).
  - [`PYTHON/revs/key_strip.py`](PYTHON/revs/key_strip.py) — the clickable function key strip under the screen.
  - [`PYTHON/install_data.py`](PYTHON/install_data.py), [`PYTHON/revs/gamedata.py`](PYTHON/revs/gamedata.py) — fetch and check the original game data (sources, commits, SHA-256).
  - [`PYTHON/revs/game/`](PYTHON/revs/game/) — the converted routines, one Python function per 6502 routine, grouped by category.
  - [`PYTHON/revs/harness.py`](PYTHON/revs/harness.py) — swaps converted routines in, and verifies them against the 6502.
  - [`PYTHON/revs/symbols.py`](PYTHON/revs/symbols.py) — label addresses, generated by `tools/make_symbols.py`.
  - [`PYTHON/revs/bbc_sound.py`](PYTHON/revs/bbc_sound.py) — the BBC SOUND/ENVELOPE system and SN76489 chip.
  - [`PYTHON/revs/oracle/`](PYTHON/revs/oracle/) — reference equipment only: a 6502 core, the minimal BBC Micro around it, and the screen renderer (mode 7, and the Revs custom split mode 4/5 screen).
  - [`PYTHON/tools/verify.py`](PYTHON/tools/verify.py) — plays a scripted session and proves each converted routine; writes `CONVERSION_STATUS.md`.
- [`RUST/`](RUST/) — Standalone Native macOS Rust implementation (`eframe 0.36`, `egui`, `AVFoundation`, `GameController`, `CoreHaptics`):
  - [`RUST/Launch Acornsoft REVS.command`](RUST/Launch%20Acornsoft%20REVS.command) — Double-clickable launcher script.
  - [`RUST/Acornsoft REVS.app`](RUST/Acornsoft%20REVS.app) — Standalone macOS application bundle.
  - [`RUST/src/main.rs`](RUST/src/main.rs) — Entry point with sRGB colour space setup and base directory resolution.
  - [`RUST/src/game.rs`](RUST/src/game.rs) — Game loop, session management, and records persistence (`SAVES/silverstone_records.json`).
  - [`RUST/src/renderer.rs`](RUST/src/renderer.rs) — Dual-mode renderer (BBC Mode 5 CRT scanline emulation & Hi-Res mode), 3D track perspective projection, wing mirrors, tachometer, and minimap.
  - [`RUST/src/physics.rs`](RUST/src/physics.rs) — Formula 3 vehicle dynamics, 5-speed transmission, clutch, wing scaling, tyre slip, and 19 AI competitors.
  - [`RUST/src/silverstone.rs`](RUST/src/silverstone.rs) — 24 Silverstone track sections, 960 segments, Catmull-Rom spline resampling, and 16 trackside road signs.
  - [`RUST/src/cpu6502_math.rs`](RUST/src/cpu6502_math.rs) — 6502 8/16-bit math engine (`adc8`, `sbc8`, `multiply_8x8_signed`, etc.).
  - [`RUST/src/controller.rs`](RUST/src/controller.rs) — Bluetooth controller abstraction with deadzone shaping and keyboard inputs.
  - [`RUST/src/sound.rs`](RUST/src/sound.rs) — Procedural SN76489 engine RPM harmonic tone generator and SFX engine.
  - [`RUST/src/macos_bridge.m`](RUST/src/macos_bridge.m) — Objective-C bridge for AVFAudio, Apple GameController framework, and CoreHaptics rumble.
