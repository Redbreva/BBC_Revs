// Practice-only optimal racing line overlay for Hi-Res mode.
// Loads both "Conservative" (safer [0.20, 0.80] line) and "Optimised" (min-curvature
// kerb-to-kerb line) along with per-segment throttle/lift/brake zones derived from the
// game's own 6502 physics. Strictly hidden during Qualifying and Race sessions.

import Foundation

public enum RacingLineMode: Int, CaseIterable, Equatable {
    case off = 0
    case conservative = 1
    case optimised = 2

    public var label: String {
        switch self {
        case .off: return "Off"
        case .conservative: return "Conservative"
        case .optimised: return "Optimised"
        }
    }

    public var shortLabel: String {
        switch self {
        case .off: return "OFF"
        case .conservative: return "CONS"
        case .optimised: return "OPT"
        }
    }

    public var next: RacingLineMode {
        switch self {
        case .off: return .conservative
        case .conservative: return .optimised
        case .optimised: return .off
        }
    }
}

public struct TrackLineProfile {
    /// Lateral position across the tarmac per player segment (0.0 = inner verge, 1.0 = outer verge).
    public let u: [Double]
    /// 0 = throttle on (green), 1 = lift / turn-in (amber), 2 = braking zone (red).
    public let zone: [UInt8]
    /// Reference speed in mph per segment from the verified physics lap.
    public let speed: [Int]
    public let lapTime: String
    public let rearWing: Int
    public let frontWing: Int
}

public struct TrackLineSet {
    public let trackName: String
    public let conservative: TrackLineProfile
    public let optimised: TrackLineProfile

    public func profile(for mode: RacingLineMode) -> TrackLineProfile? {
        switch mode {
        case .off: return nil
        case .conservative: return conservative
        case .optimised: return optimised
        }
    }
}

public enum RacingLine {
    private static let byLength: [Int: TrackLineSet] = {
        guard let obj = try? JSONSerialization.jsonObject(with: resourceData("optimal_lines", "json")) as? [String: [String: [String: Any]]] else {
            return [:]
        }
        func parse(_ d: [String: Any]) -> TrackLineProfile? {
            guard let u = (d["u"] as? [NSNumber])?.map({ $0.doubleValue }),
                  let z = (d["zone"] as? [NSNumber])?.map({ UInt8($0.intValue) }),
                  let s = (d["speed"] as? [NSNumber])?.map({ $0.intValue }),
                  !u.isEmpty, u.count == z.count, u.count == s.count else { return nil }
            return TrackLineProfile(
                u: u,
                zone: z,
                speed: s,
                lapTime: (d["lapTime"] as? String) ?? "--:--.-",
                rearWing: (d["rearWing"] as? NSNumber)?.intValue ?? 20,
                frontWing: (d["frontWing"] as? NSNumber)?.intValue ?? 14
            )
        }
        var out: [Int: TrackLineSet] = [:]
        for (name, modes) in obj {
            guard let cDict = modes["conservative"], let oDict = modes["optimised"],
                  let cons = parse(cDict), let opt = parse(oDict),
                  cons.u.count == opt.u.count else { continue }
            out[cons.u.count] = TrackLineSet(trackName: name, conservative: cons, optimised: opt)
        }
        return out
    }()

    /// True ONLY in Practice mode (qualifyingTime has bit 7 set = 0xFF, and raceStarted bit 7 = 0).
    /// Qualifying and Race sessions always return false.
    @inline(__always)
    public static func isPractice(_ m: Mem) -> Bool {
        (m[S.qualifyingTime] & 0x80 != 0) && (m[S.raceStarted] & 0x80 == 0)
    }

    public static func trackLength(_ m: Mem) -> Int {
        Int(m[S.trackLength]) | (Int(m[S.trackLength + 1]) << 8)
    }

    public static func lineSet(for m: Mem) -> TrackLineSet? {
        byLength[trackLength(m)]
    }

    public static func lineSet(for track: Track) -> TrackLineSet? {
        let wanted = "\(track)"
        return byLength.values.first { $0.trackName == wanted }
    }

    /// Corner/section name for live commentary and HUD telemetry.
    public static func sectionName(track: String, segment: Int, length: Int) -> String {
        guard length > 0 else { return "Track" }
        let startLine: Int
        switch track {
        case "Silverstone": startLine = 0
        case "BrandsHatch": startLine = 0
        case "DoningtonPark": startLine = 0
        case "OultonPark": startLine = 0
        case "Snetterton": startLine = 0
        case "Nurburgring": startLine = 0
        default: startLine = 0
        }
        let d = ((segment - startLine) % length + length) % length
        let f = Double(d) / Double(length)
        switch track {
        case "Silverstone":
            switch d {
            case 0 ..< 95: return "Start/Finish Straight"
            case 95 ..< 145: return "Copse"
            case 145 ..< 225: return "Maggotts Approach"
            case 225 ..< 270: return "Maggotts"
            case 270 ..< 345: return "Becketts"
            case 345 ..< 405: return "Chapel Curve"
            case 405 ..< 545: return "Hangar Straight"
            case 545 ..< 620: return "Stowe"
            case 620 ..< 685: return "Club Straight"
            case 685 ..< 750: return "Club"
            case 750 ..< 805: return "Abbey Approach"
            case 805 ..< 845: return "Abbey"
            case 845 ..< 965: return "Bridge Straight"
            default: return "Woodcote Chicane"
            }
        case "BrandsHatch":
            switch f {
            case 0.0 ..< 0.09: return "Brabham Straight"
            case 0.09 ..< 0.17: return "Paddock Hill Bend"
            case 0.17 ..< 0.25: return "Druids Hairpin"
            case 0.25 ..< 0.34: return "Graham Hill Bend"
            case 0.34 ..< 0.44: return "Cooper Straight"
            case 0.44 ..< 0.56: return "Surtees & Pilgrims Drop"
            case 0.56 ..< 0.68: return "Hawthorn Bend"
            case 0.68 ..< 0.78: return "Westfield & Dingle Dell"
            case 0.78 ..< 0.88: return "Sheene Curve & Stirlings"
            default: return "Clearways & Clark Curve"
            }
        case "DoningtonPark":
            switch f {
            case 0.0 ..< 0.12: return "Wheatcroft Straight"
            case 0.12 ..< 0.24: return "Redgate"
            case 0.24 ..< 0.36: return "Craner Curves"
            case 0.36 ..< 0.48: return "Old Hairpin"
            case 0.48 ..< 0.60: return "Starkey's & Schwantz"
            case 0.60 ..< 0.72: return "McLeans"
            case 0.72 ..< 0.84: return "Coppice"
            default: return "Goddard's Chicane"
            }
        case "OultonPark":
            switch f {
            case 0.0 ..< 0.12: return "Start/Finish & Old Hall"
            case 0.12 ..< 0.26: return "The Avenue & Cascades"
            case 0.26 ..< 0.40: return "Lakeside & Island Bend"
            case 0.40 ..< 0.52: return "Shell Oils Corner"
            case 0.52 ..< 0.64: return "Britten's & Hilltop"
            case 0.64 ..< 0.76: return "Knickerbrook"
            case 0.76 ..< 0.88: return "Druids"
            default: return "Lodge Corner & Deer Leap"
            }
        case "Snetterton":
            switch f {
            case 0.0 ..< 0.14: return "Senna Straight"
            case 0.14 ..< 0.28: return "Riches"
            case 0.28 ..< 0.42: return "Sear Corner"
            case 0.42 ..< 0.60: return "Revett Straight"
            case 0.60 ..< 0.76: return "Esses"
            case 0.76 ..< 0.88: return "Coram Curve"
            default: return "Russell Chicane"
            }
        case "Nurburgring":
            switch f {
            case 0.0 ..< 0.10: return "Start/Finish Straight"
            case 0.10 ..< 0.22: return "Castrol-S & Arena"
            case 0.22 ..< 0.34: return "Ford-Kurve"
            case 0.34 ..< 0.46: return "Dunlop-Kehre"
            case 0.46 ..< 0.58: return "Schumacher-S"
            case 0.58 ..< 0.70: return "Bit-Kurve"
            case 0.70 ..< 0.82: return "Hatzenbach-Bogen"
            case 0.82 ..< 0.92: return "Veedol-Schikane"
            default: return "Coca-Cola Kurve"
            }
        default:
            return "Sector \(Int(f * 3) + 1)"
        }
    }

    // Colours: Green = Throttle On, Amber = Lift / Turn-in, Red = Braking Zone
    private static let colThrottle: RGB3 = (56, 224, 96)
    private static let colLift: RGB3 = (250, 190, 44)
    private static let colBrake: RGB3 = (240, 56, 52)
    private static let colBrakeBar: RGB3 = (255, 240, 232)

    @inline(__always) private static func zoneColour(_ z: UInt8) -> RGB3 {
        switch z {
        case 2: return colBrake
        case 1: return colLift
        default: return colThrottle
        }
    }

    /// Draws the Practice-only racing line ribbon on top of the tarmac, strictly clipped to the
    /// rendered road span per scanline and to the horizon line so it never floats into the sky or grass.
    static func draw(_ buf: inout [UInt32], _ s: Scene, _ m: Mem, _ c: Circuit,
                     _ mode: RacingLineMode, _ roadBounds: [(Int, Int)],
                     _ ux: Double, _ uy: Double, _ clip: Clip) {
        guard mode != .off, !s.fence, isPractice(m),
              let set = lineSet(for: m), let prof = set.profile(for: mode) else { return }

        let n = c.n
        guard prof.u.count == n else { return }
        let view = SceneryArt.View(s, c, ux, uy, clip)
        let way = view.eye.backwards ? -1 : 1
        // Player segment index in track_circuits / optimal_lines coordinates
        let segNow = (Int(m[S.objectSegmentLo + 23]) | (Int(m[S.objectSegmentHi + 23]) << 8)) % n
        let horizonY = (159.0 - view.horizon) * uy
        let halfRibbonUnits = 9.5   // sleek, unobtrusive tarmac ribbon (~0.36m half-width)
        let halfBarUnits = 36.0     // crisp horizontal brake-point marker bar at throttle/lift -> brake transition

        struct RibbonPoint {
            let lx, ly, rx, ry: Double
            let blx, bly, brx, bry: Double
            let dist: Double
            let zone: UInt8
            let isBrakeStart: Bool
        }

        func projectWorld(_ x: Double, _ z: Double, _ y: Double) -> (sx: Double, sy: Double, dist: Double)? {
            let dx = wrapped(x - view.eye.x), dz = wrapped(z - view.eye.z)
            if dx * view.sinY + dz * view.cosY < 60.0 { return nil }
            let p = view.polar(x, z)
            if p.dist < 80.0 || p.dist > 5200.0 { return nil }
            if abs(p.across - 160.0) > 220.0 { return nil }
            let l = view.line(y, p.dist)
            if l > view.horizon + 0.5 { return nil }
            return (p.across * ux, (159.0 - l) * uy, p.dist)
        }

        var pts: [RibbonPoint] = []
        pts.reserveCapacity(46)
        for k in 1 ... 46 {
            let seg = ((segNow + k * way) % n + n) % n
            let prevSeg = ((seg - way) % n + n) % n
            // Scenery.Circuit.middle is shifted +32 relative to playerSegment / track_circuits.
            let ci = (seg - 32 + n) % n
            let t = c.heading(ci)
            let u = prof.u[seg]
            let offC = c.inner * c.half * (1.0 - 2.0 * u)
            let cx = c.middle[ci].x - t.z * offC
            let cz = c.middle[ci].z + t.x * offC
            let cy = c.height[ci]
            let z = prof.zone[seg]
            let brakeStart = z == 2 && prof.zone[prevSeg] != 2

            // Ribbon left/right edges perpendicular to road heading
            let lx = cx - t.z * halfRibbonUnits, lz = cz + t.x * halfRibbonUnits
            let rx = cx + t.z * halfRibbonUnits, rz = cz - t.x * halfRibbonUnits
            let blx = cx - t.z * halfBarUnits, blz = cz + t.x * halfBarUnits
            let brx = cx + t.z * halfBarUnits, brz = cz - t.x * halfBarUnits

            guard let pl = projectWorld(lx, lz, cy), let pr = projectWorld(rx, rz, cy) else { continue }
            let pbl = projectWorld(blx, blz, cy) ?? pl
            let pbr = projectWorld(brx, brz, cy) ?? pr
            pts.append(RibbonPoint(lx: pl.sx, ly: pl.sy, rx: pr.sx, ry: pr.sy,
                                   blx: pbl.sx, bly: pbl.sy, brx: pbr.sx, bry: pbr.sy,
                                   dist: (pl.dist + pr.dist) * 0.5, zone: z, isBrakeStart: brakeStart))
        }
        guard pts.count >= 2 else { return }

        // Draw far-to-near so near segments cleanly overlap far ones
        let maxScan = Swift.min(roadBounds.count, clip.3)
        for k in stride(from: pts.count - 2, through: 0, by: -1) {
            let a = pts[k], b = pts[k + 1]
            // Avoid connecting across huge distance jumps (e.g. off-track/back-facing wrap)
            if abs(b.dist - a.dist) > 700.0 { continue }
            let col = zoneColour(a.zone)
            let fade = (1.0 - (a.dist / 5200.0) * 0.60).clamp(0.25, 1.0)
            let alpha = UInt8((115.0 * fade).rounded())
            let quad = [(a.lx, a.ly), (a.rx, a.ry), (b.rx, b.ry), (b.lx, b.ly)]
            fillQuadClippedToRoad(&buf, quad, col, alpha, roadBounds, maxScan, horizonY, clip)

            // Crisp brake-point marker bar across the line where braking begins
            if a.isBrakeStart {
                let dxl = (b.blx - a.blx) * 0.30, dyl = (b.bly - a.bly) * 0.30
                let dxr = (b.brx - a.brx) * 0.30, dyr = (b.bry - a.bry) * 0.30
                let bar = [(a.blx, a.bly), (a.brx, a.bry), (a.brx + dxr, a.bry + dyr), (a.blx + dxl, a.bly + dyl)]
                fillQuadClippedToRoad(&buf, bar, colBrakeBar, UInt8((165.0 * fade).rounded()), roadBounds, maxScan, horizonY, clip)
            }
        }
    }

    /// Scanline-fills a translucent quad strictly inside the rendered tarmac road bounds per row.
    private static func fillQuadClippedToRoad(_ buf: inout [UInt32], _ quad: [(Double, Double)],
                                              _ col: RGB3, _ alpha: UInt8,
                                              _ roadBounds: [(Int, Int)], _ maxScan: Int,
                                              _ horizonY: Double, _ clip: Clip) {
        let minY = Swift.max(clip.1, Swift.max(Int(horizonY.rounded(.up)), Int(quad.map(\.1).min()!.rounded(.down))))
        let maxY = Swift.min(maxScan - 1, Int(quad.map(\.1).max()!.rounded(.up)))
        if minY > maxY { return }
        let n = quad.count
        for y in minY ... maxY {
            let (roadL, roadR) = roadBounds[y]
            if roadL > roadR { continue }
            let yf = Double(y) + 0.5
            var xMin = Double.infinity, xMax = -Double.infinity
            for i in 0 ..< n {
                let p0 = quad[i], p1 = quad[(i + 1) % n]
                if (p0.1 <= yf && p1.1 > yf) || (p1.1 <= yf && p0.1 > yf) {
                    let t = (yf - p0.1) / (p1.1 - p0.1)
                    let x = p0.0 + t * (p1.0 - p0.0)
                    if x < xMin { xMin = x }
                    if x > xMax { xMax = x }
                }
            }
            if xMin > xMax { continue }
            let x0 = Swift.max(clip.0, Swift.max(roadL, Int(xMin.rounded(.down))))
            let x1 = Swift.min(clip.2 - 1, Swift.min(roadR, Int(xMax.rounded(.up))))
            if x0 > x1 { continue }
            let row = y * WIN_W
            for x in x0 ... x1 {
                let idx = row + x
                buf[idx] = blend_rgba(buf[idx], col.0, col.1, col.2, alpha)
            }
        }
    }
}
