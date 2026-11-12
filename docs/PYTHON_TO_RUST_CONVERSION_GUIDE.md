# Acornsoft (BBC Model B) Python-to-Rust Conversion Guide

> **INSTRUCTIONS FOR AI AGENTS:**
> This document contains the complete architecture, scaffolding, macOS Objective-C bridge (`AVFAudio` + `GameController`), dual-mode renderer (`256×248` BBC framebuffer + `1024×992` Hi-Res vector mode), BBC MOS 8×8 bitmap font, clickable BBC function key strip, and `.app` packaging pattern used in **`Acornsoft ELITE (Model B)/RUST`**.
>
> **To save time and credits when converting another Acornsoft game from Python to Rust:**
> 1. **Do NOT re-read the Elite codebase** to rediscover how windowing, audio, gamepads, fonts, or `.app` bundles work — copy the templates in this guide directly.
> 2. Read **only** the target game's `PYTHON/` source files to understand its game-specific state, physics, track/world data, HUD, and menus.
> 3. Follow the 1-to-1 module mapping and checklist below.

---

## 1. Folder & Module Mapping

Each Acornsoft project folder (`Acornsoft <TITLE> (Model B)/`) holds two sibling implementations:

```text
Acornsoft <TITLE> (Model B)/
├── .venv/                             # Shared or local Python virtual environment
├── PYTHON_TO_RUST_CONVERSION_GUIDE.md # (Reference in Elite folder)
├── PYTHON/                            # Reference Python/Pygame implementation
│   ├── main.py
│   ├── Launch <App Name>.command
│   ├── <App Name>.app/
│   └── <pkg>/
│       ├── game.py                    # Main loop, input dispatch, state machine
│       ├── renderer.py                # Dual-mode (BBC framebuffer + Hi-Res) renderer
│       ├── key_strip.py               # 12-button clickable BBC Function Key strip
│       ├── controller.py              # Xbox / PS5 DualSense + Keyboard input
│       ├── sound.py                   # Procedural BBC SN76489 sound synthesiser
│       ├── font.py                    # BBC MOS 1.20 8x8 bitmap font
│       └── ...                        # Game-specific modules (physics, track, AI, saves)
└── RUST/                              # Native macOS Rust port (zero runtime deps)
    ├── .gitignore                     # Contains: /target/
    ├── Cargo.toml
    ├── Cargo.lock
    ├── build.rs                       # Compiles src/macos_bridge.m + links Apple frameworks
    ├── README.md
    ├── Launch <App Name>.command      # Executable zsh launcher
    ├── <App Name>.app/                # Native macOS app bundle wrapping the release binary
    │   └── Contents/
    │       ├── Info.plist
    │       └── MacOS/
    │           └── <bin_name>
    ├── saves/                         # JSON saves (100% compatible with PYTHON/saves/)
    └── src/
        ├── main.rs                    # eframe entrypoint, sRGB window colour space, unit tests
        ├── macos_bridge.m             # Objective-C bridge: AVAudioPlayer pools + GCController
        ├── game.rs                    # eframe::App implementation, state machine, menus, Lab
        ├── renderer.rs                # PixelBuffer (BBC mode) + egui::Painter (Hi-Res mode)
        ├── key_strip.rs               # 12-button BBC Function Key strip
        ├── controller.rs              # FFI gamepad polling + egui keyboard state
        ├── sound.rs                   # Procedural 16-bit 22050 Hz WAV synth -> AVAudioPlayer
        ├── font.rs                    # BBC MOS 1.20 8x8 glyph table
        └── ...                        # Game-specific modules (ported 1:1 from PYTHON/<pkg>/)
```

---

## 2. Exact `Cargo.toml` & `build.rs`

Reuse the exact crate versions below so Cargo can build from the local `~/.cargo` cache (including `--offline` once `Cargo.lock` is copied or generated).

### `RUST/Cargo.toml`
```toml
[package]
name = "bbc_<game>"
version = "1.0.0"
edition = "2021"
description = "Acornsoft <GAME> (1984 BBC Model B Edition) - Native Rust Edition"

[dependencies]
eframe = { version = "0.36", default-features = false, features = ["default_fonts", "glow"] }
serde = { version = "1.0", features = ["derive"] }
serde_json = "1.0"
fastrand = "2.3"
raw-window-handle = "0.6"

[target.'cfg(target_os = "macos")'.dependencies]
objc2-app-kit = { version = "0.3", default-features = false, features = ["std", "NSColorSpace", "NSResponder", "NSView", "NSWindow"] }

[build-dependencies]
cc = "1.2"

[profile.release]
lto = true
codegen-units = 1
strip = true
```

> **Tip:** Copy `Acornsoft ELITE (Model B)/RUST/Cargo.lock` into the new `RUST/` folder and update only the root `[[package]] name = "bbc_<game>"` entry — this avoids any network resolution and lets `cargo build --release --offline` work immediately inside the sandbox.

### `RUST/build.rs`
```rust
fn main() {
    #[cfg(target_os = "macos")]
    {
        println!("cargo:rerun-if-changed=src/macos_bridge.m");
        cc::Build::new()
            .file("src/macos_bridge.m")
            .flag("-fobjc-arc")
            .flag("-Wno-deprecated-declarations")
            .compile("macos_bridge");
        println!("cargo:rustc-link-lib=framework=Foundation");
        println!("cargo:rustc-link-lib=framework=AVFAudio");
        println!("cargo:rustc-link-lib=framework=GameController");
        println!("cargo:rustc-link-lib=framework=CoreHaptics");
    }
}
```

---

## 3. Native macOS Audio, Looping Engine & Gamepad/Haptics Bridge (`src/macos_bridge.m`)

Rather than pulling in heavy third-party audio (`cpal`/`rodio`) or gamepad (`gilrs`/`sdl2`) crates that have build or permission quirks on macOS, all Acornsoft Rust ports use a tiny Objective-C file compiled by `cc`:

- **Audio (`AVFAudio.framework`)**: Pre-allocates a rotating pool of `AVAudioPlayer` instances per sound ID from in-memory WAV bytes (`NSData`) for zero-latency polyphonic playback, plus optional seamless looping (`looping = 1`, `player.numberOfLoops = -1`) and live volume control for continuous engine/thruster notes.
- **Gamepad (`GameController.framework`)**: Polls `GCController` / `GCExtendedGamepad` (supports Xbox Wireless and Sony PS5 DualSense over Bluetooth or USB with automatic hot-plugging).
- **Haptics (`CoreHaptics.framework`)**: Drives controller rumble via `CHHapticEngine`.

### `RUST/src/macos_bridge.m`
```objc
#import <Foundation/Foundation.h>
#import <CoreHaptics/CoreHaptics.h>
#import <AVFAudio/AVFAudio.h>
#import <GameController/GameController.h>
#include <string.h>

#define MAX_SOUNDS 64
#define POOL_SIZE 3

static NSMutableArray<AVAudioPlayer *> *g_sound_pools[MAX_SOUNDS];
static int g_pool_cursor[MAX_SOUNDS];

void bbc_audio_register(int sound_id, const unsigned char *wav_data, int wav_len, int looping) {
    if (sound_id < 0 || sound_id >= MAX_SOUNDS || !wav_data || wav_len <= 0) {
        return;
    }
    @autoreleasepool {
        NSData *data = [NSData dataWithBytes:wav_data length:(NSUInteger)wav_len];
        int count = looping ? 1 : POOL_SIZE;
        NSMutableArray<AVAudioPlayer *> *pool = [NSMutableArray arrayWithCapacity:(NSUInteger)count];
        for (int i = 0; i < count; i++) {
            NSError *err = nil;
            AVAudioPlayer *player = [[AVAudioPlayer alloc] initWithData:data error:&err];
            if (player && !err) {
                player.numberOfLoops = looping ? -1 : 0;
                player.volume = 0.55f;
                [player prepareToPlay];
                [pool addObject:player];
            }
        }
        g_sound_pools[sound_id] = pool;
        g_pool_cursor[sound_id] = 0;
    }
}

void bbc_audio_play(int sound_id, float volume) {
    if (sound_id < 0 || sound_id >= MAX_SOUNDS) {
        return;
    }
    @autoreleasepool {
        NSMutableArray<AVAudioPlayer *> *pool = g_sound_pools[sound_id];
        if (!pool || pool.count == 0) {
            return;
        }
        int idx = g_pool_cursor[sound_id] % (int)pool.count;
        g_pool_cursor[sound_id] = (idx + 1) % (int)pool.count;
        AVAudioPlayer *player = pool[(NSUInteger)idx];
        if (player.isPlaying) {
            [player stop];
        }
        player.volume = volume;
        player.currentTime = 0.0;
        [player play];
    }
}

void bbc_audio_set_volume(int sound_id, float volume) {
    if (sound_id < 0 || sound_id >= MAX_SOUNDS) {
        return;
    }
    for (AVAudioPlayer *player in g_sound_pools[sound_id]) {
        player.volume = volume;
    }
}

int bbc_audio_is_playing(int sound_id) {
    if (sound_id < 0 || sound_id >= MAX_SOUNDS) {
        return 0;
    }
    for (AVAudioPlayer *player in g_sound_pools[sound_id]) {
        if (player.isPlaying) {
            return 1;
        }
    }
    return 0;
}

void bbc_audio_stop(int sound_id) {
    if (sound_id < 0 || sound_id >= MAX_SOUNDS) {
        return;
    }
    for (AVAudioPlayer *player in g_sound_pools[sound_id]) {
        if (player.isPlaying) {
            [player stop];
        }
        player.currentTime = 0.0;
    }
}

typedef struct {
    int connected;
    char name[64];
    float lx;
    float ly;
    float rx;
    float ry;
    float l2;
    float r2;
    unsigned int buttons;
} BbcGamepadRaw;

static GCController *bbc_current_controller(void) {
    static dispatch_once_t onceToken;
    dispatch_once(&onceToken, ^{
        if (@available(macOS 11.3, *)) {
            GCController.shouldMonitorBackgroundEvents = YES;
        }
        [GCController startWirelessControllerDiscoveryWithCompletionHandler:nil];
    });

    if (@available(macOS 11.0, *)) {
        if (GCController.current && GCController.current.extendedGamepad) {
            return GCController.current;
        }
    }
    for (GCController *c in [GCController controllers]) {
        if (c.extendedGamepad) {
            return c;
        }
    }
    return nil;
}

void bbc_poll_gamepad(BbcGamepadRaw *out_state) {
    if (!out_state) {
        return;
    }
    memset(out_state, 0, sizeof(BbcGamepadRaw));

    @autoreleasepool {
        GCController *ctrl = bbc_current_controller();
        if (!ctrl || !ctrl.extendedGamepad) {
            return;
        }
        GCExtendedGamepad *gp = ctrl.extendedGamepad;

        out_state->connected = 1;
        NSString *vname = ctrl.vendorName ?: @"";
        NSString *cat = ctrl.productCategory ?: @"";
        NSString *displayName = vname;
        if (displayName.length == 0) {
            displayName = cat.length > 0 ? cat : @"Gamepad";
        } else if ([cat rangeOfString:@"Xbox" options:NSCaseInsensitiveSearch].location != NSNotFound &&
                   [displayName rangeOfString:@"Xbox" options:NSCaseInsensitiveSearch].location == NSNotFound) {
            displayName = [NSString stringWithFormat:@"%@ (%@)", displayName, cat];
        }
        const char *utf8 = [displayName UTF8String];
        if (utf8) {
            strncpy(out_state->name, utf8, sizeof(out_state->name) - 1);
            out_state->name[sizeof(out_state->name) - 1] = '\0';
        }

        // In Apple's GCExtendedGamepad, thumbstick yAxis is +1 UP, -1 DOWN.
        // We negate yAxis here so ly matches SDL2/Pygame (-1 UP, +1 DOWN).
        out_state->lx = gp.leftThumbstick.xAxis.value;
        out_state->ly = -gp.leftThumbstick.yAxis.value;
        out_state->rx = gp.rightThumbstick.xAxis.value;
        out_state->ry = -gp.rightThumbstick.yAxis.value;
        out_state->l2 = gp.leftTrigger.value;
        out_state->r2 = gp.rightTrigger.value;

        unsigned int mask = 0;
        if (gp.buttonA.isPressed) mask |= (1u << 0);  // 0: Xbox A / PS5 Cross (X)
        if (gp.buttonB.isPressed) mask |= (1u << 1);  // 1: Xbox B / PS5 Circle (O)
        if (gp.buttonX.isPressed) mask |= (1u << 2);  // 2: Xbox X / PS5 Square
        if (gp.buttonY.isPressed) mask |= (1u << 3);  // 3: Xbox Y / PS5 Triangle
        if (gp.buttonOptions && gp.buttonOptions.isPressed) mask |= (1u << 4); // 4: Xbox View / PS5 Create
        if (gp.buttonHome && gp.buttonHome.isPressed) mask |= (1u << 5);       // 5: Xbox Guide / PS5 PS
        if (gp.buttonMenu.isPressed) mask |= (1u << 6);                        // 6: Xbox Menu / PS5 Options (Lab)
        if (gp.leftThumbstickButton && gp.leftThumbstickButton.isPressed) mask |= (1u << 7);  // 7: LS / L3
        if (gp.rightThumbstickButton && gp.rightThumbstickButton.isPressed) mask |= (1u << 8); // 8: RS / R3
        if (gp.leftShoulder.isPressed) mask |= (1u << 9);   // 9: LB / L1
        if (gp.rightShoulder.isPressed) mask |= (1u << 10); // 10: RB / R1
        if (gp.dpad.up.isPressed) mask |= (1u << 11);       // 11: D-Pad Up
        if (gp.dpad.down.isPressed) mask |= (1u << 12);     // 12: D-Pad Down
        if (gp.dpad.left.isPressed) mask |= (1u << 13);     // 13: D-Pad Left
        if (gp.dpad.right.isPressed) mask |= (1u << 14);    // 14: D-Pad Right
        if (@available(macOS 11.0, *)) {
            GCControllerButtonInput *shareBtn = ctrl.physicalInputProfile.buttons[@"Button Share"];
            GCControllerButtonInput *touchpadBtn = ctrl.physicalInputProfile.buttons[@"Touchpad Button"];
            if ((shareBtn && shareBtn.isPressed) || (touchpadBtn && touchpadBtn.isPressed)) {
                mask |= (1u << 15); // 15: Share / Touchpad Click
            }
        }

        out_state->buttons = mask;
    }
}

static CHHapticEngine *g_haptic_engine API_AVAILABLE(macos(11.0)) = nil;
static __weak GCController *g_haptic_controller = nil;

void bbc_rumble(float low_freq, float high_freq, int duration_ms) {
    if (@available(macOS 11.0, *)) {
        @autoreleasepool {
            GCController *ctrl = bbc_current_controller();
            if (!ctrl || !ctrl.haptics) {
                return;
            }
            if (g_haptic_engine == nil || g_haptic_controller != ctrl) {
                g_haptic_engine = [ctrl.haptics createEngineWithLocality:GCHapticsLocalityDefault];
                g_haptic_controller = ctrl;
                if (g_haptic_engine == nil) {
                    return;
                }
                g_haptic_engine.stoppedHandler = ^(__unused CHHapticEngineStoppedReason reason) {
                    g_haptic_engine = nil;
                };
                NSError *startErr = nil;
                if (![g_haptic_engine startAndReturnError:&startErr]) {
                    g_haptic_engine = nil;
                    return;
                }
            }

            float lo = MAX(0.0f, MIN(1.0f, low_freq));
            float hi = MAX(0.0f, MIN(1.0f, high_freq));
            float intensity = MAX(lo, hi);
            float sharpness = (lo + hi) > 0.001f ? hi / (lo + hi) : 0.5f;
            NSTimeInterval duration = MAX(0.01, duration_ms / 1000.0);

            CHHapticEventParameter *pI = [[CHHapticEventParameter alloc]
                initWithParameterID:CHHapticEventParameterIDHapticIntensity value:intensity];
            CHHapticEventParameter *pS = [[CHHapticEventParameter alloc]
                initWithParameterID:CHHapticEventParameterIDHapticSharpness value:sharpness];
            CHHapticEvent *ev = [[CHHapticEvent alloc] initWithEventType:CHHapticEventTypeHapticContinuous
                                                              parameters:@[pI, pS]
                                                            relativeTime:0
                                                                duration:duration];
            NSError *err = nil;
            CHHapticPattern *pattern = [[CHHapticPattern alloc] initWithEvents:@[ev] parameters:@[] error:&err];
            if (!pattern || err) {
                return;
            }
            id<CHHapticPatternPlayer> player = [g_haptic_engine createPlayerWithPattern:pattern error:&err];
            if (!player || err) {
                g_haptic_engine = nil;
                return;
            }
            [player startAtTime:CHHapticTimeImmediate error:nil];
        }
    }
}
```

---

## 4. `src/main.rs`: Window Setup, sRGB Colour Space, Menlo Bold Font & Base Dir Resolution

Three critical details in `src/main.rs`:
1. **`use_srgb_colour_space`**: By default on macOS P3 displays, `winit`/`eframe` OpenGL surfaces can appear slightly desaturated compared to SDL2/Pygame unless `NSWindow.setColorSpace(NSColorSpace::sRGBColorSpace())` is set on startup.
2. **`setup_custom_fonts` (Menlo Bold for Hi-Res Mode)**: Python's Hi-Res mode uses macOS system **Menlo Bold** (`pygame.font.SysFont(["menlo", ...], 19, bold=True)`), which produces an exact string width/height of `132×23 px` for `"LAP 2:30.69"`. If Rust falls back to `egui`'s built-in unbolded monospace font at `22.0 * s`, strings render wider (`145.7 px`) and unbolded. Loading `/System/Library/Fonts/Menlo.ttc` at **face index `2` (Menlo Bold)** into `FontFamily::Monospace` and using `FontId::new(20.0 * s, FontFamily::Monospace)` in `draw_text_dual` produces `[132.4, 23.0]`, matching Python pixel-for-pixel in bold face.
3. **`resolve_base_dir`**: Detects whether the binary is launched from inside `<App Name>.app/Contents/MacOS/<bin>`, `target/release/<bin>`, or via `cargo run`, and resolves the `RUST/` project folder so `saves/` or config files are always found.

```rust
#[cfg(target_os = "macos")]
fn use_srgb_colour_space(cc: &eframe::CreationContext<'_>) {
    use objc2_app_kit::{NSColorSpace, NSView};
    use raw_window_handle::{HasWindowHandle, RawWindowHandle};

    let Ok(handle) = cc.window_handle() else { return };
    let RawWindowHandle::AppKit(appkit) = handle.as_raw() else { return };
    let view: &NSView = unsafe { appkit.ns_view.cast().as_ref() };
    if let Some(window) = view.window() {
        window.setColorSpace(Some(&NSColorSpace::sRGBColorSpace()));
    }
}

fn setup_custom_fonts(ctx: &egui::Context) {
    let mut fonts = egui::FontDefinitions::default();
    let candidates: &[(&str, u32)] = &[
        ("/System/Library/Fonts/Menlo.ttc", 2), // Face index 2 is Menlo Bold on macOS
        ("/System/Library/Fonts/Monaco.ttf", 0),
        ("/System/Library/Fonts/SFNSMono.ttf", 0),
        ("/Library/Fonts/SFNSMono.ttf", 0),
    ];
    for (path, font_index) in candidates {
        if let Ok(bytes) = std::fs::read(path) {
            let mut data = egui::FontData::from_owned(bytes);
            data.index = *font_index;
            fonts.font_data.insert("mac_hires_mono".to_owned(), data.into());
            fonts
                .families
                .entry(egui::FontFamily::Monospace)
                .or_default()
                .insert(0, "mac_hires_mono".to_owned());
            break;
        }
    }
    ctx.set_fonts(fonts);
}

fn resolve_base_dir() -> PathBuf {
    if let Ok(exe) = std::env::current_exe() {
        if let Some(macos_dir) = exe.parent() {
            // Running inside <App>.app/Contents/MacOS/<bin> -> return parent of <App>.app
            if macos_dir.ends_with("Contents/MacOS") {
                if let Some(app_dir) = macos_dir.parent().and_then(|p| p.parent()) {
                    if let Some(project_dir) = app_dir.parent() {
                        return project_dir.to_path_buf();
                    }
                }
            }
            // Running from target/release/<bin> -> check if Cargo.toml is 2 levels up
            if let Some(root) = macos_dir.parent().and_then(|p| p.parent()) {
                if root.join("Cargo.toml").exists() {
                    return root.to_path_buf();
                }
            }
        }
    }
    std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."))
}

fn main() -> eframe::Result {
    let base_dir = resolve_base_dir();
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_title("Acornsoft <GAME> (1984 BBC Model B Edition)")
            .with_inner_size([1024.0, 1056.0]) // 1024x992 game + 64px function key strip
            .with_min_inner_size([512.0, 528.0])
            .with_icon(egui::IconData::default()),
        ..Default::default()
    };

    eframe::run_native(
        "Acornsoft <GAME> (1984 BBC Model B Edition)",
        options,
        Box::new(move |cc| {
            #[cfg(target_os = "macos")]
            use_srgb_colour_space(cc);

            setup_custom_fonts(&cc.egui_ctx);

            // Remove default egui window margins so our canvas fills the entire viewport
            cc.egui_ctx.all_styles_mut(|style| {
                style.spacing.window_margin = egui::Margin::ZERO;
            });

            Ok(Box::new(GameApp::new(base_dir)))
        }),
    )
}
```

---

## 5. `eframe 0.36` & Font Layout Gotchas (Read Before Writing `game.rs` & `renderer.rs`)

### A. `eframe 0.36` API Changes
`eframe 0.36` / `egui 0.36` has several API changes compared to older `0.27–0.30` versions that AI models often hallucinate:

1. **`eframe::App` trait method is `ui`, NOT `update`:**
   ```rust
   impl eframe::App for MyGame {
       fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
           let ctx = ui.ctx().clone();
           // ...
       }
   }
   ```
2. **`painter.rect_stroke` requires 4 arguments (`StrokeKind` at the end):**
   ```rust
   use eframe::egui::{CornerRadius, Stroke, StrokeKind};
   painter.rect_stroke(rect, CornerRadius::ZERO, Stroke::new(1.0, col), StrokeKind::Inside);
   ```
3. **`Rounding` is now `CornerRadius`:**
   Use `CornerRadius::ZERO` or `CornerRadius::same(radius_u8)` (takes `u8`, not `f32`).
4. **`ColorImage` construction requires `source_size`:**
   ```rust
   let img = egui::ColorImage {
       size: [w, h],
       source_size: egui::vec2(w as f32, h as f32),
       pixels,
   };
   ```

### B. BBC Mode Font Pitch (`pitch = 7` + 1-Bit Left Shift) vs. 8-Pixel Pitch
Always check `PYTHON/<pkg>/font.py` in the game being converted!
- When the Python `BBCBitmapFont` uses a **7-pixel horizontal advance** (`pitch = 7`) and shifts glyph bytes left by 1 bit (`row_byte << 1`), a 34-character string like `"GEOFFREY J. CRAMMOND (SILVERSTONE)"` is `34 × 7 = 238 px` wide (fitting comfortably centered inside a `240 px` title box).
- If Rust advances by `cx += 8` without shifting `row_byte << 1`, that same 34-character string becomes `34 × 8 = 272 px` wide and overflows both edges of the `256 px` BBC screen!
- Use the following `PixelBuffer::draw_text` implementation to match Python's 7 px compact BBC font layout:
  ```rust
  pub fn draw_text(&mut self, text: &str, mut x: i32, y: i32, col: (u8, u8, u8), center_x: bool) {
      let char_count = text.chars().count() as i32;
      let pitch = 7; // Or 8 only if the Python game's font.py explicitly advances by 8
      if center_x {
          x -= (char_count * pitch) / 2;
      }
      let mut cx = x;
      for ch in text.chars() {
          if ch != ' ' {
              let rows = bbc_glyph_8x8(ch);
              for (ry, &row_byte) in rows.iter().enumerate() {
                  if row_byte == 0 {
                      continue;
                  }
                  // Shift left 1 bit so glyph sits flush on col 0 with a 1px gap on col 6
                  let shifted = if pitch == 7 { row_byte << 1 } else { row_byte };
                  for rx in 0..8 {
                      if (shifted & (0x80 >> rx)) != 0 {
                          self.set_at(cx + rx, y + ry as i32, col);
                      }
                  }
              }
          }
          cx += pitch;
      }
  }
  ```

### C. Hi-Res Mode Font Size & Weight (`20.0 * s` with Menlo Bold)
With `setup_custom_fonts` registered in `src/main.rs` (loading `/System/Library/Fonts/Menlo.ttc` face index `2`), configure `draw_text_dual` to use `FontId::new(20.0 * s, FontFamily::Monospace)` so that Hi-Res text matches Python's `SysFont("menlo", 19, bold=True)` width, height, and weight pixel-for-pixel.

---

## 6. Dual-Mode Renderer Pattern (`src/renderer.rs`)

All Acornsoft conversions support **two live-toggleable graphics modes (`F12`)**:
1. **Authentic 1984 BBC Mode (`hires_mode == false`)**:
   - Draws into a software `PixelBuffer` (`256×248` or `256×256` RGB tuple array) using integer Bresenham lines, pixel polygons/scanlines, and the BBC MOS bitmap font (`src/font.rs`).
   - At the end of the frame, `present_bbc_framebuffer(ctx, painter, game_rect)` expands each logical pixel into a `4×4` block in an `egui::ColorImage` (`1024×992`), applying optional CRT scanlines (`dy == 0` darkened to `(12, 12, 12)`) and phosphor monitor tint (`CLASSIC`, `GREEN`, `AMBER`), and blits the texture into `game_rect`.
2. **Native High-Resolution Vector Mode (`hires_mode == true`)**:
   - Bypasses the software pixel buffer and renders directly into `game_rect` via `egui::Painter` at `4×` coordinate scale (`1024×992` logical space scaled by `s = game_rect.width() / 1024.0`), using anti-aliased OpenGL lines/shapes and `FontFamily::Monospace` (Menlo Bold).

### Dual-Mode Helper Methods
By writing small `*_dual` helpers on `BBCRenderer`, almost all HUD, menu, and viewport drawing code is written **once** in `256×248` BBC logical coordinates:

```rust
#[inline]
fn map_pt(&self, game_rect: Rect, hx: f32, hy: f32) -> Pos2 {
    let s = game_rect.width() / Self::HI_W; // HI_W = 1024.0
    Pos2::new(game_rect.left() + hx * s, game_rect.top() + hy * s)
}

fn draw_line_dual(
    &mut self,
    painter: &egui::Painter,
    game_rect: Rect,
    x0: f32,
    y0: f32,
    x1: f32,
    y1: f32,
    col: (u8, u8, u8),
    stroke_w: f32,
) {
    if self.hires_mode {
        let s = game_rect.width() / Self::HI_W;
        let p0 = self.map_pt(game_rect, x0 * 4.0, y0 * 4.0);
        let p1 = self.map_pt(game_rect, x1 * 4.0, y1 * 4.0);
        painter.line_segment([p0, p1], Stroke::new((stroke_w * 4.0 * s).max(1.0), self.tint_rgb(col)));
    } else {
        self.fb.draw_line(x0.round() as i32, y0.round() as i32, x1.round() as i32, y1.round() as i32, col);
    }
}

fn draw_text_dual(
    &mut self,
    painter: &egui::Painter,
    game_rect: Rect,
    text: &str,
    x: i32,
    y: i32,
    col: (u8, u8, u8),
    center_x: bool,
) {
    if self.hires_mode {
        let s = game_rect.width() / Self::HI_W;
        let font = FontId::new(20.0 * s, FontFamily::Monospace); // Matches Python Menlo Bold 19pt
        let c32 = self.tint_rgb(col);
        let pos = self.map_pt(game_rect, (x as f32) * 4.0, (y as f32) * 4.0);
        let align = if center_x { Align2::CENTER_TOP } else { Align2::LEFT_TOP };
        painter.text(pos, align, text, font, c32);
    } else {
        self.fb.draw_text(text, x, y, col, center_x);
    }
}
```

### Reusable Files to Copy Directly from `Acornsoft ELITE (Model B)/RUST/src/`
- **`src/font.rs`**: Copy unchanged (contains the full ASCII `32..=126` BBC MOS 1.20 `8×8` glyph bitmap table).
- **`src/sound.rs`**: Copy `BBCSoundSystem`, `pcm_to_wav`, `synth_sweep`, and `synth_noise`, then adjust `build_all_sounds()` to match the target game's `PYTHON/<pkg>/sound.py` sound table.
- **`src/key_strip.rs`**: Copy `FunctionKeyStrip` and adjust `get_button_specs()` and `get_active_button_idx()` to match the target game's function keys (`F0`–`F9`, `TAB: Lab`, `F12: Hi-Res / BBC Mode`).

---

## 7. Window Layout & Function Key Strip Integration (`src/game.rs`)

In `eframe::App::ui`, compute the aspect-ratio-locked `game_rect` (`1024×992`) and `strip_rect` (`1024×64`) centered inside the window:

```rust
let win_rect = ui.max_rect();
ui.painter().rect_filled(win_rect, 0.0, Color32::BLACK);

let strip_h = if self.show_key_strip {
    FunctionKeyStrip::STRIP_HEIGHT // 64.0
} else {
    0.0
};
let logical_w = 1024.0;
let logical_h = 992.0 + strip_h;
let scale = (win_rect.width() / logical_w)
    .min(win_rect.height() / logical_h)
    .max(0.1);

let target_w = logical_w * scale;
let target_h = logical_h * scale;
let ox = win_rect.left() + (win_rect.width() - target_w) * 0.5;
let oy = win_rect.top() + (win_rect.height() - target_h) * 0.5;

let game_rect = Rect::from_min_size(Pos2::new(ox, oy), egui::vec2(1024.0 * scale, 992.0 * scale));
let strip_rect = Rect::from_min_size(
    Pos2::new(ox, oy + 992.0 * scale),
    egui::vec2(1024.0 * scale, strip_h * scale),
);
```

And at the end of `ui()`:
```rust
let target_fps = if self.authentic_bbc_fps { 15 } else { 60 };
ctx.request_repaint_after(Duration::from_millis(1000 / target_fps));
```

---

## 8. Packaging the Native macOS `.app` Bundle & `.command` Launcher

Every `RUST/` port ships with both a double-clickable `.app` bundle and a `Launch <App Name>.command` script in `RUST/`.

### 1. Build & Copy Binary into `<App Name>.app`
```bash
cd "Acornsoft <TITLE> (Model B)/RUST"
cargo build --release --offline
mkdir -p "<App Name>.app/Contents/MacOS"
cp "target/release/<bin_name>" "<App Name>.app/Contents/MacOS/<bin_name>"
chmod +x "<App Name>.app/Contents/MacOS/<bin_name>"
codesign --force --deep --sign - "<App Name>.app"
```

### 2. `<App Name>.app/Contents/Info.plist`
```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleExecutable</key>
    <string><bin_name></string>
    <key>CFBundleIdentifier</key>
    <string>uk.co.redbreva.<game>.rust</string>
    <key>CFBundleName</key>
    <string><App Name> (Rust)</string>
    <key>CFBundleDisplayName</key>
    <string><App Name> (1984 Rust)</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0.0</string>
    <key>NSHighResolutionCapable</key>
    <true/>
</dict>
</plist>
```

### 3. `RUST/Launch <App Name>.command` (`chmod +x`)
```zsh
#!/bin/zsh
cd "$(dirname "$0")"
if [[ -x "./<App Name>.app/Contents/MacOS/<bin_name>" ]]; then
    exec "./<App Name>.app/Contents/MacOS/<bin_name>"
elif [[ -x "./target/release/<bin_name>" ]]; then
    exec "./target/release/<bin_name>"
else
    cargo run --release --offline
fi
```

---

## 9. Step-by-Step Workflow for Converting a New Acornsoft App

1. **Inspect only the target game's `PYTHON/` directory**:
   - Read `PYTHON/main.py` and the files in `PYTHON/<pkg>/` to list all modules, data structures, constants, and key/button bindings.
2. **Create `RUST/` scaffolding**:
   - Create `RUST/.gitignore` (`/target/`), `RUST/Cargo.toml`, and `RUST/build.rs` from Section 2.
   - Copy `Cargo.lock` from `Acornsoft ELITE (Model B)/RUST/Cargo.lock` and rename the root package entry to match `[package] name` in `Cargo.toml`.
   - Copy `src/macos_bridge.m` (Section 3) and `src/font.rs` from Elite.
3. **Port Core Infrastructure (`sound.rs`, `controller.rs`, `key_strip.rs`)**:
   - Adapt `sound.rs` with the target game's sound effects.
   - Adapt `controller.rs` with the target game's continuous controls (steering/roll/pitch/throttle/brakes) and button mappings.
   - Adapt `key_strip.rs` with the target game's 12 function key labels (ensuring `F12` displays `"BBC Mode"` when `hires_mode` is true and `"Hi-Res"` when `hires_mode` is false).
4. **Port Simulation & Domain Modules**:
   - Translate the pure math, physics, track/world generators, AI, and state structs from Python to idiomatic Rust (`serde::Serialize` / `Deserialize` for any save/profile files so JSON saves remain 100% compatible with `PYTHON/saves/`).
5. **Port `renderer.rs` and `game.rs`**:
   - Implement both BBC Mode (`PixelBuffer` 256×248) and Native Hi-Res Vector Mode (`1024×992` `egui::Painter`) with `F12` toggle, CRT phosphor modes (`CLASSIC`, `GREEN`, `AMBER`), and the `TAB` / `Options` Experimentation Lab.
6. **Write Unit Tests in `src/main.rs` & Package**:
   - Add unit tests verifying world/track data, physics steps, and save/load round-trips.
   - Run `cargo test --offline` and `cargo build --release --offline`.
   - Create `<App Name>.app`, `Info.plist`, and `Launch <App Name>.command`, and ad-hoc codesign the `.app` bundle.

