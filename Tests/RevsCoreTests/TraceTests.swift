import CryptoKit
import XCTest
@testable import RevsCore

/// The scripted runs (every track's practice and a Silverstone competition,
/// each with the self-driver, Hi-Res, the map, the strip buttons and the
/// sound) must give exactly the log the Rust version (release 2.10) gives:
/// memory, the picture buffer, registers, flags, the cycle clock, the sound
/// events, the audio samples and all four renderers, frame by frame. These are
/// the SHA-256s of the first 1,200 frames (2,400 for the competition) of the
/// Rust logs; the full 3,600-frame logs (7,200) were compared line by line.
final class TraceTests: XCTestCase {
    static let expected: [String: String] = [
        "BrandsHatch": "284f6f80a0b5bd1807c66a9dc286454906a53a4843b1a60216c09d0bdfd0baa7",
        "DoningtonPark": "61b19eafe42b1d05fe2ed26b1c12ab1fb2d79d590fcd0760524852fb99afbe71",
        "Nurburgring": "2ce17b428e28e44ec999acf00ba2ef3fb78f6ab024f9431d8b7a1d16d421f5ef",
        "OultonPark": "57542eddaa171841d89a3ec990f63dada2b8610f22d2821cd3bb53f68563a7d6",
        "Silverstone": "9e335861087759a2811172bf16baaa0d4d3cc9f92fa2b3a32d759e8d4d24beb0",
        "Silverstone_comp": "e30d95941b421f74f08a39b0c7ab2d4f78e8228e1b4c2f2d609aad31a98488c2",
        "Snetterton": "7a99a96ee6d140a3cd8e6f5e09268d5aa68e80fd571a49deeaeb3cb0088f720d",
    ]

    func testMatchesRust() throws {
        guard GameData.findDataDir() != nil else { throw XCTSkip("no game data (see README)") }
        for (track, comp) in Trace.runs {
            let name = "\(track)\(comp ? "_comp" : "")"
            let log = Trace.trace(track, comp, 1200, try GameData.load(track))
            let hash = SHA256.hash(data: Data(log.utf8)).map { String(format: "%02x", $0) }.joined()
            XCTAssertEqual(hash, Self.expected[name], name)
        }
    }
}
