# browser/records

## Module TL;DR

What browserd keeps: state.db (`state.State`), each session's log of JSON lines and the files saved for its agent
(`record.py`), and, in each action step's line, `page`: what the page did after the step, heard by the tab's
`recorder.Recorder`. `Recorder.settle` makes an action step wait until the page has settled from it (`settle.py`).
`../README.md`'s Gotchas bind this folder too.

## Directory Layout

    records/
      state.py      state.db: the profiles, the sessions, the tabs, their needs_input marks and call counts
      record.py     a session's log, JSON lines for each call and step, and the files it saves for its agent
      recorder.py   Recorder: one tab's thread on a connection of its own, filling each action step's Recording
      recording.py  Recording, and page, which builds the step line's page field from it; no I/O
      settle.py     Settling: the wait after an action step; no I/O
      world.js      the script the recorder runs in an isolated world in every frame: a ring of the page's changes

## Core Abstractions & Shared Pieces

- **A recording's life.** `Worker.ensure` (`../tabs/`) starts the tab's `Recorder`; `steps.run` (`../steps/`) calls
  `Recorder.open` as each step but those that only read the page (`steps.READS`) begins, which closes the recording
  before, and `Recorder.ended` as it ends; the thread closes a recording `recorder.AFTER` (10) seconds after its step
  ended unless the next action step began first. `record.Call.step` takes the `Recording` and holds the step's line,
  and the call's lines after it, until it closes, so a call's last lines can be written after its reply has gone.
  `Worker.stop` and `Worker.pause` stop the recorder, which closes its recordings with a note.
- **The log's lines.** A queue, queue_wait or queue_cancel call on a tab writes a line per event (`record.Call`):
  `loaded` holds the steps its file held, `ran` the whole report of a run that ended after its call had answered, and
  `files` on any of them the files saved since the call's line before. Every other call, or one refused before it has a
  tab, is one `call` line (`record.called`). A `tab_open` given steps logs those first, as a queue call on its new tab.
- **The wait.** `Recorder.settle`, called once an action step has acted, blocks until the thread's
  `settle.Settling` for the open recording gives a `settle.Settled`. The recorder's handlers feed the Settling the
  requests, main-frame navigations and downloads, dialogs and tabs it hears from the step's start, and each read its
  changes and animations; while a step waits, the thread reads every frame every `recorder.SETTLE_READ_EVERY` seconds
  and has the Settling judge after each read. The verdict also goes on the `Recording` (`settled`). A tab the page
  opens before the wait ends is followed as one more main frame (`Recorder._follow_tab`) until the wait ends.
- **Reads.** The recorder reads every frame's world (`world.js`'s `read`) every `recorder.READ_EVERY` seconds while a
  recording is open or unwritten (`SETTLE_READ_EVERY` while a step waits), as a document loads, and as each recording
  closes. Each read hands over the changes
  after the last read of the same document (by its token); `Recorder._read` joins them per document.
- **The page field.** Times are ms after the step began (below 0: before it). Lists of dicts, or of rows whose values
  `columns` names, a row ending at its last value that is not null:
  - `until`, when the recording closed, and `by`, what closed it: `step` (the next action step began), `time`
    (`AFTER`) or `end` (the recorder stopped). `window`: the window's state as the step began; `visible`: the main
    frame's `document.visibilityState` then.
  - `wait`: the wait after the step, unless the recorder stopped first: `acted` (when the action ended), `end` (when
    the rule ended it), `by` (`quiet`, `dialog`, `cap` or `cancel`), `saw` (`settle.Settling._report`'s words) and
    `framed` (the step was taken to act in a frame).
  - `navigations`: `frame`, `url`, `same` (the navigation type of a move within the document, which has `start`
    alone), `start`, `commit`, `dom`, `load`, `paint` (first contentful paint), `status`, `error`. A frame's first,
    empty document has no url.
  - `requests` (rows): `sent` below 0 for one in flight as the step began; `done` is when it finished or failed, or,
    with `error` `recorder.UNFOLLOWED`, when the recorder stopped following it (Gotchas); `messages` counts a
    websocket's or event stream's messages heard while the recording was open.
  - `changes`: per document, `frame`, `doc` (its token), `read` (when it was last read, only if before `until`: its
    later changes are missing), `per_50ms` (elements changed in each 50 ms), `kinds` (sets of kinds of change:
    `children`, `text` and attribute names) and `elements` (rows; an element's `kinds` is a place in `kinds`, `style`
    how many times its style attribute changed, `gaps` the shortest and median ms between its changes, `n` the elements
    inside it as it was added or removed, and `unshown` how many of its changes showed nothing on the page). An element
    added into one added in the same recording, and since then changed only by elements added into it, is folded into
    the outermost such element: its `n` counts them if they are more, and `built` is when the last was added.
  - `animations` (rows): CSS animations and transitions that started; `iterations` is `"Infinity"` for a loop.
  - `tabs` the page opened (`at`, `url`, `frame`), `dialogs` (`type`, `opened`, `closed`), `downloads` (`at`, `frame`,
    `url`).
  - `frames`: each frame named, by place (0 is the main frame): `url`, `parent`, `cross` (another site than the main
    frame's), `ad`, `gone` (removed, or inside a followed tab as the wait on it ended); a followed tab's main frame has
    no `parent`. `dropped` counts the entries `REQUESTS_MOST`, `NAVIGATIONS_MOST`, `ANIMATIONS_MOST` and `ELEMENTS_MOST`
    left out (`recording.py`), while `per_50ms` stops at `BUCKETS_MOST` uncounted; `notes` says what could not be heard
    or read, and why.

## Agent Gotchas & Invariants (⚠️)

- **Never send `Runtime.enable` to a page**: bot checks see it (`../tabs/README.md`, Gotchas). The recorder reads with
  `Runtime.evaluate` on the context id `Page.createIsolatedWorld` gives, never in the main world, and uses no
  `Runtime.addBinding`, whose events need it. `world.js` touches nothing of the page's own.
- **No page data.** A url is cut to host and path (`recording.cut`); no query, body, header, cookie, text or attribute
  value is kept, and `Network.enable` keeps no bodies. Of elements, only tags, attribute names and times.
- **A document cannot be read once its navigation has begun:** Chrome holds a command sent then until the next
  document commits, and sends it there (measured). So a replaced document's changes after its last read are lost (its
  group's `read` says from when), and one replaced before any read leaves no group. `Recorder._navigating` skips such
  frames so the thread does not wait on them.
- **Chrome does not say how a request ended once the tab's page that sent it is replaced** (measured; a same-site
  frame's it ends with `loadingFailed`), and never says on the tab that a web worker's own script was answered, at most
  that it failed. So `Recorder._over`, the one place a request ends, for the log and the wait both, ends a worker's
  script as it is sent, and a document's requests (`Request.document`, its loader id) as it is replaced, its frame
  removed or its session lost, with those of the frames inside it. Else they would stay in flight in every later step's
  line, and hold the wait to its cap.
- **Cross-site frames run before the recorder hears them** (`Target.setAutoAttach` without
  `waitForDebuggerOnStart`, which would make a frame wait on the recorder's thread): their first requests and changes
  can be missing. The recorder attaches to the tab, a tab it follows and their cross-site frames only, never to a
  worker.
- **Not recorded:** file choosers (`Page.setInterceptFileChooserDialog` would take the chooser from
  chrome-devtools-mcp's `upload_file`), closed shadow roots, and an open one attached after its element was added,
  until an attribute of that element changes, or it or an ancestor is added.
- **A dialog open in the tab's own frames holds their reads**: a recording closed meanwhile waits up to
  `recorder.DIALOG_HOLD` for it to close, then is written without the changes of the tab's own frames.
- **Times.** Requests and lifecycle times are Chrome's own; dialogs, tabs, downloads and moves within a document are
  from when the recorder heard them, later by however long it was busy.
- **The wait's rule.** The wait ends at the first moment, `settle.QUIET` (50 ms) or more after the action, whose last
  50 ms held no counted change and nothing it waits on. A dialog in the tab ends it at once; else it gives up
  `settle.CAP` ms after the action. Of what began since the step did, it waits on:
  - a navigation of the main frame (a move within the document too), from when the page asks for it or Chrome begins
    it until its document's DOMContentLoaded, or until it stops before a document commits;
  - a fetch, XHR, document, script or stylesheet request of the main frame, until its response or, with none, until it
    ends (`Recorder._over`); a url asked again since the step began (polling) holds nothing, unless it is a
    navigation's;
  - a CSS animation or transition in any frame, cross-site ones too, until its scheduled end, unless it runs more than
    `settle.LOOPS` times;
  - a tab the page opened before the wait ended, until its DOMContentLoaded, or until it closes or opens a dialog; its
    requests and changes count as the tab's own.

  A change counts if it shows on the page (`world.js` says which do), until it is churn: the same kinds of change to
  the same element `CHURN_COUNT` times, each under `CHURN_GAP` ms apart, with no counted request open. A batch of
  `BATCH_MOST` elements or more counts even so. When the step acted in a frame (`recorder.FRAMED`, read from the focus
  once it acted), the frames' requests and the cross-site frames' changes count too.
- **Where the wait is blunt.** It watches from the step's start, browserd's own work before the action included (a
  name's search, a fill's read). A pseudo-element's animation has no timing and a scroll-driven one no duration, so
  neither is waited for. Navigations are timed as the recorder hears them, so the wait's DOMContentLoaded can be later
  than the log's `dom`. The rule may end the wait only at a time every frame has been read past, so a step returns a
  read or two later, and a page too busy to answer reads waits to the cap.
- **Chrome holds a followed tab's setup until its first real document commits** (measured: `Page.enable` or
  `Page.setLifecycleEventsEnabled`), so the thread waits on it up to the wait's cap, and hears nothing else meanwhile;
  whether a tab had loaded before it was heard is read from its `document.readyState`.
- **The ring holds `RING` changes per document** (32768 in the main frame, 4096 in others) between reads; past it the
  oldest go and a note says from when changes are complete.
