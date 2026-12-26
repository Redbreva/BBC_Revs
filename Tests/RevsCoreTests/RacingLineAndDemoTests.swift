import XCTest
@testable import RevsCore

final class RacingLineAndDemoTests: XCTestCase {
    private let tracks: [(Track, Int)] = [
        (.Silverstone, 1024),
        (.BrandsHatch, 914),
        (.DoningtonPark, 719),
        (.OultonPark, 819),
        (.Snetterton, 686),
        (.Nurburgring, 982),
    ]

    func testOptimalLinesAllSixTracks() {
        for (track, expectedLen) in tracks {
            guard let set = RacingLine.lineSet(for: track) else {
                XCTFail("Missing RacingLine set for \(track)")
                continue
            }
            for (name, prof) in [("conservative", set.conservative), ("optimised", set.optimised)] {
                XCTAssertEqual(prof.u.count, expectedLen, "\(track) \(name) u length")
                XCTAssertEqual(prof.zone.count, expectedLen, "\(track) \(name) zone length")
                XCTAssertEqual(prof.speed.count, expectedLen, "\(track) \(name) speed length")
                XCTAssertTrue(prof.u.allSatisfy { $0 >= 0.0 && $0 <= 1.0 }, "\(track) \(name) u in [0,1]")
                XCTAssertTrue(prof.zone.allSatisfy { $0 <= 2 }, "\(track) \(name) valid zones")
                XCTAssertTrue(prof.zone.contains(0), "\(track) \(name) has throttle zones")
                XCTAssertTrue(prof.zone.contains(2), "\(track) \(name) has braking zones")
                XCTAssertNotEqual(prof.lapTime, "--:--.-", "\(track) \(name) has verified lap time")
            }
        }
    }

    func testIsPracticeGating() {
        let m = Mem()
        // Practice: qualifyingTime = 0xFF (bit 7 set), raceStarted = 0x28 (bit 7 clear)
        m[S.qualifyingTime] = 0xFF
        m[S.raceStarted] = 0x28
        XCTAssertTrue(RacingLine.isPractice(m))

        // Qualifying: qualifyingTime = 0x05 (bit 7 clear), raceStarted = 0x28 (bit 7 clear)
        m[S.qualifyingTime] = 0x05
        m[S.raceStarted] = 0x28
        XCTAssertFalse(RacingLine.isPractice(m))

        // Race: raceStarted bit 7 set
        m[S.qualifyingTime] = 0xFF
        m[S.raceStarted] = 0x80
        XCTAssertFalse(RacingLine.isPractice(m))
        m[S.qualifyingTime] = 0x05
        XCTAssertFalse(RacingLine.isPractice(m))
    }

    func testBundledDemosLoadAndReplayCleanly() throws {
        guard GameData.findDataDir() != nil else {
            throw XCTSkip("Game data not installed")
        }
        let savedSolid = Extras.solid_cars
        defer { Extras.solid_cars = savedSolid }
        for (track, _) in tracks {
            guard let rec = DemoPlayer.load(track: track) else {
                XCTFail("Missing bundled demo for \(track)")
                continue
            }
            let dp = DemoPlayer(rec)
            let data = try GameData.load(track)
            Extras.set_all(true)
            Extras.solid_cars = true
            var sawEvents = 0
            var bestSec = 999.0
            var bestStr = "--:--.-"
            var crashed = false
            var df = 0
            var prevLap: UInt8 = 0
            run_revs(track, data) { g, h, snap in
                if dp.finished { return false }
                let onTrack = snap.end_ula_ctrl & 0x02 == 0
                dp.step(g, h, onTrack)
                sawEvents += dp.drainEvents().count
                if onTrack {
                    df += 1
                    let m = g.m
                    let me = Int(m[S.currentPlayer])
                    if m[S.crashedIntoFence] != 0 { crashed = true }
                    let ln = m[S.driverLapNumber + me]
                    if df > 600 && ln != prevLap {
                        prevLap = ln
                        let bm = Int(m[S.bestLapMinutes + me] >> 4) * 10 + Int(m[S.bestLapMinutes + me] & 0x0F)
                        let bs = Int(m[S.bestLapSeconds + me] >> 4) * 10 + Int(m[S.bestLapSeconds + me] & 0x0F)
                        let bt = Int(m[S.bestLapTenths + me] >> 4) % 10
                        let sec = Double(bm * 60 + bs) + Double(bt) * 0.1
                        if sec > 30 && sec < 300 && sec < bestSec {
                            bestSec = sec
                            bestStr = String(format: "%d:%02d.%d", bm, bs, bt)
                        }
                    }
                }
                return true
            }
            XCTAssertFalse(crashed, "\(track) demo must not crash")
            XCTAssertGreaterThan(sawEvents, 5, "\(track) demo must emit live commentary events")
            XCTAssertEqual(bestStr, rec.lapTimeFormatted, "\(track) demo replays to exact documented lap time")
        }
    }
}
