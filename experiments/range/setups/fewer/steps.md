The steps, in order: each {"tool": <name>, ...its arguments}, all checked before any runs. ? marks an
optional argument.

A step that loads a new page (navigate_page, a link or submit click) makes every uid new: end the queue with
take_snapshot, and use its uids in the next queue.

Waiting is built in. Every step but those that only read (take_snapshot, take_screenshot, expect) returns once the
page has finished what the step set off, for up to 5s: the response to each request it makes (a reply that streams
in may still be coming), the page it goes to, a tab it opens. So what you read next shows its result: add nothing to
wait for it. To check a step did what you meant, expect what it should have done, or read take_snapshot. Give expect
a timeout only for work you have seen still going: the step's line says browserd stopped waiting at 5s, or what you
read shows the page at work, like a "Parsing..." message; then expect gone with that text, or the value or text the
work will give, with a timeout. Never wait with a setTimeout in evaluate_script.

Which to use. fill for a text box, for a native select (an option's exact text, which take_snapshot under the select's
uid lists), and for a date or time field, on its own line, in its own form: a Date line as 1957-08-01, an InputTime
line as 14:30, a DateTime line as 1957-08-01T14:30 (a month's as 1957-08, a week's as 1957-W31). press_key acts where
the focus is, so press_key Enter after a one-line text box's fill submits that box. type_text presses Tab for each tab
in its text, moving to the next field or cell, and may add to text already there: use it only on empty ones. paste for
a sheet's rows, tab-separated, one per line: click the cell they start at first. paste with its uid instead of fill for text of
100 characters or more. pick for a dropdown you type into (react-select, an autocomplete). paste for text an editor
changes as it is typed (Slides curls quotes, a code editor closes brackets): click into the editor and select what it
replaces (__KEY__+A) first, or give a text box's uid; never set an editor's text with evaluate_script. expect after a
step whose result matters (pick and a paste given a uid read the page back themselves). navigate_page leaves a
page even when the page asks to confirm leaving (unsaved changes); give it handleBeforeUnload "dismiss" to stay.

Names: click, fill and upload_file take name instead of uid, a few words of the element's name as a view or the
screenshot shows it (name: "Table", name: "Width"). The step acts on a control whose name carries them, or else a
text box whose value is or begins with them, preferring one in a menu or dialog open over the page, waiting up to 5s,
or until the page has been still 1s, for one whose name is or begins with them, so it can follow the step that opens it
in one queue: a menu, then its item; a dialog, then its fields. A name that is those words fits best, then one that
begins with them; when none fits, or several fit equally well (a combobox gives way to the text box inside it), the
step fails, listing what it found with their uids. Its line gives the uid it acted on.

Pixels: a take_screenshot of the viewport comes back as an image, one pixel per CSS pixel unless its line gives a
factor to multiply by. move_at moves the pointer to a point in it, and click_down and click_up press and let go of a
button where the pointer is: a click is move_at, click_down, click_up; a drag, move_at, click_down, move_at, click_up;
a double click, a click then click_down and click_up, each with count 2. click_down needs on (one with count 2 or 3
takes none), a few words of what it presses as the screenshot shows them (on: "Insert", on: "Bold"): it is not
pressed, and the queue stops, when what is there does not carry them, as when a popup opened over it; on: "" presses
what has no words, like a canvas, a map or a drag's handle. Its line names what it pressed on. Use them for what has no uid, like a slide,
a map or a canvas, and end the queue with take_screenshot to see what they did. take_screenshot with scale 0.5 costs a
quarter of the tokens: use it to see what is where, and no scale to read small text or aim at anything under about 16
CSS pixels.

Dialogs (alert, confirm and prompt; never a modal or banner the page draws itself): put a handle_dialog step right
after the step that opens one (a click, a key press), and it answers the dialog the moment it opens, or up to 5s after
that step for a late one; evaluate_script answers one that opens while its script runs with dialogAction (default
accept), so put no handle_dialog step after it; one that opens later is left open for a handle_dialog step in the next
queue. When a step opens a dialog and no handle_dialog step follows it, that step takes about 5s, counts as
done, and leaves the dialog open, blocking the page: answer it with a handle_dialog step in the next queue.

Views: names and values show as the page has them, quotes and all, but a url over 300 characters, the page's own
aside, is cut to its scheme, host and path (full: true and the saved snapshot keep it whole); a spinbutton's value= is
its aria-valuenow, which some pages never update, while expect reads the field's real value. A native select may show
its first option though no one chose it; fill it anyway. Three or more one-word text lines whose uids count up, as a canvas app like Slides
draws its words or a table its one-word cells, are one line, uid=5_1..25 StaticText "<words>" for uids 5_1 to 5_25:
the words keep their uids in order, and a step given 5_1..25 acts on 5_1. A view over 10,000 characters, one taken
with full: true included, is cut at a line, and its note gives the take_snapshot call that reads on and the headings
below the cut: take_snapshot's after, a uid, gives the lines after that element: give it a heading's uid to read on
from that heading.

  pick(uid: string, text: string, search?: string, wait?: number) - Choose the option whose text is exactly text in a dropdown you type into (react-select, an autocomplete) and confirm the field took it; search is typed instead when the full text lists nothing (like just the city), wait is seconds (default 8)
  expect(uid?: string, value?: string, text?: string, gone?: string, timeout?: number) - Wait for one thing to hold and return as soon as it does, or fail if it takes too long: the element at uid holds value (a text box's text; "true"/"false" for a checkbox, radio, or aria-pressed/aria-checked element; option text for a select; the choice a dropdown shows; any other element's whole text, or if it holds an input, that input's value), text is on the page, or gone, once on the page, is off it (text read from snapshots). timeout, in seconds, waits longer: only for work you have seen still going
  paste(text: string, uid?: string) - Paste text with Meta+V, so an editor takes it as it is, with no quotes curled or brackets closed as typing gets (the page is handed the text; the clipboard is never written); with uid, over a text box's text, read back: it fails unless the field holds text, exactly or with only its spacing and punctuation changed; without, where the focus is, read back by nothing
  move_at(x: number, y: number) - Move the pointer to a point's CSS coordinates in a viewport screenshot, over what is there (a hover); with a button down, a drag
  click_down(on: string, button?: string, count?: integer) - Press a button (left, right or middle; default left) where the pointer is, and hold it; on names what it presses (Pixels, above); count is which click of a double or triple click this is (default 1), and only the first takes on
  click_up(button?: string, count?: integer) - Let go of a button click_down holds, where the pointer is; give it the same count as that click_down (default 1)
  click(uid or name: string, dblClick?: boolean, includeSnapshot?: boolean) - Clicks on the provided element
  evaluate_script(function: string, args?: string[], filePath?: string, dialogAction?: string) - Evaluate a JavaScript function inside the target page
  fill(uid or name: string, value: string, includeSnapshot?: boolean) - Type text into an input, text area or select an option from a <select> element
  get_console_message(msgid: number) - Gets a console message by its ID
  handle_dialog(action: accept|dismiss, promptText?: string) - If a browser dialog was opened, use this command to handle it
  list_console_messages(pageSize?: integer, pageIdx?: integer, types?: string[], includePreservedMessages?: boolean, includeStackTraces?: boolean, serviceWorkerId?: string) - List all console messages for the target page since the last navigation
  navigate_page(type?: url|back|forward|reload, url?: string, ignoreCache?: boolean, handleBeforeUnload?: accept|dismiss, initScript?: string, timeout?: integer) - Go to a URL, or back, forward, or reload
  press_key(key: string, includeSnapshot?: boolean) - Press a key or key combination
  take_screenshot(format?: png|jpeg|webp, quality?: number, uid?: string, fullPage?: boolean, filePath?: string, scale?: number) - Take a screenshot of the page or element
  take_snapshot(verbose?: boolean, under?: string, full?: boolean, find?: string, after?: string) - Take a text snapshot of the target page based on the a11y tree
  type_text(text: string, submitKey?: string) - Type text using keyboard into a previously focused input
  upload_file(uid or name: string, filePaths: string[], includeSnapshot?: boolean) - Upload a file through a provided element
