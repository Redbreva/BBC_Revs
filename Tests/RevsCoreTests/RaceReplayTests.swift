import XCTest
@testable import RevsCore

final class RaceReplayTests: XCTestCase {
    func testRecordAndRenderChaseReplay() throws {
        guard GameData.findDataDir() != nil else {
            throw XCTSkip("Game data not installed")
        }
        let savedSolid = Extras.solid_cars
        defer { Extras.solid_cars = savedSolid }
        Extras.set_all(true)
        Extras.solid_cars = true

        let rec = RaceReplay(track: .Silverstone, totalLaps: 5)
        let data = try GameData.load(.Silverstone)
        let drv = AutoDriver(.Pro)
        var df = 0
        // Record a snippet from the Silverstone DemoPlayer (Practice) just to exercise recording + rendering
        // and verify zero crashes, non-empty frames, and sane chase-cam pixel output.
        if let demo = DemoPlayer.load(track: .Silverstone) {
            let dp = DemoPlayer(demo)
            run_revs(.Silverstone, data) { g, h, snap in
                let on = snap.end_ula_ctrl & 0x02 == 0
                dp.step(g, h, on)
                if on {
                    df += 1
                    rec.recordFrame(g, elapsedFrame: df)
                    if df >= 600 { return false }
                }
                return true
            }
        }
        _ = drv
        XCTAssertGreaterThan(rec.frames.count, 100, "Replay recorded unique physics keyframes")
        XCTAssertEqual(rec.frames[0].cars.count, 20, "Replay records all 20 car slots")
        // Verify strictly increasing keyframe timestamps (no duplicate VSync freeze-frames)
        for i in 1 ..< rec.frames.count {
            XCTAssertGreaterThan(rec.frames[i].timeSec, rec.frames[i - 1].timeSec)
        }

        let renderer = ChaseReplayRenderer()
        var buf = [UInt32](repeating: 0, count: WIN_W * GAME_H)
        let rendered = renderer.render(replay: rec, timeSec: rec.durationSec * 0.5, camera: .closeChase, showRacingLine: true, buf: &buf, dt: 1.0 / 60.0)
        XCTAssertNotNil(rendered)
        // Render mid-interval frames to exercise smooth Catmull-Rom + cross-segment interpolation
        for frac in [0.25, 0.37, 0.63, 0.78] {
            let f = renderer.render(replay: rec, timeSec: rec.durationSec * frac, camera: .closeChase, showRacingLine: true, buf: &buf, dt: 1.0 / 60.0)
            XCTAssertNotNil(f)
        }
        // Verify picture has real variety (sky, grass, road, cars — not solid black)
        let unique = Set(stride(from: 0, to: buf.count, by: 97).map { buf[$0] })
        XCTAssertGreaterThan(unique.count, 25, "Chase camera frame contains sky, road, scenery and cars")
    }
}
