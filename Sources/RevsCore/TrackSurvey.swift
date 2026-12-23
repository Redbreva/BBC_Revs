// Where each circuit's verges are, and how high (`RevsApp --survey <dir>`). The game keeps only the
// segments near the car, so on the first frames on the track its own GetTrackSegment is run right
// round the circuit, and each segment noted as it reaches the front of the buffer.
// tools/scenery_art/place.py puts the trees and stands beside them.

import Foundation

public enum TrackSurvey {
    @inline(__always) private static func s16(_ m: Mem, _ lo: Int, _ hi: Int) -> Int { Int(Int16(bitPattern: UInt16(m[lo]) | UInt16(m[hi]) << 8)) }

    /// [inner x, height, inner z, outer x, outer z] of the segment at the front of the buffer
    private static func front(_ m: Mem) -> [Int] {
        let i = Int(m[S.frontSegmentIndex])
        return [s16(m, S.xSegmentCoordILo + i, S.xSegmentCoordIHi + i), s16(m, S.ySegmentCoordILo + i, S.ySegmentCoordIHi + i),
                s16(m, S.zSegmentCoordILo + i, S.zSegmentCoordIHi + i),
                s16(m, S.xSegmentCoordOLo + i, S.xSegmentCoordOHi + i), s16(m, S.zSegmentCoordOLo + i, S.zSegmentCoordOHi + i)]
    }

    /// The view from places right round a circuit, for looking at its scenery: every `step` segments from `first`
    public static func views(_ track: Track, _ first: Int, _ step: Int, _ count: Int, _ show: @escaping (Int, GameState, FrameSnapshot) -> Void) {
        let data = try! GameData.load(track)
        _ = Trace.trace(track, false, 700, data) { f, g, snap, _, _, _ in
            guard f == 700, snap.end_ula_ctrl & 0x02 == 0 else { return }
            for i in 0 ..< count {
                for _ in 0 ..< (i == 0 ? first : step) { try! GetTrackSegment(g) }
                try! BuildPlayerCar(g)
                for _ in 0 ..< 8 { try! GetTrackAndMarkers(g) }
                try! ResetTrackLines(g)
                try! DrawTrack(g)
                try! SetBackground(g)
                try! BuildRoadSign(g)
                g.x = 23
                g.m[S.xStoreDraw] = 23
                try! DrawCarOrSign(g)
                try! DrawCornerMarkers(g)
                try! DrawTrackView(g)
                show(first + i * step, g, snap)
            }
        }
    }

    public static func run(_ out_dir: String) {
        for (track, comp) in Trace.runs where !comp {
            let data = try! GameData.load(track)
            let last: UInt64 = 700
            _ = Trace.trace(track, false, last, data) { f, g, snap, _, _, _ in
                guard f == last, snap.end_ula_ctrl & 0x02 == 0 else { return }
                let m = g.m
                let length = Int(m[S.trackLength]) | Int(m[S.trackLength + 1]) << 8
                var seen = [[Int]](repeating: [], count: length)
                for _ in 0 ..< length {
                    try! GetTrackSegment(g)
                    seen[Int(m[S.objectSegmentLo + 23]) | Int(m[S.objectSegmentHi + 23]) << 8] = front(m)
                }
                print("\(track): \(seen.filter { !$0.isEmpty }.count) of \(length) segments")
                let rows = seen.map { "[" + $0.map(String.init).joined(separator: ",") + "]" }
                try! ("[" + rows.joined(separator: ",\n") + "]\n").write(toFile: out_dir + "/survey_\(track).json", atomically: true, encoding: .utf8)
            }
        }
    }
}
