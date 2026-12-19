import Testing
@testable import FreefallClient

/// Wake word matching (local patch): only "Jarvis" that starts an utterance.
@Suite struct WakeWordTests {
    typealias W = WakeWord.Word
    static func words(_ s: String, pauseBefore: Int? = nil) -> [W] {
        s.split(separator: " ").enumerated().map { i, w in
            let gap = pauseBefore.map { i >= $0 ? 0.8 : 0 } ?? 0
            return W(String(w), Double(i) * 0.3 + gap, Double(i) * 0.3 + gap + 0.25)
        }
    }

    @Test func takesTheCommandAfterTheWakeWord() {
        #expect(WakeWord.command(in: Self.words("Jarvis, open Notion.")) == "open Notion")
        #expect(WakeWord.command(in: Self.words("hey jarvis open notion")) == "open notion")
        #expect(WakeWord.command(in: Self.words("Jervis search YouTube for lofi")) == "search YouTube for lofi")
    }

    @Test func ignoresTheNameMidSentenceOrAlone() {
        #expect(WakeWord.command(in: Self.words("I told Jarvis about it")) == nil)
        #expect(WakeWord.command(in: Self.words("Jarvis")) == nil)
        #expect(WakeWord.command(in: Self.words("so anyway Jarvis open Notes", pauseBefore: 2)) == "open Notes")
    }
}

import AVFoundation

@Suite struct WakeLevelTests {
    @Test func levelOfSilenceAndOfAToneAndCopy() throws {
        let fmt = try #require(AVAudioFormat(standardFormatWithSampleRate: 48_000, channels: 1))
        let buf = try #require(AVAudioPCMBuffer(pcmFormat: fmt, frameCapacity: 480))
        buf.frameLength = 480
        #expect(WakeWord.levelDB(buf) == -120)
        for i in 0..<480 { buf.floatChannelData![0][i] = 0.1 * sin(Float(i) * 0.3) }
        let db = WakeWord.levelDB(buf)
        #expect(db > -24 && db < -22)  // 0.1 peak sine: about -23 dBFS
        let copy = try #require(WakeWord.copy(buf))
        #expect(copy.frameLength == 480 && copy.floatChannelData![0][7] == buf.floatChannelData![0][7])
    }
}

@Suite struct NoiseFloorTests {
    @Test func learnsTheRoomAndIgnoresSpeech() {
        var f = WakeWord.NoiseFloor()
        for _ in 0..<1500 { f.feed(-40) }  // a fan: about a minute of buffers
        #expect(f.db > -42.5 && f.threshold > -30)
        for _ in 0..<100 { f.feed(-15) }  // someone talking for 4 s
        #expect(f.db < -38)
    }
}
