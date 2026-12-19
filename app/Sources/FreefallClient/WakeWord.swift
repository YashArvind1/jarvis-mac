import AppKit
import AVFoundation
import Foundation
import Speech
import os

/// "Jarvis, open Notion" without the talk keys (local patch). Apple speech
/// recognition, on this Mac only (never Apple's servers); room audio never
/// leaves this process. Only the words after the wake word go on, as if typed.
/// Off with `defaults write ai.freefall.app wakeWord -bool false`.
public final class WakeWord {
    public static let words: Set<String> = ["jarvis", "jervis", "jarvus", "jarviss"]
    static let leadIns: Set<String> = ["hey", "hi", "ok", "okay", "yo"]
    /// A wake word mid-sentence counts only after a pause this long.
    static let pauseBefore = 0.45
    static let settle = 0.9  // seconds without a new partial before the command is sent
    static let maxRequest = 50.0  // seconds before a fresh request, so old speech drops out
    /// Recognition runs only while there is sound (saves CPU in a quiet room):
    /// it starts above this level and stops after `quietStop` seconds below it.
    /// A fixed level (`wakeThresholdDB`), else 12 dB above the room's learned noise floor.
    static var fixedThresholdDB: Float? { (UserDefaults.standard.object(forKey: "wakeThresholdDB") as? NSNumber)?.floatValue }
    static let aboveFloorDB: Float = 12

    /// Slowly follows the room's background level; speech (well above it) barely moves it.
    public struct NoiseFloor {
        public var db: Float = -60
        public init() {}
        public mutating func feed(_ level: Float) {
            // Down fast; up slowly (~20 s) and never more than 10 dB toward one sound, so speech barely moves it.
            if level < db { db += 0.05 * (level - db) } else { db += 0.002 * (min(level, db + 10) - db) }
        }
        public var threshold: Float { WakeWord.fixedThresholdDB ?? max(-58, db + WakeWord.aboveFloorDB) }
    }
    static let quietStop = 2.5
    static let prerollBuffers = 14  // ~0.6 s at 48 kHz, so the start of "Jarvis" is kept

    /// RMS level of a float buffer in dBFS (-120 for silence or another format).
    public static func levelDB(_ buf: AVAudioPCMBuffer) -> Float {
        guard let ch = buf.floatChannelData, buf.frameLength > 0 else { return -120 }
        let n = Int(buf.frameLength)
        var sum: Float = 0
        for i in 0..<n { sum += ch[0][i] * ch[0][i] }
        let rms = (sum / Float(n)).squareRoot()
        return rms > 0 ? 20 * log10(rms) : -120
    }

    static func copy(_ buf: AVAudioPCMBuffer) -> AVAudioPCMBuffer? {
        guard let src = buf.floatChannelData,
              let out = AVAudioPCMBuffer(pcmFormat: buf.format, frameCapacity: buf.frameLength),
              let dst = out.floatChannelData else { return nil }
        out.frameLength = buf.frameLength
        for c in 0..<Int(buf.format.channelCount) {
            dst[c].update(from: src[c], count: Int(buf.frameLength))
        }
        return out
    }

    public struct Word: Equatable {
        public var text: String
        public var start: Double
        public var end: Double
        public init(_ text: String, _ start: Double, _ end: Double) { self.text = text; self.start = start; self.end = end }
    }

    static func norm(_ s: String) -> String { s.lowercased().filter { $0.isLetter || $0.isNumber } }

    /// The command after the last wake word that starts an utterance (first
    /// word, after "hey", or after a pause), or nil.
    public static func command(in words: [Word]) -> String? {
        for i in stride(from: words.count - 1, through: 0, by: -1) where Self.words.contains(norm(words[i].text)) {
            var j = i - 1
            if j >= 0, leadIns.contains(norm(words[j].text)) { j -= 1 }
            let lead = j + 1  // first word of the wake phrase
            let starts = lead == 0 || words[lead].start - words[lead - 1].end >= pauseBefore
            guard starts else { continue }
            let rest = words[(i + 1)...].map(\.text).joined(separator: " ")
                .trimmingCharacters(in: CharacterSet.whitespaces.union(.punctuationCharacters))
            return rest.isEmpty ? nil : rest
        }
        return nil
    }

    public var onCommand: ((String) -> Void)?
    /// Checked when a command is ready: false while busy or push-to-talk is on.
    public var allowed: () -> Bool = { true }
    public private(set) var running = false

    /// Rebuilt on every start: after a device change the old one keeps a stale mic format.
    var engine = AVAudioEngine()
    var restartGen = 0
    var retries = 0
    let recognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-US"))
    var request: SFSpeechAudioBufferRecognitionRequest?
    var task: SFSpeechRecognitionTask?
    var requestStart = Date()
    var pending: String?
    var lastChange = Date()
    var timer: Timer?
    var generation = 0
    var preroll: [AVAudioPCMBuffer] = []
    var lastLoud = Date.distantPast
    var floor = NoiseFloor()
    var buffersSeen = 0, buffersRecognized = 0
    var lastReport = Date()

    var observers: [NSObjectProtocol] = []

    public init() {
        // Sleep, wake and a new input device stop the engine without a word: start it again.
        let restart: (Notification) -> Void = { [weak self] _ in self?.restart() }
        observers.append(NotificationCenter.default.addObserver(
            forName: .AVAudioEngineConfigurationChange, object: nil, queue: .main) { [weak self] n in
                if let self, (n.object as? AVAudioEngine) === self.engine { self.restart() }
            })
        observers.append(NSWorkspace.shared.notificationCenter.addObserver(
            forName: NSWorkspace.didWakeNotification, object: nil, queue: .main, using: restart))
    }

    /// Stop and start again after the system settles (only if it was on).
    func restart() {
        guard running || restartGen > 0 else { return }
        Self.log.info("restarting after wake or device change")
        stop()
        // Several notifications arrive in a burst: only the last one starts the mic.
        restartGen += 1
        let gen = restartGen
        DispatchQueue.main.asyncAfter(deadline: .now() + 2.5) { [weak self] in
            guard let self, gen == self.restartGen else { return }
            self.restartGen = 0
            self.startIfAllowed()
        }
    }
    /// No words are logged: only what happened (`log stream --predicate 'subsystem == "ai.freefall.app"'`).
    static let log = Logger(subsystem: "ai.freefall.app", category: "wake")

    public static var enabled: Bool { UserDefaults.standard.object(forKey: "wakeWord") as? Bool ?? true }

    /// Asks for Speech Recognition once (macOS shows its own prompt), then starts.
    public func startIfAllowed() {
        guard Self.enabled, !running else { return }
        SFSpeechRecognizer.requestAuthorization { status in
            Self.log.info("speech authorization \(status.rawValue, privacy: .public)")
            DispatchQueue.main.async { if status == .authorized { self.start() } }
        }
    }

    func start() {
        guard !running, let r = recognizer, r.isAvailable, r.supportsOnDeviceRecognition else {
            Self.log.error("not started: recognizer available \(self.recognizer?.isAvailable ?? false, privacy: .public), on-device \(self.recognizer?.supportsOnDeviceRecognition ?? false, privacy: .public)")
            return
        }
        engine = AVAudioEngine()
        let input = engine.inputNode
        // A device mid-switch reports no channels or rate; installing a tap then aborts the app.
        let format = input.outputFormat(forBus: 0)
        guard format.sampleRate > 0, format.channelCount > 0,
              input.inputFormat(forBus: 0).sampleRate == format.sampleRate else {
            Self.log.error("mic not ready (\(format.sampleRate, privacy: .public) Hz), trying again")
            retries += 1
            if retries <= 10 { resume(after: 2) }
            return
        }
        retries = 0
        input.installTap(onBus: 0, bufferSize: 2048, format: format) { [weak self] buf, _ in
            guard let copy = Self.copy(buf) else { return }
            let db = Self.levelDB(buf)
            DispatchQueue.main.async { self?.feed(copy, db) }
        }
        engine.prepare()
        do { try engine.start() } catch {
            Self.log.error("mic engine failed: \(error.localizedDescription, privacy: .public)")
            input.removeTap(onBus: 0); return
        }
        Self.log.info("listening for the wake word")
        running = true
        timer = Timer.scheduledTimer(withTimeInterval: 0.25, repeats: true) { [weak self] _ in self?.tick() }
    }

    public func stop() {
        guard running else { return }
        running = false
        timer?.invalidate(); timer = nil
        endRequest()
        preroll.removeAll()
        engine.stop()
        engine.inputNode.removeTap(onBus: 0)
        pending = nil
    }

    /// Back on after push-to-talk or Live, once the mic is free.
    public func resume(after s: Double = 0.8) {
        DispatchQueue.main.asyncAfter(deadline: .now() + s) { [weak self] in self?.startIfAllowed() }
    }

    func feed(_ buf: AVAudioPCMBuffer, _ db: Float) {
        guard running else { return }
        floor.feed(db)
        buffersSeen += 1
        if request != nil { buffersRecognized += 1 }
        if db > floor.threshold {
            lastLoud = Date()
            if request == nil {
                newRequest()
                preroll.forEach { request?.append($0) }
                preroll.removeAll()
            }
        }
        if let request {
            request.append(buf)
        } else {
            preroll.append(buf)
            if preroll.count > Self.prerollBuffers { preroll.removeFirst() }
        }
    }

    /// No request: the recognizer sleeps until the next sound.
    func endRequest() {
        generation += 1
        task?.cancel(); task = nil
        request?.endAudio(); request = nil
        pending = nil
    }

    func newRequest() {
        generation += 1
        let gen = generation
        task?.cancel()
        request?.endAudio()
        pending = nil
        guard running, let r = recognizer else { return }
        let req = SFSpeechAudioBufferRecognitionRequest()
        req.requiresOnDeviceRecognition = true  // never Apple's servers
        req.shouldReportPartialResults = true
        req.contextualStrings = ["Jarvis"]
        request = req
        requestStart = Date()
        task = r.recognitionTask(with: req) { [weak self] result, error in
            DispatchQueue.main.async { self?.handle(result, error, gen) }
        }
    }

    func handle(_ result: SFSpeechRecognitionResult?, _ error: Error?, _ gen: Int) {
        guard gen == generation, running else { return }
        if let result {
            let words = result.bestTranscription.segments.map { Word($0.substring, $0.timestamp, $0.timestamp + $0.duration) }
            let cmd = Self.command(in: words)
            if cmd != pending { pending = cmd; lastChange = Date() }
            if result.isFinal { fire(); return }
        }
        if error != nil { fire(); endRequest() }
    }

    func tick() {
        guard running else { return }
        if Date().timeIntervalSince(lastReport) > 60, buffersSeen > 0 {
            let pct = 100 * buffersRecognized / buffersSeen
            Self.log.info("noise floor \(Int(self.floor.db), privacy: .public) dB, recognizing \(pct, privacy: .public)% of the time")
            lastReport = Date(); buffersSeen = 0; buffersRecognized = 0
        }
        if pending != nil, Date().timeIntervalSince(lastChange) >= Self.settle { fire(); return }
        guard request != nil, pending == nil else { return }
        if Date().timeIntervalSince(lastLoud) > Self.quietStop { endRequest(); return }
        if Date().timeIntervalSince(requestStart) > Self.maxRequest { newRequest() }
    }

    func fire() {
        guard let cmd = pending else { return }
        pending = nil
        endRequest()  // the next sound starts an empty request, so this one cannot fire twice
        let ok = allowed()
        Self.log.info("wake word heard, \(cmd.count, privacy: .public) chars, \(ok ? "sent" : "busy: dropped", privacy: .public)")
        if ok { onCommand?(cmd) }
    }
}
