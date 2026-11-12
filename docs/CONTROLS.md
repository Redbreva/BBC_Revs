# Acornsoft REVS (Model B) — Keyboard & Bluetooth Controller Guide

This reference covers the **Xbox Wireless Controller**, **Sony PS5 DualSense Wireless Controller**, **Authentic 1985 BBC Model B Keyboard**, and **Function Key Strip** controls for *Acornsoft REVS*.

---

## 1. Xbox & Sony PS5 Bluetooth Controller Controls

Connect your **Xbox Wireless Controller** or **Sony PS5 DualSense Controller** via Bluetooth or USB-C before or during gameplay (automatic hot-plugging is supported):

| Xbox Control | PS5 DualSense Control | On Track (Driving) | In Menus / Setup / Lab |
|---|---|---|---|
| **Left Stick Left / Right** | **Left Stick Left / Right** | Progressive Formula 3 Steering | Adjust Wing Angles / Laps |
| **D-Pad Left / Right** | **D-Pad Left / Right** | Digital Steering Left / Right | Adjust Values / 6502 Lab Byte `A` |
| **D-Pad Up / Down** | **D-Pad Up / Down** | — | Navigate Menu Rows / 6502 Lab Byte `B` |
| **RT Trigger** (or **A**) | **R2 Trigger** (or **Cross `✕`**) | Analog Throttle (Accelerate) | Confirm / Select Menu Option |
| **LT Trigger** (or **X**) | **L2 Trigger** (or **Square `▢`**) | Analog Brake | — |
| **Right Stick Up / Down** | **Right Stick Up / Down** | Alternative Analog Throttle / Brake | — |
| **RB** (or **B**) | **R1** (or **Circle `◯`**) | **Shift Gear Up** (`R -> N -> 1 -> 2 -> 3 -> 4 -> 5`) | Next Silverstone Section (in Lab) / Back |
| **LB** | **L1** | **Shift Gear Down** (`5 -> 4 -> 3 -> 2 -> 1 -> N -> R`) | Prev Silverstone Section (in Lab) |
| **Y Button** | **Triangle `△`** | **Start Engine (`T`)** (press again at standstill in `N` for 1st Gear) | Confirm / Start Session |
| **LS (Left Stick Click)** | **L3 (Left Stick Click)** | **Steering Amplifier** (`SPACE` — faster lock-to-lock rate) | — |
| **RS (Right Stick Click)** | **R3 (Right Stick Click)** | Toggle **Silverstone Track Map Overlay** (`M`) | — |
| **View Button** | **Create / Touchpad** | Return to **Main Menu / Pit Garage** (`F1`) | View 20-Driver Standings (`F8`) |
| **Menu Button (`☰`)** | **Options Button** | Open **6502 Math & Silverstone Track Lab** (`F10`) | Toggle **6502 & Track Lab** (`F10`) |

### Controller Haptic Rumble
Both Xbox and PS5 controllers provide real-time force feedback for:
- **Red & White Silverstone Apex Kerbs** (sharp high-frequency buzz)
- **Grass Verges** (heavy low-frequency vibration)
- **Tyre Skids & Oversteer Spins** (modulated scrub vibration)
- **Wheel-to-Wheel Contact / Pit Wall Shunts** (strong impact jolt)

---

## 2. Authentic 1985 BBC Model B Keyboard Controls

Geoff Crammond's original 1985 BBC Micro key layout (`ProcessDrivingKeys` and `ProcessShiftedKeys`) is preserved alongside convenient modern arrow/number bindings:

### Core Driving Keys
| BBC Model B Key | Modern Alternative | Function |
|---|---|---|
| **`T`** | — | **Start Engine** (Starter Motor — must be pressed before driving!) |
| **`S`** | **`Up Arrow`** | **Throttle / Accelerate** |
| **`A`** | **`Down Arrow`** | **Brake** |
| **`L`** | **`,` (`<`)** or **`Left Arrow`** | **Steer Left** |
| **`;`** (or **`'`**) | **`.` (`>`)** or **`Right Arrow`** | **Steer Right** |
| **`SPACEBAR`** | — | **Steering Amplifier** (hold while steering for faster lock rate) |
| **`Q`** | **`W`** or **`Page Up`** | **Gear Up** (`R -> N -> 1 -> 2 -> 3 -> 4 -> 5`) |
| **`TAB`** | **`Z`**, **`Ctrl`**, or **`Page Down`** | **Gear Down** (`5 -> 4 -> 3 -> 2 -> 1 -> N -> R`) |
| **`1` – `5`** | — | Direct select **1st – 5th Gear** |
| **`N`** (or **`0`**) | — | Direct select **Neutral (`N`)** |
| **`R`** | — | Direct select **Reverse (`R`)** (when below 15 mph) |

### Shifted & Session Commands (`ProcessShiftedKeys`)
| Key Combination | Function |
|---|---|
| **`Shift + P`** or **`Escape`** | Return to **Main Menu / Pit Garage** |
| **`Shift + R`** | **Restart** Current Session / Return to Grid |
| **`Shift + A`** | Toggle **Assisted Steering** (`ON` / `OFF`) |
| **`Shift + S`** | Toggle **SN76489 Sound Effects** (`ON` / `OFF`) |
| **`P`** or **`F`** | **Freeze / Pause** Simulation |
| **`M`** | Toggle **Silverstone Circuit Minimap Overlay** |
| **`Cmd + Q`** | Quit Application |

---

## 3. BBC Function Key Strip (`F1` – `F12` or Mouse Click)

The bottom of the window displays the interactive BBC Function Key Strip (you can either press `F1`–`F12` on your keyboard or click any button with the mouse/trackpad):

- **`F1`**: Main Menu / Pits
- **`F2`**: Start **Practice Session** at Silverstone
- **`F3`**: Start **Qualifying Session** (set grid position against the 19 AI drivers)
- **`F4`**: Start **Silverstone Grand Prix Race** (20-car standing start with countdown lights)
- **`F5`**: **Wing Setup Garage** (adjust Front & Rear Wing angles `0`–`40`)
- **`F6`**: Toggle **Assisted Steering** (`ON` / `OFF`)
- **`F7`**: Toggle **Silverstone Track Map Overlay** (`ON` / `OFF`)
- **`F8`**: View **20-Driver Qualifying Grid & Race Standings**
- **`F9`**: **Restart** Current Session
- **`F10`**: Open **Mark Moxon 6502 Disassembly & Silverstone Track Lab**
- **`F11`**: Toggle **Authentic 1985 BBC 15 FPS** vs **Modern 60 FPS** timing
- **`F12`**: Toggle **Authentic BBC Mode 5 (256×248)** vs **Hi-Res Vector Mode (1024×992)**
