// Fetches the original game data into the app's data folder, pinned and
// hash-checked (RUST/src/gamedata.rs install_to): the Acornsoft files and the
// Revs+ tracks from Mark Moxon's Revs source, and the two fonts built from
// jsbeeb's OS ROM and teletext data. Only ever run with the player's say-so.

import CryptoKit
import Foundation

public let MOXON = "https://raw.githubusercontent.com/markmoxon/revs-source-code-bbc-micro/81ee59f5a1a4527b9fcd5ea3b2240a086216ebe4/"
public let JSBEEB = "https://raw.githubusercontent.com/mattgodbolt/jsbeeb/7bc75a1bd4225de948b9eb9ecc3462a50c9346fe/"

private let DOWNLOADS: [(String, String, String)] = [
    ("Revs2.bin", "4-reference-binaries/acornsoft/Revs2.bin", "13b9593b0fba171095d718c2e422a5f005a844a7aeb9e8e47e27e6e2b4799cc6"),
    ("Silverstone.bin", "4-reference-binaries/acornsoft/Silverstone.bin", "4f2ad3d23bbedd066dcc9e3a376eeb02352cdb5b2bcfd710c7097d0e66715f36"),
    ("BrandsHatch.bin", "4-reference-binaries/revsplus/BrandsHatch.bin", "3bd1d6bc95f9bd358ded4e9711b87f0b355ebcecac6e66e1b35cb4f951ab9777"),
    ("DoningtonPark.bin", "4-reference-binaries/revsplus/DoningtonPark.bin", "af35d5d2237d725d3e2f48eba6548ee8779244f2b60abe02d8eba7972d6c0139"),
    ("Nurburgring.bin", "4-reference-binaries/revsplus/Nurburgring.bin", "09f0c97123e96df5c778a3fa53a4673d0af036c14a941dcbe3a531001fe15dba"),
    ("OultonPark.bin", "4-reference-binaries/revsplus/OultonPark.bin", "d6eee806fb856b1742c0690dc3dcce206503192ce383b9fe0d4fd709831f883a"),
    ("Snetterton.bin", "4-reference-binaries/revsplus/Snetterton.bin", "d7014af604833a0dabd33e765db2c1e43ebe7af112a7d7a2e5090a83b5c86ba4"),
    ("PLUSCRN.bin", "1-source-files/images/%24.PLUSCRN.bin", "d3eef773a8a8deb04b83d207fe08be6fb77afd80d7da8ae62fd8ba1820eebdea"),
]
private let OS_ROM = ("os.rom", "public/roms/os.rom", "2d9fea69017864f6962704481829f95fee08446c8c3a13826d5d4e44000ac9de")
private let TELETEXT_JS = ("teletext_data.js", "src/teletext_data.js", "e9eeee7822ff6083f7ec19a5c62d498f9d3005eef1abde664b85fd8099a1572a")
private let MOS_FONT_SHA = "593944439d6fcef5c1dab4b0ae18d40c02667894b2e979af9b17c49121a51a6e"
private let TELETEXT_FONT_SHA = "c0d271eda351a0744a8c8bbd6a0832ad6a705ee755857f48f6f0b3798e3117a6"

func sha256_hex(_ d: [UInt8]) -> String { SHA256.hash(data: d).map { String(format: "%02x", $0) }.joined() }

private func check_sha(_ name: String, _ data: [UInt8], _ expected: String) throws {
    let got = sha256_hex(data)
    if got != expected { throw GameDataError("\(name) is not the expected file (SHA-256 \(got), expected \(expected))") }
}

/// One file, synchronously (the caller is off the main thread).
private func fetch(_ name: String, _ url: String, _ sha: String) throws -> [UInt8] {
    guard let u = URL(string: url) else { throw GameDataError("bad URL for \(name)") }
    var result: Result<[UInt8], Error> = .failure(GameDataError("could not download \(name)"))
    if u.isFileURL {
        result = Result { [UInt8](try Data(contentsOf: u)) }
    } else {
        let done = DispatchSemaphore(value: 0)
        let cfg = URLSessionConfiguration.ephemeral
        cfg.timeoutIntervalForResource = 60
        URLSession(configuration: cfg).dataTask(with: u) { data, resp, err in
            if let err { result = .failure(GameDataError("could not download \(name): \(err.localizedDescription)")) }
            else if let http = resp as? HTTPURLResponse, http.statusCode != 200 {
                result = .failure(GameDataError("could not download \(name): HTTP \(http.statusCode)"))
            } else if let data { result = .success([UInt8](data)) }
            done.signal()
        }.resume()
        done.wait()
    }
    let bytes = try result.get()
    try check_sha(name, bytes, sha)
    return bytes
}

func build_mos_font(_ rom: [UInt8]) throws -> [UInt8] {
    if rom.count != 16384 { throw GameDataError("expected a 16384-byte os.rom, got \(rom.count)") }
    let font = Array(rom[0 ..< 768])
    try check_sha("mos_font.bin", font, MOS_FONT_SHA)
    return font
}

func build_teletext_font(_ js: String) throws -> [UInt8] {
    guard let start = js.range(of: "new Uint8Array(["), let end = js.range(of: "]);", options: .backwards) else {
        throw GameDataError("teletext_data.js: the font array is missing")
    }
    let body = js[start.upperBound ..< end.lowerBound]
    var bits: [UInt8] = []
    for line in body.split(separator: "\n", omittingEmptySubsequences: false) {
        let code = line.components(separatedBy: "//")[0]
        for tok in code.split(whereSeparator: { !$0.isASCII || !$0.isNumber }) {
            switch tok {
            case "0": bits.append(0)
            case "1": bits.append(1)
            default: throw GameDataError("teletext_data.js: unexpected token '\(tok)'")
            }
        }
    }
    if bits.count != 96 * 60 { throw GameDataError("teletext_data.js: expected \(96 * 60) bits, got \(bits.count)") }
    var rows: [UInt8] = []
    for i in stride(from: 0, to: bits.count, by: 6) {
        var v: UInt8 = 0
        for b in bits[i ..< i + 6] { v = (v << 1) | b }
        rows.append(v)
    }
    try check_sha("teletext_font.bin", rows, TELETEXT_FONT_SHA)
    return rows
}

extension GameData {
    /// Downloads, checks and writes all ten files into `dir`. `progress` is
    /// called with each file's name. The tests point the sources at local
    /// copies (file URLs), so they never use the network.
    public static func install(to dir: URL, moxon: String = MOXON, jsbeeb: String = JSBEEB,
                               progress: (String) -> Void = { _ in }) throws {
        var files: [(String, [UInt8])] = []
        for (name, rel, sha) in DOWNLOADS {
            progress(name)
            files.append((name, try fetch(name, moxon + rel, sha)))
        }
        progress(OS_ROM.0)
        let rom = try fetch(OS_ROM.0, jsbeeb + OS_ROM.1, OS_ROM.2)
        progress(TELETEXT_JS.0)
        let js = try fetch(TELETEXT_JS.0, jsbeeb + TELETEXT_JS.1, TELETEXT_JS.2)
        guard let jsText = String(bytes: js, encoding: .utf8) else { throw GameDataError("teletext_data.js is not UTF-8") }
        files.append(("mos_font.bin", try build_mos_font(rom)))
        files.append(("teletext_font.bin", try build_teletext_font(jsText)))
        let fm = FileManager.default
        do {
            try fm.createDirectory(at: dir, withIntermediateDirectories: true)
            for (name, data) in files {
                let tmp = dir.appendingPathComponent(name + ".part")
                try Data(data).write(to: tmp)
                let dst = dir.appendingPathComponent(name)
                if fm.fileExists(atPath: dst.path) { try fm.removeItem(at: dst) }
                try fm.moveItem(at: tmp, to: dst)
            }
        } catch {
            throw GameDataError("Could not write the game data to \(dir.path): \(error.localizedDescription)")
        }
    }
}
