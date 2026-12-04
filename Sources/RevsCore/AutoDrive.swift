// The self-driving tutorial: the game drives a lap through the joystick ADC
// and fire button so you can learn the circuit, at Novice, Competent or Pro
// (RUST/src/autodrive.rs).

import Foundation

private let PLAYER = 23
private let PI = Double.pi
private let WHEEL_CURVE = 0.0565 / 1000.0
private let GRIP = 0.045
private let GRIP_CAP = 113.0
private let LOOK_MIN = 350.0
private let LOOK_PER_SPEED = 3.0
private let LOST = 100.0
private let TURN_SPEED: Int32 = 25
private let LAUNCH_REVS: UInt8 = 60
private let UP_REVS: UInt8 = 110
private let DOWN_REVS: UInt8 = 60
private let TOP_GEAR: UInt8 = 6
private let SHIFT_GAP: UInt8 = 30
private let GEAR_FRAMES: UInt8 = 3
private let SHARP = 80.0

public enum AutoLevel: Equatable {
    case Novice, Competent, Pro

    public var label: String {
        switch self {
        case .Novice: return "Novice"
        case .Competent: return "Competent"
        case .Pro: return "Pro"
        }
    }

    public static func next(_ cur: AutoLevel?) -> AutoLevel? {
        switch cur {
        case nil: return .Novice
        case .Novice?: return .Competent
        case .Competent?: return .Pro
        case .Pro?: return nil
        }
    }

    fileprivate var style: (Double, Double, Double, Bool, Int32) {
        switch self {
        case .Pro: return (1.0, 1.0, 6.5, false, 0)
        case .Competent: return (0.9, 0.9, 6.0, false, 0)
        case .Novice: return (0.75, 1.0, 5.0, true, 8)
        }
    }
}

private func track_name_by_length(_ len: UInt16) -> String? {
    switch len {
    case 914: return "BrandsHatch"
    case 719: return "DoningtonPark"
    case 982: return "Nurburgring"
    case 819: return "OultonPark"
    case 1024: return "Silverstone"
    case 686: return "Snetterton"
    default: return nil
    }
}

private let racing_lines: [String: [Double]] = {
    let obj = try! JSONSerialization.jsonObject(with: resourceData("racing_lines", "json")) as! [String: [NSNumber]]
    return obj.mapValues { $0.map { $0.doubleValue } }
}()

@inline(__always) private func s16(_ lo: UInt8, _ hi: UInt8) -> Int32 {
    Int32(Int16(bitPattern: UInt16(lo) | (UInt16(hi) << 8)))
}

private func player_xz(_ m: Mem) -> (Double, Double) {
    (Double(s16(m[S.xPlayerCoordHi], m[S.xPlayerCoordTop])), Double(s16(m[S.zPlayerCoordHi], m[S.zPlayerCoordTop])))
}

private func stick_for(_ wheel: Double) -> (Double, Bool) {
    let w = abs(wheel)
    let space = w > 15.0
    let stick = (w / (space ? 63.0 : 15.75)).squareRoot().min(1.0)
    return (Double(signOf: wheel, magnitudeOf: stick), space)
}

private func car_speed(_ m: Mem) -> Int32 {
    let v = Int32(m[S.playerSpeedHi])
    return ((v * 33) >> 8) + 2 * v
}

@inline(__always) private func atan2_(_ y: Double, _ x: Double) -> Double { Foundation.atan2(y, x) }

public final class AutoDriver {
    public let level: AutoLevel
    var shift_wait: UInt8 = 0
    var slowing = false
    var to_joystick = true
    var prev_r1 = false
    var prev_l1 = false
    var gear_frames: UInt8 = 0
    var gear_dir: Int8 = 0

    public init(_ level: AutoLevel) { self.level = level }

    private static func point(_ m: Mem, _ i: Int, _ inner: Bool) -> (Double, Double) {
        if inner {
            return (Double(s16(m[S.xSegmentCoordILo + i], m[S.xSegmentCoordIHi + i])),
                    Double(s16(m[S.zSegmentCoordILo + i], m[S.zSegmentCoordIHi + i])))
        }
        return (Double(s16(m[S.xSegmentCoordOLo + i], m[S.xSegmentCoordOHi + i])),
                Double(s16(m[S.zSegmentCoordOLo + i], m[S.zSegmentCoordOHi + i])))
    }

    private static func racing_line(_ m: Mem) -> [Double]? {
        let len = UInt16(m[S.trackLength]) | (UInt16(m[S.trackLength + 1]) << 8)
        guard let name = track_name_by_length(len), let line = racing_lines[name] else { return nil }
        return line.count == Int(len) ? line : nil
    }

    private static func path(_ m: Mem) -> [(Double, Double)] {
        let line = racing_line(m)
        let obj_seg = Int(m[S.objectSegmentLo + PLAYER]) | (Int(m[S.objectSegmentHi + PLAYER]) << 8)
        let here = Int(m[S.playerSegmentIndex])
        let front = Int(m[S.frontSegmentIndex])
        let ahead = ((front + 120 - here) % 120) / 3
        var out: [(Double, Double)] = []
        out.reserveCapacity(ahead + 1)
        for k in 0 ... ahead {
            let i = (here + 3 * k) % 120
            let (xi, zi) = point(m, i, true)
            let (xo, zo) = point(m, i, false)
            if let l = line {
                let dx = (xo - xi + 32768.0).rem_euclid(65536.0) - 32768.0
                let dz = (zo - zi + 32768.0).rem_euclid(65536.0) - 32768.0
                let u = l[(obj_seg + k) % l.count]
                out.append((xi + u * dx, zi + u * dz))
            } else {
                out.append(((xi + xo) * 0.5, (zi + zo) * 0.5))
            }
        }
        return out
    }

    private static func aim(_ m: Mem, _ pts: [(Double, Double)], _ speed: Int32) -> (Double, Double) {
        let (x, z) = player_xz(m)
        let reach = LOOK_MIN + Double(speed) * LOOK_PER_SPEED
        var target = pts.last ?? (x, z)
        for p in pts.dropFirst() where (p.0 - x).hypot(p.1 - z) >= reach {
            target = p
            break
        }
        let yaw = (UInt16(m[S.playerYawAngleHi]) << 8) | UInt16(m[S.playerYawAngleLo])
        let heading = Double(yaw) * 2.0 * PI / 65536.0
        let bearing = atan2_(target.0 - x, target.1 - z)
        let alpha = (bearing - heading + PI).rem_euclid(2.0 * PI) - PI
        return (alpha, (target.0 - x).hypot(target.1 - z))
    }

    private static func grip_curvature(_ m: Mem, _ speed: Double) -> Double {
        let wings = (Double(m[S.wingSetting]) + Double(m[S.wingSetting + 1])) / 2.0 / 154.0
        let v = speed.max(1.0)
        return GRIP * wings * v.min(GRIP_CAP) / (v * v)
    }

    private static func speed_for(_ m: Mem, _ kappa: Double) -> Double {
        var (lo, hi) = (1.0, 255.0)
        for _ in 0 ..< 20 {
            let mid = (lo + hi) * 0.5
            if grip_curvature(m, mid) >= kappa { lo = mid } else { hi = mid }
        }
        return lo
    }

    private func target_speed(_ m: Mem, _ pts: [(Double, Double)]) -> Int32 {
        let (sharp_k, gentle_k, brake_rate, _, _) = level.style
        var best = 255.0
        var travelled = 0.0
        if pts.count >= 3 {
            for w in 0 ... pts.count - 3 {
                let (a, b, c) = (pts[w], pts[w + 1], pts[w + 2])
                let d1 = (b.0 - a.0).hypot(b.1 - a.1)
                let d2 = (c.0 - b.0).hypot(c.1 - b.1)
                if d1 > 0.0 && d2 > 0.0 {
                    let t1 = atan2_(b.0 - a.0, b.1 - a.1)
                    let t2 = atan2_(c.0 - b.0, c.1 - b.1)
                    let turn = abs((t2 - t1 + PI).rem_euclid(2.0 * PI) - PI)
                    let kappa = turn / ((d1 + d2) * 0.5)
                    if kappa > 1e-6 {
                        var v = AutoDriver.speed_for(m, kappa)
                        v *= v < SHARP ? sharp_k : gentle_k
                        best = best.min((v * v + brake_rate * (travelled + d1)).squareRoot())
                    }
                }
                travelled += d1
            }
        }
        return best >= 255.0 ? 255 : as_i32(best)
    }

    /// Drive one frame through the BBC's joystick ADC; returns any BBC INKEYs to hold.
    public func update(_ g: GameState, _ h: BbcHost, _ on_track: Bool) -> [UInt8] {
        let m = g.m
        var keys: [UInt8] = []
        let joystick_mode = m[S.configJoystick] & 0x80 != 0

        if !on_track {
            h.adc[1] = 0x8000
            h.adc[2] = 0x8000
            h.fire_buttons = 0
            return keys
        }

        if to_joystick {
            if joystick_mode {
                to_joystick = false
            } else {
                keys.append(1)   // SHIFT
                keys.append(115) // f2
            }
        }

        let gear = m[S.gearNumber]
        let speed = car_speed(m)
        let revs = m[S.revCount]

        var steer = 0.0, throttle = 0.0, brake = 0.0
        var starter = false, start_space = false, r1 = false, l1 = false

        if m[S.engineStatus] & 0x80 == 0 {
            if gear > 1 { l1 = true } else { starter = true }
        } else {
            let backwards = m[S.directionFacing] & 0x80 != 0
            let pts = AutoDriver.path(m)
            let (alpha, dist) = AutoDriver.aim(m, pts, speed)
            let kappa = 2.0 * alpha.sin() / dist.max(1.0)
            let most = AutoDriver.grip_curvature(m, Double(speed)) / WHEEL_CURVE
            var wheel = (kappa / WHEEL_CURVE).min(63.0).min(most).max(-most).max(-63.0)
            if backwards { wheel = 63.0 }
            let (st, sp) = stick_for(wheel)
            steer = st
            start_space = sp

            var target = target_speed(m, pts)
            if abs(kappa) > 1e-6 {
                target = Swift.min(target, as_i32(AutoDriver.speed_for(m, abs(kappa))))
            }
            if backwards || abs(alpha.to_degrees()) > LOST {
                target = Swift.min(target, TURN_SPEED)
            }

            let (_, _, _, full_brake, overslow) = level.style
            if gear <= 1 {
                throttle = 1.0
                if revs > LAUNCH_REVS && shift_wait == 0 {
                    r1 = true
                    shift_wait = SHIFT_GAP
                }
            } else if slowing || speed > target + 1 {
                slowing = overslow > 0 && speed > target - overslow
                if full_brake || (speed > target + 12 && abs(wheel) <= 12.0) {
                    brake = 1.0
                } else {
                    brake = 0.6
                }
            } else if target == 255 || speed < target - 4 {
                throttle = 1.0
            } else {
                throttle = 0.3
            }

            if shift_wait > 0 {
                shift_wait -= 1
            } else if gear >= 2 {
                if revs > UP_REVS && gear < TOP_GEAR && throttle >= 1.0 {
                    r1 = true
                    shift_wait = SHIFT_GAP
                } else if revs < DOWN_REVS && gear > 2 {
                    l1 = true
                    shift_wait = SHIFT_GAP
                }
            }
        }

        var power = throttle.clamp(0.0, 1.0) - brake.clamp(0.0, 1.0)
        if r1 && !prev_r1 && gear_frames == 0 {
            gear_dir = 1
            gear_frames = GEAR_FRAMES
        } else if l1 && !prev_l1 && gear_frames == 0 {
            gear_dir = -1
            gear_frames = GEAR_FRAMES
        }
        prev_r1 = r1
        prev_l1 = l1

        var fire = false
        if gear_frames > 0 {
            gear_frames -= 1
            fire = true
            power = gear_dir > 0 ? 1.0 : power.min(0.0)
        }

        h.adc[1] = as_u16(32768.0 - steer.clamp(-1.0, 1.0) * 32767.0)
        h.adc[2] = as_u16(32768.0 + power * 32767.0)
        h.fire_buttons = fire ? 1 : 0

        if starter { keys.append(36) }     // T
        if start_space { keys.append(99) } // SPACE
        return keys
    }
}
