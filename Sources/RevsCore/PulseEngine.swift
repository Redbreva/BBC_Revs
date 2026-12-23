// The Hi-Res engine: a Formula 3 car's four cylinders, made as it plays. Each fires a pulse of
// exhaust into the pipe; the pipe rings, a silencer softens it, and noise from the combustion rides
// on each pulse. No recordings. The method is that of the V8 in Redbreva's Stunt Car Racer
// (audio/engine_synth.cpp).

import Foundation

/// What BbcSoundState needs of an engine's sound
public protocol EngineVoice: AnyObject {
    /// The engine is to be heard (Hi-Res, on the track and not paused)
    var active: Bool { get set }
    /// The starter motor is turning the engine over (heard while active)
    var starter_on: Bool { get set }
    /// 0 when the engine is stopped
    var target_rpm: Double { get set }
    /// 0 to 1
    var target_throttle: Double { get set }
    func next_sample(_ sample_rate: Double) -> Float
}

extension EngineSynth: EngineVoice {}

public final class PulseEngine: EngineVoice {
    /// Small differences between the cylinders: in strength, and in when each fires (in firings)
    private static let STRENGTH: [Float] = [1.0, 0.96, 1.03, 0.97]
    private static let TIMING: [Float] = [0.0, 0.03, -0.025, 0.02]
    /// The pipe's echo time (s)
    private static let ECHO: Float = 0.0058
    private static let GAIN: Float = 0.46

    public var active = false
    public var starter_on = false
    public var target_rpm = 0.0
    public var target_throttle = 0.0

    private let starter = StarterSynth()
    private struct Pulse { var age: Float, strength: Float }
    private var pulses: [Pulse] = []
    private static let PIPE = 16384
    private var pipe = [Float](repeating: 0, count: PIPE)
    private var pipeAt = 0
    private var pipeLp: Float = 0
    private var rpm: Float = 900, throttle: Float = 0, level: Float = 0
    private var crank = 0.0 // the crank's angle through the four-stroke cycle, 0 to 1
    private var next = 0 // which firing comes next
    private var random: UInt32 = 7
    private var lp1: Float = 0, lp2: Float = 0, bodyA: Float = 0, bodyB: Float = 0, hp: Float = 0
    private var noiseLp: Float = 0, noiseBp1: Float = 0, noiseBp2: Float = 0, svLow: Float = 0, svBand: Float = 0

    // What depends only on the sample rate (the filters were tuned at 44.1 kHz)
    private var rate = 0.0
    private var dt: Float = 0, rpmEase: Float = 0, throttleEase: Float = 0, levelEase: Float = 0
    private var echo = 0
    private var k45: Float = 0, k35: Float = 0, k25: Float = 0, k60: Float = 0, k002: Float = 0

    public init() { pulses.reserveCapacity(8) }

    private func setRate(_ r: Double) {
        rate = r
        dt = Float(1 / r)
        let ease = { (t: Double) in Float(1 - exp(-1 / (r * t))) }
        rpmEase = ease(0.04); throttleEase = ease(0.025); levelEase = ease(0.03)
        echo = Swift.min(Int(PulseEngine.ECHO * Float(r)), PulseEngine.PIPE - 1)
        k45 = scaled(0.45); k35 = scaled(0.35); k25 = scaled(0.25); k60 = scaled(0.60); k002 = scaled(0.002)
    }

    /// A one-pole filter's step at 44.1 kHz, as it must be at this rate to sound the same
    private func scaled(_ k: Float) -> Float { rate == 44100 ? k : 1 - powf(1 - k, Float(44100 / rate)) }

    @inline(__always) private func noise() -> Float {
        random = random &* 1664525 &+ 1013904223
        return Float(random >> 8) / 8388608 - 1
    }

    public func next_sample(_ sample_rate: Double) -> Float {
        if sample_rate != rate { setRate(sample_rate) }
        let crankSound = active ? Float(starter.next_sample(starter_on, sample_rate)) : 0
        let on = active && target_rpm > 150
        if level < 0.0005 {
            if !on { level = 0; return crankSound }
            rpm = Float(Swift.max(target_rpm, 300)) // it catches: nothing to ease from
        }
        level += ((on ? 1 : 0) - level) * levelEase
        // As it stops, it fades at the revs it had
        if on {
            rpm += (Float(Swift.max(target_rpm, 300)) - rpm) * rpmEase
            throttle += (0.12 + 0.88 * Float(target_throttle.clamp(0, 1)) - throttle) * throttleEase
        }
        return engineSample() * PulseEngine.GAIN * level + crankSound
    }

    private func engineSample() -> Float {
        // the crank turns, and the cylinders fire in turn
        let n = 4
        crank += Double(rpm) / 120 * Double(dt)
        if crank >= (Double(next + 1) + Double(PulseEngine.TIMING[(next + 1) % n])) / Double(n) {
            let s = PulseEngine.STRENGTH[next] * (0.25 + 0.75 * throttle) * (1 + 0.04 * noise())
            if pulses.count < 8 { pulses.append(Pulse(age: 0, strength: s)) }
            next = (next + 1) % n
            if next == 0 { crank -= 1 }
        }

        // the pulses: a quick push of gas, dying away (shorter at higher revs)
        var gas: Float = 0
        let tau = 0.0016 * (1500 / (rpm + 500)) + 0.0004
        var p = 0
        while p < pulses.count {
            let a = pulses[p].age / tau
            gas += a * expf(1 - a) * pulses[p].strength
            pulses[p].age += dt
            if pulses[p].age > tau * 12 { pulses.swapAt(p, pulses.count - 1); pulses.removeLast() } else { p += 1 }
        }

        // the pipe rings (its open end sends the pulse back inverted)
        let mask = PulseEngine.PIPE - 1
        pipeLp += (pipe[(pipeAt - echo) & mask] - pipeLp) * k45
        let out = gas - 0.55 * pipeLp
        pipe[pipeAt] = out
        pipeAt = (pipeAt + 1) & mask

        // combustion noise riding on the pulses: the rasp
        let hiss = noise() * gas
        noiseLp += (hiss - noiseLp) * k35
        let rasp = hiss - noiseLp
        noiseBp1 += (rasp - noiseBp1) * k25

        // the silencer (two low-passes), a body resonance near 110 Hz, and no DC
        let x = out + noiseBp1 * (0.15 + 0.25 * throttle)
        let cut = scaled(0.18 + 0.12 * throttle)
        lp1 += (x - lp1) * cut
        lp2 += (lp1 - lp2) * cut
        let w = 2 * Float.pi * 110 * dt
        bodyA += w * bodyB
        bodyB += w * (lp2 - bodyA) - w * 0.35 * bodyB
        // hiss from the tailpipe: the combustion noise the silencer lets through
        noiseBp2 += (rasp - noiseBp2) * k60
        var y = lp2 + 0.25 * bodyA + noiseBp2 * (0.14 + 0.28 * throttle)
        hp += (y - hp) * k002
        y -= hp

        // less below the firing note: a high-pass that follows the revs
        let f = 2 * sinf(Float.pi * 0.55 * rpm * Float(n) / 120 * dt)
        let high = y - svLow - 1.2 * svBand
        svBand += f * high
        svLow += f * svBand

        // a little drive: louder pulses squash, as a real exhaust does
        return tanhf(high * 1.6)
    }
}
