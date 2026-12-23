// The BBC Micro's SN76489 sound chip and the MOS SOUND and ENVELOPE
// commands (RUST/src/audio.rs, from PYTHON/revs/bbc_sound.py): channel 0
// noise, 1 to 3 square-wave tones, OSWORD 7 and 8, OSBYTE 21 and the
// 100 Hz envelope tick. The audio output itself is in the app.

import Foundation

private let MASTER: Float = 0.18

@inline(__always) private func signed_byte(_ v: UInt8) -> Int32 { Int32(Int8(bitPattern: v)) }

struct Channel {
    var queue: [(Int32, UInt8, UInt8)] = [] // (amplitude, pitch, duration)
    var playing = false
    var level: Int32 = 0
    var pitch: UInt8 = 0
    var ticks_left: Int32 = 0 // 1/100 s; -1 forever, -2 release linger
    var env: [UInt8]? = nil   // 13 bytes
    var env_amp: Int32 = 0
    var env_phase: UInt8 = 0
    var env_wait: UInt8 = 0
    var env_section = 0
    var env_steps: UInt8 = 0
    var base_pitch: UInt8 = 0
    var phase = 0.0
    var lfsr: UInt16 = 0x4000
    var noise_bit = true
}

public final class BbcSoundState {
    var ch = [Channel](repeating: Channel(), count: 4)
    var envelopes: [UInt8: [UInt8]] = [:]
    public var mute_mask: UInt8 = 0
    /// The Hi-Res engine: the first one, which the trace's hashes are of, unless another is given
    public let engine: EngineVoice

    public init(engine: EngineVoice = EngineSynth()) { self.engine = engine }

    public func handle_event(_ ev: SoundEvent) {
        switch ev {
        case .Sound(let d): sound(d[0], d[1], d[2], d[3])
        case .Envelope(let p): envelopes[p[0]] = Array(p[1 ..< 14])
        case .Flush(let n): flush(Int(n))
        case .Tick: tick()
        }
    }

    private func sound(_ chan_word: UInt16, _ amplitude: UInt16, _ pitch: UInt16, _ duration: UInt16) {
        let n = Int(chan_word & 3)
        let amp = signed_byte(UInt8(amplitude & 0xFF))
        if chan_word & 0x10 != 0 {
            ch[n].queue.removeAll()
            ch[n].playing = false
        }
        if ch[n].queue.count < 5 {
            ch[n].queue.append((amp, UInt8(pitch & 0xFF), UInt8(duration & 0xFF)))
        }
        if !ch[n].playing { next(n) }
    }

    private func flush(_ n: Int) {
        if n < 4 {
            ch[n].queue.removeAll()
            ch[n].playing = false
            ch[n].level = 0
        }
    }

    private func next(_ n: Int) {
        guard !ch[n].queue.isEmpty else { return }
        let (amp, pitch, duration) = ch[n].queue.removeFirst()
        let env: [UInt8]? = amp > 0 ? envelopes[UInt8(truncatingIfNeeded: amp)] : nil
        ch[n].playing = true
        ch[n].pitch = pitch
        ch[n].base_pitch = pitch
        ch[n].ticks_left = duration == 255 ? -1 : Int32(duration) * 5
        if let e = env {
            ch[n].env = e
            ch[n].env_amp = 0
            ch[n].env_phase = 0
            ch[n].env_wait = 0
            ch[n].env_section = 0
            ch[n].env_steps = 0
            ch[n].level = 0
        } else {
            ch[n].env = nil
            ch[n].level = (-amp).clamp(0, 15)
        }
    }

    private func tick() {
        for n in 0 ..< 4 {
            if !ch[n].playing { continue }
            if ch[n].env != nil { BbcSoundState.envelope_step(&ch[n]) }
            if ch[n].ticks_left > 0 {
                ch[n].ticks_left -= 1
                if ch[n].ticks_left == 0 {
                    if !ch[n].queue.isEmpty {
                        next(n)
                    } else if ch[n].env != nil {
                        ch[n].env_phase = 3
                        ch[n].ticks_left = -2
                    } else {
                        ch[n].playing = false
                        ch[n].level = 0
                    }
                }
            }
        }
    }

    private static func envelope_step(_ c: inout Channel) {
        guard let e = c.env else { return }
        let step_len = Swift.max(e[0] & 0x7F, 1)
        c.env_wait &+= 1
        if c.env_wait < step_len { return }
        c.env_wait = 0
        if c.env_section < 3 {
            c.pitch = UInt8(truncatingIfNeeded: Int32(c.pitch) + signed_byte(e[1 + c.env_section]))
            c.env_steps &+= 1
            while c.env_section < 3 && c.env_steps >= e[4 + c.env_section] {
                c.env_section += 1
                c.env_steps = 0
            }
            if c.env_section == 3 && e[0] & 0x80 == 0 {
                c.env_section = 0
                c.pitch = c.base_pitch
                while c.env_section < 3 && e[4 + c.env_section] == 0 { c.env_section += 1 }
            }
        }
        let aa = signed_byte(e[7]), ad = signed_byte(e[8]), as_ = signed_byte(e[9]), ar = signed_byte(e[10])
        let ala = Int32(e[11]), ald = Int32(e[12])
        switch c.env_phase {
        case 0:
            c.env_amp &+= aa
            if (aa > 0 && c.env_amp >= ala) || (aa <= 0 && c.env_amp <= ala) {
                c.env_amp = ala
                c.env_phase = 1
            }
        case 1:
            c.env_amp &+= ad
            if (ad < 0 && c.env_amp <= ald) || (ad > 0 && c.env_amp >= ald) || ad == 0 {
                if ad != 0 { c.env_amp = ald }
                c.env_phase = 2
            }
        case 2: c.env_amp &+= as_
        default: c.env_amp &+= ar
        }
        c.env_amp = c.env_amp.clamp(0, 126)
        c.level = c.env_amp >> 3
    }

    @inline(__always) private static func divider(_ pitch: UInt8) -> Double {
        let freq = 261.626 * Foundation.pow(2.0, (Double(pitch) - 53.0) / 48.0)
        return (4_000_000.0 / (32.0 * freq)).rounded().clamp(1.0, 1023.0)
    }

    public func next_sample(_ sample_rate: Double) -> Float {
        var mix: Float = 0.0
        let ch1_pitch = ch[1].pitch
        for n in 0 ..< 4 {
            if mute_mask & UInt8(1 << n) != 0 { continue }
            if !ch[n].playing || ch[n].level <= 0 { continue }
            let vol = MASTER * Foundation.powf(10.0, Float(-(15 - ch[n].level)) / 10.0)
            let wave: Float
            if n == 0 {
                let rate = ch[n].pitch & 3
                let white = ch[n].pitch & 4 != 0
                if rate == 3 && !white {
                    // Periodic noise clocked by channel 1's tone (the engine note)
                    let d = BbcSoundState.divider(ch1_pitch)
                    let freq = 4_000_000.0 / (32.0 * d) / 15.0
                    ch[n].phase = (ch[n].phase + freq / sample_rate).truncatingRemainder(dividingBy: 1.0)
                    wave = ch[n].phase < 1.0 / 15.0 ? 1.0 : -1.0
                } else {
                    let shift_hz = rate == 3 ? 4_000_000.0 / (32.0 * BbcSoundState.divider(ch1_pitch))
                        : 4_000_000.0 / 512.0 / Double(UInt32(1) << rate)
                    ch[n].phase += shift_hz / sample_rate
                    while ch[n].phase >= 1.0 {
                        ch[n].phase -= 1.0
                        let bit = ch[n].lfsr & 1
                        ch[n].noise_bit = bit != 0
                        let fb = white ? (ch[n].lfsr ^ (ch[n].lfsr >> 1)) & 1 : bit
                        ch[n].lfsr = (ch[n].lfsr >> 1) | (fb << 14)
                    }
                    wave = ch[n].noise_bit ? 1.0 : -1.0
                }
            } else {
                let d = BbcSoundState.divider(ch[n].pitch)
                let freq = 4_000_000.0 / (32.0 * d)
                ch[n].phase = (ch[n].phase + freq / sample_rate).truncatingRemainder(dividingBy: 1.0)
                wave = ch[n].phase < 0.5 ? 1.0 : -1.0
            }
            mix += wave * vol
        }
        mix += engine.next_sample(sample_rate)
        return mix.clamp(-1.0, 1.0)
    }
}
