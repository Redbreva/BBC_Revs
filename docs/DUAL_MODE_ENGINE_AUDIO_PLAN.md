# Dual-Mode Engine Audio Plan (Authentic BBC SN76489 vs. Hi-Res Realistic Engine Sound)

## 1. Problem Statement & Motivation
In the original 1980s BBC Model B games (*Revs*, *Aviator*), audio was produced by the Texas Instruments SN76489 sound chip. This hardware could only generate raw square waves and LFSR periodic/white noise:
- **Low RPM / Idle**: A gritty, mechanical throb that feels authentic and nostalgic.
- **High RPM / Full Throttle**: Square waves contain infinite odd harmonics ($3f, 5f, 7f, \dots$) falling off slowly at $1/n$. At high engine frequencies ($200\text{--}400\text{ Hz}$ fundamental), these harsh harmonics peak at $1.5\text{--}6\text{ kHz}$—the most sensitive frequency band for human hearing—creating an irritating, metallic "bee in a tin can" buzz.

When running the apps in **Hi-Res Mode** (`F12`), modern high-resolution graphics and anti-aliased vectors are paired with this harsh 8-bit buzzer. This plan introduces a dual-mode sound system:
1. **BBC Mode (`F12` OFF)**: Conserves the authentic 1980s SN76489 square-wave pulse synthesis.
2. **Hi-Res Mode (`F12` ON)**: Switches seamlessly to a deep, resonant, physically modelled acoustic engine sound with warm combustion pulses, exhaust manifold harmonics, and high-frequency roll-off.

---

## 2. Acoustic Modelling Specifications

### A. Acornsoft REVS (2.0L Formula 3 Racing Engine)
- **Engine Type**: Inline-4 cylinder, 4-stroke, naturally aspirated racing engine.
- **Fundamental Firing Frequency**: $f_0 = (\text{RPM} / 60) \times 2$.
  - Idle ($1,100\text{ RPM}$): $\sim 36.7\text{ Hz}$.
  - Redline ($8,600\text{ RPM}$): $\sim 286.7\text{ Hz}$.
- **Acoustic Harmonics & Timbre**:
  - $1.0 \times f_0$: Primary combustion pulse order (deep manifold resonance).
  - $2.0 \times f_0$: Twin-cam 16-valve cylinder breathing order.
  - $3.0 \times f_0$ & $4.0 \times f_0$: High-pressure exhaust manifold bark.
  - Mild intake throat modulation and low-level mechanical noise.
  - **Acoustic Low-Pass Filter**: Exponential high-frequency harmonic decay rolling off above $1.8\text{ kHz}$ to completely eliminate the harsh buzz while keeping the aggressive racing bite.

### B. Acornsoft AVIATOR (27L Rolls-Royce Merlin XII Spitfire Engine)
- **Engine Type**: 60° V12 supercharged aero engine.
- **Fundamental Firing Frequency**: $f_0 = (\text{RPM} / 60) \times 6$ (6 firing pulses per revolution).
  - Idle ($800\text{ RPM}$): $80\text{ Hz}$.
  - Max Takeoff ($3,000\text{ RPM}$): $300\text{ Hz}$.
- **Acoustic Harmonics & Timbre**:
  - Staggered bank-to-bank phase offset creating the legendary deep, throaty Merlin V12 "growl".
  - Faint, high-frequency supercharger whine component proportional to throttle/boost.
  - Airspeed-dependent low-frequency propeller wash / wind rush.
  - Heavy low-end fundamental body, warm mid-range roar, zero high-frequency square buzzing.

---

## 3. Implementation Architecture

### 1. Dual Engine Sound Banks
In `sound.py` (Python) and `sound.rs` (Rust):
- Maintain two sets of engine loop sounds across the RPM bands:
  - `_engine_bands_bbc`: The classic SN76489 square-wave loops.
  - `_engine_bands_hires`: The new acoustic multi-harmonic resonant loops.
- Both sets are pre-synthesised in memory at startup (28 bands for Revs, 32 bands for Aviator).

### 2. Runtime Switching (`set_hires_mode`)
- Expose `set_hires_mode(enabled: bool)` on `BBCSoundSystem`.
- When toggled, the active looping engine channel/player immediately cross-updates its buffer to the active band in the selected mode, preserving the current RPM pitch with zero interruption or audio clicks.

### 3. Key Handler & GUI Strip Hook
- In `game.py` and `game.rs`:
  - When `F12` is pressed or the 12th button on the Function Key Strip is clicked, toggle both `renderer.hires_mode` and `sound.set_hires_mode(...)`.

---

## 4. Rollout Strategy
1. **Revs**: Implement and test both Python and Rust editions first (fully functional codebase).
2. **Aviator**: Implement the Python sound system once ongoing bug fixes are complete.

