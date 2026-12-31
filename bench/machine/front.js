// Gives a Mac's front, and with it the keyboard, back to the app that had it when a batch's Chrome takes it. Given the
// batch's ledger, where each such Chrome's row begins chrome<TAB><pid>, and the pid of the process that started it,
// with which it ends.
ObjC.import('AppKit')
ObjC.bindFunction('getppid', ['int', []])

// Seconds within which a batch's new Chrome is in the ledger: more than browsers.opened waits for one to answer.
const LISTED = 30

// Whether the app in front, up for so many seconds, is the person's: undefined for a Chrome too new to tell.
function persons(name, pid, seconds, rows) {
  if (name !== 'com.google.Chrome') return true
  if (rows.split('\n').some(row => row.startsWith(`chrome\t${pid}\t`))) return false
  if (seconds > LISTED) return true
}

function run([ledger, parent]) {
  let before = null
  while ($.getppid() === +parent) {  // given, not asked for here: it may have ended before this began
    // Not told by a notification, which came 0.4 s late (measured).
    $.NSRunLoop.currentRunLoop.runUntilDate($.NSDate.dateWithTimeIntervalSinceNow(0.05))
    const app = $.NSWorkspace.sharedWorkspace.frontmostApplication
    if (app.isNil() || before && app.processIdentifier === before.processIdentifier) continue
    const rows = $.NSString.stringWithContentsOfFileEncodingError(ledger, $.NSUTF8StringEncoding, null)
    const theirs = persons(app.bundleIdentifier.js, app.processIdentifier,
                           app.launchDate.isNil() ? Infinity : -app.launchDate.timeIntervalSinceNow, rows.js || '')
    if (theirs) before = app
    else if (theirs === false && before) before.activateWithOptions(0)
  }
}
