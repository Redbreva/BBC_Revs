# Revs (BBC_Revs): instructions for whoever works on this next

Read this whole file before changing anything. It says what this project is, how it was proved,
and the rules Mark works by.

## 1. What this is

A native Mac app (Swift, AppKit, AVFoundation, GameController, no third-party code) of Geoff
Crammond's *Revs* (Acornsoft, 1985, BBC Micro), with the five Revs+ circuits, a Hi-Res view (F12),
a track map (M), a self-driving tutorial (D) and computer assisted steering (C). Released as
**v3.00** (4 December 2026); the README lists what each release since has added.

It is **not a re-imagining**. The history, newest first:

| Tag | What |
|---|---|
| `v3.10` | Controller rumble (`RoadFeel.swift`, `Rumble.swift`); it only reads the game's memory, so the game and the trace are unchanged |
| `v3.9` | F7 on the title screen and track list (`Game.choosingDemo`, WATCH A DEMO), strip keys grey when they can't be used, and the web version (`Web/`); `RevsCore` unchanged |
| `v3.8` | Hi-Res HUD, starting lights, Qualifying countdown and F9, smoother steering, CAS defaults by input, wings per track, and the Race Replay |
| `v3.7` | Hi-Res only: Practice-only racing line (`RacingLine.swift`, Conservative & Optimised with throttle/lift/brake zones), verified track demos with live commentary (`DemoPlayer.swift`, `DemoCommentaryPanel.swift`), live 0–180 MPH speedometer (`speedo_face.png`), spherically wrapped gear knob digits, and gentler controller steering (`Pad.shapeSteer`). 6502 physics and Classic untouched |
| `v3.6` | Hi-Res only: solid cars (`SolidCars.swift`) and a proper crash (`Crash.swift`); nothing shown or heard racing round during PLEASE WAIT. Classic keeps the BBC's rules |
| `v3.5` | The key strip drawn with the series' shared lettering (BBCGameKit); the game unchanged |
| `v3.4` | Hi-Res title, menus, pits, cockpit, 3D cars, scenery and engine sounds; the function keys as in the other games; the game unchanged |
| `v3.2`, `v3.3` | Controller pause and a new icon; the standard window and a remembered display |
| `v3.01` | The key strip restyled to match Manic Miner and Sentinel; the game unchanged (section 3) |
| `v3.00` | This Swift app, proved identical to the Rust version (section 3) |
| `v2.10-rust` | The Rust app, converted from the Python and proved against it routine by routine (`RUST/`) |
| `v1.00` to `v2.10` | The Python version (`PYTHON/`): every one of the original's 231 6502 routines transliterated, same name, same 64K memory map, and proved against the original binary by running both from the same state (`PYTHON/tools/verify.py`). Its old AGENTS.md has the full method, the mistakes made, and the Hi-Res design notes |

`PYTHON/` and `RUST/` were removed from `main` after 3.00; check out those tags to see them. The
Swift source comments still name the Rust file each part came from (`RUST/src/...`): those paths
are at `v2.10-rust`.

The rule from the start still holds: **nothing is written from an idea of what the game does.**
Game behaviour comes from the 6502 code. If you find yourself inventing it, stop.

## 2. Layout

| Path | What it is |
|---|---|
| `Sources/RevsCore/Game/` | The converted routines by category (one Swift function per 6502 routine, same name) |
| `Sources/RevsCore/State.swift`, `Prelude.swift` | The machine state, the flag helpers, and Rust's numeric cast rules (`as_u8()` etc.), so the routines behave exactly as the Rust ones. Arithmetic wraps (`&+`, `&-`, `&*`) as Rust's release build did |
| `Sources/RevsCore/Machine.swift`, `Video.swift`, `BbcSound.swift` | The BBC Micro model (VIAs, CRTC, video ULA, MOS calls), the screen renderer, the SN76489 sound chip |
| `Sources/RevsCore/CodeVars.swift`, `Picture.swift` | Values the original keeps in its own code, and the picture's own buffer (the memory map work, old AGENTS.md section 7.5) |
| `Sources/RevsCore/Extras.swift` | Post-1.00 behaviour changes, each a switch, off by default, on in the app |
| `Sources/RevsCore/Scene.swift`, `HiRes.swift`, `TrackMap.swift`, `AutoDrive.swift`, `KeyStrip.swift`, `Loader.swift` | What the game draws (for Hi-Res), the Hi-Res view and engine sound (`HiResRenderer(first_art: true)` draws the first, flat cockpit and cars, which the trace's hashes are of: keep it and its `dash_*` and `wheel` pictures), the map, the self-driver, the key strip's drawing (`KeyStrip.buttons` is the first strip, which the trace's hashes are of: keep it), the Revs+ loading screen and track menu |
| `Sources/RevsCore/PulseEngine.swift` | The Hi-Res engine sound the player hears. `EngineSynth` in `HiRes.swift` is the first one, which the trace's hashes are of: keep it. The starter motor is shared |
| `Sources/RevsCore/Scenery.swift` | The trees, stands and pits beside the road in the Hi-Res view (`Resources/scenery.json`: where they are, in the game's units). `Eye` is where the game saw the view from (`Scene.eye`, read from its memory); everything is projected with the game's own geometry, so it stands still beside the road. An addition: the game knows nothing of it, and `HiResRenderer(first_art: true)` draws none. What is outside the car is kept until the game shows a new view (`Scene.serial`) |
| `Sources/RevsCore/Rivals.swift` | The other cars' engines, heard in Hi-Res races: `RivalEars` works out the three nearest from the game's memory (their speeds are the game's; the gears are this app's guess, as the game gives them none), `RivalMix` makes the stereo sound |
| `Sources/RevsCore/Crash.swift` | Running into the fence in Hi-Res: a catch fence dragged by the car, dust, and the driver's head shaken, over what the game last saw. When and for how long are the game's own (`irqCounter`, 156 to 255: two seconds). `HiResRenderer(first_art: true)` still draws the first, plain brown one |
| `Sources/RevsCore/SolidCars.swift` | Cars that cannot be driven through, in Hi-Res only (Mark, 24 December 2026): `Extras.solid_cars`, which the app sets from the Hi-Res switch, and which `set_all` leaves alone, so Classic and the trace keep the BBC's rules. Called once a pass, after `MoveCars`; it moves the other cars, shares out the speed, and gives the BBC's own spin and push off the track for a hard knock. Drivers coming up fast also steer round the player |
| `Sources/RevsCore/RoadFeel.swift` | What a controller lets the driver feel: `RoadFeel.frame` works out, once a frame, a steady rumble (grass, slipping tyres) and knocks (the fence, and the game's own thud, sound 4) from the game's memory and the sounds it asked for. It only reads: the game and the trace know nothing of it. `Sources/RevsApp/Rumble.swift` plays it on the Mac, `PadRumble` in `Web/Join.swift` in a browser |
| `Sources/RevsCore/TrackSurvey.swift` | Walks each circuit with the game's own `GetTrackSegment` and writes down every segment, for `tools/scenery_art/place.py` |
| `Sources/RevsCore/CarArt.swift` | The pictures rendered from the 3D car: the cockpit, the wheel (every 6°, turned the rest of the way), the other drivers' cars |
| `Sources/RevsCore/Menu.swift` | What the game's menus are asking (`g.menu`, noted by the routines; not part of the BBC's memory) and `MenuDriver`, which answers with the BBC's own keys and typed characters |
| `Sources/RevsCore/GameData.swift`, `Install.swift` | Finding the game data, and fetching it (pinned commits, SHA-256 checked) |
| `Sources/RevsCore/Trace.swift` | The scripted headless runs and their log (the proof) |
| `Sources/RevsCore/Symbols.swift`, `TrackSymbols.swift`, `AppSymbols.swift` | Label addresses (generated from the Rust version; do not edit by hand) |
| `Sources/RevsCore/Resources/` | Hi-Res artwork, racing lines, circuit outlines |
| `Sources/RevsApp/` | The app: window, keys, controller, audio, menus, `--snapshot`, `--icon`, `--trace`. `HiResMenu.swift` turns keys, mouse and controller into menu events; `MenuScreens.swift` draws the Hi-Res title, menus and pits. `--menus <dir>` and `--playtest` check them. `--views <png> <track> <first> <step>` draws twelve views round a circuit and times them; `--race-sound <wav> <first frame> <frames>` records the scripted race and lists the cars heard; `--survey <dir>` runs `TrackSurvey`. `Strip.swift` is the strip the player sees: F1 to F12, laid out as in the other games |
| `Blender/` | The finished models, textures packed, for opening by hand |
| `tools/title_art/`, `tools/screen_art/`, `tools/cockpit_art/`, `tools/scenery_art/` | The scripts behind them; `render.sh` in each. `cockpit_art` writes `Resources/cockpit_*`, `car_*`, `gear_*` and `assets/icon_car.png`; `Blender/Cockpit.blend` may have been edited by hand, and `cockpit3d.py` replaces every `ck …` object in it. `screen_art/bake.py` writes `Resources/menu_*.jpg` and `wing_*.jpg`. `scenery_art` renders `Blender/Scenery.blend` to `Resources/tree_*`, `stand_*`, `pits_*` and `roof.png`, and `place.py` writes `scenery.json`, repeating `screen_art/track3d.py`'s layout so that both agree: change them together |
| `Web/` | The web version (28 December 2026): the same source compiled to WebAssembly by BBCGameKit's web tools (`~/Developer/BBCGameKit/Web`), built to `~/Developer/Builds/Revs-Web`. `game.sh` edits a copy of some Mac files as it takes them, by matching their text, so after changing `Game.swift`, `main.swift`, `Snapshot.swift`, `MenuScreens.swift` or the files it names in `RevsCore`, build it again and run its test. `look.js` repeats the installer's addresses and hashes: change both together |
| `Tests/RevsCoreTests/` | `TraceTests` (the proof), `MenuTests` (the menu driver against the game), `SceneryTests` (the scenery's geometry and the other cars' revs against the game's own figures, the crash, and the wait after the player's time is up), `SolidCarsTests` (the other cars kept out of the player's in Hi-Res, and not in Classic), `RoadFeelTests` (the rumble; `REVS_FEEL=1` prints every moment felt) and `InstallTests` (the data installer, offline) |
| `bundle_app.sh`, `package_release.sh`, `run_tests.sh` | Build `Revs.app`; build the release `.dmg`/`.zip`; run the tests. All build output goes to `~/Developer/Builds/BBC_Revs/` (section 4) |
| `CONTROLS.md` | Every key and controller button |
| `docs/` | The README gallery (`00`-`11` PNGs) and `guide/` (the user guide's source) |
| `REFERENCE/` | Mark Moxon's disassembly, the original binaries and fonts. Git-ignored, **never commit it** |

The game data (ten files, about 39 KB) is never in the repo or the app: the app fetches it into
`~/Library/Application Support/Acornsoft Revs/Data/` (shared with the 2.10 Rust app). Tests look in
`REVS_DATA_DIR`, then `./Data`, then that folder. `Data/` is git-ignored: **never commit it.**

## 3. The proof, and how to keep it

`Trace.runs` is seven scripted sessions: practice on all six circuits, and a Silverstone
competition through qualifying into the race, with the self-driver, Hi-Res, the map, the key strip
and the sound in use. Each frame's log line hashes all of memory, the picture buffer, the
registers and flags, the cycle clock, the sound events, the audio samples, and the BBC, Hi-Res,
map and key strip pictures.

* When 3.00 was made, the full logs (32,400 frames) were compared line by line with the same logs
  from the Rust app at `v2.10-rust`, and were identical. The Rust side of that harness lived only
  in a session scratch folder and is gone; the Rust code is at the tag if it is ever needed again.
* `TraceTests` pins the SHA-256 of each session's first 1,200 frames (2,400 for the competition).
  Run it with **`./run_tests.sh`** (`swift test -c release`, about four and a half minutes; a debug build is far too slow). It
  needs the game data and is skipped without it.
* **If a change makes `TraceTests` fail, the change altered how the game behaves.** That is only
  acceptable for a deliberate, agreed change, and then it belongs behind a switch in
  `Extras.swift`. Never update the pinned hashes to make a failure go away; say what changed and
  why, and ask Mark first. Never weaken a check.
* In 3.01 (9 December 2026) the key strip was restyled (`KeyStrip.swift`: colours, rounded bevelled
  buttons, layout margins; same button order, centres and spacing). Its picture is in every log
  line, so all seven pinned hashes changed, and Mark agreed to re-pin them. Nothing else changed:
  the strip code only reads the game's state. From 3.01 the logs' strip pictures no longer match
  the Rust version's; the rest of each line still does.
* The map's start line was drawn in the wrong place until December 2026. `TrackMap(true_start: true)`
  is right and is what the app uses; the trace keeps the old place, so its pinned hashes stand.
* Window furniture (the key strip, resizing, key mapping, menus) lives in `RevsApp` and needs no
  switch, but anything visual or audible still needs Mark's hands-on check.
* `InstallTests` checks the installer against the files in `REFERENCE/` through file URLs. **Never
  test the first-run data download against the network**, and never run the app's no-data first
  run without blocking the network: its dialogue can download.

## 4. Building and releasing

```zsh
./run_tests.sh                  # swift test -c release
./bundle_app.sh                 # Revs.app, ad hoc signed
open ~/Developer/Builds/BBC_Revs/Revs.app
./package_release.sh 3.10       # dist/Revs-v3.10-macOS-arm64.dmg, .zip, SHA256SUMS-v3.10.txt
```

* **Nothing is built inside the repo** (Mark, 4 December 2026). The repo is in the iCloud-synced
  Documents folder: codesign refuses iCloud's extended attributes, and iCloud makes conflict
  copies ("Revs 2.app") when a build replaces files it is syncing. All three scripts use
  `~/Developer/Builds/BBC_Revs/` (`REVS_BUILD_DIR` to change it): SwiftPM's `.build/`, `Revs.app`
  and `dist/`. Use the scripts, or pass `--scratch-path` to any `swift build` or `swift test` you
  run by hand. Check the zip with `codesign --verify --deep --strict` after unzipping.
* iCloud sometimes leaves conflict copies (`Drawing 2.swift`, `03_bbc_pits 2.png`). They break
  the build when they are Swift files. Compare each with its original before deleting it.
* Releases on GitHub (Redbreva/BBC_Revs): the `.dmg`, the `.zip` and the SHA-256 file; notes
  start with how to install, then a NOTE: about the game data, then what is new, the proof and
  the known issues.

## 5. The user guide

`Revs_UserGuide.pdf` is **built**, not edited, and not kept in git (`.gitignore`): `./package_release.sh`
rebuilds it and packs it beside the app in the .dmg and .zip. The source is `docs/guide/Revs_UserGuide.md`, and
`python3 docs/guide/build_guide.py` rebuilds it with WordCraft (A4, a title page with the cover
picture and the blurb, the game's own colours for headings and tables). The same builder is used
by every game in `Games/`; only the Markdown differs. It reads the finished PDF back (PDFKit, via
`swift`) and starts a section on a new page when a small table would split from its heading.

* The paragraphs before the first `#` heading are the title page's blurb; `cover`, `palette`
  (dark, mid, light) and the rest are in the front matter.
* When Mark hands back edited wording, carry it into the Markdown and rebuild. Keep his wording;
  fix only clear typos and list them.
* Render every page and look at it before handing a guide over: nothing stranded at the foot of
  a page.

## 6. Working with Mark

* He tests in the app himself. Give him the exact steps and what to look for.
* Commit verified work without asking. Anything he has to try by hand (the window, sound, the
  controller, anything visual) waits until he confirms it. **Every push, merge and release needs
  his say-so.** End commit messages with a `Co-Authored-By:` line naming the model.
* Downloads need his permission.
* UK English in all documentation (colour, centre, tyre, analogue, practise as a verb). Claims
  in the docs must be literally true.
* Report honestly: what was checked and how, and what was not.
* Do not regenerate or "improve" things that work (the machine model, the renderer, the sound
  chip, the Hi-Res artwork, the controller mapping) unless something is demonstrably wrong.
* Do not copy Mark Moxon's commentary from the disassembly; it is his copyright.

## 7. Known issues

* The Pro self-driver has run off twice at the Nürburgring in a window run (the headless lap test
  laps it cleanly).
* The self-driver does not know about the other cars: it is for practice.
