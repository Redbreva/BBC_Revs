/// What the driver would feel, for the controller's rumble. It is read from the game's memory and the sounds it asks for after
/// each frame, and the game knows nothing of it.
public struct RoadFeel {
    /// The three things for which the game makes its thud, with how hard, 0 to 1
    public enum Knock: Equatable {
        /// Into the fence
        case fence
        /// Touching another car, or spinning off the road
        case spin(Float)
        /// Thrown up by a verge or the grass
        case bump(Float)

        /// How strong the rumble is, how sharp, and how long it lasts
        public var force: (strength: Float, sharpness: Float, seconds: Double) {
            switch self {
            case .fence: return (1, 0.35, 0.8)
            case .spin(let hard): return (0.55 + 0.45 * hard, 0.45, 0.3)
            case .bump(let hard): return (0.35 + 0.5 * hard, 0.6, 0.14)
            }
        }
    }

    /// The steady rumble, 0 to 1: the grass, or the tyres losing their grip
    public private(set) var hum: Float = 0
    private var inFence = false, quiet = 0

    public init() {}

    /// After each frame, with the sounds asked for in it. A frame's knock, if there is one
    public mutating func frame(_ g: GameState, _ sounds: [SoundEvent]) -> Knock? {
        let m = g.m, wasInFence = inFence
        inFence = m[S.crashedIntoFence] != 0
        quiet = Swift.max(quiet - 1, 0)
        hum = 0
        if inFence { return wasInFence ? nil : .fence }

        let speed = Float(m[S.playerSpeedHi]), aloft = m[S.heightAboveTrack] != 0
        if speed > 2, !aloft {
            // The game gives the grass a new height each time it moves the car, 1 to 7, and 0 on the road
            let grass = Float(m[S.bumpyGrassHeight])
            if grass > 0 { hum = Swift.min(speed / 45, 1) * (0.3 + 0.06 * grass) }
            let slipping = [0, 1].filter { m[S.tyreSqueal + $0] & 0x80 != 0 }.count
            if slipping > 0 { hum = Swift.max(hum, 0.14 + 0.1 * Float(slipping)) }
        }

        guard quiet == 0, sounds.contains(where: { RoadFeel.isThud($0, m) }) else { return nil }
        quiet = 8
        if aloft, m[S.yJumpHeight] != 0 { return .bump(Swift.min(speed / 60, 1)) }
        return .spin(Swift.min(Float(abs(Int(Int8(bitPattern: m[S.spinYawAngleTop])))) / 16, 1))
    }

    /// The game's sound 4, which is for these alone
    static func isThud(_ e: SoundEvent, _ m: Mem) -> Bool {
        guard case .Sound(let words) = e else { return false }
        return [0, 2, 3].allSatisfy { (i: Int) -> Bool in
            words[i] == UInt16(m[S.soundData + 32 + i * 2]) | UInt16(m[S.soundData + 33 + i * 2]) << 8
        }
    }
}
