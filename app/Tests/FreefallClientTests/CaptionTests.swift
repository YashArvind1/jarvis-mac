import AppKit
import Foundation
import SwiftUI
import Testing
@testable import FreefallClient

/// The Jarvis caption strip (local patch): plain-word steps and its lifecycle.
@Suite struct CaptionTests {
    @Test func describesCommandLinesInPlainWords() {
        #expect(BuddyModel.describe(line: "open \"Google Chrome\"") == "Opening Google Chrome")
        #expect(BuddyModel.describe(line: "type \"youtube.com\\n\"") == "Typing \u{201C}youtube.com \u{21B5}\u{201D}")
        #expect(BuddyModel.describe(line: "press cmd+t") == "Pressing cmd+t")
        #expect(BuddyModel.describe(line: "click 600 128") == "Clicking")
        #expect(BuddyModel.describe(line: "wait 600") == nil)
    }

    @Test func followsAUserTaskAndKeepsTheLastThreeSteps() {
        let m = BuddyModel()
        m.captionStep("click 1 1")  // no task yet: nothing to show
        #expect(m.caption == nil)
        m.captionTask("open Calculator", state: "active", byUser: false)  // a task from MCP shows too
        #expect(m.caption?.heard == "open Calculator")
        m.captionTask("search YouTube for MKBHD", state: "active", byUser: true)
        for line in ["open \"Google Chrome\"", "wait 600", "press cmd+t", "type \"x\"", "click 2 2"] { m.captionStep(line) }
        #expect(m.caption?.steps == ["Pressing cmd+t", "Typing \u{201C}x\u{201D}", "Clicking"])
        m.captionTask("search YouTube for MKBHD", state: "done", byUser: true)
        #expect(m.caption?.outcome == "done" && m.caption?.ended != nil)
        m.captionTask("search YouTube for MKBHD", state: "active", byUser: true)
        m.captionTask("a task the model added", state: "active", byUser: false)
        #expect(m.caption?.heard == "search YouTube for MKBHD")
    }

    /// FREEFALL_HUD_PNG=<path> writes the reactor and caption strip, for a look.
    @MainActor @Test func rendersTheHUD() throws {
        let c = BuddyModel.Caption(heard: "Search YouTube for MKBHD", steps: ["Opening Google Chrome", "Pressing cmd+t", "Typing \u{201C}youtube.com/results?search_query=MKBHD \u{21B5}\u{201D}"], start: 0)
        let view = VStack(spacing: 30) {
            HStack(spacing: 30) {
                ForEach([BuddyState.idle, .listening, .thinking, .working, .paused, .error, .done], id: \.self) { s in
                    BuddyView(state: s, micLevel: 0.5, time: 0.3, breath: 0.5).scaleEffect(2.5).frame(width: 70, height: 70)
                }
            }
            CaptionStrip(caption: c, state: .working, time: 0.3).frame(width: 620)
        }
        .padding(40)
        .background(Color(white: 0.92))
        let r = ImageRenderer(content: view)
        r.scale = 2
        let image = try #require(r.nsImage)
        if let path = ProcessInfo.processInfo.environment["FREEFALL_HUD_PNG"],
           let tiff = image.tiffRepresentation, let png = NSBitmapImageRep(data: tiff)?.representation(using: .png, properties: [:]) {
            try png.write(to: URL(fileURLWithPath: path))
        }
        #expect(image.size.width > 600)
    }
}

/// Local patch: the companion stays hidden while Jarvis is idle.
@Suite struct CompanionShownTests {
    @Test func onlyWhileSomethingIsHappening() {
        let m = BuddyModel()
        #expect(!m.shown)  // idle
        m.set(state: .listening)  // the brain's idle label
        #expect(!m.shown)
        m.hearing = true  // talk keys held
        #expect(m.shown)
        m.hearing = false
        m.set(state: .thinking)
        #expect(m.shown)
        m.set(state: .paused)  // after a stop
        #expect(!m.shown)
        m.set(state: .listening)
        m.say("Done")
        #expect(m.shown)  // a reply bubble keeps it up
        m.hideWhenIdle = false
        m.bubble = nil
        #expect(m.shown)
    }
}

@Suite struct IdleChangeUnionTests {
    @Test func unionCoversBoth() {
        #expect(ScreenCapturer.union([10, 10, 5, 5], [0, 20, 2, 2]) == [0, 10, 15, 12])
        #expect(ScreenCapturer.union([], [1, 2, 3, 4]) == [1, 2, 3, 4])
    }
}
