// Deterministic Hi-Res Demo Mode playback (formatVersion 2 input stream, zero RAM patching)
// with live telemetry and UK-English motorsport commentary for all six circuits.

import Foundation

public struct DemoFrame: Codable {
    public var adc1: UInt16
    public var adc2: UInt16
    public var fire: UInt8
    public var keys: [UInt8]
}

public struct DemoRecording: Codable {
    public var formatVersion: Int
    public var track: String
    public var driver: String
    public var mode: String
    public var lapNumber: Int
    public var lapTimeSeconds: Double
    public var lapTimeFormatted: String
    public var rearWing: Int
    public var frontWing: Int
    public var frameCount: Int
    public var setupNotes: String
    public var initialMemoryBase64: String
    public var frames: [DemoFrame]
}

public struct DemoCommentaryEvent {
    public enum Kind: String {
        case info = "INFO"
        case setup = "SETUP"
        case brake = "BRAKE"
        case throttle = "POWER"
        case shift = "SHIFT"
        case lap = "LAP"
        case done = "DONE"
    }
    public let kind: Kind
    public let text: String
    public init(_ kind: Kind, _ text: String) {
        self.kind = kind
        self.text = text
    }
}

public struct DemoTelemetry {
    public var trackName = ""
    public var targetLap = "--:--.-"
    public var rearWing = 0
    public var frontWing = 0
    public var section = ""
    public var speedMph = 0
    public var gearLabel = "N"
    public var revs = 0
    public var rpm = 0
    public var throttle = 0.0
    public var brake = 0.0
    public var progress = 0.0
    public var lapTime = "0:00.0"
    public var frameIndex = 0
    public var totalFrames = 0
    public var zone: UInt8 = 0
    public var finished = false
}

public final class DemoPlayer {
    public let recording: DemoRecording
    public let track: Track
    public let lineProfile: TrackLineProfile?

    public private(set) var frameIndex = 0
    public private(set) var finished = false
    public private(set) var telemetry = DemoTelemetry()

    private var wingStage = 0
    private var lastSection = ""
    private var lastZone: UInt8 = 0
    private var lastGear: UInt8 = 1
    private var lastLapNumber: UInt8 = 0
    private var announcedStart = false
    private var drivingFrames = 0
    private var bestLapShown = ""
    private var pendingEvents: [DemoCommentaryEvent] = []

    public init(_ recording: DemoRecording) {
        self.recording = recording
        self.track = track_from_name(recording.track) ?? .Silverstone
        self.lineProfile = RacingLine.lineSet(for: track)?.optimised
        telemetry.trackName = DemoPlayer.prettyTrackName(recording.track)
        telemetry.targetLap = recording.lapTimeFormatted
        telemetry.rearWing = recording.rearWing
        telemetry.frontWing = recording.frontWing
        telemetry.totalFrames = recording.frames.count
        pendingEvents.append(DemoCommentaryEvent(.setup,
            "\(telemetry.trackName) hot lap demo — verified \(recording.lapTimeFormatted) with W \(recording.rearWing)/\(recording.frontWing) (rear/front)."))
        pendingEvents.append(DemoCommentaryEvent(.info,
            "Pure deterministic input replay on untouched 6502 physics. Short-shifting at 5,300–6,500 rpm (matching the rev counter) for peak acceleration."))
    }

    public static func prettyTrackName(_ raw: String) -> String {
        switch raw {
        case "BrandsHatch": return "Brands Hatch"
        case "DoningtonPark": return "Donington Park"
        case "Nurburgring": return "Nürburgring"
        case "OultonPark": return "Oulton Park"
        case "Snetterton": return "Snetterton"
        default: return raw
        }
    }

    public static func load(track: Track) -> DemoRecording? {
        let name = "\(track)"
        guard let url = resourceBundle.url(forResource: name, withExtension: "json", subdirectory: "Resources/Demos"),
              let data = try? Data(contentsOf: url),
              let rec = try? JSONDecoder().decode(DemoRecording.self, from: data) else {
            return nil
        }
        return rec
    }

    public static func load(from path: String) -> DemoRecording? {
        guard let data = try? Data(contentsOf: URL(fileURLWithPath: path)),
              let rec = try? JSONDecoder().decode(DemoRecording.self, from: data) else {
            return nil
        }
        return rec
    }

    /// Feeds the next recorded frame into the host and updates telemetry & live commentary.
    public func step(_ g: GameState, _ h: BbcHost, _ onTrack: Bool) {
        if frameIndex >= recording.frames.count {
            if !finished {
                finished = true
                telemetry.finished = true
                pendingEvents.append(DemoCommentaryEvent(.done,
                    "Demo complete! Best recorded lap: \(bestLapShown.isEmpty ? recording.lapTimeFormatted : bestLapShown). Press Escape or Stop Demo to return to play."))
            }
            h.adc[1] = 0x8000
            h.adc[2] = 0x8000
            h.fire_buttons = 0
            h.keys_down.removeAll()
            return
        }

        let rf = recording.frames[frameIndex]
        frameIndex += 1
        h.adc[1] = rf.adc1
        h.adc[2] = rf.adc2
        h.fire_buttons = rf.fire
        h.keys_down = Set(rf.keys)

        if !onTrack {
            if wingStage == 0 && h.waiting_for_key && h.key_buffer.isEmpty {
                h.key_buffer = Array("\(recording.rearWing)\r".utf8)
                wingStage = 1
                pendingEvents.append(DemoCommentaryEvent(.setup, "Setting rear wing to \(recording.rearWing) in the pits…"))
            } else if wingStage == 1 && h.waiting_for_key && h.key_buffer.isEmpty {
                h.key_buffer = Array("\(recording.frontWing)\r".utf8)
                wingStage = 2
                pendingEvents.append(DemoCommentaryEvent(.setup, "Setting front wing to \(recording.frontWing) — rear wing carries 3× the drag of front wing."))
            }
            telemetry.frameIndex = frameIndex
            telemetry.progress = Double(frameIndex) / Double(max(1, recording.frames.count))
            return
        }

        drivingFrames += 1
        let m = g.m
        let me = Int(m[S.currentPlayer])
        let len = RacingLine.trackLength(m)
        let seg = len > 0 ? (Int(m[S.objectSegmentLo + 23]) | (Int(m[S.objectSegmentHi + 23]) << 8)) % len : 0
        let v = Int(m[S.playerSpeedHi])
        let spdMph = ((v * 33) >> 8) + 2 * v
        let gear = m[S.gearNumber]
        let revs = Int(m[S.revCount])
        let power = (Double(rf.adc2) - 32768.0) / 32767.0
        let thr = max(0.0, min(1.0, power))
        let brk = max(0.0, min(1.0, -power))
        let secName = RacingLine.sectionName(track: recording.track, segment: seg, length: len)
        let zone = lineProfile.flatMap { seg < $0.zone.count ? $0.zone[seg] : nil } ?? 0

        if !announcedStart && m[S.engineStatus] & 0x80 != 0 {
            announcedStart = true
            pendingEvents.append(DemoCommentaryEvent(.info, "Engine fired — out lap underway to build up to full speed for the flying lap."))
        }

        if secName != lastSection && drivingFrames > 80 {
            lastSection = secName
            let ref = lineProfile.flatMap { seg < $0.speed.count ? $0.speed[seg] : nil } ?? spdMph
            if zone == 2 {
                pendingEvents.append(DemoCommentaryEvent(.brake, "Approaching \(secName) — hard on the brakes from \(spdMph) mph."))
            } else if ref >= 145 {
                pendingEvents.append(DemoCommentaryEvent(.throttle, "\(secName) — flat out, accelerating past \(spdMph) mph."))
            } else {
                pendingEvents.append(DemoCommentaryEvent(.info, "Into \(secName) at \(spdMph) mph (gear \(Self.gearText(gear)))."))
            }
        }

        if zone != lastZone && drivingFrames > 150 {
            if zone == 2 && lastZone != 2 {
                pendingEvents.append(DemoCommentaryEvent(.brake, "Braking point for \(secName) at \(spdMph) mph."))
            } else if zone == 0 && lastZone == 2 {
                pendingEvents.append(DemoCommentaryEvent(.throttle, "Back on full throttle exiting \(secName) (\(spdMph) mph)."))
            }
            lastZone = zone
        }

        if gear != lastGear && drivingFrames > 80 {
            if gear > lastGear && gear >= 3 && gear <= 6 {
                let rpmVal = Self.rpm(from: revs)
                pendingEvents.append(DemoCommentaryEvent(.shift, "Shift up \(Self.gearText(lastGear))→\(Self.gearText(gear)) at \(Self.formatRPM(rpmVal)) rpm (\(spdMph) mph)."))
            }
            lastGear = gear
        }

        let lapNum = m[S.driverLapNumber + me]
        if drivingFrames > 600 && lapNum != lastLapNumber {
            lastLapNumber = lapNum
            let bm = Self.bcdByte(m[S.bestLapMinutes + me])
            let bs = Self.bcdByte(m[S.bestLapSeconds + me])
            let bt = Int(m[S.bestLapTenths + me] >> 4) % 10
            if bm < 5 {
                let s = String(format: "%d:%02d.%d", bm, bs, bt)
                bestLapShown = s
                pendingEvents.append(DemoCommentaryEvent(.lap, "Flying lap complete! Official clock: \(s)."))
            }
        }

        let cm = Self.bcdByte(m[S.clockMinutes + 1])
        let cs = Self.bcdByte(m[S.clockSeconds + 1])
        let ct = Int(m[S.clockTenths + 1] >> 4) % 10

        telemetry.section = secName
        telemetry.speedMph = spdMph
        telemetry.gearLabel = Self.gearText(gear)
        telemetry.revs = revs
        telemetry.rpm = Self.rpm(from: revs)
        telemetry.throttle = thr
        telemetry.brake = brk
        telemetry.zone = zone
        telemetry.frameIndex = frameIndex
        telemetry.progress = Double(frameIndex) / Double(max(1, recording.frames.count))
        telemetry.lapTime = String(format: "%d:%02d.%d", cm, cs, ct)
    }

    public func drainEvents() -> [DemoCommentaryEvent] {
        guard !pendingEvents.isEmpty else { return [] }
        let out = pendingEvents
        pendingEvents.removeAll()
        return out
    }

    public static func rpm(from revCount: Int) -> Int {
        Int((Double(revCount) * 1000.0 / 16.89 / 50.0).rounded()) * 50
    }

    private static func formatRPM(_ rpm: Int) -> String {
        let f = NumberFormatter()
        f.numberStyle = .decimal
        return f.string(from: NSNumber(value: rpm)) ?? "\(rpm)"
    }

    private static func gearText(_ g: UInt8) -> String {
        switch g {
        case 0: return "R"
        case 1: return "N"
        case 2: return "1"
        case 3: return "2"
        case 4: return "3"
        case 5: return "4"
        case 6: return "5"
        default: return "?"
        }
    }

    @inline(__always) private static func bcdByte(_ b: UInt8) -> Int {
        Int(b >> 4) * 10 + Int(b & 0x0F)
    }
}
