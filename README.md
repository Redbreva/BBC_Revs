# Acornsoft Revs (for macOS and the web) — v3.10

There are two versions, made from the same source:

- **macOS:** a native app. [Download it](https://github.com/Redbreva/BBC_Revs/releases/latest) (Apple silicon), or build it yourself.
- **Web:** the same game in a browser, on a Mac, Windows or Linux computer. You build it yourself: see [Web/README.md](Web/README.md).

This is **Geoff Crammond's *Revs***, the 1985 Acornsoft Formula 3 simulation for the BBC Micro, with the five extra circuits of **Revs+**. The Mac app is built in Swift with Apple's own **AppKit**, **AVFoundation** and **GameController**: no third-party code, an app of about 17 MB. The original game's files can't be included (they are Acornsoft's copyright), so the first time it starts, either version asks before fetching them (see [The game data](#the-game-data)).

This is not a re-imagining. Every one of the original's 231 6502 routines was transliterated, routine by routine, from Mark Moxon's fully documented disassembly ([revs.bbcelite.com](https://revs.bbcelite.com/)) and proved against the original code, working on the same 64K memory map. The dashboard, the track, the cars and the text are the original's own bytes. On top of that, and switchable at any time with `F12`, is a **Hi-Res view**: a title screen, menus and pits rendered in Blender, a 1980s Formula 3 cockpit, a graded sky, the road, cars and signs redrawn at the window's resolution, trees and grandstands beside the track, and realistic engine sounds, all drawn from the game's own state.

## Gallery

### Hi-Res

| Title | Select Track | Practice or Competition |
|---|---|---|
| ![Hi-Res title](docs/12_hires_title.png) | ![Hi-Res track menu](docs/13_hires_track_menu.png) | ![Hi-Res main menu](docs/14_hires_main_menu.png) |

| The Pits | Entering a Driver | The Grid |
|---|---|---|
| ![Hi-Res pits](docs/15_hires_pits.png) | ![Hi-Res driver's name](docs/16_hires_driver.png) | ![Hi-Res grid](docs/17_hires_grid.png) |

### BBC, and on the track

| Revs+ Loading Screen | Choose a Circuit | Practice or Competition |
|---|---|---|
| ![Loading screen](docs/00_loading_screen.png) | ![Track menu](docs/01_track_menu.png) | ![Main menu](docs/02_bbc_main_menu.png) |

| The Pits | Silverstone (BBC) | Silverstone (Hi-Res, with map) |
|---|---|---|
| ![The pits](docs/03_bbc_pits.png) | ![Silverstone BBC](docs/04_bbc_silverstone.png) | ![Silverstone Hi-Res](docs/05_hires_silverstone_map.png) |

| Brands Hatch (Hi-Res) | Brands Hatch (BBC) | Nürburgring (Hi-Res) |
|---|---|---|
| ![Brands Hatch Hi-Res](docs/06_hires_brands_hatch_map.png) | ![Brands Hatch BBC](docs/07_bbc_brands_hatch_map.png) | ![Nurburgring Hi-Res](docs/08_hires_nurburgring_map.png) |

| On Pole (BBC) | Racing (Hi-Res) | Racing, All 20 Drivers on the Map |
|---|---|---|
| ![Race grid](docs/09_bbc_race_grid.png) | ![Race Hi-Res](docs/10_hires_race.png) | ![Race with map](docs/11_hires_race_map.png) |

## Downloads

| Release | What | Files |
|---|---|---|
| **v3.10** | Controller rumble (this code) | `Revs-v3.10-macOS-arm64.dmg` / `.zip` |
| **v3.9** | Choose which demo to watch from the title screen; keys that can't be used are grey | `Revs-v3.9-macOS-arm64.dmg` / `.zip` |
| **v3.8** | Modern Hi-Res HUD, starting lights gantry, Qualifying countdown & fast F9, smooth controller steering, automatic CAS defaults, per-track wings & chase-cam Race Replay PoC | `Revs-v3.8-macOS-arm64.dmg` / `.zip` |
| **v3.7** | Practice racing line, Hi-Res track demos with commentary, live speedometer, wrapped gear digits & gentler controller steering | `Revs-v3.7-macOS-arm64.dmg` / `.zip` |
| **v3.6** | Solid cars and a proper crash in Hi-Res | `Revs-v3.6-macOS-arm64.dmg` / `.zip` |
| **v3.5** | Clearer key-strip lettering | `Revs-v3.5-macOS-arm64.dmg` / `.zip` |
| **v3.4** | Hi-Res title, menus, pits, cockpit, scenery and engine sounds | `Revs-v3.4-macOS-arm64.dmg` / `.zip` |
| **v3.3** | Standard window and a remembered display | `Revs-v3.3-macOS-arm64.dmg` / `.zip` |
| **v3.2** | Controller pause and a new icon | `Revs-v3.2-macOS-arm64.dmg` / `.zip` |
| **v3.01** | Restyled key strip | `Revs-v3.01-macOS-arm64.dmg` / `.zip` |
| **v3.00** | First native Swift app | `Revs-v3.00-macOS-arm64.dmg` / `.zip` |
| **v2.10** | The Python version (needs Python 3) | `Revs-2.10.zip` |
| **v2.10-rust** | The Rust app | on its own release page |

All are on the [Releases](../../releases) page. The app is ad hoc signed, not notarised: the first time, right-click **Revs.app** and choose **Open** (or allow it in **System Settings › Privacy & Security**).

### The game data

The original game's files are not in this repository or the app: the game is copyright Acornsoft, and the fonts come from Acorn's MOS ROM and the SAA5050 teletext chip. The first time the app starts it asks before fetching them (about 85 KB) from Mark Moxon's Revs repository and jsbeeb on GitHub. Each source is pinned to one commit and every file is checked against its SHA-256 before anything is written, so the game always runs on exactly the bytes it was proved against. The ten files (39 KB) are kept in `~/Library/Application Support/Acornsoft Revs/Data/` (**Game › Show Game Data in Finder**), shared with the v2.10 Rust app.

## What's New in v3.10

- **Controller rumble** while you drive with JOYSTICK: steady while the tyres slip or run on grass, a knock when you touch another car, hit a bump or spin, and the hardest when you hit the fence.

It follows what the game already works out, so the driving is unchanged.

## What Was New in v3.9

- **Choose a demo from the title screen**: `F7` (**DEMO WATCH**) now works there in Hi-Res. It opens the track list under the heading WATCH A DEMO: choose a circuit with `1` to `6`, the arrows, the mouse or a controller, then `Space`, a click or the controller's button plays its demo. `Esc` goes back to the ordinary track list, and `F1` races instead.
- **`F7` works on the track list too**, and plays the demo of the circuit that is lit. On both screens the key was lit before, but did nothing.
- **Keys that can't be used are grey**: `F2` (PAUSE), `F4` (PIT STOP) and `F9` (RETIRE) while a demo drives or during PLEASE WAIT, and `F4` and `F9` while the game is paused. They were lit, but did nothing.
- **A web version**: the same game can now be built to play in a browser (see [Web/README.md](Web/README.md)).

The driving is unchanged.

## What Was New in v3.8

- **Modern Hi-Res top HUD**: replaces the blocky BBC bitmap header text with crisp translucent glass pills and tabular-monospaced numerals across Practice (`LAP`, `PRACTICE`, `BEST`), Qualifying (`LAP`, live `QUALY M:SS` countdown, `BEST`), and Race (`POS`, `LAP`, ahead/behind drivers), plus matching alert banners (`PLEASE WAIT`, `TIME UP`, `FINAL LAP`). Classic mode keeps the original bitmap text.
- **Qualifying countdown timer & instant `F9` finish**: shows exact remaining Qualifying time (amber `< 1:00`, red `< 0:15`, `TIME UP` when expired) with a subtle `F9 TO RACE` badge once a lap is set. Pressing **F9** (labelled **END QUAL / TO RACE** in Qualifying) fast-forwards the AI grid calculation so you go straight to the race menus with your best lap preserved.
- **Hi-Res starting-lights gantry**: renders a 5-lamp gantry above the horizon on the race starting grid driven directly by the BBC's `raceStarted`/`raceStarting` sequence (`START ENGINE: T / Y` → progressive red `HOLD` → amber `GET SET` → green `GO!` → lights out), using matching modern caption pills.
- **Chase-camera Race Replay (PoC)**: records compact unique-physics keyframes of all 20 cars during Race mode and plays them back from a smooth elevated chase camera (`Close`/`High`/`Far Chase`, Catmull-Rom + continuous cross-segment AI interpolation, `0.5×–4×`, scrubbable timeline, optional racing line). Offered via a button after finishing a race and **Game › Watch Last Race Replay (Chase Cam)**.
- **Refined steering curve & smooth wheel animation**: replaces the piecewise smoothstep table (which caused sensitivity spikes turning into corners) with a single continuous curve (`2.60*u^2.2 + 13.15*u^4.2`, 5% deadzone, full `15.75°` lock at 100%) and smooths visual steering wheel rotation using all 7 fractional sub-bits of `steeringLo`.
- **Automatic CAS defaults by input**: **CAS** defaults **ON** for keyboard (`KEYS`) where digital keys lack analogue feathering, and **OFF** for analogue controllers (`JOYSTICK`) for direct turn-in. Manual toggles (**⇧6** on / **⇧3** off) remain respected until you switch control mode (**F8**) or start a new session.
- **Repurposed strip keys & per-track wing persistence**: **F5** (`LINE`, also **C** or **R**) cycles the Practice-only Optimal Racing Line; **F7** (`DEMO`) watches or stops the verified Track Demo; the old Self-Drive mode is retired from the live UI. Wing settings are now remembered per track in both Hi-Res and Classic pits.
- **Crash fix**: fixed an `EXC_BREAKPOINT` crash in `SceneryArt.shadow` when a tree's shadow projected entirely off-screen during a steep camera angle/crash.

## What Was New in v3.7

- **Practice-only Optimal Racing Line (Hi-Res)**: press **R** or choose **Game › Racing Line (Practice)** to cycle `Off`, `Conservative`, and `Optimised` across all six circuits. The sleek translucent ribbon shows **green** for throttle on, **amber** for lift / turn-in, and **red** for braking zones with a crossbar marking the braking point. Strictly hidden in Qualifying, Race, and Classic mode.
- **Hi-Res Track Demo Mode with live commentary**: choose **Game › Watch Track Demo (Hi-Res)** (or launch with `--demo <track>`) to watch verified deterministic hot laps for all six circuits alongside a floating **Demo Commentary** panel showing real tachometer RPM, speed, gear, lap clock, throttle/brake bars, corner names, braking points, and setup notes: Silverstone (`1:24.6`), Brands Hatch (`1:28.2`), Donington Park (`1:10.5`), Oulton Park (`1:18.6`), Snetterton (`1:02.9`), and Nürburgring (`1:37.7`).
- **Live 0–180 MPH speedometer in Hi-Res**: replaces the decorative left-hand oil dial inside the existing chrome bezel, matching the tachometer typography, red arc, and orange needle.
- **Wrapped gear knob digits**: the `R`, `N`, and `1`–`5` markings are spherically wrapped onto the ivory shift knob, enlarged by ~30% for easy reading, with engraved bevels and aligned clear-coat highlight.
- **Gentler initial controller steering**: adds a 5% centre deadzone and progressive exponent (`1.35`) before feeding the BBC joystick ADC so slight thumbstick adjustments trim the line smoothly while preserving full steering lock at maximum throw.

The 1985 6502 physics engine, `racing_lines.json`, `TraceTests`, and Classic mode remain untouched.

## What Was New in v3.6

- **The other cars are solid in Hi-Res**: you can no longer drive through them, nor they through you. A light touch pushes the cars apart, and running into a slower car holds you behind it. A hard knock spins you and, in a race, can put the other car out. A driver coming up fast steers round you if there is time.
- **A proper crash in Hi-Res**: run into the fence and the car drags it along, with a snapped post, dust and a shaken view, in place of the sky turning brown.
- **After your qualifying time is up**, the map no longer shows the other cars racing round at great speed while the game works out their laps, you no longer hear them, and Hi-Res shows PLEASE WAIT. The same goes for the wait at the end of a race.
- **Fixed**: a car close beside you, half out of view, could be drawn far too big.

Classic keeps the BBC's 1985 rules, where cars can pass through each other, and its own crash screen.

## What Was New in v3.5

- **Clearer key-strip lettering**: the function keys under the picture now use the same lettering as the other games in the series, with each key's setting in yellow. It is drawn at the window's own size, so it stays sharp when the window is large.
- **Updated gallery**, showing the new strip.

The game is unchanged.

## What Was New in v3.4

- **Hi-Res title, track menu and pits**, and every menu in between: a full-face racing helmet, a model of each circuit, and a Formula 3 car whose wings tilt as you set them, all rendered in Blender. Classic keeps the BBC's own screens exactly.
- **The view from the driver's seat**: the Hi-Res cockpit is now the inside of that same car, with new dials, a leather wheel that turns in true perspective, an ivory gear knob and a labelled CAS lamp.
- **A new Hi-Res engine sound**: four cylinders firing into a ringing exhaust, made as you drive from the game's own revs and throttle, with more rasp and life than before. Classic keeps the BBC's engine note.
- **The other drivers' cars** are the 3D car too, in the game's four colours, on the track and in your mirrors, exactly where the game puts them.
- **Trees, grandstands and pit buildings beside the track**, on all six circuits, placed to match the models on the track menu. They are scenery only: nothing in the driving knows about them.
- **You can hear the other cars** in a Hi-Res race: up to three at a time, louder as they come closer, to the left or right, and changing pitch as they pass.
- **A new app icon** with the 3D car.
- **Set the wings without the keyboard**: drag the sliders, click − and +, or use a controller. Both start at 20; typed numbers still work.
- **Mouse and controller on every Hi-Res menu**, and the controller works the BBC's menus too.
- **The function keys match the other games in the series**: `F1` Play, `F2` Pause, `F3` Sound, `F8` Control, `F10` Full screen, `F11` Tracks, `F12` Hi-Res, and the strip under the picture shows all twelve. The BBC's own function keys still need `Shift`, as they always did.
- **Choose KEYS or JOYSTICK on any screen** with `F8`, from the title onwards; the choice is remembered. It could not be changed until a track had been chosen.
- **The controller still drives after changing track.**
- **Sound on and off** with `F3`.
- **`F12` works on every screen**, including the title and the track menu.
- **Track map fix**: the yellow start line is now drawn where the start line is, and always across the track.

The driving is unchanged.

## What Was New in v3.3

- **The window matches the other games in the series**: it opens at the same size, larger on a big screen, keeps its shape and stops shrinking at 640 × 520.
- **The game remembers your display**: it starts in the BBC picture the first time, then in whichever you last chose with `F12`.
- **The picture has the BBC's own proportions**: the full width of a 4:3 screen, with black bars above and below where the original left lines unused.
- **Updated gallery**, showing the new shape.

The game is unchanged.

## What Was New in v3.2

- **Losing the controller pauses the game** while you are driving, and a message says when it has reconnected; `P` carries on.
- **Low-battery warning** for the controller.
- **New app icon**, with a shaded Formula 3 car.

## What Was New in v3.01

- **Restyled key strip**, to match the other games in the series (Manic Miner, Sentinel): red bevelled keys with rounded corners on a dark bar, the key in cream and its labels in white. A button that is on (CAS, pause, the map, the self-driver, full screen, Hi-Res) is blue, and one that can't be used is dimmed.
- **Updated gallery**, showing the new strip.

The game is unchanged: only the strip's picture differs, so the proof tests' pinned hashes were updated for it.

## What Was New in v3.00

- **Native Swift App**: one small app with no Python or Rust runtime; it starts at once and keeps its proportions as the window is resized (`⌘F` for full screen).
- **Proven Against v2.10**: seven scripted sessions (practice on all six circuits, and a Silverstone competition through qualifying into the race, with the self-driver, the Hi-Res view, the map, the key strip and the sound all in use) give a byte-for-byte identical log from the Swift and Rust versions for all 32,400 frames: all of memory, the picture, the registers and flags, the cycle clock, every sound command, the audio samples, and the BBC, Hi-Res, map and key strip pictures.
- **A Game menu**: Change Track (`⌘T`) and Show Game Data in Finder.
- The game data download now asks in the app's own window, and is checked offline by the tests.

## Key Features

- **The Original, Exactly**: the BBC's custom split screen (mode 4 text lines over the mode 5 track view and dashboard), its timing, its sound chip and envelopes, and Geoff Crammond's driving model and computer drivers, all as the 1985 code has them.
- **Six Circuits**: Silverstone from the Acornsoft release, and Brands Hatch, Donington Park, the Nürburgring, Oulton Park and Snetterton from Revs+, chosen from the Revs+ loading screen and track menu.
- **Practice and Competition**: practice sessions, and a Formula 3 championship of qualifying and races (5, 10 or 20 laps) against 19 computer drivers at Novice, Amateur or Professional class.
- **Hi-Res Menus and Pits (`F12`)**: title, track menu, drivers, tables and pits in Hi-Res, for the keyboard, mouse or controller.
- **Hi-Res View (`F12`)**: the view from the driver's seat of a 1980s Formula 3 car modelled in Blender (analogue rev counter, gear knob, turning steering wheel, mirrors with the cars behind you), a graded sky, kerbs, 3D Formula 3 cars, signs and corner markers, and a realistic engine and starter motor in place of the BBC's engine note. The other cars are solid in Hi-Res: you cannot drive through them, nor they through you, as you can on the BBC. With `F12` off the game is the original.
- **Track Map (`M`)**: the circuit traced segment by segment, with you and, in qualifying and races, all the other drivers.
- **Optimal Racing Line (`F5`, `C`, or `R`)**: Practice-only Hi-Res tarmac ribbon (`Off`, `Conservative`, `Optimised`), colour-coded for throttle, lift, and braking zones.
- **Track Demo Mode (`F7`)**: verified deterministic hot laps on all six circuits with live telemetry and commentary panel.
- **Computer Assisted Steering (`⇧6` / `⇧3`)** and the Revs+ drift change — defaults **ON** for keyboard, **OFF** for controller.
- **Chase-Camera Race Replay (PoC)**: smooth elevated chase-cam replay of all 20 cars from your last race.
- **Function Keys**: `F1` to `F12`, laid out as in the other games of the series, and as clickable buttons under the picture.
- **Controllers**: PlayStation (DualSense, DualShock 4) and Xbox controllers, presented to the game as the BBC's analogue joystick.

## Controls

Every key and controller button is listed in [`CONTROLS.md`](CONTROLS.md).

- **Driving** (the BBC's keys, with Mac alternatives): `S` or `↑` throttle · `A` or `↓` brake · `L` `;` or `←` `→` steer (hold `Space` to steer faster) · `Q` gear up · `Tab` gear down · `T` start the engine
- **Function keys** (or click the strip): `F1` play / resume · `F2` or `P` pause · `F3` sound · `F4` pit stop · `F5`, `C` or `R` racing line (Practice) · `F6` or `M` map · `F7` track demo · `F8` KEYS or JOYSTICK · `F9` end qualifying / retire · `F10` or `⌘F` full screen · `F11` or `⌘T` track menu · `F12` BBC / Hi-Res
- **The BBC's own shifted keys** work too: `⇧` and a digit stands for SHIFT and that function key (`⇧6` / `⇧3` turn CAS on / off) · `⇧→` restarts the game
- **Menus**: `1` to `6` to choose · `Space` or `Return` to continue · type names and numbers, `Return` to finish, `⌫` to rub out
- **Hi-Res menus**: also `↑` `↓` and the mouse to choose · in the pits `↑` `↓` pick a wing, `←` `→`, the sliders or digits set it
- **Controllers**: left stick steers · `R2` / `RT` throttle, `L2` / `LT` brake · `R1` / `RB` or `Circle` / `B` gear up · `L1` / `LB` or `Square` / `X` gear down · `Cross` / `A` the fire button (continue in the menus) · D-pad or left stick to choose in the menus and set the wings · `Triangle` / `Y` starter · `Options` / `Menu` Space · rumble for grass, slipping tyres, bumps, other cars and the fence

## Getting Started

1. Open the app. The first time, let it fetch the game data.
2. Press any key on the loading screen, choose a circuit with `1` to `6`, and press `Space`. (`F12` changes to Hi-Res, where the mouse and a controller choose too.)
3. Press `1` for practice, `Space`, and set the wings (`20` and `20` are a good start; in Classic type each and press `Return`, in Hi-Res they start there: press `Space`).
4. On the track, press `T` until the engine catches, change up into first with `Q`, and hold `S` to accelerate. Change up near the top of the rev counter.
5. Not sure where a bend goes? Press `F5` (or `C`) in Practice to show the Optimal Racing Line, or `F7` to watch the verified Track Demo with commentary.

## Known Issues

- The Chase-Camera Race Replay is a proof of concept using the existing rear/front car sprites (not full 3D side angles yet) and is held in memory for your last completed race only.

## User Guide

The illustrated user guide, `Revs_UserGuide.pdf`, is packed beside the app in the release downloads.

It is built from `docs/guide/Revs_UserGuide.md` by `python3 docs/guide/build_guide.py` (it needs `wordcraft-cli`, and Swift to check the page layout). Edit the Markdown, not the PDF: the PDF is not kept in the repository, and `./package_release.sh` rebuilds it.

## Building & Testing

```zsh
./run_tests.sh
./bundle_app.sh
open ~/Developer/Builds/BBC_Revs/Revs.app
```

Everything is built outside the repository, in `~/Developer/Builds/BBC_Revs/` (set `REVS_BUILD_DIR` to change it), so nothing is built inside iCloud Drive.

The tests need the game data (they look in `REVS_DATA_DIR`, `./Data` and the app's data folder) and are skipped without it. `./run_tests.sh` (`swift test -c release`) replays the seven scripted sessions and checks their logs against the Rust version's (a debug build is far slower), and checks the Hi-Res menus, the scenery and the other cars' engines against the game, the solid cars and the crash, and the data installer against local copies of its sources; it all takes about four and a half minutes. `./package_release.sh 3.6` builds the release `.dmg` and `.zip` in `dist/` there. `RevsApp --trace <dir>` writes the full scripted logs, and `RevsApp --snapshot <dir>` renders the gallery above. `RevsApp --menus <dir>` plays the Hi-Res menus through a competition, picturing each screen beside the BBC's, and `RevsApp --playtest` checks the app's own loop, from the title to the track and back.

The Python version, with the tools that proved every routine against the original 6502 code, is kept at the [`v2.10`](../../tree/v2.10) tag; the Rust version at [`v2.10-rust`](../../tree/v2.10-rust).

*Revs* is copyright Acornsoft (1985), written by Geoff Crammond. The annotated source this version was converted from is by Mark Moxon.

## Project Structure

| Path | What |
|---|---|
| `Sources/RevsCore/` | The game, its Hi-Res view, the data installer and the scripted trace (file by file in [AGENTS.md](AGENTS.md)) |
| `Sources/RevsApp/` | The Mac app: window, keys, controllers, the icon and `--snapshot` |
| `Web/` | The web version: what joins the same source to a browser page (see its [README](Web/README.md)) |
| `Tests/RevsCoreTests/` | The trace tests (the proof), the menu and scenery tests, and the data-installer tests |
| `Blender/` | The models behind the Hi-Res screens, ready to open: the helmet, the car, its cockpit, the REVS lettering, the flag, the six circuits, and the trees, grandstand and pits beside the track |
| `tools/title_art/`, `tools/screen_art/`, `tools/cockpit_art/`, `tools/scenery_art/` | The scripts that build and render them |
| `CONTROLS.md` | Every key and controller button |
| `docs/` | The gallery pictures, and `guide/` (the user guide's source) |
| `bundle_app.sh`, `run_tests.sh`, `package_release.sh` | Build the app, run the tests, make the release downloads |
