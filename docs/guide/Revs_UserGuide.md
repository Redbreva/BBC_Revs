---
title: Acornsoft Revs
subtitle: "macOS Native Edition, version 3.00: User Guide"
---

A native Mac version of Geoff Crammond's **Revs**, the 1985 Acornsoft Formula 3 simulation for the BBC Micro, with the five extra circuits of Revs+.

It was built in Swift with Apple's own AppKit, AVFoundation and GameController. No third-party code was used.

NOTE: The original game's files can't be included (they are © Acornsoft), so the first time it starts the app asks before downloading them (see The Game Data).

The aim of the game is to drive a Formula 3 car round six British and German circuits. You can practise on your own, or qualify and race against nineteen computer drivers in a race on any of the included circuits.

If you want a healthy dose of nostalgia, you can play with the original BBC Model B Mode 5 graphics and sound, exactly as it was back in 1985. However if your taste is for something a little more contemporary, you can switch at any time to a Hi-Res cockpit view with a realistic engine sound.

```{=openxml}
<w:p><w:pPr><w:pStyle w:val="Normal"/></w:pPr></w:p>
```

# Background

## The Original Game

Revs was written by the legendary Geoff Crammond and published by Acornsoft in 1985 for the BBC Micro. It modelled a real car (its engine, gears, tyres and wings) on the Silverstone circuit with real gradients. Later releases and platform versions added Brands Hatch, Donington Park, Oulton Park and Snetterton, and the Nürburgring, along with CAS (Computer Assisted Steering).

Geoff Crammond went on to write Formula One Grand Prix and its sequels.

## This Edition

This version is not a re-imagining. All of the original's 231 6502 routines were transliterated from Mark Moxon's excellent disassembly of the original code (revs.bbcelite.com), and the results were proved against the original by running both from the same state and comparing memory, registers and flags. The routines work on the original's own 64K memory map, so the dashboard, the track, the cars and the text you see are the original's own bytes, and the game runs to its own timing.

That conversion was released in Python (versions 1.00 to 2.10), then converted to Rust (the 2.10 Rust app). Version 3.00 is a native Mac app in Swift, checked to give identical logs of memory, picture, registers, timing, sound and every picture the window can show. Some additional features have been added that were not in the original – Hi-Res graphics and a map overview, for example.

# Gallery

| The Revs+ loading screen | Choosing a circuit |
|:---:|:---:|
| ![](../00_loading_screen.png){width=3.1in} | ![](../01_track_menu.png){width=3.1in} |

| Practice or competition | Setting the wings in the pits |
|:---:|:---:|
| ![](../02_bbc_main_menu.png){width=3.1in} | ![](../03_bbc_pits.png){width=3.1in} |

| Silverstone, the original BBC screen | Silverstone in Hi-Res, with the map |
|:---:|:---:|
| ![](../04_bbc_silverstone.png){width=3.1in} | ![](../05_hires_silverstone_map.png){width=3.1in} |

| Brands Hatch in Hi-Res | Brands Hatch on the BBC screen |
|:---:|:---:|
| ![](../06_hires_brands_hatch_map.png){width=3.1in} | ![](../07_bbc_brands_hatch_map.png){width=3.1in} |

| The Nürburgring in Hi-Res | On pole for a race |
|:---:|:---:|
| ![](../08_hires_nurburgring_map.png){width=3.1in} | ![](../09_bbc_race_grid.png){width=3.1in} |

| Racing in Hi-Res | The map shows every driver in a race |
|:---:|:---:|
| ![](../10_hires_race.png){width=3.1in} | ![](../11_hires_race_map.png){width=3.1in} |


# Getting Started

## Installing

1. Download **Revs-3.00-macOS-arm64.dmg** (or the .zip) from the GitHub Releases page. The app needs a Mac with Apple silicon and macOS 14 or later.
2. Open the .dmg and drag **Revs** onto Applications.
3. The app is signed but not notarised by Apple. The first time, right-click **Revs** and choose **Open**, then confirm. If macOS still refuses, open **System Settings › Privacy & Security** and click **Open Anyway**.

## The Game Data

The original game's files are not included: the game is copyright Acornsoft, and the fonts come from Acorn's MOS ROM and the teletext chip. The first time the app starts, it asks before fetching them (about 85 KB) from Mark Moxon's Revs repository and jsbeeb on GitHub. Every file is checked against a fixed fingerprint (SHA-256) before it is kept, so the game always runs on exactly the bytes it was checked with. They are kept in your Library (**Game › Show Game Data in Finder**); if you already played the 2.10 Rust app they are already there, and nothing is fetched.

## Choosing a Circuit

The Revs+ loading screen comes first; press any key to skip it. On the track menu press **1** to **6** for Brands Hatch, Donington Park, the Nürburgring, Oulton Park, Silverstone or Snetterton, then **Space** or **Return**. **⌘T** (or **Game › Change Track**, or the key strip's Change Track button) brings you back here from the game.

## The Screen

The picture is the BBC's own split screen: two lines of text (lap times, or your race position and the drivers either side of you) over the view from the cockpit, with the rev counter, the gear, the tyres and the mirrors. Under it is the **key strip**, a row of buttons for the game's shifted keys and the window's own switches; each shows its key, and clicking it presses that key. The window keeps its proportions when you resize it; **⌘F** (or the green button) gives full screen.

# Controls

## Driving

Every key of the 1985 original works, with Mac alternatives on top.

| Action | Keys |
|---|---|
| Throttle | **S**, or **↑** |
| Brake | **A**, or **↓** |
| Steer left / right | **L** / **;**, or **←** / **→** |
| Steer faster | hold **Space** while steering |
| Gear up / down | **Q** / **Tab** |
| Start the engine | **T** (hold until it catches) |

```{=openxml}
<w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr></w:p>
```

## The Shifted Keys

The original reads its function keys only with SHIFT held. Here **⇧** and a digit stands for SHIFT and that BBC function key, so no fn key is needed; the key strip has buttons for them too.

| Action | Keys |
|---|---|
| Pause / resume (on the track) | **P** (or ⇧End to pause, ⌫ to resume) |
| Pit stop | **⇧0** |
| Keyboard / joystick control | **⇧1** / **⇧2** |
| Computer assisted steering on / off | **C** (or ⇧6 / ⇧3) |
| Retire from the race | **⇧7** |
| Restart the game | **⇧→** |

```{=openxml}
<w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr></w:p>
```

## Menus

- **1**, **2**, **3** (or the keypad) choose an option; **Space** or **Return** continues.
- Type names and numbers (wing settings, the number of drivers); **Return** finishes, **⌫** rubs out.

## The Window

| Action | Keys |
|---|---|
| BBC / Hi-Res view | **F12** |
| Track map on / off | **M** |
| Self-driver: Novice, Competent, Pro, off | **D** |
| Back to the track menu | **⌘T** |
| Full screen | **⌘F** |
| Quit | **⌘Q** |

```{=openxml}
<w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr></w:p>
```

## Xbox and PlayStation Controllers

A controller is presented to the game as the BBC's analogue joystick, so the steering is the original's own joystick code. When one is connected the game switches to joystick control on the track; **⇧1** goes back to the keyboard and **⇧2** back to the joystick.

| Control | Does |
|---|---|
| Left stick | Steer |
| R2 / RT, L2 / LT | Throttle, brake |
| R1 / RB, or Circle / B | Gear up |
| L1 / LB, or Square / X | Gear down |
| Cross / A | The joystick's fire button; continue in the menus |
| Triangle / Y | Start the engine |
| Options / Menu | Space |

```{=openxml}
<w:p><w:pPr><w:pStyle w:val="BodyText"/></w:pPr></w:p>
```

On the BBC the fire button changes up at full throttle and down otherwise; the gear buttons do that for you.

# Playing Revs

## Practice

1. Choose **1** for practice and press **Space**.
2. In the pits, set the front and rear wings (0 to 40; type each and press **Return**). 20 and 20 is a good start: more wing gives more grip in the bends and less speed on the straights.
3. On the track, hold **T** until the engine catches, change up from neutral into first with **Q**, and accelerate with **S**. Change up as the needle nears the red.
4. Brake before a bend, not in it, and change down as you slow. Too fast and the tyres squeal, then the car slides off onto the grass.

## Competition

Choose **2** for a Formula 3 championship. Enter the drivers' names and pick a class: Novice, Amateur or Professional. Each driver has a qualifying session to set a lap time, which decides the grid, then the race: 5, 10 or 20 laps. During a race the text lines show your position, the laps to go, and the drivers in front and behind.

## Pit Stops and Retiring

**⇧0** calls for a pit stop; **⇧7** retires from the race. **P** pauses and resumes.

## Computer Assisted Steering

CAS, from the later Superior Software release and Revs+, adds steering of its own towards the edge of the road ahead on the side you are steering to, to help you round the bends: more at low speed and on tighter corners. It does nothing while you are not steering. **C** turns it on and off; a mark under the 12 on the rev counter (the red lamp in Hi-Res) shows it is on.

## The Self-Driving Tutorial

Not sure where a bend goes, or how fast it can be taken? On the track, press **D** (or the strip's Self-Drive button) and the game drives, along a racing line worked out for each circuit and through the game's own joystick controls: watch where it brakes and how fast each bend goes. Press **D** again for the next level: **Novice** drives as a beginner does (too slow and too early on the brakes for the sharp corners), **Competent** a little more boldly, and **Pro** takes every bend at the car's grip. Once more after Pro takes the wheel back. It does not know about the other cars, so use it in practice.

## The Track Map

**M** shows a plan of the circuit in the top right of the sky, with your car in red and, in qualifying and races, the other drivers in blue. The yellow tick is the start line.

# Display and Sound

## BBC Mode and Hi-Res

**F12** switches between the original BBC picture and the Hi-Res view at any time on the track: a graded sky, the road and kerbs, Formula 3 cars, signs, the start flag and corner markers drawn at the window's resolution, and a high-resolution 1980s Formula 3 cockpit with an analogue rev counter, gear knob, turning steering wheel and the cars behind you in the mirrors. Everything is drawn from the game's own state, so the cars, signs and track are exactly where the original puts them. With F12 off the picture is the original's. The menus stay as the original's in both.

## Sound

On the BBC screen you hear the BBC's own sound chip, playing the game's own sound and envelope commands. In Hi-Res a realistic engine and starter motor replace the BBC's engine note, following the revs and the throttle; the tyre squeal stays the BBC's. The Mac's own volume keys set the volume.

# What's New in v3.00

- **Native Swift app**: one small app with no Python or Rust runtime; it starts at once and keeps its proportions as the window is resized.
- **Checked against v2.10**: seven scripted sessions (practice on all six circuits, and a Silverstone competition into the race, with the self-driver, Hi-Res, the map, the key strip and the sound all in use) give identical logs from the Swift and Rust versions for all 32,400 frames.
- A **Game** menu with Change Track and Show Game Data in Finder; the game data download asks in the app's own window.

# Known Issues

- The Pro self-driver has run off twice at the Nürburgring in a window run (a headless lap test laps it cleanly), as in v2.10.
- The self-driver does not know about the other cars.

# Credits

Revs was written by Geoff Crammond and published by Acornsoft in 1985; Revs+ and its extra circuits followed. This version was converted from Mark Moxon's annotated disassembly of the original (revs.bbcelite.com). The fonts are built from the BBC Micro's MOS ROM and teletext data as kept in jsbeeb.
