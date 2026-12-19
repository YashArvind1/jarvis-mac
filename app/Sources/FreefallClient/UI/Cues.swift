import AppKit

/// Short system sounds for state changes (local patch: silent "Jarvis" mode,
/// no speech). Only the Freefall app plays them, never tests or the CLI.
/// Off with `defaults write ai.freefall.app soundCues -bool false`.
public enum Cues {
    static let isApp = Bundle.main.bundleIdentifier == "ai.freefall.app"
    static var enabled: Bool { isApp && (UserDefaults.standard.object(forKey: "soundCues") as? Bool ?? true) }

    static func name(for s: BuddyState) -> String? {
        switch s {
        case .listening: return "Tink"
        case .thinking: return "Pop"
        case .done: return "Glass"
        case .error: return "Basso"
        default: return nil
        }
    }

    public static func play(for s: BuddyState) {
        guard enabled, let n = name(for: s), let sound = NSSound(named: NSSound.Name(n))?.copy() as? NSSound else { return }
        sound.volume = 0.35
        sound.play()
    }
}
