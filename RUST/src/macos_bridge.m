// Native macOS bridge for Acornsoft REVS (Rust Edition).
//
// - AVFAudio: plays the procedurally synthesised SN76489 sound effects (pooled
//   one-shot players) and the looping Formula 3 engine-note RPM bands.
// - GameController: polls Xbox Wireless / PS5 DualSense Bluetooth controllers and
//   maps them to the canonical SDL2 GameController layout used by the Python version.
// - CoreHaptics: controller rumble for kerbs, grass, skids and shunts.

#import <Foundation/Foundation.h>
#import <CoreHaptics/CoreHaptics.h>
#import <AVFAudio/AVFAudio.h>
#import <GameController/GameController.h>
#include <string.h>

#define MAX_SOUNDS 64
#define POOL_SIZE 3

static NSMutableArray<AVAudioPlayer *> *g_sound_pools[MAX_SOUNDS];
static int g_pool_cursor[MAX_SOUNDS];

void revs_audio_register(int sound_id, const unsigned char *wav_data, int wav_len, int looping) {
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
                [player prepareToPlay];
                [pool addObject:player];
            }
        }
        g_sound_pools[sound_id] = pool;
        g_pool_cursor[sound_id] = 0;
    }
}

void revs_audio_play(int sound_id, float volume) {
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

void revs_audio_set_volume(int sound_id, float volume) {
    if (sound_id < 0 || sound_id >= MAX_SOUNDS) {
        return;
    }
    NSMutableArray<AVAudioPlayer *> *pool = g_sound_pools[sound_id];
    for (AVAudioPlayer *player in pool) {
        player.volume = volume;
    }
}

int revs_audio_is_playing(int sound_id) {
    if (sound_id < 0 || sound_id >= MAX_SOUNDS) {
        return 0;
    }
    NSMutableArray<AVAudioPlayer *> *pool = g_sound_pools[sound_id];
    for (AVAudioPlayer *player in pool) {
        if (player.isPlaying) {
            return 1;
        }
    }
    return 0;
}

void revs_audio_stop(int sound_id) {
    if (sound_id < 0 || sound_id >= MAX_SOUNDS) {
        return;
    }
    NSMutableArray<AVAudioPlayer *> *pool = g_sound_pools[sound_id];
    for (AVAudioPlayer *player in pool) {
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
} RevsGamepadRaw;

static GCController *revs_current_controller(void) {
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

void revs_poll_gamepad(RevsGamepadRaw *out_state) {
    if (!out_state) {
        return;
    }
    memset(out_state, 0, sizeof(RevsGamepadRaw));

    @autoreleasepool {
        GCController *ctrl = revs_current_controller();
        if (!ctrl || !ctrl.extendedGamepad) {
            return;
        }
        GCExtendedGamepad *gp = ctrl.extendedGamepad;

        out_state->connected = 1;
        NSString *displayName = ctrl.vendorName ?: @"";
        if (displayName.length == 0) {
            displayName = ctrl.productCategory ?: @"Gamepad";
        }
        const char *utf8 = [displayName UTF8String];
        if (utf8) {
            strncpy(out_state->name, utf8, sizeof(out_state->name) - 1);
            out_state->name[sizeof(out_state->name) - 1] = '\0';
        }

        // Apple's thumbstick yAxis is +1 UP; SDL2 (used by the Python version) is -1 UP.
        // Negate so the Rust controller code sees the same convention as SDL2.
        out_state->lx = gp.leftThumbstick.xAxis.value;
        out_state->ly = -gp.leftThumbstick.yAxis.value;
        out_state->rx = gp.rightThumbstick.xAxis.value;
        out_state->ry = -gp.rightThumbstick.yAxis.value;
        out_state->l2 = gp.leftTrigger.value;
        out_state->r2 = gp.rightTrigger.value;

        // Canonical SDL2 GameController button indices (0..15)
        unsigned int mask = 0;
        if (gp.buttonA.isPressed) mask |= (1u << 0);   // A / Cross
        if (gp.buttonB.isPressed) mask |= (1u << 1);   // B / Circle
        if (gp.buttonX.isPressed) mask |= (1u << 2);   // X / Square
        if (gp.buttonY.isPressed) mask |= (1u << 3);   // Y / Triangle
        if (gp.buttonOptions && gp.buttonOptions.isPressed) mask |= (1u << 4); // View / Create
        if (gp.buttonHome && gp.buttonHome.isPressed) mask |= (1u << 5);       // Guide / PS
        if (gp.buttonMenu.isPressed) mask |= (1u << 6);                        // Menu / Options
        if (gp.leftThumbstickButton && gp.leftThumbstickButton.isPressed) mask |= (1u << 7);   // LS / L3
        if (gp.rightThumbstickButton && gp.rightThumbstickButton.isPressed) mask |= (1u << 8); // RS / R3
        if (gp.leftShoulder.isPressed) mask |= (1u << 9);   // LB / L1
        if (gp.rightShoulder.isPressed) mask |= (1u << 10); // RB / R1
        if (gp.dpad.up.isPressed) mask |= (1u << 11);
        if (gp.dpad.down.isPressed) mask |= (1u << 12);
        if (gp.dpad.left.isPressed) mask |= (1u << 13);
        if (gp.dpad.right.isPressed) mask |= (1u << 14);
        if (@available(macOS 11.0, *)) {
            GCControllerButtonInput *shareBtn = ctrl.physicalInputProfile.buttons[@"Button Share"];
            GCControllerButtonInput *touchpadBtn = ctrl.physicalInputProfile.buttons[@"Touchpad Button"];
            if ((shareBtn && shareBtn.isPressed) || (touchpadBtn && touchpadBtn.isPressed)) {
                mask |= (1u << 15);
            }
        }
        out_state->buttons = mask;
    }
}

static CHHapticEngine *g_haptic_engine API_AVAILABLE(macos(11.0)) = nil;
static __weak GCController *g_haptic_controller = nil;

void revs_rumble(float low_freq, float high_freq, int duration_ms) {
    if (@available(macOS 11.0, *)) {
        @autoreleasepool {
            GCController *ctrl = revs_current_controller();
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
