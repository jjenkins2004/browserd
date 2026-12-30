// Gives a Mac's front, and with it the keyboard, back to the app that had it when a batch's Chrome takes it. Given
// abort.py's ledger, which names those Chromes; ends with the process that started it.
ObjC.import('AppKit')
ObjC.bindFunction('getppid', ['int', []])

const LISTED = 30  // seconds within which a batch's new Chrome is in the ledger

function run([ledger]) {
  const parent = $.getppid()
  let before = null

  function ours(pid) {
    const rows = ObjC.unwrap($.NSString.stringWithContentsOfFileEncodingError(ledger, $.NSUTF8StringEncoding, null))
    return (rows || '').split('\n').map(row => row.split('\t')).some(row => /chrome/.test(row[0]) && +row[1] === pid)
  }

  while ($.getppid() === parent) {
    // Not told by a notification, which came 0.4 s late (measured).
    $.NSRunLoop.currentRunLoop.runUntilDate($.NSDate.dateWithTimeIntervalSinceNow(0.05))
    const app = $.NSWorkspace.sharedWorkspace.frontmostApplication
    if (app.isNil() || before && app.processIdentifier === before.processIdentifier) continue
    if (app.bundleIdentifier.js !== 'com.google.Chrome') before = app
    else if (ours(app.processIdentifier)) before && before.activateWithOptions(0)
    else if (app.launchDate.isNil() || -app.launchDate.timeIntervalSinceNow > LISTED) before = app
  }
}
