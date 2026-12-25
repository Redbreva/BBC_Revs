// Cars that cannot be driven through (an addition, for Hi-Res only: Extras.solid_cars). The BBC only notices another car
// within 1.4 metres of one point, never the one behind, and then spins the player and lets the two pass through each other.
// Here each car is a box, tested once a pass, after the game has moved the player and then the others and before it draws
// them. An overlap is put right by moving the other car, along the road or across it; the two share the speed they met at.
// What a hard knock does is the game's own: the player spins, and in a race the other car is out of it.
// Everything is read from, and written to, the game's own memory; places are worked out as its BuildCarObjects does.

import Foundation

final class SolidCars {
    // Metres
    static let LENGTH = 4.1, WIDTH = 1.8, NOSE = 2.25
    private static let METRE = Circuit.METRE
    /// The game's speeds for the other cars, in miles an hour, to units a pass: twice the speed, in 256ths of a segment
    private static let MOVE = 2.0 / 256
    /// How much of the speed they met at they part with
    private static let BOUNCE = 0.15
    /// Below this (miles an hour) they only lean on each other; from HARD the other car is out of the race, as with the BBC's worst
    private static let KNOCK = 6.0, HARD = 32.0
    /// Passes between one knock from a car and the next
    private static let QUIET = 7

    private struct Seen { var along: Double, across: Double, long: Double, wide: Double, pass: Int }
    private var seen = [Seen?](repeating: nil, count: 20)
    private var knocked = [Int](repeating: -1000, count: 20)
    private var pass = 0
    /// How many knocks there have been
    private(set) var knocks = 0

    /// Where car n is: its place, the way the road goes there, the way across it (towards racing line 255), both unit
    /// vectors, a segment's length and the width of one step of the racing line; nil if it is outside the game's track buffer
    struct Place { var x = 0.0, z = 0.0, tx = 0.0, tz = 0.0, ox = 0.0, oz = 0.0, segment = 0.0, line = 0.0 }
    static func place(_ m: Mem, _ n: Int) -> Place? {
        func word(_ lo: Int, _ hi: Int) -> Int { Int(m[lo]) | Int(m[hi]) << 8 }
        func byte(_ a: Int) -> Double { Double(Int8(bitPattern: m[a])) }
        let length = word(S.trackLength, S.trackLength + 1)
        if length == 0 { return nil }
        let front = word(S.objectSegmentLo + 23, S.objectSegmentHi + 23), at = word(S.objectSegmentLo + n, S.objectSegmentHi + n)
        let back = ((m[S.directionFacing] & 0x80 != 0 ? at - front : front - at) % length + length) % length
        if back > 38 { return nil }
        let y = (Int(m[S.frontSegmentIndex]) + 120 - 3 * back) % 120, v = Int(m[S.segmentVector + y])
        let ix = byte(S.xTrackSegmentI + v), iz = byte(S.zTrackSegmentI + v), ox = byte(S.xTrackSegmentO + v), oz = byte(S.zTrackSegmentO + v)
        let il = (ix * ix + iz * iz).squareRoot(), ol = (ox * ox + oz * oz).squareRoot()
        if il < 1 || ol < 1 { return nil }
        let on = Double(m[S.carProgress + n]) / 256, line = Double(m[S.carRacingLine + n]) * 4 / 256
        return Place(x: Double(Int16(bitPattern: UInt16(word(S.xSegmentCoordILo + y, S.xSegmentCoordIHi + y)))) + ix * on + ox * line,
                     z: Double(Int16(bitPattern: UInt16(word(S.zSegmentCoordILo + y, S.zSegmentCoordIHi + y)))) + iz * on + oz * line,
                     tx: ix / il, tz: iz / il, ox: ox / ol, oz: oz / ol, segment: il, line: ol * 4 / 256)
    }

    private static func get24(_ m: Mem, _ lo: Int, _ hi: Int, _ top: Int) -> Double {
        Double(Int(Int8(bitPattern: m[top])) << 16 | Int(m[hi]) << 8 | Int(m[lo])) / 256
    }
    private static func put24(_ g: GameState, _ v: Double, _ lo: Int, _ hi: Int, _ top: Int) {
        let i = Int((v * 256).rounded())
        g.m[lo] = UInt8(truncatingIfNeeded: i); g.m[hi] = UInt8(truncatingIfNeeded: i >> 8); g.m[top] = UInt8(truncatingIfNeeded: i >> 16)
    }
    /// The player's speed over the ground, in units a pass
    private static func velocity(_ m: Mem) -> (x: Double, z: Double) {
        (get24(m, S.xPlayerSpeedLo, S.xPlayerSpeedHi, S.xPlayerSpeedTop) / 128, get24(m, S.zPlayerSpeedLo, S.zPlayerSpeedHi, S.zPlayerSpeedTop) / 128)
    }
    private static func setVelocity(_ g: GameState, _ v: (x: Double, z: Double)) {
        put24(g, v.x * 128, S.xPlayerSpeedLo, S.xPlayerSpeedHi, S.xPlayerSpeedTop)
        put24(g, v.z * 128, S.zPlayerSpeedLo, S.zPlayerSpeedHi, S.zPlayerSpeedTop)
    }

    /// After MoveCars
    func settle(_ g: GameState) throws {
        pass += 1
        let m = g.m
        if m[S.raceStarting] & 0x80 != 0 || m[S.crashedIntoFence] != 0 { return }
        let me = Int(m[S.currentPlayer]), u = SolidCars.METRE
        var near: [(Int, Double)] = []
        let eye = Eye(m)
        for n in 0 ..< 20 where n != me {
            guard let p = SolidCars.place(m, n) else { seen[n] = nil; continue }
            let dx = wrapped(p.x - eye.x), dz = wrapped(p.z - eye.z), d = (dx * dx + dz * dz).squareRoot() / u
            dodge(g, n, p, (dx * p.tx + dz * p.tz) / u + SolidCars.LENGTH / 2, (dx * p.ox + dz * p.oz) / u)
            if d < 14 { near.append((n, d)) } else { seen[n] = nil }
        }
        near.sort { $0.1 < $1.1 }
        for (n, _) in near { try against(g, n) }
    }

    /// A driver coming up much faster than the player steers for the side with room, if there is time. The BBC's own drivers
    /// look only five segments on and may not make it: that never mattered while they could pass through
    private func dodge(_ g: GameState, _ n: Int, _ p: Place, _ along: Double, _ across: Double) {
        let m = g.m, clear = SolidCars.WIDTH + 0.35, gap = -along - SolidCars.LENGTH - 0.2
        if gap <= 0 || abs(across) >= clear || m[S.carStatus + n] & 1 != 0 { return }
        let v = SolidCars.velocity(m), mph = SolidCars.MOVE * p.segment
        let closing = Double(m[S.carSpeedHi + n]) - (v.x * p.tx + v.z * p.tz) / mph
        if closing < 25 { return }
        let passes = gap * SolidCars.METRE / (closing * mph)
        if passes > 9 { return }
        let line = Double(m[S.carRacingLine + n]), step = p.line / SolidCars.METRE
        let up = (clear - across) / step, down = (clear + across) / step   // steps of the line to go by on either side
        let way = line + up > 246 ? -1.0 : line - down < 9 ? 1.0 : up < down ? 1.0 : -1.0
        let turn = Swift.min((way > 0 ? up : down) / Swift.max(passes, 1), 13)
        g.m[S.carRacingLine + n] = UInt8(Swift.min(Swift.max(line + way * turn, 3), 252))
    }

    /// How car n's box stands to the player's, in metres: how far on its middle is, along the road and across it, and how
    /// far apart they have to be not to touch; and which way the other car is from the driver's seat
    struct Meeting { var along, across, long, wide, dx, dz, yaw: Double
        /// How deep in each other they are: 0 or less if they are clear
        var overlap: Double { Swift.min(long - abs(along), wide - abs(across)) }
    }
    static func meeting(_ m: Mem, _ p: Place) -> Meeting {
        let eye = Eye(m), dx = wrapped(p.x - eye.x) / METRE, dz = wrapped(p.z - eye.z) / METRE
        // The player's box, as it stands to the road
        let a = eye.yaw * Double.pi / 32768, c = abs(sin(a) * p.tx + Foundation.cos(a) * p.tz), s = (1 - Swift.min(c * c, 1)).squareRoot()
        // The game's place for a car is its tail, and for the player the driver's seat
        return Meeting(along: dx * p.tx + dz * p.tz + LENGTH / 2, across: dx * p.ox + dz * p.oz,
                       long: LENGTH / 2 + c * NOSE + s * WIDTH / 2, wide: WIDTH / 2 + c * WIDTH / 2 + s * NOSE, dx: dx, dz: dz, yaw: a)
    }

    private func against(_ g: GameState, _ n: Int) throws {
        let m = g.m, u = SolidCars.METRE
        guard let p = SolidCars.place(m, n) else { return }
        let now = SolidCars.meeting(m, p), long = now.long, wide = now.wide, a = now.yaw
        var along = now.along, across = now.across
        defer { seen[n] = Seen(along: along, across: across, long: long, wide: wide, pass: pass) }
        let deep = long - abs(along), over = wide - abs(across)
        if deep <= 0 || over <= 0 { return }

        // Which way they met: as they were a pass ago, if that tells
        var end = deep < over * 1.5, ahead = along > 0, outer = across > 0
        var closing = 0.0
        if let was = seen[n], was.pass == pass - 1 {
            let clearAlong = abs(was.along) - was.long, clearAcross = abs(was.across) - was.wide
            if clearAlong > -0.05 && clearAcross < -0.05 { end = true } else if clearAcross > -0.05 && clearAlong < -0.05 { end = false }
            if end && clearAlong > -0.3 { ahead = was.along > 0 }
            if !end && clearAcross > -0.3 { outer = was.across > 0 }
            closing = outer ? was.across - across : across - was.across   // metres a pass
        }
        var v = SolidCars.velocity(m)
        let mph = SolidCars.MOVE * p.segment   // units a pass to a mile an hour
        // To the player's right, for which way it spins
        let right = now.dx * Foundation.cos(a) - now.dz * sin(a)

        if end {
            let way = ahead ? 1.0 : -1.0, by = ahead ? long - along : long + along
            try shift(g, n, way * by * u / p.segment)
            along = way * long
            let mine = v.x * p.tx + v.z * p.tz, his = (Double(m[S.carSpeedHi + n]) + Double(m[S.carSpeedLo + n]) / 256) * mph
            let met = way * (mine - his)
            if met <= 0 { return }
            let share = met * (1 + SolidCars.BOUNCE) / 2
            v.x -= way * share * p.tx; v.z -= way * share * p.tz
            SolidCars.setVelocity(g, v)
            let speed = Swift.min(Swift.max((his + way * share) / mph, 0), 189)
            g.m[S.carSpeedHi + n] = UInt8(speed); g.m[S.carSpeedLo + n] = UInt8((speed - speed.rounded(.down)) * 256)
            // A car caught by the one behind takes it better than one that runs into another
            let hit = met / mph
            try knock(g, n, hit, spin: ahead ? right : -right, off: abs(across) / wide, soft: ahead ? 1 : 0.55)
        } else {
            let way = outer ? 1.0 : -1.0, by = outer ? wide - across : wide + across
            let line = Double(m[S.carRacingLine + n]), want = line + way * by * u / p.line
            let to = Swift.min(Swift.max(want, 3), 252)
            g.m[S.carRacingLine + n] = UInt8(to.rounded())
            // No more road for the other car: the player gives way
            let rest = (want - to) * p.line
            if abs(rest) > 1 {
                let x = SolidCars.get24(m, S.xPlayerCoordLo, S.xPlayerCoordHi, S.xPlayerCoordTop) - rest * p.ox
                let z = SolidCars.get24(m, S.zPlayerCoordLo, S.zPlayerCoordHi, S.zPlayerCoordTop) - rest * p.oz
                SolidCars.put24(g, x, S.xPlayerCoordLo, S.xPlayerCoordHi, S.xPlayerCoordTop)
                SolidCars.put24(g, z, S.zPlayerCoordLo, S.zPlayerCoordHi, S.zPlayerCoordTop)
            }
            across = way * wide
            let toward = way * (v.x * p.ox + v.z * p.oz)
            if toward > 0 { v.x -= way * toward * 1.2 * p.ox; v.z -= way * toward * 1.2 * p.oz }
            v.x *= 0.99; v.z *= 0.99   // the wheels rub
            SolidCars.setVelocity(g, v)
            let hit = Swift.max(closing, 0) * u / mph
            try knock(g, n, Swift.min(hit, 18), spin: -right, off: 0.3, soft: 0.6)
        }
    }

    /// Moves car n along the road by part of a segment, as the game does
    private func shift(_ g: GameState, _ n: Int, _ segments: Double) throws {
        var on = Int((Double(g.m[S.carProgress + n]) + segments * 256).rounded())
        g.x = UInt8(n)
        while on > 255 { on -= 256; g.x = UInt8(n); try MoveObjectForward(g) }
        while on < 0 {
            // Not back over the start line, or it would count the lap twice
            if g.m[S.objectSegmentLo + n] == 0 && g.m[S.objectSegmentHi + n] == 0 { on = 0; break }
            on += 256; g.x = UInt8(n); try MoveObjectBack(g)
        }
        g.m[S.carProgress + n] = UInt8(on)
    }

    /// The game's own ProcessContact, for a knock of so many miles an hour: its damage is 0 to 74, 40 being the end of the other
    /// car's race, and the player's spin its speed times the damage, up to 16
    private func knock(_ g: GameState, _ n: Int, _ hit: Double, spin: Double, off: Double, soft: Double) throws {
        if hit < SolidCars.KNOCK || pass - knocked[n] < SolidCars.QUIET && hit < SolidCars.HARD { return }
        knocked[n] = pass
        knocks += 1
        let damage = Swift.min(hit * 40 / SolidCars.HARD, 74) * soft
        let out = damage >= 40
        if out && g.m[S.raceStarted] & 0x80 != 0 {
            g.x = UInt8(n)
            try g.jsr(PushCarOffTrack)
        }
        let speed = Swift.max(Double(g.m[S.carSpeedHi + Int(g.m[S.currentPlayer])]), hit)
        let turn = Swift.min(speed * damage / 256, 16) * (out ? 1 : 0.35 + 0.65 * Swift.min(off, 1))
        g.a = UInt8(bitPattern: Int8(spin < 0 ? -turn : turn))
        g.nz(g.a)
        try SquealTyres(g)
    }
}
