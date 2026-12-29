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
      settle.py     Settling: the wait after an action step, ../../experiments/wait/rules/design1.ts live; no I/O
      world.js      the script the recorder runs in an isolated world in every frame: a ring of the page's changes

## Core Abstractions & Shared Pieces

- **A recording's life.** `Worker.ensure` (`../tabs/`) starts the tab's `Recorder`; `steps.run` (`../steps/`) calls
  `Recorder.open` as each step but those that only read the page (`steps.READS`) begins, which closes the recording
  before, and `Recorder.ended` as it ends; the thread closes a recording `recorder.AFTER` (10) seconds after its step
  ended unless the next action step began first. `record.Call.step` takes the `Recording` (`record.py`'s docstring
  says how its line waits for it), so a call's last lines can be written after its reply has gone.
  `Worker.stop` and `Worker.pause` stop the recorder, which closes its recordings with a note.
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
    `children`, `text` and attribute names) and `elements` (rows; an element's `kinds` is a place in `kinds`, its
    `unshown` how many of its changes showed nothing on the page, and elements added into an element added in the same
    recording are folded into it, `recording._changes` says how).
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
- **The wait is design1.ts's rule, its numbers as written, but for a tab the page opens, a request, which holds it until
  its response or, with none, until it ends (`Recorder._over`), and a navigation, which is not given up when its document
  request has no response (`settle._open_until` says why for both), a change, which counts only if it shows on the page
  (`world.js` says which do), an animation, which is not waited for if it runs more than `settle.LOOPS` times, and the
  cap (`settle.CAP` says why); only how it hears differs.**
  Elements are told apart by `world.js`'s id, not design1.ts's tag, id and class; a batch of changes is one document's
  changes in one ms, not one MutationObserver call; open shadow roots count. Whether the step acted in a frame is read
  from the focus once it acted (`recorder.FRAMED`). Watching starts as the step begins, browserd's own work before the
  action included (a name's search, a fill's read). Repeated urls are told apart by `hash()`, the url not kept.
  Navigations, dialogs, tabs and downloads are timed as the recorder hears them, and an animation from `animationstart`
  or `transitionrun` (`Settling.animated` says how its end is reckoned), not from CDP's `Animation` domain; a
  pseudo-element's animation has no timing, and a scroll-driven one no duration (design1.ts takes its percentage as ms),
  so neither is waited for. A tab the page opens before the wait ends holds it until its DOMContentLoaded, and its
  requests and changes count as the tab's, where design1.ts only reports it; one opened later is only reported. The rule
  may end the wait only at a time every frame has been read past, so a step returns a read or two after the rule's end,
  and a page too busy to answer reads waits to the cap.
- **Chrome holds a followed tab's setup until its first real document commits** (measured: `Page.enable` or
  `Page.setLifecycleEventsEnabled`), so the thread waits on it up to the wait's cap, and hears nothing else meanwhile;
  whether a tab had loaded before it was heard is read from its `document.readyState`.
- **The ring holds `RING` changes per document** (32768 in the main frame, 4096 in others) between reads; past it the
  oldest go and a note says from when changes are complete.
