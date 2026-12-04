// The original game files the game runs: found in the app's data folder
// (RUST/src/gamedata.rs). Fetching them is in GameDataInstall.swift.

import Foundation

public func track_filename(_ track: Track) -> String {
    switch track {
    case .Silverstone: return "Silverstone.bin"
    case .BrandsHatch: return "BrandsHatch.bin"
    case .DoningtonPark: return "DoningtonPark.bin"
    case .Nurburgring: return "Nurburgring.bin"
    case .OultonPark: return "OultonPark.bin"
    case .Snetterton: return "Snetterton.bin"
    }
}

public func track_from_name(_ name: String) -> Track? {
    switch name.lowercased() {
    case "silverstone": return .Silverstone
    case "brandshatch", "brands_hatch", "brands": return .BrandsHatch
    case "doningtonpark", "donington_park", "donington": return .DoningtonPark
    case "nurburgring": return .Nurburgring
    case "oultonpark", "oulton_park", "oulton": return .OultonPark
    case "snetterton": return .Snetterton
    default: return nil
    }
}

let ALL_FILES = [
    "Revs2.bin", "Silverstone.bin", "BrandsHatch.bin", "DoningtonPark.bin", "Nurburgring.bin",
    "OultonPark.bin", "Snetterton.bin", "PLUSCRN.bin", "mos_font.bin", "teletext_font.bin",
]

public struct GameDataError: Error, CustomStringConvertible {
    public let description: String
    init(_ s: String) { description = s }
}

public final class GameData {
    public var revs2: [UInt8]
    public var track_bin: [UInt8]
    public var pluscrn: [UInt8]
    public var mos_font: [UInt8]
    public var teletext_font: [UInt8]

    init(revs2: [UInt8], track_bin: [UInt8], pluscrn: [UInt8], mos_font: [UInt8], teletext_font: [UInt8]) {
        self.revs2 = revs2
        self.track_bin = track_bin
        self.pluscrn = pluscrn
        self.mos_font = mos_font
        self.teletext_font = teletext_font
    }

    /// The app's own folder for the game data:
    /// ~/Library/Application Support/Acornsoft Revs/Data (shared with the earlier versions).
    public static var userDataDir: URL {
        FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Library/Application Support/Acornsoft Revs/Data")
    }

    static func hasAllFiles(_ dir: URL) -> Bool {
        ALL_FILES.allSatisfy { FileManager.default.fileExists(atPath: dir.appendingPathComponent($0).path) }
    }

    /// `REVS_DATA_DIR`, then `Data/` in the current folder, then the app's data folder.
    public static func findDataDir() -> URL? {
        var dirs: [URL] = []
        if let e = ProcessInfo.processInfo.environment["REVS_DATA_DIR"] { dirs.append(URL(fileURLWithPath: e)) }
        dirs.append(URL(fileURLWithPath: FileManager.default.currentDirectoryPath).appendingPathComponent("Data"))
        dirs.append(userDataDir)
        return dirs.first(where: hasAllFiles)
    }

    public static func load(_ track: Track) throws -> GameData {
        guard let dir = findDataDir() else {
            throw GameDataError("Could not find the game data (Revs2.bin and the rest in \(userDataDir.path) or REVS_DATA_DIR)")
        }
        return try load_from_dir(dir, track)
    }

    static func loadFile(_ dir: URL, _ name: String) throws -> [UInt8] {
        let p = dir.appendingPathComponent(name)
        guard let d = FileManager.default.contents(atPath: p.path) else { throw GameDataError("Failed to read \(p.path)") }
        return [UInt8](d)
    }

    public static func load_from_dir(_ dir: URL, _ track: Track) throws -> GameData {
        GameData(revs2: try loadFile(dir, "Revs2.bin"), track_bin: try loadFile(dir, track_filename(track)),
                 pluscrn: try loadFile(dir, "PLUSCRN.bin"), mos_font: try loadFile(dir, "mos_font.bin"),
                 teletext_font: try loadFile(dir, "teletext_font.bin"))
    }

    public func reload_track(_ track: Track) throws {
        guard let dir = GameData.findDataDir() else { throw GameDataError("Data directory missing") }
        track_bin = try GameData.loadFile(dir, track_filename(track))
    }
}
