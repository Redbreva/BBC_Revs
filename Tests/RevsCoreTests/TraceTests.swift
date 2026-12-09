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
        "BrandsHatch": "728cd66c58edb1885c683c6af7621d470ee600cd849ababc6b8d8703a7bd51b8",
        "DoningtonPark": "461f1ed641fdb30d25078695387875474983009209b10ae8ba4efa9eb3f079e2",
        "Nurburgring": "c5f23e6ed6124fd8ea21b8252e92f996624b98390707f2a1cd98d43b62c82fb1",
        "OultonPark": "5531062b1576c756492688f8d76de4dd16ed98bc2ba84048cc178e83c1810a5b",
        "Silverstone": "66645977ca8166fb3bd2d29a6c4ca572aab99371f4c67d0d3e8873cbe33b1c36",
        "Silverstone_comp": "34571e9c4c777a1da2c832b439286e941ed7b84a0101910513574291ac7e6631",
        "Snetterton": "2d94695fa58c7b86c909616ea3a7a2133f0f8fbbb9ece1215444fcb6600dff4b",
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
