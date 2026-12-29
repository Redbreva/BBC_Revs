import BBCController
import CoreHaptics
import RevsCore

/// The controller's rumble: a steady one that follows the road, and knocks over it. (Web/Join.swift has the web version's.)
final class PadRumble {
    private var player: CHHapticAdvancedPatternPlayer?
    private weak var engine: CHHapticEngine?
    private var level: Float = 0

    /// Every frame, with what the driver feels
    func play(hum: Float, knock: RoadFeel.Knock?) {
        if let f = knock?.force {
            sharedControllerMonitor.playRumble(impactIntensity: f.strength, impactSharpness: 0.8, continuousIntensity: f.strength * 0.85,
                                               continuousSharpness: f.sharpness, duration: f.seconds, decayTail: true)
        }
        steady(Swift.min(Swift.max(hum, 0), 1))
    }

    private func steady(_ hum: Float) {
        let motors = sharedControllerMonitor.haptics
        if hum == 0 || motors == nil || motors !== engine {
            try? player?.stop(atTime: CHHapticTimeImmediate)
            player = nil
        }
        guard hum > 0, let motors else { return }
        do {
            if player == nil {
                try motors.start()
                let event = CHHapticEvent(eventType: .hapticContinuous,
                                          parameters: [CHHapticEventParameter(parameterID: .hapticIntensity, value: 1),
                                                       CHHapticEventParameter(parameterID: .hapticSharpness, value: 0.2)],
                                          relativeTime: 0, duration: 100)
                let p = try motors.makeAdvancedPlayer(with: CHHapticPattern(events: [event], parameters: []))
                p.loopEnabled = true
                try send(hum, p)
                try p.start(atTime: CHHapticTimeImmediate)
                (player, engine, level) = (p, motors, -1)
            }
            guard hum != level, let player else { return }
            try send(hum, player)
            level = hum
        } catch {
            player = nil
        }
    }

    private func send(_ hum: Float, _ p: CHHapticAdvancedPatternPlayer) throws {
        try p.sendParameters([CHHapticDynamicParameter(parameterID: .hapticIntensityControl, value: hum, relativeTime: 0)], atTime: CHHapticTimeImmediate)
    }
}
