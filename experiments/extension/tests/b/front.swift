// Prints a line of JSON for each change in what this Mac shows in front, until its stdin closes: front <browser's pid> [back]
// "back", there or as a line on stdin, gives the front back to the app the browser took it from.

import AppKit

let browser = pid_t(CommandLine.arguments[1])!
let givesBack = CommandLine.arguments.contains("back")
var ended = false
var longestGapMs = 0.0

func say(_ what: String, _ more: [String: Any] = [:]) {
    let anyInput = CGEventType(rawValue: ~0)!
    var line = more
    line["what"] = what
    line["at"] = Date().timeIntervalSince1970 * 1000
    line["touched"] = CGEventSource.secondsSinceLastEventType(.hidSystemState, eventType: anyInput) * 1000
    print(String(data: try! JSONSerialization.data(withJSONObject: line), encoding: .utf8)!)
    fflush(stdout)
}

var front = NSWorkspace.shared.frontmostApplication
var lastOtherApp = front

var userChoseBrowser = false
func userIsActive() -> Bool { CGEventSource.secondsSinceLastEventType(.hidSystemState, eventType: CGEventType(rawValue: ~0)!) < 1 }

func giveBack() {
    if userChoseBrowser || userIsActive() { return }
    guard NSWorkspace.shared.frontmostApplication?.processIdentifier == browser, let lastOtherApp, lastOtherApp.processIdentifier != browser else { return }
    say("gave the front back", ["app": lastOtherApp.localizedName ?? "?", "allowed": lastOtherApp.activate()])
}

func came(_ app: NSRunningApplication?) {
    guard let app, app != front else { return }
    say("app in front", ["app": app.localizedName ?? "?", "was": front?.localizedName ?? "none",
                          "browser": app.processIdentifier == browser || front?.processIdentifier == browser])
    front = app
    if app.processIdentifier != browser {
        lastOtherApp = app
    } else {
        userChoseBrowser = userIsActive()
        if givesBack { giveBack() }
    }
}

NSWorkspace.shared.notificationCenter.addObserver(forName: NSWorkspace.didActivateApplicationNotification, object: nil, queue: nil) { note in
    came(note.userInfo![NSWorkspace.applicationUserInfoKey] as? NSRunningApplication)
}

struct Window { let bounds: CGRect; let above: Set<Int> }
var ordinaryWindowsFrontToBack: [Int] = []

func look() -> [Int: Window] {
    let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as! [[String: Any]]
    var above = Set<Int>(), found: [Int: Window] = [:]
    ordinaryWindowsFrontToBack = []
    for window in list {
        let number = window[kCGWindowNumber as String] as! Int
        if window[kCGWindowOwnerPID as String] as! pid_t == browser {
            found[number] = Window(bounds: CGRect(dictionaryRepresentation: window[kCGWindowBounds as String] as! CFDictionary)!, above: above)
        }
        if window[kCGWindowLayer as String] as! Int == 0 {
            above.insert(number)
            ordinaryWindowsFrontToBack.append(number)
        }
    }
    return found
}

Thread.current.qualityOfService = .userInteractive
Thread {
    while readLine() == "back" { DispatchQueue.main.async { giveBack() } }
    ended = true
}.start()
var windows = look()
var looked = ProcessInfo.processInfo.systemUptime
say("ready", ["app": front?.localizedName ?? "none", "browser": front?.processIdentifier == browser])
while !ended {
    RunLoop.main.run(until: Date(timeIntervalSinceNow: 0.002))
    came(NSWorkspace.shared.frontmostApplication)
    let now = look()
    let time = ProcessInfo.processInfo.systemUptime
    longestGapMs = max(longestGapMs, (time - looked) * 1000)
    looked = time
    for (number, window) in now {
        let size = "\(Int(window.bounds.width))x\(Int(window.bounds.height))"
        guard let before = windows[number] else { say("window appeared", ["window": number, "size": size]); continue }
        if before.bounds != window.bounds { say("window moved", ["window": number, "size": size]) }
        if !before.above.intersection(ordinaryWindowsFrontToBack).isSubset(of: window.above) { say("window raised", ["window": number, "size": size]) }
    }
    for number in windows.keys where now[number] == nil { say("window left", ["window": number]) }
    windows = now
}
say("ended", ["longestGap": longestGapMs])
