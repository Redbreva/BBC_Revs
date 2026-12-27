import XCTest
@testable import RevsCore

/// What the Hi-Res view adds beside the road, and the other cars' engines, against the game's own figures
final class SceneryTests: XCTestCase {
    private func load(_ t: Track) throws -> GameData {
        guard let d = try? GameData.load(t) else { throw XCTSkip("no game data") }
        return d
    }

    /// Every circuit has its scenery, and the road's middle and heights are where the game's own segments are
    func testCircuitsMatchTheGame() throws {
        for (track, comp) in Trace.runs where !comp {
            let data = try load(track)
            var checked = 0, worst = 0.0
            _ = Trace.trace(track, false, 700, data) { f, g, _, _, _, _ in
                guard f == 700, let c = Circuit.of(g.m) else { return }
                let m = g.m
                func at(_ lo: Int, _ hi: Int) -> Double { Double(Int16(bitPattern: UInt16(m[lo]) | UInt16(m[hi]) << 8)) }
                let front = Int(m[S.objectSegmentLo + 23]) | Int(m[S.objectSegmentHi + 23]) << 8
                for back in 0 ..< 33 {
                    let i = (Int(m[S.frontSegmentIndex]) + 120 - 3 * back) % 120, s = (front + c.n - back) % c.n
                    let xi = at(S.xSegmentCoordILo + i, S.xSegmentCoordIHi + i), zi = at(S.zSegmentCoordILo + i, S.zSegmentCoordIHi + i)
                    let xo = at(S.xSegmentCoordOLo + i, S.xSegmentCoordOHi + i), zo = at(S.zSegmentCoordOLo + i, S.zSegmentCoordOHi + i)
                    let mx = xi + wrapped(xo - xi) / 2, mz = zi + wrapped(zo - zi) / 2
                    worst = Swift.max(worst, abs(wrapped(mx - c.middle[s].x)), abs(wrapped(mz - c.middle[s].z)))
                    XCTAssertEqual(at(S.ySegmentCoordILo + i, S.ySegmentCoordIHi + i), c.height[s], "\(track) \(s)")
                    let t = c.heading(s)
                    XCTAssertEqual((wrapped(xi - mx) * -t.z + wrapped(zi - mz) * t.x) > 0, c.inner > 0, "\(track): the inner verge's side at \(s)")
                    checked += 1
                }
            }
            XCTAssertEqual(checked, 33, "\(track)")
            XCTAssertLessThan(worst, 40, "\(track): a third of a segment")
        }
        XCTAssertEqual(Circuit.all.count, 6)
        for c in Circuit.all.values {
            for t in c.trees {
                let gap = c.middle.map { let x = wrapped($0.x - t.x), z = wrapped($0.z - t.z); return (x * x + z * z).squareRoot() }.min()!
                XCTAssertGreaterThan(gap - c.half, 6.5 * Circuit.METRE)
            }
        }
    }

    /// The verges the game drew are where this view puts them, so that the scenery stands still beside the road
    func testSeenAsTheGameSeesIt() throws {
        for run in [0, 1, 5] {
            let (track, comp) = Trace.runs[run]
            let data = try load(track)
            var miss: [Double] = []
            _ = Trace.trace(track, comp, 1500, data) { f, g, snap, _, _, _ in
                guard f >= 900, f % 50 == 0, snap.end_ula_ctrl & 2 == 0, let c = Circuit.of(g.m), !g.scene_shown.fence else { return }
                let s = g.scene_shown, v = SceneryArt.View(s, c, 3, 2.8125, (0, 0, WIN_W, GAME_H))
                // This view's verges, in BBC pixels and lines
                var ours: [[(Double, Double)]] = [[], []]
                for k in 1 ... 40 {
                    let i = ((v.eye.front - 32 + k) % c.n + c.n) % c.n, t = c.heading(i), p = c.middle[i]
                    for (j, side) in [c.half, -c.half].enumerated() {
                        let q = v.polar(p.x - t.z * side, p.z + t.x * side)
                        ours[j].append((q.across, v.line(c.height[i], q.dist)))
                    }
                }
                for e in s.edges where e.kind == 1 || e.kind == 2 {
                    for p in e.points where p.drawn {
                        let x = 160 + Double(p.yaw) / 32, y = Double(Int8(bitPattern: p.pitch))
                        guard abs(x - 160) < 200, y > 20 else { continue }
                        // How far from the nearer of our two verges
                        var best = 1e9
                        for line in ours { for k in 0 ..< line.count - 1 {
                            let (ax, ay) = line[k], (bx, by) = line[k + 1], dx = bx - ax, dy = by - ay
                            let t = Swift.min(Swift.max(((x - ax) * dx + (y - ay) * dy) / Swift.max(dx * dx + dy * dy, 1e-9), 0), 1)
                            let ex = ax + dx * t - x, ey = ay + dy * t - y
                            best = Swift.min(best, (ex * ex + ey * ey).squareRoot())
                        } }
                        miss.append(best)
                    }
                }
            }
            miss.sort()
            XCTAssertGreaterThan(miss.count, 100, "\(track)")
            XCTAssertLessThan(miss[miss.count / 2], 1, "\(track): BBC pixels, half of them")
            XCTAssertLessThan(miss[miss.count * 95 / 100], 2, "\(track): BBC pixels, nearly all of them")
        }
    }

    /// The revs worked out for the other cars are the player's own rev counter, given the player's speed and gear
    func testRevsAreTheGames() throws {
        let data = try load(.Silverstone)
        var checked = 0
        _ = Trace.trace(.Silverstone, false, 1500, data) { f, g, _, _, _, _ in
            let m = g.m, gear = Int(m[S.gearNumber])
            guard m[S.engineStatus] & 0x80 != 0, gear >= 2, m[S.clutchEngaged] & 0x80 == 0, m[S.revCount] > 10 else { return }
            let speed = Double(m[S.playerSpeedHi]) + Double(m[S.playerSpeedLo]) / 256
            // Within what one pass of the game can change it by (the speed moves on after the revs are set)
            XCTAssertEqual(RivalEars.revs(m, speed: speed, gear: gear), Double(m[S.revCount]), accuracy: 12, "frame \(f)")
            checked += 1
        }
        XCTAssertGreaterThan(checked, 200)
    }

    /// While the others' laps are run through after the player's time is up, the map does not show them racing round
    func testPleaseWait() throws {
        guard let data = try? GameData.load(.Silverstone) else { throw XCTSkip("no game data") }
        let map = TrackMap(true_start: true)
        var win = [UInt32](repeating: 0, count: WIN_W * WIN_H), driving = 0, waiting = 0
        _ = Trace.trace(.Silverstone, true, 2000, data) { f, g, snap, _, _, _ in
            guard f % 50 == 0, f < 3500, snap.end_ula_ctrl & 2 == 0 else { return }
            for i in win.indices { win[i] = 0 }
            map.draw(&win, g.m, others: !g.finishing)
            let blue = win.contains(0x005A_C8FA)
            if g.finishing {
                waiting += 1
                XCTAssertFalse(blue, "frame \(f)")
                let words = g.scene.text.sorted { ($0.key.y, $0.key.x) < ($1.key.y, $1.key.x) }.map { String(UnicodeScalar($0.value)) }.joined()
                XCTAssertTrue(words.contains("PLEASE"), words)
            } else { driving += 1; XCTAssertTrue(blue, "frame \(f)") }
        }
        XCTAssertGreaterThan(driving, 5)
        XCTAssertGreaterThan(waiting, 5)
    }

    /// Running into the fence: the view is still there behind it, it moves, and it is dark when the game takes over again
    func testCrash() throws {
        let data = try load(.Silverstone), hr = HiResRenderer()
        var seen = 0
        _ = Trace.trace(.Silverstone, false, 900, data) { f, g, snap, _, _, _ in
            guard f == 900, snap.end_ula_ctrl & 2 == 0 else { return }
            let count = g.m[S.irqCounter], size = WIN_W * GAME_H
            func picture(_ at: UInt8, _ fence: Bool) -> [UInt32] {
                var win = [UInt32](repeating: 0, count: WIN_W * WIN_H)
                g.m[S.irqCounter] = at
                g.scene_shown.fence = fence
                hr.render(g, data.mos_font, &win)
                return Array(win[0 ..< size])
            }
            let plain = picture(156, false), hit = picture(156, true), later = picture(190, true), end = picture(255, true)
            func same(_ a: [UInt32], _ b: [UInt32]) -> Double { Double(zip(a, b).filter { $0 == $1 }.count) / Double(size) }
            XCTAssertLessThan(same(plain, hit), 0.9)
            XCTAssertLessThan(same(hit, later), 0.5)
            func light(_ p: [UInt32]) -> Int { p.reduce(0) { $0 + Int($1 >> 8 & 255) } / size }
            XCTAssertGreaterThan(light(later), 40)
            XCTAssertLessThan(light(end), 25)
            XCTAssertEqual(picture(156, false), plain)   // and nothing is left of it
            g.m[S.irqCounter] = count
            seen += 1
        }
        XCTAssertEqual(seen, 1)
    }

    /// Nothing is heard alone in practice; in the race, three cars at the most, the nearest first and none past 180 m
    func testWhoIsHeard() throws {
        let data = try load(.Silverstone)
        _ = Trace.trace(.Silverstone, false, 900, data) { _, g, snap, _, _, _ in
            if snap.end_ula_ctrl & 2 == 0 { XCTAssertEqual(RivalEars().hear(g.m), []) }
        }
        var heard = 0
        let ears = RivalEars(), mix = RivalMix()
        _ = Trace.trace(.Silverstone, true, 2700, data) { f, g, snap, _, _, _ in
            guard f > 4400, snap.end_ula_ctrl & 2 == 0 else { return }
            let r = ears.hear(g.m)
            XCTAssertLessThanOrEqual(r.count, 3)
            XCTAssertEqual(r.map { $0.distance }, r.map { $0.distance }.sorted())
            for c in r { XCTAssertLessThan(c.distance, 180); XCTAssertLessThanOrEqual(abs(c.side), 1); XCTAssertTrue((1000 ... 10000).contains(c.rpm)) }
            heard += r.count
            mix.set(r)
            for _ in 0 ..< 960 { let (a, b) = mix.next(48000); XCTAssertTrue(abs(a) < 1.5 && abs(b) < 1.5) }
        }
        XCTAssertGreaterThan(heard, 1000)
        mix.set([])
        for _ in 0 ..< 96000 { _ = mix.next(48000) }
        XCTAssertTrue(mix.silent)
        XCTAssertTrue(mix.next(48000) == (0, 0))
    }

    /// Regression test for crash in SceneryArt.shadow when a tree's shadow projects entirely below
    /// or above the clipped viewport (e.g. during a steep camera pitch/crash).
    func testTreeShadowClippedOffScreen() throws {
        let data = try load(.Silverstone)
        _ = data
        guard let c = Circuit.all.values.first(where: { !$0.trees.isEmpty }),
              let tree = c.trees.first else {
            throw XCTSkip("no circuit tree")
        }
        let art = SceneryArt()
        var buf = [UInt32](repeating: 0, count: WIN_W * WIN_H)
        let clip: Clip = (0, 0, WIN_W, GAME_H)
        // Put eye ~200 units away looking straight at the tree, testing extreme vertical offsets
        for dy in [-600.0, -400.0, -250.0, 250.0, 400.0, 600.0] {
            var eye = Eye()
            eye.x = tree.x
            eye.z = tree.z - 220
            eye.y = tree.y + dy
            eye.yaw = 0
            eye.pitch = dy < 0 ? 110 : -110
            let v = SceneryArt.View(eye, 60, Double(WIN_W) / 320.0, Double(GAME_H) / 208.0, clip)
            art.drawWithExtras(&buf, v, c, Double(WIN_W) / 320.0, Double(GAME_H) / 208.0, clip, extras: [])
        }
        // Also test normal SceneryArt.draw with a sharply pitched scene view right by the tree
        var scene = Scene()
        scene.eye.x = tree.x
        scene.eye.z = tree.z - 220
        scene.eye.y = tree.y - 300
        scene.eye.yaw = 0
        scene.eye.pitch = 100
        scene.horizon = 1
        let m = Mem()
        art.draw(&buf, scene, m, c, Double(WIN_W) / 320.0, Double(GAME_H) / 208.0, clip) { _, _ in }
    }
}
