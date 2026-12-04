import XCTest
@testable import RevsCore

/// The installer against local copies of its sources (REFERENCE/, never
/// committed), so it runs with no network: every file must pass its pinned
/// SHA-256, the fonts must be built exactly, and the result must load.
final class InstallTests: XCTestCase {
    func testInstallFromLocalCopies() throws {
        let root = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        let ref = root.appendingPathComponent("REFERENCE")
        guard FileManager.default.fileExists(atPath: ref.appendingPathComponent("jsbeeb/os.rom").path) else {
            throw XCTSkip("no REFERENCE/ copies")
        }
        let fm = FileManager.default
        let tmp = fm.temporaryDirectory.appendingPathComponent("revs-install-\(UUID().uuidString)")
        defer { try? fm.removeItem(at: tmp) }
        let js = tmp.appendingPathComponent("jsbeeb")
        try fm.createDirectory(at: js.appendingPathComponent("public/roms"), withIntermediateDirectories: true)
        try fm.createDirectory(at: js.appendingPathComponent("src"), withIntermediateDirectories: true)
        try fm.copyItem(at: ref.appendingPathComponent("jsbeeb/os.rom"), to: js.appendingPathComponent("public/roms/os.rom"))
        try fm.copyItem(at: ref.appendingPathComponent("jsbeeb/teletext_data.js"), to: js.appendingPathComponent("src/teletext_data.js"))

        let out = tmp.appendingPathComponent("Data")
        var seen: [String] = []
        try GameData.install(to: out, moxon: ref.appendingPathComponent("revs-source-code-bbc-micro").absoluteString + "/",
                             jsbeeb: js.absoluteString + "/", progress: { seen.append($0) })
        XCTAssertEqual(seen.count, 10)
        XCTAssertTrue(GameData.hasAllFiles(out))
        let fonts = ref.appendingPathComponent("fonts")
        for f in ["mos_font.bin", "teletext_font.bin"] {
            XCTAssertEqual(try Data(contentsOf: out.appendingPathComponent(f)), try Data(contentsOf: fonts.appendingPathComponent(f)), f)
        }
        for t in Track.allCases { _ = try GameData.load_from_dir(out, t) }

        // A file that is not the pinned one is refused, and nothing is written
        let bad = tmp.appendingPathComponent("bad")
        let js2 = tmp.appendingPathComponent("js2")
        try fm.createDirectory(at: js2.appendingPathComponent("public/roms"), withIntermediateDirectories: true)
        try fm.copyItem(at: ref.appendingPathComponent("jsbeeb/teletext_data.js"), to: js2.appendingPathComponent("public/roms/os.rom"))
        XCTAssertThrowsError(try GameData.install(to: bad, moxon: ref.appendingPathComponent("revs-source-code-bbc-micro").absoluteString + "/",
                                                  jsbeeb: js2.absoluteString + "/")) { e in
            XCTAssertTrue("\(e)".contains("not the expected file"), "\(e)")
        }
        XCTAssertFalse(fm.fileExists(atPath: bad.path))
    }
}
