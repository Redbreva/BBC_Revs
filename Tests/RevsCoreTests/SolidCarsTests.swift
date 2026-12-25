import XCTest
@testable import RevsCore

/// Cars that cannot be driven through (Hi-Res only). In the scripted race the player stands on the grid as the others come
/// by; here each car behind is held on a line straight through the player.
final class SolidCarsTests: XCTestCase {
    private func race(solid: Bool) throws -> (passes: Int, overlaps: Int, worst: Double, touches: Int) {
        guard let data = try? GameData.load(.Silverstone) else { throw XCTSkip("no game data") }
        var out = (passes: 0, overlaps: 0, worst: 0.0, touches: 0), serial = -1
        _ = Trace.trace(.Silverstone, true, 2700, data) { f, g, snap, _, _, _ in
            Extras.solid_cars = solid
            guard f > 4400, snap.end_ula_ctrl & 2 == 0, g.scene_shown.serial != serial else { return }
            serial = g.scene_shown.serial
            let m = g.m, me = Int(m[S.currentPlayer])
            out.passes += 1
            for n in 0 ..< 20 where n != me {
                guard let p = SolidCars.place(m, n) else { continue }
                let c = SolidCars.meeting(m, p)
                if c.overlap > -0.15 { out.touches += 1 }
                if c.overlap > 0.15 { out.overlaps += 1; out.worst = max(out.worst, c.overlap) }
                if c.along < 0 { g.m[S.carRacingLine + n] = m[S.carRacingLine + me]; g.m[S.carSteering + n] = 0 }
            }
        }
        Extras.solid_cars = false
        return out
    }

    func testCarsAreSolid() throws {
        XCTAssertFalse(Extras.solid_cars, "off unless the app asks: the BBC's rules")
        let bbc = try race(solid: false), ours = try race(solid: true)
        XCTAssertGreaterThan(bbc.passes, 100)
        XCTAssertGreaterThan(bbc.overlaps, 50, "on the BBC they go through")
        XCTAssertGreaterThan(ours.touches, 10, "they do reach the player")
        XCTAssertLessThanOrEqual(ours.overlaps, 2)
        XCTAssertLessThan(ours.worst, 0.6)
    }
}
