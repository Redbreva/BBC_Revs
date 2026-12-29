import XCTest
@testable import RevsCore

/// What the controller's rumble follows, in a drive that leaves the road
final class RoadFeelTests: XCTestCase {
    private struct Moment { var frame: UInt64, speed: Int, hum: Float, knock: RoadFeel.Knock?, grass: Int, slip: Bool, fence: Bool, thud: Bool, aloft: Bool }

    /// Practice at Silverstone: the self-driver drives, but every so often the wheel is let go at full throttle
    private func drive(_ data: GameData, frames: UInt64) -> [Moment] {
        Extras.set_all(true)
        defer { Extras.set_all(false) }
        var out: [Moment] = [], feel = RoadFeel(), typed = Array("20\r20\r".utf8), next: UInt64 = 0
        let driver = AutoDriver(.Pro)
        var started: UInt64 = 0
        run_revs(.Silverstone, data) { g, h, snap in
            let f = snap.frame_num, on_track = snap.end_ula_ctrl & 2 == 0
            let sounds = h.sound_log
            h.sound_log.removeAll()
            h.keys_down.removeAll()
            guard on_track else {
                if h.waiting_for_key, !typed.isEmpty { h.key_buffer.append(typed.removeFirst()) }
                if f > next + 60 { h.keys_down.insert(typed.count == 6 && f < 220 ? 49 : 99) }
                if f > next + 68 { next = f }
                return f < 3000
            }
            if started == 0 { started = f }
            let t = f - started, knock = feel.frame(g, sounds), m = g.m
            if t > 60 {
                out.append(Moment(frame: t, speed: Int(m[S.playerSpeedHi]), hum: feel.hum, knock: knock, grass: Int(m[S.bumpyGrassHeight]),
                                  slip: (m[S.tyreSqueal] | m[S.tyreSqueal + 1]) & 0x80 != 0, fence: m[S.crashedIntoFence] != 0,
                                  thud: sounds.contains { RoadFeel.isThud($0, m) }, aloft: m[S.heightAboveTrack] != 0))
            }
            if t >= 200, m[S.engineStatus] & 0x80 == 0 { h.keys_down.insert(36) }
            if (240 ..< 300).contains(t) { h.keys_down.formUnion([99, 66]) }
            if t >= 300, t % 1500 < 1000 {
                for k in driver.update(g, h, on_track) { h.keys_down.insert(k) }
            } else if t > 1000 {
                (h.adc[1], h.adc[2], h.fire_buttons) = (0x8000, 0xFFFF, 0)
            }
            return t < frames
        }
        return out
    }

    func testFeel() throws {
        guard let data = try? GameData.load(.Silverstone) else { throw XCTSkip("no game data") }
        let ride = drive(data, frames: 9000)
        if ProcessInfo.processInfo.environment["REVS_FEEL"] != nil {
            for m in ride where m.knock != nil || m.frame % 25 == 0 { print(m) }
        }
        let still = ride.filter { $0.speed <= 2 }, grass = ride.filter { $0.grass > 0 && $0.speed > 10 && !$0.aloft && !$0.fence }
        XCTAssertGreaterThan(still.count, 50)
        XCTAssertTrue(still.allSatisfy { $0.hum == 0 }, "nothing is felt standing still")
        XCTAssertGreaterThan(grass.count, 50, "it did leave the road")
        XCTAssertTrue(grass.allSatisfy { $0.hum > 0.05 })
        XCTAssertTrue(ride.allSatisfy { $0.hum >= 0 && $0.hum <= 1 })
        let clean = ride.filter { $0.grass == 0 && !$0.slip }
        XCTAssertGreaterThan(clean.count, 500)
        XCTAssertTrue(clean.allSatisfy { $0.hum == 0 }, "nor on the road with the tyres gripping")

        let knocks = ride.filter { $0.knock != nil }
        XCTAssertGreaterThan(knocks.count, 3)
        for k in knocks { XCTAssertTrue(k.thud || k.knock == .fence, "\(k)") }
        let crashes = zip(ride, ride.dropFirst()).filter { !$0.fence && $1.fence }.count
        XCTAssertEqual(ride.filter { $0.knock == .fence }.count, crashes, "once for each crash")
        XCTAssertTrue(ride.allSatisfy { !$0.fence || $0.hum == 0 })
        XCTAssertTrue(knocks.contains { if case .bump = $0.knock { true } else { false } }, "a verge or the grass")
        XCTAssertTrue(knocks.contains { if case .spin = $0.knock { true } else { false } }, "spinning off")
    }

    /// The game's own CheckForCrash, for a car well off the road and facing away from it
    func testFence() throws {
        guard let data = try? GameData.load(.Silverstone) else { throw XCTSkip("no game data") }
        var checked = false
        run_revs(.Silverstone, data) { g, h, snap in
            guard snap.frame_num > 50 else { return true }
            var feel = RoadFeel()
            g.m[S.playerSpeedHi] = 60; g.m[S.bumpyGrassHeight] = 7; g.m[S.heightAboveTrack] = 0; g.m[S.crashedIntoFence] = 0
            XCTAssertNil(feel.frame(g, []))
            XCTAssertGreaterThan(feel.hum, 0.5)
            g.m[S.edgeDistanceHi] = 2; g.m[S.edgeYawAngle] = 127
            h.sound_log.removeAll()
            do { try CheckForCrash(g) } catch { XCTFail("\(error)") }
            XCTAssertTrue(h.sound_log.contains { RoadFeel.isThud($0, g.m) })
            XCTAssertEqual(feel.frame(g, h.sound_log), .fence)
            XCTAssertNil(feel.frame(g, h.sound_log), "once")
            XCTAssertEqual(feel.hum, 0)
            checked = true
            return false
        }
        XCTAssertTrue(checked)
    }

    /// The thud is known by its sound: none of the game's other four could be taken for it
    func testOtherSoundsAreNotThuds() throws {
        guard let data = try? GameData.load(.Silverstone) else { throw XCTSkip("no game data") }
        var checked = false
        run_revs(.Silverstone, data) { g, _, snap in
            guard snap.frame_num > 50 else { return true }
            func sound(_ n: Int) -> SoundEvent { .Sound((0 ..< 4).map { UInt16(g.m[S.soundData + n * 8 + $0 * 2]) | UInt16(g.m[S.soundData + n * 8 + 1 + $0 * 2]) << 8 }) }
            for n in 0 ..< 4 { XCTAssertFalse(RoadFeel.isThud(sound(n), g.m), "sound \(n)") }
            XCTAssertTrue(RoadFeel.isThud(sound(4), g.m))
            checked = true
            return false
        }
        XCTAssertTrue(checked)
    }
}
