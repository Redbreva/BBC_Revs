# Geoff Crammond & Mark Moxon 6502-to-Python Conversion Guide
## Architectural Patterns, Fixed-Point Physics, and Lessons Learned from BBC Model B Ports

> **TARGET AUDIENCE & PURPOSE:**
> This guide records the hard-won technical lessons, mathematical patterns, and verification protocols established during the conversion and debugging of Geoffrey Crammond's *Acornsoft AVIATOR* (1983) from Mark Moxon's documented 6502 assembly disassembly (`aviator.bbcelite.com`).
> 
> It is specifically designed to prevent identical failures in the two upcoming Crammond/Moxon BBC Micro conversions:
> 1. **`Acornsoft REVS (Model B)`** (`revs.bbcelite.com` — Formula 3 vehicle dynamics, 3D track curve generation, aerodynamic wings, and tire slip models).
> 2. **`Acornsoft SENTINEL (Model B)`** (`sentinel.bbcelite.com` — 3D fractal landscape ray-casting, energy transfer economics, and boulder/tree/hyperspace mechanics).

---

## 1. The Core Philosophy of Geoff Crammond's 6502 Engines

Geoffrey Crammond's simulation codebases on the 2 MHz BBC Micro are masterpieces of computational efficiency. Operating within $32\text{ KB}$ of RAM and without floating-point hardware, Crammond achieved real-time 3D flight and racing physics using:
* **Multi-byte fixed-point arithmetic**: Variables split across `(Top, Hi, Lo, Bot)` bytes.
* **Eulerian numerical integration**: Forces rotated via 3D direction-cosine matrices and integrated into velocity and position vectors.
* **Compressed procedural tables**: Object groups, prototype track curves, and shared coordinate offsets.
* **Direct hardware matrix keyboard scanning**: Custom key-logger routines bypassing the BBC MOS 2-key rollover limit.

When porting these routines to modern high-level languages like Python (and later Rust), high-level assumptions frequently introduce subtle, catastrophic bugs. Below are the 9 fundamental pitfalls and their exact solutions.

---

## 2. The 9 Critical Conversion Pitfalls & Mathematical Solutions

### Pitfall 1: Multi-Byte Fixed-Point Arithmetic & The Double `>> 8` Shift Trap

#### The Assembly Architecture:
In 6502 assembly, positional coordinates and velocities are represented with multi-byte precision:
* **Position**: 24-bit or 32-bit: `xPlaneTop` (integer pages), `xPlaneHi` (world units), `xPlaneLo` (sub-units), `xPlaneBot` (fractional byte).
* **Velocity**: 24-bit: `xVelocityTop` (high speed / sign), `xVelocityHi` (standard velocity), `xVelocityLo` (sub-units).
* **Acceleration/Force**: 16-bit: `dxVelocityHi`, `dxVelocityLo`.

When the 6502 code executes `AdjustVelocity` and `AdjustRotation`:
1. `AdjustVelocity`: The 16-bit delta vector `(dxVelocityHi, dxVelocityLo)` is added **directly** with carry into `(xVelocityHi, xVelocityLo)`:
   $$\text{Velocity}_{\text{new}} = \text{Velocity}_{\text{old}} + \mathbf{dVelocity}$$
   *Notice: `dVelocity` is NOT divided by 256 here!*
2. `AdjustRotation`: The velocity is added with lower byte alignment to update the world coordinate:
   $$\text{xPlaneBot} = \text{xPlaneBot} + \text{xVelocityHi}$$
   $$\text{xPlaneLo} = \text{xPlaneLo} + \text{xVelocityTop} + \text{Carry}$$
   *Here, velocity is shifted down by 8 bits (division by 256) into world units.*

#### The Python Failure:
Porting authors frequently see 16-bit values and insert `>> 8` at every step:
```python
# CATASTROPHIC BUG: Double right-shift
self.z_velocity += self.dz_velocity >> 8    # 1st division by 256
self.z_plane += self.z_velocity >> 8        # 2nd division by 256
```
This divided motion by $256 \times 256 = 65,536$. At $40\text{ mph}$, position updated by less than 1 coordinate unit every 100 frames, leaving the aircraft or race car frozen stationary.

#### The Golden Rule:
1. Always trace whether 6502 `ADC` instructions align `Lo` to `Lo` (direct addition) or `Hi` to `Bot` (implicit `/ 256`).
2. In Python, use **floating-point accumulators** to preserve fractional momentum across frames:
   ```python
   # Correct 1:1 numerical integration:
   self.z_velocity_accum += self.dz_velocity * dt_scale
   self.z_velocity = int(round(self.z_velocity_accum))

   self.z_plane_accum += (self.z_velocity * dt_scale) / 256.0
   self.z_plane = int(round(self.z_plane_accum))
   ```

---

### Pitfall 2: Loop Timestep Decoupling & Modern 60 FPS Scaling

#### The Assembly Architecture:
* On the BBC Micro, the main flight/physics loop runs at approximately **$12.5\text{ Hz}$** (every 80 ms, synchronous with raster frames).
* In *Revs*, the physics loop runs at **$25\text{ Hz}$** (every 40 ms).
* Modern Python (Pygame) or Rust (eframe/winit) targets **$60\text{ FPS}$** (16.67 ms).

#### The Trap:
If you step the 6502 physics formulas at 60 FPS without scaling, everything runs $4.8\times$ too fast (fuel drains in 13 seconds, acceleration is supersonic, turns are violent). 
If you simply scale with integer integer division (`int(round(delta * (12.5 / 60.0)))`), small forces and low velocities truncate to zero every frame, creating an artificial deadzone where vehicles cannot overcome static friction.

#### The Golden Rule:
* Define a global timestep ratio: `dt_scale = (12.5 / 60.0) if not authentic_fps else 1.0`.
* Scale all integration accumulators by `dt_scale`.
* Store state variables as integers for 6502 bitwise operations, but back them with `float` accumulators to ensure zero truncation loss.

---

### Pitfall 3: Resting Attitude vs. Boundary Clamping (The Taildragger Misconception)

#### The Assembly Architecture:
In *Aviator*, `ProcessLanding Part 4` / `clan8` contains:
```assembly
LDX xRotationHi
BPL clan8           \ If xRotationHi is positive (pitch up <= 1792), skip
LDX #&EA            \ Otherwise clamp to zero pitch
JSR ResetVariable
```
The value $1792$ ($+9.84^\circ$) in the disassembly is an **upper boundary limit** (tailwheel ground contact), **NOT** a resting angle! When sitting on Runway 36, the aircraft sits **level** with $xRotation = 0$.

#### The Failure:
The port author assumed a Spitfire taildragger must sit pitched up $+9.84^\circ$ on the runway:
```python
# BUG: Forcing pitch-up on ground
target_pitch = 1792
self.x_plane_angle += (target_pitch - self.x_plane_angle) // 4
```
**Two catastrophic consequences resulted:**
1. **Empty Windshield**: The canopy viewport is only 160 pixels high ($y = 0..159$). Tilting the camera up $+9.84^\circ$ moved the projected ground horizon from $y = 96$ down to $y = 184.8$. Every runway line and tree projected below $y \ge 180$, completely off-screen.
2. **Induced Drag Lockup**: Forward velocity at pitch $+9.84^\circ$ created a downward relative airflow against the aircraft's belly ($yVelocityP = -145$). This generated $11,310$ units of aerodynamic force. When rotated into world coordinates by Matrix 2, the vector tilted backward, producing $-1933$ units of backward drag that cancelled $88\%$ of engine thrust, capping top speed at $34\text{ mph}$.

#### The Golden Rule:
* **Never infer initial resting attitudes from conditional branch limits in update loops.**
* Always verify initial resting coordinates from `NewGame`, `ResetVariables`, or track/runway spawning tables.
* Ground constraints must be **bounds clamps**, not attractors:
  ```python
  if self.on_ground and self.uc_status == 1:
      if abs(forward_speed) < 500 and self.elevator_pos <= 0:
          self.x_plane_angle = 0  # Level at rest / low-speed taxi
      else:
          self.x_plane_angle = max(0, min(1792, self.x_plane_angle))
  ```

---

### Pitfall 4: Unconditional Variable Overwrite in Ground / Surface Contact

#### The Assembly Architecture:
In 6502 `ProcessLanding Part 3`:
```assembly
LDA yVelocityTop
BPL clan12          \ If yVelocityTop >= 0 (moving upward), do not zero!
LDA #0              \ If moving downward into ground, zero out downward velocity
STA yVelocityTop
```
Downward velocity is halted by the ground, but upward velocity (lift / spring rebound) is **preserved**.

#### The Failure:
The Python port had:
```python
# BUG: Unconditional wipeout of vertical velocity on ground
if self.y_plane <= ground_level:
    self.y_plane = ground_level
    self.y_velocity = 0   # Erases upward aerodynamic lift every frame!
```
Even when the engine was running at full military power and wings generated 15,000 units of lift, the aircraft could **never take off** because its upward velocity was reset to zero every single frame before position was integrated.

#### The Golden Rule:
Surface contact normal forces must be **one-sided inequality constraints**:
```python
if self.y_plane <= ground_level:
    self.y_plane = ground_level
    self.y_plane_accum = float(ground_level)
    if self.y_velocity < 0:
        self.y_velocity = 0
        self.y_velocity_accum = 0.0
    self.on_ground = 1
```

---

### Pitfall 5: Spurious State Transitions & Startup Guard Clauses

#### The Assembly Architecture:
Aerodynamic stall detection ($zVelocityP \le |yVelocityP| \times 4$) and asymmetric wing-drop logic are only evaluated when the aircraft is **airborne** ($onGround = 0$).

#### The Failure:
At initialization, forward speed is 0. If $yPlane$ experienced a sub-pixel fluctuation above ground level ($10.001$), the stall check fired ($0 \le 0$), permanently locking the aircraft in a stall at rest!
* In *Aviator*, stall recovery requires forward speed $\ge 115\text{ mph}$ ($forwardSpeed \ge 2816$). Trapped on the runway, the aircraft could never recover.
* The stall state immediately triggered `sound.play_stall_warning()` every $0.20\text{ seconds}$ (`_synth_beep(220 Hz)`), generating the reported **"continuous ticking noise"**.

#### The Golden Rule:
All dynamic flight/racing states (stall, spin, tire skid, crash, wing drop) must have an explicit guard clause prioritizing ground status:
```python
if self.on_ground or self.y_plane <= ground_level:
    self.stalling = False
elif self.stalling:
    if (forward_speed >> 8) >= 11 and forward_speed > stall_threshold:
        self.stalling = False
else:
    if forward_speed <= stall_threshold and self.y_plane > ground_level:
        self.stalling = True
```

---

### Pitfall 6: Object Groups, Compressed Coordinates & Indirect Pointer Tables

#### The Assembly Architecture:
To conserve RAM on the BBC Micro, Geoff Crammond used **Object Groups**:
* In *Aviator*: Objects 6 to 9 are scenery groups (trees, pylons, buildings). Each group has 8 instances scattered across the world map.
* In the main object table, `X_OBJECT_HI[6..9]` and `Z_OBJECT_HI[6..9]` are **0**.
* The actual coordinates are stored in separate group tables (`X_GROUP_OBJECT_HI` and `Z_GROUP_OBJECT_HI`), unpacked at runtime by `SetObjectCoords`. Instance 0 of group 6 is the tree beside the runway at $X = 51200, Z = 20992$.

#### The Failure:
The renderer looked up `X_OBJECT_HI[obj_id]`, which evaluated to $(0, 0, 0)$ for all trees, making the runway tree and all airfield scenery invisible.

#### The Golden Rule:
* Always audit `world_data.py` / `track_data.py` for group structures and instance indices.
* Inspect `SetObjectCoords` (Aviator), `BuildTrackSegment` (Revs), or `UnpackLandscape` (Sentinel) to see how prototype objects are instantiated.
* Ensure group instances route to their dedicated coordinate tables:
  ```python
  if 6 <= obj_id <= 9:
      ox = X_GROUP_OBJECT_HI[(obj_id - 6) * 8] << 8
      oy = 0
      oz = Z_GROUP_OBJECT_HI[(obj_id - 6) * 8] << 8
  ```

---

### Pitfall 7: HUD Dial Calibrations, Needles & Screen Coordinate Trigonometry

#### The Mathematical Trap:
* In standard cartesian trigonometry: $+X$ is $0^\circ$ (right), $+Y$ is $90^\circ$ (up), $-X$ is $180^\circ$ (left), $-Y$ is $270^\circ$ (down).
* In computer graphics screens: $+Y$ points **downward**.
* Real cockpit instruments (ASI, Altimeter, Revs tachometer) sweep **clockwise**.
* In standard screen coordinates, drawing with:
  $$\text{angle} = \theta_{\text{start}} + \text{fraction} \times \Delta\theta$$
  sweeps **counter-clockwise** (backwards)!
* Sweeping clockwise requires subtracting the angular fraction:
  $$\text{angle} = \theta_{\text{start}} - \text{fraction} \times \Delta\theta$$

#### The Failure:
The Aviator Airspeed Indicator was configured as `math.radians(-135 + spd_fraction * 270)`. As the aircraft accelerated down the runway, the needle swept backwards through the bottom of the dial instead of clockwise through $100, 200, 300\text{ mph}$.

#### The Golden Rule:
* Verify dial sweep directions and min/max angular limits against authentic BBC Model B screenshots.
* Airspeed Indicator ($0\text{ to }400\text{ mph}$):
  $$\text{Airspeed} = \frac{\mathbf{zVelocityP} \times 125}{3072}$$
  $$\theta = 225^\circ - \left(\frac{\text{Airspeed}}{400.0}\right) \times 270^\circ \quad (225^\circ \to -45^\circ)$$

---

### Pitfall 8: BBC Two-Key Rollover, Matrix Key-Loggers & Control Conflicts

#### The Assembly Architecture:
The BBC Micro keyboard controller (6522 VIA) had a strict 2-key rollover limit. Crammond bypassed this by scanning OSBYTE matrix keys individually into a 16-bit table (`UpdateKeyLogger`), tracking paired keys:
* Pitch: `L` (up) / `<` (down)
* Roll: `S` (bank left) / `D` (bank right)
* Rudder: `A` (left) / `+` (right)
* Throttle: `E` (increase) / `W` (decrease)
* Engine: `T` (ignition starter)

#### The Failure:
A copy-paste error in `game.py` and `CONTROLS.md` assigned `S` to **both** Roll Left and Open Throttle, and `D` to both Roll Right and Rudder Left. Pressing `S` opened the throttle but prevented banking left.

#### The Golden Rule:
* Document the complete control matrix before writing the keyboard event handler.
* Never allow key collisions between flight surfaces and engine/system toggles.
* Support both authentic BBC Micro keys and modern ergonomic alternatives (Arrow keys, Gamepad analog sticks/triggers).

---

### Pitfall 9: BBC Mode 5 8×8 Typography, 7-Pixel Character Pitch & Column Budgeting

#### The Hardware & Architecture:
On the BBC Model B, characters are stored in ROM (Acorn MOS 1.20) as 8×8 bitmap matrices (8 bytes per glyph, where MSB is the leftmost pixel).
In BBC graphics modes:
* **Mode 5 (standard 20-column)**: Logical width is 160 pixels. At standard 8-pixel pitch, a line holds at most $160 / 8 = \mathbf{20\text{ characters}}$.
* **Mode 5 / Mode 4 Split Screens (Revs & Elite)**: Logical width is 256 pixels. At standard 8-pixel pitch, a line holds at most $256 / 8 = \mathbf{32\text{ characters}}$.

#### The Failure:
Modern desktop ports introduce telemetry strings, controller pairing banners, help prompts, and vehicle descriptors that exceed 32 columns:
* **Combined navigation prompt**: `"UP/DN + ENTER OR A/CROSS TO SELECT"` is **34 characters**. At standard 8px spacing: $34 \times 8 = 272\text{ px}$. On a 256px wide display, this overshoots the screen width by 16 pixels, truncating text off the right edge or wrapping disastrously.
* **Bluetooth gamepad identifiers**: macOS `GCController` and SDL2 report vendor names like `"DualSense Wireless Controller"` (29 chars) or `"Xbox Wireless Controller"` (24 chars). When prepended with a status prefix (e.g., `"PAD: DUALSENSE WIRELESS CONTROLLER"` = 34 chars), it spills over the screen boundary or crashes into adjacent HUD columns.
* **Compact Model B Title Screens**: In Aviator's 160-pixel Mode 5 title layout: `"SUPERMARINE SPITFIRE MK II"` is **26 characters**. At 8px pitch ($208\text{ px}$), it overflows the screen width by 48 pixels!

#### The Mathematical & Glyphic Solution:
1. **The 7-Pixel Character Pitch (`pitch = 7`)**:
   In the authentic Acorn MOS font table, almost all alphanumeric glyphs have an intrinsic body width of 5 to 6 pixels, with at least 1 pixel of empty padding.
   By shifting each glyph row byte 1 bit to the left during bitmap extraction:
   ```python
   # Align glyph body flush to x=0:
   if (row_byte << 1) & (0x80 >> x):
       base.set_at((x, y), rgba)
   ```
   and advancing the horizontal text cursor by **7 pixels** (`cx += 7 * scale`) instead of 8 pixels:
   * A 256-pixel line expands from 32 characters to **36 characters** ($256 / 7 \approx 36.57$).
   * The 34-character string `"UP/DN + ENTER OR A/CROSS TO SELECT"` now measures exactly $34 \times 7 = \mathbf{238\text{ pixels}}$, fitting comfortably inside the 252-pixel inner frame with 9 pixels of clean centering margin on each side.
   * Glyphs remain crisp, authentic, and completely legible without any visual overlapping.

2. **In 160-Pixel Displays (Aviator Title & HUD Menus)**:
   For ultra-dense lines in 160-pixel Mode 5, a **6-pixel pitch** (`char_spacing = 6`) expands capacity to **26 characters** ($160 / 6 \approx 26.6$). This allows full titles like `"SUPERMARINE SPITFIRE MK II"` ($26 \times 6 = 156\text{ px}$) to render centered across the screen without clipping.

3. **Controller Name Normalization**:
   Do not blit raw OS controller strings directly. Normalize dynamic controller strings into short, predictable tokens:
   ```python
   if controller_name:
       up = controller_name.strip().upper()
       if "DUALSENSE" in up:
           label = "DUALSENSE WIRELESS"
       elif "XBOX" in up:
           label = "XBOX WIRELESS"
       else:
           label = up.replace("CONTROLLER", "").strip()[:25]
   ```

#### The Golden Rule:
* Default to **7-pixel pitch** for BBC Mode 5 256-pixel layouts (Revs, Elite, Sentinel HUD).
* Default to **6-pixel pitch** for 160-pixel layouts (Aviator compact text).
* Reserve 8-pixel pitch exclusively for pure 40-column Mode 7 Teletext / Mode 0-2 monochrome text modes.
* Always calculate string pixel width before blitting: $\text{width} = \text{len}(\text{string}) \times \text{pitch} \le \text{viewport\_width}$.

---

## 3. Specific Guidance for the Upcoming Two Projects

### A. Specific Guidance for `Acornsoft REVS (Model B)`
1. **Track Geometry & Segment Prototypes (`revs.bbcelite.com`)**:
   * Geoff Crammond built tracks (Silverstone, Brands Hatch, Donington, Oulton Park, Snetterton) out of 3D curve prototypes (`trackSection`, `trackSegment`).
   * Curvature is stored as 8-bit rates of change (`segmentRate`). Ensure track forward vectors are integrated with float accumulators so tracks do not drift or fail to close at the finish line.
2. **Formula 3 Tire & Aerodynamic Physics**:
   * Front and rear wings produce downforce proportional to forward speed squared ($v^2$). Downforce increases tire cornering grip.
   * Do NOT use linear approximations for tire slip angles. Preserve Crammond's piecewise tire grip lookup table (`corneringGrip`).
3. **Engine Sound Synthesis (Cosworth 2.0L 4-Cylinder)**:
   * Engine pitch scales directly with engine RPM ($0..7500\text{ RPM}$).
   * Unlike Aviator's Merline XII pulse train, Revs uses an alternating pulse-width modulation scheme. Check `MakeEngineSound` in the Revs disassembly.

### B. Specific Guidance for `Acornsoft THE SENTINEL (Model B)`
1. **5-Bit Procedural Landscape Generation (`sentinel.bbcelite.com`)**:
   * The 10,000 landscapes in The Sentinel are generated deterministically using a 16-bit pseudo-random number generator seed (`landscapeSeed`).
   * Heights are 5-bit ($0..31$). Ensure the PRNG matches Crammond's Galois LFSR exactly, or landscapes will not match original BBC level codes.
2. **Ray-Casting Visibility & LOS (Line of Sight)**:
   * The Sentinel absorbs the player if it can see the square beneath the player's base.
   * Crammond's LOS routine performs an integer DDA (Digital Differential Analyzer) ray-cast across the 5-bit heightmap. Ensure ray elevation rounding matches the 6502 assembly exactly so players can hide behind terrain ridges.
3. **Energy Economics & Hyperspace Transfers**:
   * Energy units ($1\text{ energy} = 1\text{ tree}$, $2 = \text{boulder}$, $3 = \text{synth}$, $4 = \text{sentinel}$).
   * Creating a robot shell costs 3 units. Moving requires creating a shell, transferring consciousness, and absorbing the old shell.

---

## 4. Verification Protocol for All Future Ports

Before declaring any 6502-to-Python conversion ready for user testing, execute this 6-point verification checklist:

| Step | Verification Check | Passing Criteria |
|---|---|---|
| **1. Ground Zero Check** | Render frame at rest in cockpit/starting grid. | All wireframe lines (runway, track curves, horizon) visible. Pixel count $> 400$ in BBC mode, $> 1500$ in Hi-Res mode. |
| **2. Physics Acceleration** | Apply full throttle/power for 5 seconds in headless simulation. | Velocity increases smoothly into target regime ($> 70\text{ mph}$ for aircraft/racing car). Distance advances $> 500$ units. |
| **3. Ground Separation** | Initiate liftoff / suspension rebound. | Vertical velocity accumulates positively. Ground flag transitions cleanly from `1` to `0`. |
| **4. Guard Clause Audit** | Check idle state at rest with zero inputs. | `stalling == False`, `skidding == False`, `crashed == False`. No continuous alarm beeps in audio system. |
| **5. Instrument Needle Audit** | Test gauge needles at 0%, 50%, and 100% telemetry. | Needles sweep clockwise. Angles match dial face markings. |
| **6. Typography & Line-Fitting** | Audit all menus, HUD lines, and controller banners at maximum string length. | Max string width $\le$ viewport width ($256\text{ px}$ in Mode 5 / Revs / Sentinel, $160\text{ px}$ in Aviator). No truncated glyphs or screen-edge overflow. 7px pitch active for dense text. |
