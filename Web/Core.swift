import AppleShims

/// The recorded lap for a circuit.
func webDemo(_ track: String) -> DemoRecording? {
    guard let data = try? Data(contentsOf: resource("Demos/\(track).json")), let o = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
          let frames = o["frames"] as? [Any] else { return nil }
    func text(_ k: String) -> String { o[k] as? String ?? "" }
    func number(_ v: Any?) -> Double { (v as? NSNumber)?.doubleValue ?? 0 }
    return DemoRecording(formatVersion: Int(number(o["formatVersion"])), track: text("track"), driver: text("driver"), mode: text("mode"), lapNumber: Int(number(o["lapNumber"])),
                         lapTimeSeconds: number(o["lapTimeSeconds"]), lapTimeFormatted: text("lapTimeFormatted"), rearWing: Int(number(o["rearWing"])),
                         frontWing: Int(number(o["frontWing"])), frameCount: Int(number(o["frameCount"])), setupNotes: text("setupNotes"),
                         initialMemoryBase64: "", frames: frames.map { f in
        let f = f as! [String: Any]
        return DemoFrame(adc1: UInt16(number(f["adc1"])), adc2: UInt16(number(f["adc2"])), fire: UInt8(number(f["fire"])), keys: (f["keys"] as? [Any] ?? []).map { UInt8(number($0)) })
    })
}

/// What the tests ask about the car.
public enum WebCar {
    /// How far the wheel is turned, in degrees to the right
    public static func wheel(_ m: Mem) -> Double { wheel_angle(m) }
    public static func mph(_ m: Mem) -> Int { let v = Int(m[S.playerSpeedHi]); return (v * 33) >> 8 + 2 * v }
    public static func gear(_ m: Mem) -> Int { Int(m[S.gearNumber]) - 1 }
    // For a test that hasn't all day
    public static func speed(_ m: Mem, _ v: Int) { m[S.playerSpeedHi] = UInt8(v) }
    public static func endQualifying(_ m: Mem, _ k: Int) { m[S.clockMinutes] = m[S.qualifyingTime] &+ UInt8(k) }
}
