// The other cars' engines in Hi-Res (the original is silent about them). Which cars, how far off, on which side and
// how fast are the game's own; their revs come from their speed through the game's own gear ratios. The sound is
// the player's engine (PulseEngine) once for each of the nearest three, fainter and duller with distance. The levels
// are those of the opponent in Redbreva's Stunt Car Racer (audio/sound_synth.cpp).

import Foundation

/// One car that can be heard
public struct Rival: Equatable {
    public var driver = 0
    public var rpm = 0.0
    public var throttle = 0.0
    /// In metres
    public var distance = 0.0
    /// -1 (left) to 1 (right)
    public var side = 0.0
}

/// Works out which cars can be heard, once a frame
public final class RivalEars {
    public static let VOICES = 3
    static let FAR = 180.0
    /// The game's speeds for the other cars are in miles an hour
    private static let MPH = 0.44704
    private static let SOUND = 340.0
    private var gear = [Int](repeating: 2, count: 20)

    public init() {}

    /// The other cars' speeds are 2 + 33/256 times the player's playerSpeedHi (the end of the game's own sums for its car)
    static let CAR_SPEED = 2 + 33.0 / 256

    /// The rev counter at a speed (as playerSpeedHi) in a gear (as gearNumber: 2 is first), as the game works it out for the player
    static func revs(_ m: Mem, speed: Double, gear: Int) -> Double { speed * Double(m[S.trackGearRatio + gear]) / 32 }

    public func hear(_ m: Mem) -> [Rival] {
        // In practice the player is alone
        let race = m[S.raceStarted] & 0x80 != 0
        guard race || m[S.qualifyingTime] & 0x80 == 0, let c = Circuit.of(m) else { return [] }
        let eye = Eye(m), me = Int(m[S.currentPlayer])
        let a = eye.yaw * Double.pi / 32768, mine = Double(m[S.carSpeedHi + me]) * RivalEars.MPH
        var out: [Rival] = []
        for n in 0 ..< 20 where n != me {
            let speed = Double(m[S.carSpeedHi + n])
            let status = m[S.carStatus + n]
            if status & 1 != 0 && speed < 1 { continue }   // out of the race, and stopped
            let p = c.place(m, n)
            let dx = wrapped(p.x - eye.x) / Circuit.METRE, dz = wrapped(p.z - eye.z) / Circuit.METRE
            let d = (dx * dx + dz * dz).squareRoot()
            if d >= RivalEars.FAR { continue }

            // The highest gear that keeps it pulling
            func revs(_ g: Int) -> Double { RivalEars.revs(m, speed: speed / RivalEars.CAR_SPEED, gear: g) }
            while gear[n] < 6 && revs(gear[n]) > 118 { gear[n] += 1 }
            while gear[n] > 2 && revs(gear[n]) < 74 && revs(gear[n] - 1) < 112 { gear[n] -= 1 }
            let pulling = speed >= 1 && status & 0x80 == 0
            // Its clutch slips as it pulls away, as the player's does; standing, it ticks over
            let least = pulling && gear[n] == 2 ? 3500.0 : 1700
            var rpm = Swift.min(Swift.max(revs(gear[n]) * 1000 / 16.89, least), 7800)
            // No two engines quite alike
            rpm *= 0.97 + 0.01 * Double(n * 3 % 7)
            // Coming, it sounds higher; going, lower
            let t = c.heading(Int(p.along) % c.n), v = speed * RivalEars.MPH
            let near = Swift.max(d, 1.5)
            let closing = ((sin(a) * mine - t.x * v) * dx + (cos(a) * mine - t.z * v) * dz) / near
            rpm *= 1 + Swift.min(Swift.max(closing / RivalEars.SOUND, -0.25), 0.25)
            // The metre added eases it through the middle when the cars are almost touching
            let right = dx * cos(a) - dz * sin(a)
            out.append(Rival(driver: n, rpm: rpm, throttle: pulling ? 1 : speed < 1 ? 0.05 : 0, distance: d, side: right / (d + 1)))
        }
        out.sort { $0.distance < $1.distance }
        return Array(out.prefix(RivalEars.VOICES))
    }
}

/// Plays them, in stereo
public final class RivalMix {
    private static let GAIN: Float = 0.42, HALF: Float = 22, FAR = Float(RivalEars.FAR)
    private static let BRIGHT: Float = 7000, DULL: Float = 500
    private static let SIDE: Float = 0.75

    private struct Voice {
        let engine = PulseEngine()
        var driver = -1
        var wanted: Rival?
        var level: Float = 0, distance: Float = 0, side: Float = 0
        var low: Float = 0, cut: Float = 0
        var left: Float = 0, right: Float = 0
        var stepL: Float = 0, stepR: Float = 0
    }
    private var voices = (0 ..< RivalEars.VOICES).map { _ in Voice() }
    /// The levels are eased in steps of this many samples
    private static let PART = 64
    private var at = 0

    public init() {}

    /// The cars to be heard now; a car keeps its voice until it has died away
    public func set(_ cars: [Rival]) {
        for i in voices.indices { voices[i].wanted = cars.first { $0.driver == voices[i].driver } }
        for car in cars where !voices.contains(where: { $0.driver == car.driver }) {
            guard let i = voices.firstIndex(where: { $0.wanted == nil && $0.level < 0.002 }) else { continue }
            voices[i].driver = car.driver
            voices[i].wanted = car
            voices[i].distance = Float(car.distance)
            voices[i].side = Float(car.side)
        }
        for i in voices.indices {
            if let w = voices[i].wanted {
                voices[i].engine.target_rpm = w.rpm
                voices[i].engine.target_throttle = w.throttle
            }
        }
    }

    public var silent: Bool { voices.allSatisfy { $0.wanted == nil && $0.level == 0 } }

    /// The next sample, left and right
    public func next(_ rate: Double) -> (Float, Float) {
        if at == 0 { ease(rate) }
        at = (at + 1) % RivalMix.PART
        var l: Float = 0, r: Float = 0
        for i in voices.indices where voices[i].level > 0 {
            voices[i].low += (voices[i].engine.next_sample(rate) - voices[i].low) * voices[i].cut
            voices[i].left += voices[i].stepL
            voices[i].right += voices[i].stepR
            l += voices[i].low * voices[i].left
            r += voices[i].low * voices[i].right
        }
        return (l, r)
    }

    private func ease(_ rate: Double) {
        let part = Float(RivalMix.PART), step = 1 - expf(-part / Float(rate) / 0.16)
        for i in voices.indices {
            var loud: Float = 0
            if let w = voices[i].wanted {
                voices[i].distance += (Float(w.distance) - voices[i].distance) * step
                voices[i].side += (Float(w.side) - voices[i].side) * step
                let d = voices[i].distance
                if d < RivalMix.FAR { loud = RivalMix.GAIN / (1 + d / RivalMix.HALF) * (1 - d / RivalMix.FAR) }
            }
            voices[i].level += (loud - voices[i].level) * step
            if loud == 0 && voices[i].level < 0.0005 { voices[i].level = 0; voices[i].left = 0; voices[i].right = 0; voices[i].engine.active = false; continue }
            voices[i].engine.active = true
            let d = voices[i].distance
            voices[i].cut = 1 - expf(-2 * Float.pi * (RivalMix.DULL + (RivalMix.BRIGHT - RivalMix.DULL) / (1 + d / RivalMix.HALF)) / Float(rate))
            // Equal power: as loud in all wherever it is, and 1 on each side in the middle
            let turn = (voices[i].side * RivalMix.SIDE + 1) * Float.pi / 4, k = voices[i].level * Float(2).squareRoot()
            voices[i].stepL = (cosf(turn) * k - voices[i].left) / part
            voices[i].stepR = (sinf(turn) * k - voices[i].right) / part
        }
    }
}
