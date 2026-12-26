import AVFoundation
import BBCController
import GameController
import RevsCore

/// The sound: the BBC's sound chip (and the Hi-Res engine) played through
/// AVAudioEngine, one sample at a time as the Rust version's output stream did.
/// Each track gets a fresh sound state; between tracks there is none, so
/// nothing carries on sounding in the menus.
final class Audio {
    private let lock = NSLock()
    private var state: BbcSoundState?
    private let rivals = RivalMix()
    private let engine = AVAudioEngine()
    private var started = false
    /// F3: the sound chip carries on, unheard
    private var silent = false
    var muted: Bool {
        get { lock.lock(); defer { lock.unlock() }; return silent }
        set { lock.lock(); silent = newValue; lock.unlock() }
    }

    init() {
        let out = engine.outputNode.outputFormat(forBus: 0)
        let rate = out.sampleRate > 0 ? out.sampleRate : 48000
        guard let format = AVAudioFormat(standardFormatWithSampleRate: rate, channels: 2) else { return }
        let source = AVAudioSourceNode(format: format) { [weak self] _, _, frames, abl -> OSStatus in
            let buffers = UnsafeMutableAudioBufferListPointer(abl)
            guard let self, buffers.count > 1, let data = buffers[0].mData?.assumingMemoryBound(to: Float.self),
                  let right = buffers[1].mData?.assumingMemoryBound(to: Float.self) else { return noErr }
            self.lock.lock()
            if let s = self.state {
                for i in 0 ..< Int(frames) {
                    let v = s.next_sample(rate)
                    let (l, r) = self.rivals.next(rate)
                    data[i] = self.silent ? 0 : Audio.limited(v + l)
                    right[i] = self.silent ? 0 : Audio.limited(v + r)
                }
            } else {
                for i in 0 ..< Int(frames) { data[i] = 0; right[i] = 0 }
            }
            self.lock.unlock()
            return noErr
        }
        engine.attach(source)
        engine.connect(source, to: engine.mainMixerNode, format: format)
        do { try engine.start(); started = true } catch { started = false }
    }

    /// As it is up to 0.8, then rounded off, so that several cars at once never clip
    static func limited(_ v: Float) -> Float {
        abs(v) <= 0.8 ? v : (v < 0 ? -1 : 1) * (0.8 + 0.2 * tanhf((abs(v) - 0.8) / 0.2))
    }

    /// A fresh sound chip for a track (nil: silence)
    func reset(_ on: Bool) {
        lock.lock()
        state = on ? BbcSoundState(engine: PulseEngine()) : nil
        rivals.set([])
        lock.unlock()
    }

    func push(_ events: [SoundEvent]) {
        if events.isEmpty { return }
        lock.lock()
        if let s = state { for e in events { s.handle_event(e) } }
        lock.unlock()
    }

    /// active: the Hi-Res sound replaces the BBC's engine channels (muted);
    /// paused: the game is paused, so the Hi-Res engine is silent too.
    func setHiRes(_ active: Bool, paused: Bool, rpm: Double, throttle: Double, starter: Bool, rivals cars: [Rival] = []) {
        lock.lock()
        rivals.set(active && !paused ? cars : [])
        if let s = state {
            s.mute_mask = active ? 0b0111 : 0
            s.engine.active = active && !paused
            s.engine.starter_on = starter
            s.engine.target_rpm = rpm
            s.engine.target_throttle = throttle
        }
        lock.unlock()
    }
}

/// The controller's state in plain terms (RUST/src/gc_pad.rs).
struct PadReading {
    var steer: Float = 0, throttle: Float = 0, brake: Float = 0
    var fire = false, starter = false, start = false, r1 = false, l1 = false
    /// For the menus: the D-pad or the left stick, and B
    var up = false, down = false, left = false, right = false, back = false
}

let sharedControllerMonitor = BBCControllerMonitor()

/// The first connected controller with a full gamepad layout, read now
/// (called on the main thread).
func readController() -> PadReading? {
    sharedControllerMonitor.refreshController()
    guard let pad = sharedControllerMonitor.extendedGamepad else { return nil }
    let stick = pad.leftThumbstick, dpad = pad.dpad
    return PadReading(
        steer: pad.leftThumbstick.xAxis.value,
        throttle: pad.rightTrigger.value,
        brake: pad.leftTrigger.value,
        fire: pad.buttonA.isPressed,
        starter: pad.buttonY.isPressed,
        start: pad.buttonMenu.isPressed,
        // Circle (B) and Square (X) change gear too, as R1 and L1
        r1: pad.rightShoulder.isPressed || pad.buttonB.isPressed,
        l1: pad.leftShoulder.isPressed || pad.buttonX.isPressed,
        up: dpad.up.isPressed || stick.yAxis.value > 0.6, down: dpad.down.isPressed || stick.yAxis.value < -0.6,
        left: dpad.left.isPressed || stick.xAxis.value < -0.6, right: dpad.right.isPressed || stick.xAxis.value > 0.6,
        back: pad.buttonB.isPressed)
}

/// A controller presented to the game as the BBC's analogue joystick, as
/// RUST/src/pad.rs: left stick steers, the triggers are throttle and brake,
/// A is fire (gear change; SPACE in the menus), R1/L1 (or B/X) change gear
/// up/down, Y is T (the starter), Menu is SPACE.
final class Pad {
    private static let SHIFT: UInt8 = 1, F1: UInt8 = 114, F2: UInt8 = 115, SPACE: UInt8 = 99, KEY_T: UInt8 = 36
    /// How long a gear-change press is held (50 Hz frames)
    private static let GEAR_FRAMES: UInt32 = 12
    /// Custom smooth steering response curve (stick deflection -> effective wheel angle,
    /// inverted through Revs' built-in square law `wheel = 15.75 * adc^2`).
    /// Ultra-gentle off centre for holding a straight line, smoothly ramping to full lock at 100%.
    private static let STEER_CURVE: [(x: Float, w: Float)] = [
        (0.05, 0.00),
        (0.10, 0.02),
        (0.15, 0.03),
        (0.20, 0.06),
        (0.25, 0.14),
        (0.30, 0.28),
        (0.35, 0.60),
        (0.40, 1.00),
        (0.60, 3.60),
        (0.80, 8.50),
        (1.00, 15.75),
    ]

    private static func shapeSteer(_ raw: Float) -> Float {
        let clamped = Swift.min(Swift.max(raw, -1), 1)
        let mag = abs(clamped)
        guard mag > STEER_CURVE[0].x else { return 0 }
        var wheel: Float = 15.75
        for i in 0 ..< STEER_CURVE.count - 1 {
            let p0 = STEER_CURVE[i], p1 = STEER_CURVE[i + 1]
            if mag <= p1.x {
                let u = (mag - p0.x) / (p1.x - p0.x)
                // Smoothstep blend eliminates sharp slope corners between control points
                let s = u * u * (3 - 2 * u)
                wheel = p0.w + (p1.w - p0.w) * (0.4 * u + 0.6 * s)
                break
            }
        }
        let adc = (wheel / 15.75).squareRoot()
        return clamped < 0 ? -adc : adc
    }

    private var gear: Int8 = 0
    private var gear_frames: UInt32 = 0
    private var prev_r1 = false, prev_l1 = false

    /// Feeds the controller to the BBC's joystick port for this frame; returns
    /// the BBC keys (INKEY numbers) it is holding down. `reading` is nil when there is no
    /// controller or KEYS is chosen (F8): the game is kept in the mode that matches.
    func update(_ reading: PadReading?, _ g: GameState, _ h: BbcHost, _ on_track: Bool) -> [UInt8] {
        var keys: [UInt8] = []
        let joystick_mode = g.m[Sym.configJoystick] & 0x80 != 0
        let driving = on_track && g.m[Sym.configPause] & 0x80 == 0
        guard let s = reading else {
            h.adc[1] = 0x8000
            h.adc[2] = 0x8000
            h.fire_buttons = 0
            if driving && joystick_mode { keys += [Pad.SHIFT, Pad.F1] }
            return keys
        }
        if driving && !joystick_mode { keys += [Pad.SHIFT, Pad.F2] }
        let steer = Pad.shapeSteer(s.steer)
        var power = Swift.max(s.throttle, 0) - Swift.max(s.brake, 0)
        if s.r1 && !prev_r1 && gear_frames == 0 {
            gear = 1
            gear_frames = Pad.GEAR_FRAMES
        } else if s.l1 && !prev_l1 && gear_frames == 0 {
            gear = -1
            gear_frames = Pad.GEAR_FRAMES
        }
        prev_r1 = s.r1
        prev_l1 = s.l1
        var fire = s.fire && on_track
        if gear_frames > 0 {
            gear_frames -= 1
            fire = true
            power = gear > 0 ? 1 : Swift.min(power, 0)
        }
        // The BBC's ADC reads high for left and for up, low for right and down
        h.adc[1] = satU16(Float(0x8000) - steer * Float(0x7FFF))
        h.adc[2] = satU16(Float(0x8000) + power * Float(0x7FFF))
        h.fire_buttons = fire ? 1 : 0
        if s.starter { keys.append(Pad.KEY_T) }
        if s.start || (s.fire && !on_track) { keys.append(Pad.SPACE) }
        return keys
    }
}

@inline(__always) func satU16(_ f: Float) -> UInt16 {
    f.isNaN ? 0 : f <= 0 ? 0 : f >= 65535 ? 65535 : UInt16(f)
}
