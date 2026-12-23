import XCTest
@testable import RevsCore

/// The Hi-Res menus' driver answers the game's questions as a player at the BBC's keyboard would.
final class MenuTests: XCTestCase {
    /// Plays: `step` is called every frame with the driver synced, and returns what the player
    /// does (nil to finish) and whether the display is Hi-Res
    private func play(_ limit: Int = 4000, _ step: @escaping (GameState, BbcHost, MenuDriver, Int, Bool) -> (MenuEvents, Bool)?) throws {
        guard GameData.findDataDir() != nil else { throw XCTSkip("no game data") }
        Extras.set_all(true)
        let d = MenuDriver()
        var was: Bool?, frames = 0, finished = false
        run_revs(.Silverstone, try GameData.load(.Silverstone)) { g, h, snap in
            frames += 1
            h.sound_log.removeAll()
            let track = snap.end_ula_ctrl & 2 == 0
            if track { d.driving(g) }
            if was != nil { d.sync(g) }
            guard let (e, hires) = step(g, h, d, frames, track) else { finished = true; return false }
            h.keys_down.removeAll()
            if !h.waiting_for_key { h.key_buffer.removeAll() }
            if track { d.sync(g); was = nil } else {
                d.sync(g, fresh: hires != was)
                was = hires
                if hires { d.handle(e, g); h.keys_down.formUnion(d.advance(g, h)) } else {
                    h.keys_down.formUnion(d.classic(e, g, h))
                    if e.confirm { h.keys_down.insert(99) } // the controller's A
                }
            }
            return frames < limit
        }
        XCTAssertTrue(finished, "stuck at \(String(describing: d.prompt)) after \(frames) frames")
    }

    private func wings(_ g: GameState) -> [Int] { [Int(g.m[S.rearWingSetting]), Int(g.m[S.frontWingSetting])] }

    /// Every setting the sliders can give reaches the game, for both wings
    func testWings() throws {
        for (r, f) in [(0, 40), (7, 10), (40, 0), (20, 20), (31, 9)] {
            try play { g, _, d, n, track in
                var e = MenuEvents()
                if track { XCTAssertEqual(self.wings(g), [r, f]); return nil }
                if d.prompt == .wings(0) {
                    if d.rear != r { e.setWing = (0, r) } else if d.front != f { e.setWing = (1, f) } else { e.confirm = n % 5 == 0 }
                } else { e.confirm = n % 5 == 0 }
                return (e, true)
            }
        }
    }

    /// The wings start at 20 and 20; the game's own check of them is untouched
    func testWingsStartAt20AndStayInRange() throws {
        try play { _, _, d, _, _ in
            var e = MenuEvents()
            guard case .wings = d.prompt else { e.confirm = true; return (e, true) }
            XCTAssertEqual([d.rear, d.front], [20, 20])
            e.digits = [4, 5] // 45 is out of range: 4, then 5
            d.handle(e, GameState())
            XCTAssertEqual(d.rear, 5)
            var on = MenuEvents(); on.stepWing = (1, 99)
            d.handle(on, GameState())
            XCTAssertEqual(d.front, 40)
            return nil
        }
    }

    /// Restart Game in the pits goes back to the first menu, though the BBC only looks for it after both wings
    func testRestartFromThePits() throws {
        var pits = false
        try play { _, _, d, n, _ in
            var e = MenuEvents()
            if case .wings = d.prompt { pits = true; e.restart = n % 5 == 0 } else if pits, d.prompt == .options(.main) { return nil } else { e.confirm = n % 5 == 0 }
            return (e, true)
        }
    }

    /// F12 at any point: the rear wing entered on the BBC's screen, the rest on the Hi-Res one, and the other way about
    func testSwitchingInThePits() throws {
        var typed = false
        try play { g, h, d, n, track in
            var e = MenuEvents()
            if track { XCTAssertEqual(self.wings(g), [33, 12]); return nil }
            if d.prompt == .wings(0), !typed, h.waiting_for_key { h.key_buffer += Array("8\r".utf8); typed = true; return (e, false) }
            if d.prompt == .wings(0) { return (e, typed ? false : true) }
            if d.prompt == .wings(1) {
                if d.rear != 33 { e.setWing = (0, 33) } else if d.front != 12 { e.setWing = (1, 12) } else { e.confirm = n % 5 == 0 }
                return (e, true)
            }
            e.confirm = n % 5 == 0
            return (e, true)
        }
    }

    /// Classic with nothing but a controller: a competition, a driver's name, and the wings
    func testControllerInClassic() throws {
        var seen: [MenuPrompt] = [], since = 0
        try play(8000) { g, h, d, n, track in
            var e = MenuEvents()
            if track {
                XCTAssertEqual(self.wings(g), [22, 20])
                XCTAssertEqual(g.currentDriverName, "Player 1")
                XCTAssertEqual(g.m[S.raceClass], 1)
                return nil
            }
            guard let p = d.prompt else { return (e, false) }
            if seen.last != p { seen.append(p); since = 0 }
            since += 1
            let at = since - 20 // a press now and then
            guard at >= 0, at % 20 == 0 else { return (e, false) }
            switch p {
            case .options(.main), .options(.raceClass): if at < 40 { e.down = true } else { e.confirm = true }
            case .options(.qualifying): if at < 20 { e.up = true } else { e.confirm = true }
            case .wings(0): if at < 40 { e.up = true } else { e.confirm = true }
            default: e.confirm = true
            }
            return (e, false)
        }
        XCTAssertEqual(seen.prefix(4), [.options(.main), .options(.raceClass), .options(.qualifying), .name])
    }
}
