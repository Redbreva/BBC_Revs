// Proof-of-concept Race Replay recorder and 3D Chase Camera renderer.
// Records all 20 cars' compact positions in memory during Race mode (~140 B/sample at 25 Hz,
// so a 7-minute race uses ~1.5 MB) and renders a chase-cam replay reusing the existing
// Circuit geometry, SceneryArt (trees, stands, pits) and CarArt sprites.
// Leaves the 6502 physics engine and Classic mode completely untouched.

import Foundation

public struct ReplayCarSample {
    public var seg: UInt16
    public var progress: UInt8
    public var racingLine: UInt8
    public var speed: UInt8
    public var status: UInt8
    public var driverIndex: UInt8
    public var isRetired: Bool { status & 0x01 != 0 }
}

public struct ReplayFrame {
    public var timeSec: Double
    public var playerX: Double
    public var playerY: Double
    public var playerZ: Double
    public var playerYaw: Double   // 0..65536 clockwise from +z
    public var playerSpeedMph: Int
    public var playerGear: UInt8
    public var playerRevs: UInt8
    public var playerLap: UInt8
    public var playerPos: UInt8    // 1..20
    public var playerSlot: UInt8
    public var playerBackwards: Bool
    public var totalLaps: UInt8
    public var cars: [ReplayCarSample]
}

public enum ChaseCameraMode: Int, CaseIterable, Equatable {
    case closeChase = 0
    case highChase = 1
    case farChase = 2

    public var label: String {
        switch self {
        case .closeChase: return "Close Chase"
        case .highChase: return "High Chase"
        case .farChase: return "Far Chase"
        }
    }

    var distMetres: Double {
        switch self {
        case .closeChase: return 11.5
        case .highChase: return 15.0
        case .farChase: return 22.0
        }
    }

    var heightMetres: Double {
        switch self {
        case .closeChase: return 2.6
        case .highChase: return 4.2
        case .farChase: return 6.2
        }
    }

    /// Eye pitch (BBC convention: negative tilts the view downward so the player car
    /// sits cleanly in the lower fifth of the screen across all three camera angles).
    var pitchDown: Double {
        switch self {
        case .closeChase: return -1.0
        case .highChase: return -20.0
        case .farChase: return -21.0
        }
    }
}

public final class RaceReplay {
    public let track: Track
    public let trackName: String
    public let totalLaps: Int
    public private(set) var frames: [ReplayFrame] = []
    public var durationSec: Double { frames.last?.timeSec ?? 0.0 }
    public var isEmpty: Bool { frames.isEmpty }

    private var lastSceneSerial = -1
    private var startTimeSec: Double?
    private static let maxSamples = 30_000 // ~45 minutes of physics keyframes at ~11 Hz

    public init(track: Track, totalLaps: Int) {
        self.track = track
        self.trackName = DemoPlayer.prettyTrackName("\(track)")
        self.totalLaps = max(1, totalLaps)
        frames.reserveCapacity(5_000)
    }

    public static func isRacing(_ g: GameState) -> Bool {
        g.m[S.raceStarted] & 0x80 != 0
    }

    public static func totalLaps(_ g: GameState) -> Int {
        Int(g.m[S.numberOfLaps])
    }

    /// Call once per 50 Hz frame while on track during a race.
    /// Captures one keyframe per unique BBC physics tick (`g.scene_shown.serial`), avoiding
    /// duplicate VSync frames between ~11 Hz physics passes (which caused stop-start judder).
    public func recordFrame(_ g: GameState, elapsedFrame: Int) {
        let serial = g.scene_shown.serial
        guard serial != 0, serial != lastSceneSerial, frames.count < Self.maxSamples else { return }
        lastSceneSerial = serial
        let m = g.m
        let eye = Eye(m)
        let me = Int(m[S.currentPlayer])
        let len = RacingLine.trackLength(m)
        guard len > 0 else { return }
        let tNow = Double(elapsedFrame) * 0.020
        if startTimeSec == nil { startTimeSec = tNow }
        let relTime = tNow - (startTimeSec ?? tNow)

        let v = Int(m[S.playerSpeedHi])
        let mph = ((v * 33) >> 8) + 2 * v
        let pos = UInt8(Swift.min(20, Swift.max(1, Int(m[S.currentPosition]) + 1)))
        let lap = m[S.driverLapNumber + Swift.min(me, 19)]

        var cars: [ReplayCarSample] = []
        cars.reserveCapacity(20)
        for n in 0 ..< 20 {
            let seg = UInt16((Int(m[S.objectSegmentLo + n]) | (Int(m[S.objectSegmentHi + n]) << 8)) % len)
            cars.append(ReplayCarSample(
                seg: seg,
                progress: m[S.carProgress + n],
                racingLine: m[S.carRacingLine + n],
                speed: m[S.carSpeedHi + n],
                status: m[S.carStatus + n],
                driverIndex: UInt8(n)
            ))
        }

        frames.append(ReplayFrame(
            timeSec: relTime,
            playerX: eye.x,
            playerY: eye.y,
            playerZ: eye.z,
            playerYaw: eye.yaw,
            playerSpeedMph: mph,
            playerGear: m[S.gearNumber],
            playerRevs: m[S.revCount],
            playerLap: lap,
            playerPos: pos,
            playerSlot: UInt8(Swift.min(19, Swift.max(0, me))),
            playerBackwards: eye.backwards,
            totalLaps: UInt8(Swift.min(255, totalLaps)),
            cars: cars
        ))
    }
}

/// Renders a recorded RaceReplay from a smooth elevated chase camera above and behind
/// the player's car, showing the 3D circuit, kerbs, trees, grandstands, pits and all 20 cars.
public final class ChaseReplayRenderer {
    private let cars = CarArt()
    private let scenery = SceneryArt()
    private let ux = Double(WIN_W) / 320.0
    private let uy = Double(GAME_H) / 208.0
    private var smoothedYaw: Double?

    public init() {}

    public func resetCamera() {
        smoothedYaw = nil
    }

    private func wrapAngle(_ v: Double) -> Double {
        let r = v.truncatingRemainder(dividingBy: 65536.0)
        return r < 0 ? r + 65536.0 : r
    }

    private func wrapTrack(_ v: Double, _ n: Double) -> Double {
        let r = v.truncatingRemainder(dividingBy: n)
        return r < 0 ? r + n : r
    }

    private func wrapTrackDelta(_ d: Double, _ n: Double) -> Double {
        d - (d / n).rounded() * n
    }

    public func render(replay: RaceReplay, timeSec: Double, camera: ChaseCameraMode,
                       showRacingLine: Bool, buf: inout [UInt32], dt: Double = 0.0) -> ReplayFrame? {
        guard !replay.frames.isEmpty,
              let circuit = Circuit.all[trackLengthFor(replay.track)] else { return nil }

        let n = circuit.n
        let nd = Double(n)
        // Find bracketing keyframes and smoothly interpolate player + all 20 AI cars
        let (f, carAlongs, carLines) = interpolate(replay.frames, timeSec: timeSec, trackLen: nd)
        let lineProf = showRacingLine ? RacingLine.lineSet(for: replay.track)?.optimised : nil

        // Frame-rate-independent exponential yaw damping so camera glides smoothly across 60/120 Hz
        let rawYaw = wrapAngle(f.playerYaw)
        let camYaw: Double
        if let prev = smoothedYaw, dt > 0 {
            let diff = wrapped(rawYaw - prev)
            if abs(diff) > 16384 {
                camYaw = rawYaw // snap on huge jump (scrubbing)
            } else {
                let alpha = 1.0 - exp(-dt * 9.0)
                camYaw = wrapAngle(prev + diff * alpha)
            }
        } else {
            camYaw = rawYaw
        }
        smoothedYaw = camYaw

        let aRad = camYaw * Double.pi / 32768.0
        let sinY = sin(aRad), cosY = cos(aRad)
        let backDist = camera.distMetres * Circuit.METRE
        let upUnits = camera.heightMetres * Circuit.METRE / Circuit.HEIGHT
        var eye = Eye()
        eye.x = f.playerX - sinY * backDist
        eye.z = f.playerZ - cosY * backDist
        eye.y = f.playerY + upUnits
        eye.yaw = camYaw
        eye.pitch = camera.pitchDown

        let clip: Clip = (0, 0, WIN_W, GAME_H)
        let horizonBBC = 60.0 - eye.pitch
        let horizonY = (159.0 - horizonBBC) * uy

        HiResRenderer.draw_sky(&buf, horizonY)
        HiResRenderer.draw_ground(&buf, horizonY)

        let view = SceneryArt.View(eye, horizonBBC, ux, uy, clip)

        // Helper: project a world point with near-plane clipping
        func proj(_ wx: Double, _ wz: Double, _ wy: Double) -> (sx: Double, sy: Double, dist: Double, fwd: Double)? {
            let dx = wrapped(wx - eye.x), dz = wrapped(wz - eye.z)
            let fwd = dx * view.sinY + dz * view.cosY
            if fwd < 65.0 { return nil }
            let p = view.polar(wx, wz)
            if p.dist > 14000.0 { return nil }
            let l = view.line(wy, p.dist)
            return (p.across * ux, (159.0 - l) * uy, p.dist, fwd)
        }

        // Determine nearest track segment to player to draw road far-to-near (behind -> far ahead)
        let playerSeg = Int(f.cars[Int(f.playerSlot)].seg) % n
        let backSegs = 12
        let aheadSegs = 78

        let roadFar: RGB3 = (96, 96, 102)
        let roadNear: RGB3 = (60, 60, 66)
        let kerbRed: RGB3 = (178, 54, 48)
        let kerbWhite: RGB3 = (218, 218, 210)
        let edgeWhite = rgb(236, 236, 232)

        for k in stride(from: aheadSegs, through: -backSegs, by: -1) {
            let seg0 = ((playerSeg + k) % n + n) % n
            let seg1 = (seg0 + 1) % n
            // Circuit.middle is shifted +32 relative to playerSegment
            let ci0 = (seg0 - 32 + n) % n
            let ci1 = (seg1 - 32 + n) % n

            let t0 = circuit.heading(ci0), t1 = circuit.heading(ci1)
            let off = circuit.inner * circuit.half
            let y0 = circuit.height[ci0], y1 = circuit.height[ci1]

            let i0x = circuit.middle[ci0].x - t0.z * off, i0z = circuit.middle[ci0].z + t0.x * off
            let o0x = circuit.middle[ci0].x + t0.z * off, o0z = circuit.middle[ci0].z - t0.x * off
            let i1x = circuit.middle[ci1].x - t1.z * off, i1z = circuit.middle[ci1].z + t1.x * off
            let o1x = circuit.middle[ci1].x + t1.z * off, o1z = circuit.middle[ci1].z - t1.x * off

            guard let pi0 = proj(i0x, i0z, y0), let po0 = proj(o0x, o0z, y0),
                  let pi1 = proj(i1x, i1z, y1), let po1 = proj(o1x, o1z, y1) else { continue }
            if max(pi0.sx, max(po0.sx, max(pi1.sx, po1.sx))) < -60 || min(pi0.sx, min(po0.sx, min(pi1.sx, po1.sx))) > Double(WIN_W) + 60 { continue }

            let dMid = (pi0.dist + po0.dist) * 0.5
            let tCol = (1.0 - (dMid / 8000.0)).clamp(0.0, 1.0)
            let roadCol = rgb(
                UInt8(Double(roadFar.0) + (Double(roadNear.0) - Double(roadFar.0)) * tCol),
                UInt8(Double(roadFar.1) + (Double(roadNear.1) - Double(roadFar.1)) * tCol),
                UInt8(Double(roadFar.2) + (Double(roadNear.2) - Double(roadFar.2)) * tCol)
            )
            fill_polygon(&buf, [(pi0.sx, pi0.sy), (po0.sx, po0.sy), (po1.sx, po1.sy), (pi1.sx, pi1.sy)], { _ in roadCol }, clip)

            // Kerbs on both sides
            let kerbCol = (seg0 % 2 == 0) ? rgb(kerbRed.0, kerbRed.1, kerbRed.2) : rgb(kerbWhite.0, kerbWhite.1, kerbWhite.2)
            let kw = 0.065
            let ki0 = (pi0.sx + (po0.sx - pi0.sx) * kw, pi0.sy + (po0.sy - pi0.sy) * kw)
            let ki1 = (pi1.sx + (po1.sx - pi1.sx) * kw, pi1.sy + (po1.sy - pi1.sy) * kw)
            let ko0 = (po0.sx + (pi0.sx - po0.sx) * kw, po0.sy + (pi0.sy - po0.sy) * kw)
            let ko1 = (po1.sx + (pi1.sx - po1.sx) * kw, po1.sy + (pi1.sy - po1.sy) * kw)
            fill_polygon(&buf, [(pi0.sx, pi0.sy), ki0, ki1, (pi1.sx, pi1.sy)], { _ in kerbCol }, clip)
            fill_polygon(&buf, [ko0, (po0.sx, po0.sy), (po1.sx, po1.sy), ko1], { _ in kerbCol }, clip)

            // Crisp white verge lines
            draw_line(&buf, ri(pi0.sx), ri(pi0.sy), ri(pi1.sx), ri(pi1.sy), 1, edgeWhite, clip)
            draw_line(&buf, ri(po0.sx), ri(po0.sy), ri(po1.sx), ri(po1.sy), 1, edgeWhite, clip)

            // Chequered start/finish stripe across seg 0
            if seg0 == 0 {
                let checks = 10
                for c in 0 ..< checks {
                    let u0 = Double(c) / Double(checks), u1 = Double(c + 1) / Double(checks)
                    let a0 = (pi0.sx + (po0.sx - pi0.sx) * u0, pi0.sy + (po0.sy - pi0.sy) * u0)
                    let a1 = (pi0.sx + (po0.sx - pi0.sx) * u1, pi0.sy + (po0.sy - pi0.sy) * u1)
                    let b0 = (pi1.sx + (po1.sx - pi1.sx) * u0, pi1.sy + (po1.sy - pi1.sy) * u0)
                    let b1 = (pi1.sx + (po1.sx - pi1.sx) * u1, pi1.sy + (po1.sy - pi1.sy) * u1)
                    let cc = c % 2 == 0 ? rgb(244, 244, 240) : rgb(24, 24, 26)
                    fill_polygon(&buf, [a0, a1, b1, b0], { _ in cc }, clip)
                }
            }

            // Optional Optimised racing line ribbon inside replay
            if let lp = lineProf {
                let uA = lp.u[seg0], uB = lp.u[seg1]
                let z = lp.zone[seg0]
                let lCol: RGB3 = z == 2 ? (240, 56, 52) : z == 1 ? (250, 190, 44) : (56, 224, 96)
                let rw = 0.032
                let p0l = (pi0.sx + (po0.sx - pi0.sx) * (uA - rw), pi0.sy + (po0.sy - pi0.sy) * (uA - rw))
                let p0r = (pi0.sx + (po0.sx - pi0.sx) * (uA + rw), pi0.sy + (po0.sy - pi0.sy) * (uA + rw))
                let p1l = (pi1.sx + (po1.sx - pi1.sx) * (uB - rw), pi1.sy + (po1.sy - pi1.sy) * (uB - rw))
                let p1r = (pi1.sx + (po1.sx - pi1.sx) * (uB + rw), pi1.sy + (po1.sy - pi1.sy) * (uB + rw))
                let alpha = UInt8((125.0 * (1.0 - (dMid / 8000.0) * 0.5)).clamp(40, 125))
                fill_polygon(&buf, [p0l, p0r, p1r, p1l], { _ in blend_rgba(roadCol, lCol.0, lCol.1, lCol.2, alpha) }, clip)
            }
        }

        // Collect all 20 cars as depth-sorted extras alongside SceneryArt's trees & stands
        var carExtras: [(dist: Double, draw: (inout [UInt32]) -> Void)] = []
        carExtras.reserveCapacity(20)
        let carWidthMetres = 1.95
        let pixelsPerRad = 65536.0 / (2.0 * Double.pi) / 32.0

        for (slot, c) in f.cars.enumerated() {
            let isPlayer = slot == Int(f.playerSlot)
            if !isPlayer && c.isRetired { continue }

            let wx: Double, wz: Double, wy: Double, headingX: Double, headingZ: Double
            if isPlayer {
                wx = f.playerX; wz = f.playerZ; wy = f.playerY
                let py = f.playerYaw * Double.pi / 32768.0
                headingX = sin(py); headingZ = cos(py)
            } else {
                let along = wrapTrack(carAlongs[slot], nd)
                let seg = Int(along.rounded(.down)) % n
                let on = along - Double(seg)
                let ci = (seg - 32 + n) % n
                let ciNext = (ci + 1) % n
                let h0 = circuit.heading(ci), h1 = circuit.heading(ciNext)
                let hx = h0.x + (h1.x - h0.x) * on
                let hz = h0.z + (h1.z - h0.z) * on
                let hl = (hx * hx + hz * hz).squareRoot()
                let tx = hl > 1e-6 ? hx / hl : h0.x
                let tz = hl > 1e-6 ? hz / hl : h0.z
                let off = circuit.inner * circuit.half * (1.0 - carLines[slot] / 128.0)
                wx = circuit.middle[ci].x + (circuit.middle[ciNext].x - circuit.middle[ci].x) * on - tz * off
                wz = circuit.middle[ci].z + (circuit.middle[ciNext].z - circuit.middle[ci].z) * on + tx * off
                wy = circuit.height[ci] + (circuit.height[ciNext] - circuit.height[ci]) * on
                headingX = tx; headingZ = tz
            }

            guard let pt = proj(wx, wz, wy) else { continue }
            if pt.sx < -120 || pt.sx > Double(WIN_W) + 120 { continue }
            // Perspective car width in screen pixels
            let carW = (carWidthMetres * Circuit.METRE) / pt.dist * pixelsPerRad * ux
            let carH = carW * 0.50
            if carW < 2.0 { continue }

            // Check if viewed from behind or front-on (dot product of car heading with camera forward)
            let fromBehind = (headingX * sinY + headingZ * cosY) >= 0.0
            let livery = isPlayer ? 1 : (Int(c.driverIndex) & 3) // highlight player car in crimson red!
            let drawBox = Rect(
                x: ri(pt.sx - carW * 0.5),
                y: ri(pt.sy - carH),
                w: Swift.max(1, ri(carW)),
                h: Swift.max(1, ri(carH))
            )

            carExtras.append((dist: pt.dist, draw: { [self] b in
                // Soft elliptical shadow on tarmac underneath car
                let shRect = Rect(x: ri(pt.sx - carW * 0.54), y: ri(pt.sy - carH * 0.14),
                                  w: Swift.max(2, ri(carW * 1.08)), h: Swift.max(2, ri(carH * 0.24)))
                fill_ellipse(&b, shRect, rgb(24, 24, 28), clip)

                if fromBehind {
                    cars.drawRear(&b, drawBox, livery, uy / ux, clip)
                } else {
                    cars.drawFront(&b, centre: pt.sx, bottom: pt.sy, height: carH, livery, uy / ux, clip)
                }

                // Crisp marker pip above the player's car so it's unmistakable in a pack
                if isPlayer {
                    let tipY = Double(drawBox.y) - 6.0
                    let tri: [(Double, Double)] = [(pt.sx, tipY), (pt.sx - 7, tipY - 10), (pt.sx + 7, tipY - 10)]
                    fill_polygon(&b, tri, { _ in rgb(255, 232, 64) }, clip)
                    draw_line(&b, ri(pt.sx - 7), ri(tipY - 10), ri(pt.sx + 7), ri(tipY - 10), 1, rgb(20, 20, 24), clip)
                }
            }))
        }

        scenery.drawWithExtras(&buf, view, circuit, ux, uy, clip, extras: carExtras)
        return f
    }

    private func trackLengthFor(_ track: Track) -> Int {
        switch track {
        case .BrandsHatch: return 914
        case .DoningtonPark: return 719
        case .Nurburgring: return 982
        case .OultonPark: return 819
        case .Silverstone: return 1024
        case .Snetterton: return 686
        }
    }

    /// Catmull-Rom spline evaluation on scalar values (already unwrapped around p1)
    private func catmullRom(_ p0: Double, _ p1: Double, _ p2: Double, _ p3: Double, _ t: Double) -> Double {
        let t2 = t * t, t3 = t2 * t
        return 0.5 * (
            (2.0 * p1) +
            (-p0 + p2) * t +
            (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 +
            (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
        )
    }

    private func interpolate(_ frames: [ReplayFrame], timeSec: Double, trackLen n: Double) -> (ReplayFrame, [Double], [Double]) {
        func rawState(_ fr: ReplayFrame) -> (ReplayFrame, [Double], [Double]) {
            let alongs = fr.cars.map { Double($0.seg) + Double($0.progress) / 256.0 }
            let lines = fr.cars.map { Double($0.racingLine) }
            return (fr, alongs, lines)
        }
        if timeSec <= frames[0].timeSec { return rawState(frames[0]) }
        if timeSec >= frames[frames.count - 1].timeSec { return rawState(frames[frames.count - 1]) }
        var lo = 0, hi = frames.count - 1
        while lo + 1 < hi {
            let mid = (lo + hi) / 2
            if frames[mid].timeSec <= timeSec { lo = mid } else { hi = mid }
        }
        let a = frames[lo], b = frames[hi]
        let span = b.timeSec - a.timeSec
        guard span > 1e-6 else { return rawState(a) }
        let t = ((timeSec - a.timeSec) / span).clamp(0.0, 1.0)

        let p0f = frames[Swift.max(0, lo - 1)]
        let p3f = frames[Swift.min(frames.count - 1, hi + 1)]
        let dx12 = wrapped(b.playerX - a.playerX)
        let dy12 = wrapped(b.playerY - a.playerY)
        let dz12 = wrapped(b.playerZ - a.playerZ)
        let dyaw12 = wrapped(b.playerYaw - a.playerYaw)

        var out = a
        out.timeSec = timeSec
        // Smooth Catmull-Rom for player trajectory & heading (falls back to linear on teleports/resets)
        let useSpline = (dx12 * dx12 + dz12 * dz12) < (1500.0 * 1500.0) && lo > 0 && hi + 1 < frames.count
        if useSpline {
            out.playerX = a.playerX + catmullRom(wrapped(p0f.playerX - a.playerX), 0, dx12, wrapped(p3f.playerX - a.playerX), t)
            out.playerY = a.playerY + catmullRom(wrapped(p0f.playerY - a.playerY), 0, dy12, wrapped(p3f.playerY - a.playerY), t)
            out.playerZ = a.playerZ + catmullRom(wrapped(p0f.playerZ - a.playerZ), 0, dz12, wrapped(p3f.playerZ - a.playerZ), t)
            out.playerYaw = wrapAngle(a.playerYaw + catmullRom(wrapped(p0f.playerYaw - a.playerYaw), 0, dyaw12, wrapped(p3f.playerYaw - a.playerYaw), t))
        } else {
            out.playerX = a.playerX + dx12 * t
            out.playerY = a.playerY + dy12 * t
            out.playerZ = a.playerZ + dz12 * t
            out.playerYaw = wrapAngle(a.playerYaw + dyaw12 * t)
        }
        out.playerSpeedMph = Int((Double(a.playerSpeedMph) + Double(b.playerSpeedMph - a.playerSpeedMph) * t).rounded())

        // Continuous unwrapped interpolation for ALL 20 AI cars across segment boundaries (including n-1 -> 0)
        let count = Swift.min(a.cars.count, b.cars.count)
        var alongs = [Double](repeating: 0.0, count: count)
        var lines = [Double](repeating: 0.0, count: count)
        for i in 0 ..< count {
            let sA = Double(a.cars[i].seg) + Double(a.cars[i].progress) / 256.0
            let sB = Double(b.cars[i].seg) + Double(b.cars[i].progress) / 256.0
            let dS = wrapTrackDelta(sB - sA, n)
            let dL = Double(b.cars[i].racingLine) - Double(a.cars[i].racingLine)
            if abs(dS) < 12.0 {
                let along = wrapTrack(sA + dS * t, n)
                alongs[i] = along
                lines[i] = Double(a.cars[i].racingLine) + dL * t
            } else {
                alongs[i] = sA
                lines[i] = Double(a.cars[i].racingLine)
            }
        }
        return (out, alongs, lines)
    }
}
