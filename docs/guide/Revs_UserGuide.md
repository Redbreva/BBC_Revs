---
title: Revs
subtitle: macOS Native Edition — Version 3.10
cover: ../10_hires_race.png
cover_alt: Racing in Hi-Res on Silverstone
palette: 7A1010 C62828 FBE3E3
---

A native macOS recreation of Geoff Crammond’s 1985 Acornsoft BBC Micro Formula 3 simulation **Revs**, with the five extra circuits of **Revs+**, built in Swift with AppKit, AVFoundation, and GameController — zero external dependencies.

You drive a Formula 3 car round six British and German circuits, practising on your own or qualifying and racing against nineteen computer drivers. Switch at any time (**F12**) between the modern **Hi-Res** cockpit view (with realistic engine sound and live track map) and the authentic **1985 BBC Model B Mode 5** graphics and sound.

# Background

## The Original Game

*Revs* was written by **Geoff Crammond** and published by **Acornsoft** in 1985 for the BBC Micro. It modelled a real Formula 3 car — its engine, gears, tyres, and wings — on the Silverstone circuit with real gradients. Later releases added Brands Hatch, Donington Park, Oulton Park, Snetterton, and the Nürburgring, along with **CAS** (Computer Assisted Steering). Crammond went on to write *Formula One Grand Prix* and its sequels.

## This Edition

Every routine of the original simulation comes from Mark Moxon’s annotated disassembly (`revs.bbcelite.com`), preserving the exact physics, track geometry, dashboard, and timing of the 1985 release. On top of that foundation, this macOS edition adds a **Hi-Res Formula 3 cockpit and track view**, realistic throttle-linked engine audio, a live **track map** (`M`), a **Practice-only Optimal Racing Line** (`F5`/`C`/`R`), **verified Track Demos with live commentary** (`F7`), a **Chase-Camera Race Replay** (PoC), a **red bevelled function-key strip**, and full DualSense / Xbox controller support.

## The Game Data

Because the original game data and fonts remain copyright Acornsoft, they are not bundled inside the app. The first time **Revs** launches, it asks permission before downloading them (about 85 KB, verified against fixed fingerprints) and stores them in your Library (**Game › Show Game Data in Finder**).

\pagebreak

# Gallery

| ![The Hi-Res title](../12_hires_title.png) | ![Choosing a circuit (Hi-Res)](../13_hires_track_menu.png) | ![The pits (Hi-Res)](../15_hires_pits.png) |
|---|---|---|
| ![The Revs+ loading screen](../00_loading_screen.png) | ![Choosing a circuit (BBC)](../01_track_menu.png) | ![The pits (BBC)](../03_bbc_pits.png) |
| ![Silverstone (BBC)](../04_bbc_silverstone.png) | ![Silverstone (Hi-Res)](../05_hires_silverstone_map.png) | ![Brands Hatch (Hi-Res)](../06_hires_brands_hatch_map.png) |
| ![On pole for a race](../09_bbc_race_grid.png) | ![Racing in Hi-Res](../10_hires_race.png) | ![Racing with the map](../11_hires_race_map.png) |

# Playing Revs

## Choosing a Circuit

The Revs+ loading screen appears first; press any key to skip it. On the track menu press **1** to **6** for **Brands Hatch**, **Donington Park**, the **Nürburgring**, **Oulton Park**, **Silverstone**, or **Snetterton**, then **Space** or **Return**. In Hi-Res (**F12**) you can also use the arrow keys, click a circuit, or choose with a controller’s D-pad; click it again (or press **Cross / A**) to race. Press **F11** (or **⌘T**, or **Game › Change Track**) to return to the menu at any time.

## Practice

1. Choose **1** for practice and press **Space**.
2. In the pits, set the rear and front wings, from 0 to 40. In Classic, type each and press **Return**, then **Space**. In Hi-Res, drag the sliders, click **−** and **+**, use the arrow keys or type the number, then press **Space** or click **TO DRIVE**; the wings on the car tilt as you set them. **20 and 20** is a good start: more wing gives more grip in the bends and less speed on the straights.
3. On the track, hold **T** until the engine catches, change up from neutral into first with **Q**, and accelerate with **S** (or **↑**). Change up as the needle nears the red.
4. Brake before a bend, not in it, and change down as you slow. Too fast and the tyres squeal, then the car slides off onto the grass.

## Competition

Choose **2** for a Formula 3 championship. Enter the drivers’ names and pick a class: **Novice**, **Amateur**, or **Professional**. Each driver gets a qualifying session to set a lap time — deciding the starting grid — followed by a **5, 10, or 20 lap** race. During a race the text lines show your position, laps remaining, and the drivers immediately ahead and behind.

## Pit Stops, Retiring, and Pause

- **F4** calls for a pit stop, once the car has stopped; **F9** retires from the race (in practice, back to the start); **F2** or **P** pauses and resumes. If your controller disconnects while you are driving, the game pauses itself; press **P** to carry on.

## Computer Assisted Steering (CAS)

CAS (from the later Superior Software release and Revs+) adds gentle steering assistance towards the edge of the road ahead on the side you are steering to — helping most at low speed and on tighter corners. It does nothing while you are not steering, or while facing backwards. A mark under the 12 on the rev counter (the red lamp marked **CAS**, to the right of the rev counter, in Hi-Res) shows it is active.

- **Defaults automatically by input:**
  - **Keyboard (`KEYS`) — defaults ON:** Digital keys are strictly on or off with no analogue feathering, so tapping left/right without assistance makes it hard to hold a smooth arc through corners. CAS smooths that out for keyboard drivers.
  - **Controller (`JOYSTICK`) — defaults OFF:** An analogue thumbstick with the progressive steering curve gives fine, continuous control from gentle straight-line trim through full hairpin lock. Leaving CAS off keeps the car feeling direct and prevents the assist from pulling against your chosen line.
- **Manual override:** Press **⇧6** to turn CAS **ON** or **⇧3** to turn CAS **OFF** at any time during a stint. Your choice stays active until you switch control mode (**F8**) or start a new session.

## Hi-Res Track Demo & Racing Line

Not sure where a bend goes or how fast it can be taken? Two Hi-Res aids help you learn any circuit:

- **Optimal Racing Line (Practice only):** Press **F5**, **C**, or **R** (or **Game › Racing Line (Practice)**) to cycle **Off → Conservative → Optimised**. The translucent tarmac ribbon is colour-coded **green** (throttle on), **amber** (lift / turn-in), and **red** (braking zone). Hidden during Qualifying and Races, and in Classic mode.
- **Track Demo with Commentary:** Press **F7** (or **Game › Watch Track Demo (Hi-Res)**) to watch a verified hot lap on the current circuit with a separate live telemetry and commentary panel. On the title screen, **F7** first asks which circuit to watch; on the track list it plays the one that is lit. Press **Escape** or **F7** again to stop.

## The Track Map

Press **F6** or **M** to display a plan of the circuit in the top right of the sky, showing your car in red, other drivers in blue during qualifying and races, and the start line as a yellow tick.

# The Screen & Function Keys

The picture is the BBC’s split screen: two lines of text (lap times, or your race position and neighbouring drivers) over the cockpit view with rev counter, gear, tyres, and mirrors. Underneath sits the **red bevelled key strip** of function keys, laid out as in the other games of the series. Clicking any key presses it; active toggles such as CAS or the map light up in **blue**, and unavailable keys are dimmed.

The black bars above and below the picture are the lines the original left unused. The window keeps its proportions when resized; press **F10** (or **⌘F**, or the green button) for full screen.

## Function Keys

| Key | Button | What it does |
|---|---|---|
| **F1** | PLAY | Continue in the menus; RESUME when paused |
| **F2** | PAUSE | Pause or carry on (or **P**) |
| **F3** | SOUND | Sound on or off |
| **F4** | PIT STOP | Back to the pits, once stopped |
| **F5** | LINE | Optimal Racing Line in Hi-Res Practice (or **C** / **R**) |
| **F6** | MAP | Track map (or **M**) |
| **F7** | DEMO | Watch / stop verified Hi-Res Track Demo with commentary |
| **F8** | CONTROL | KEYS or JOYSTICK, on any screen |
| **F9** | RETIRE / END QUAL | End qualifying straight to race, retire, or RESTART in menus |
| **F10** | FULLSCRN | Full screen (or **⌘F**) |
| **F11** | TRACKS | Back to the track menu (or **⌘T**) |
| **F12** | HI-RES | BBC or Hi-Res view |

The original reads its own function keys only with Shift held, and those still work: **⇧** and a digit stands for Shift and that BBC function key, such as **⇧0** for a pit stop, or **⇧6** / **⇧3** to turn CAS on / off. **⇧→** restarts the game.

# Controls & Game Controllers

## Driving & Menus

Every key of the 1985 original works alongside modern Mac arrow keys:

| Action | Keys |
|---|---|
| Throttle | **S**, or **↑** |
| Brake | **A**, or **↓** |
| Steer left / right | **L** / **;**, or **←** / **→** |
| Steer faster | Hold **Space** while steering |
| Gear up / down | **Q** / **Tab** |
| Start the engine | **T** (hold until it catches) |
| Choose menu option | **1**, **2**, **3** (then **Space** or **Return**) |
| Edit text / numbers | Type, **⌫** rubs out, **Return** finishes |
| Hi-Res menus | **↑** **↓** or the mouse to choose; click again to continue |
| Hi-Res pits | **↑** **↓** choose a wing; **←** **→**, the slider or a number sets it |

## Xbox and PlayStation Controllers

A connected controller acts as the BBC’s analogue joystick using the original’s own steering code. The first time you connect one, the game chooses JOYSTICK; **F8** changes between KEYS and JOYSTICK on any screen, and the choice is remembered. If a controller disconnects while you are driving, the game pauses; press **P** to carry on with the keyboard, or reconnect the controller first.

| Control | Does |
|---|---|
| Left stick | Steer |
| R2 / RT, L2 / LT | Throttle, brake |
| R1 / RB, or Circle / B | Gear up |
| L1 / LB, or Square / X | Gear down |
| Cross / A | Fire button (change up at full throttle, down otherwise); continue in menus |
| Triangle / Y | Start the engine |
| Options / Menu | Space |
| D-pad, or left stick | In the menus: choose, and set the wings in the pits |

The controller rumbles, if it can: steadily while the tyres slip or run on grass, with a knock when you touch another car, hit a bump or spin, and hardest when you hit the fence. It does so only while you drive with the controller, not with KEYS or while a demo drives.

# Display, Audio & Saves

## BBC Mode and Hi-Res

**F12** switches at any time, on any screen, between the authentic **1985 BBC Mode 5** cockpit and the **Hi-Res** view: a graded sky, asphalt road and kerbs, Formula 3 cars, signs, start flag, corner markers, and a detailed 1980s cockpit with analogue rev counter, gear knob, turning steering wheel, and rear-view mirrors. Every car, sign, and kerb is drawn in the exact position of the original simulation. The trees, grandstands, and pit buildings beside the track are an addition of this edition, for the view only: they have no effect on the driving. One rule does differ: in Hi-Res the other cars are solid, so you cannot drive through them, nor they through you. A light touch pushes the cars apart; a hard knock spins you and, in a race, can put the other car out. BBC mode keeps the 1985 rules, where cars can pass through each other. The title, the menus and the pits have Hi-Res screens of their own, worked by keyboard, mouse or controller; BBC mode keeps the originals. The first time you play, the game starts in the BBC picture; after that it starts in whichever you used last.

## Sound

In BBC mode you hear the original BBC sound chip tones and envelopes. In Hi-Res, a realistic four-cylinder engine and starter motor follow the revs and throttle while retaining the classic tyre squeal. In a race you also hear the nearest cars, up to three at a time: louder as they come closer, and to the left or right of you. Volume follows your Mac’s system volume.

## Saved Game Data

Downloaded game data and fonts are kept in your Library (**Game › Show Game Data in Finder**) so future launches start immediately offline.

# Credits

- **Original game:** *Revs* (1985) and *Revs+* by **Geoff Crammond**, published by **Acornsoft**.
- **Reference / Disassembly:** Mark Moxon’s annotated disassembly (`revs.bbcelite.com`) and BBC Micro MOS ROM / teletext font data via `jsbeeb`.
- **macOS Edition:** Native Swift, AppKit, AVFoundation, and GameController build with zero external dependencies.
