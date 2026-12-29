# browser/steps

## Module TL;DR

What a `queue` call runs: its steps, on a thread of their own, and the report they make. A step is one of
chrome-devtools-mcp's tools, sent to the tab's process (`../tabs/`), or one of browserd's own: the checked steps
(`pick`, `expect`), the pointer steps (`click_at`, `move_at`), and a `take_screenshot` of the viewport.
`../README.md`'s Gotchas bind this folder too: read it first.

## Directory Layout

    steps/
      steps.py       a queue: load, check, run; view, a snapshot cut to what an agent reads
      short.py       how a view's lines are printed: in a short form, and none that repeats a line above it
      runs.py        Run, a queue's steps on a thread of their own, and Runs, by id, for queue_wait and queue_cancel
      checked.py     the checked steps; fill_refused and read_fills, which judge a fill before it runs
      pointer.py     click_at, move_at: mouse input over browserd's own connection
      hit.py         what a press lands on, and whether it carries the words the step's on names; fit, which a step's
                     name is matched by too
      screenshot.py  a viewport take_screenshot; keeps a queue's tab drawn
      dialogs.py     answers a dialog the moment it opens, for a handle_dialog step

## Core Abstractions & Shared Pieces

- **A queue** is `load` (the steps, or a file of them) → `check` (every step, before any runs) → `run`, which hands
  each step to `_step` and passes its reply through `view` and `_capped`, one report section per step and one line of
  the session's log (`record.Call.step`); a step neither in `READS` nor named by `READ_PREFIXES` is an action: it opens
  a recording of what the page does after it, for its line, and once it has acted waits until the page has settled
  from it (`Recorder.settle`, `../records/README.md`); `_waited` gives the report's line for what that wait saw.
  Every file a step saves (a screenshot without a filePath, given one by
  `_placed`, a whole snapshot, a reply too long for the report) is a new file from `record.Call.save`, named by an
  id. A queue stops at the first failed step, or before a step once its run is cancelled; its report then names the
  steps not run and ends with where the page now is saved, unless queue_cancel stopped the step's
  chrome-devtools-mcp, and after a refused press a screenshot of the page (`_after_stop` says why). `run`'s docstring
  says how a stopped queue is marked.
- **browserd's own steps.** `checked.py` and `pointer.py` each give `STEPS`, `KEYS` (the arguments each step takes),
  `problem` (what `check` refuses), `describe` (their lines of the `steps` argument's description) and `run`; `check`
  and `_step` look a step up in `STEPS`. A new step needs all five.
- **Two ways to the tab.** A chrome-devtools-mcp step goes through `devtools` with the tab's `page_id`. The dialog
  answerer, each pointer step (and `hit.read` on a press's connection), a viewport screenshot and
  `screenshot.drawing` each open a connection of their own to the tab's `target` with `connect`; both come from the
  tab's `Worker`.

## Agent Gotchas & Invariants (⚠️)

- **A step is `{"tool": name, ...arguments}`, never with `pageId`**: the tab argument chooses the page. `check` refuses
  the whole queue for any step that could only fail, so a typo at step 40 does not run steps 1 to 39 first.
- **Claude Code drops a tool's reply after about 60s** (measured: a 55s queue came back, a 65s one did not, though the
  server ran it to the end). So a queue's steps run as a `runs.Run`, and a call answers within `runs.ANSWER_WAIT`
  (50s): with the whole report if the run ended, else with its id and its report so far, which `queue_wait` and
  `queue_cancel` carry on from. A timeout over `checked.WAIT_MOST` is refused, and a chrome-devtools-mcp step still
  unanswered after `STEP_MOST` has its process stopped.
- **Claude Code drops an error result's images, and cuts one over about 10,000 characters out of its middle** (seen in
  a trace; a success of 17,593 came whole). So a stopped queue is not an error result; only a call refused before its
  steps run is one.
- **A dialog blocks the page.** A `handle_dialog` step right after the step that opens one answers it as it opens
  (`dialogs.Answerer`), or up to `dialogs.LATE` after, unless that step is in `OWN_DIALOGS` and answers its own;
  puppeteer marks a dialog closed by another connection handled, so chrome-devtools-mcp goes on. A chrome-devtools-mcp
  step that opens one with nothing to answer it counts as done once chrome-devtools-mcp's 5s wait on it runs out, and a
  pointer step after `pointer.DIALOG_WAIT`. A pointer step or viewport screenshot with a dialog open already fails after
  5s, saying to answer it first.
- **A viewport `take_screenshot` is browserd's own**, `screenshot.SCALE` image pixels per CSS pixel unless `scale`
  says otherwise (fewer past `screenshot.LONGEST`), its line giving the factor to the CSS pixels the pointer steps take;
  chrome-devtools-mcp's is in device pixels, twice CSS pixels on a Retina Mac. Chrome does not draw a tab in a
  minimized window, nor reliably a background one, so `run` keeps its tab drawn while it runs (`screenshot.drawing`).
- **A `click_at` names what it presses, in `on`** (checked at the first press of a double or triple click). Just before
  the press goes out, `hit.read` reads what is at the point; a press there that does not carry those words
  (`hit.carries`), or that `hit.read` could not read, is not sent, and the queue stops. So a popup, a reload, or a layer
  the screenshot did not show (one at opacity 0) stops the press. `on: ""` presses what has no words, and checks
  nothing. Keys are never checked.
- **A step may give name instead of uid** when its chrome-devtools-mcp tool needs a uid (`click`, `fill`,
  `upload_file`; `_named_tool`): `_step` finds the control in snapshots taken up to `NAME_WAIT`, preferring one inside
  a popup open over the page (`POPUPS`; `_names` says which are open), and runs the step on its uid (`_named` says which
  control fits and when the snapshots stop).
- **Every snapshot a report holds is a view** (`_view`'s docstring), printed in `short.py`'s form, or with
  `full: true` its lines as written; either is cut at `VIEW_MOST`. The whole snapshot is saved in the session's
  outputs folder, and the header names the file. `find` and the cut go by a view's longer lines, before `short.py`:
  agents search for roles and `uid=`, and a cut counted on the short form would let more of a long page in.
- **A step that begins a download says where it went**, since chrome-devtools-mcp's reply never does (an agent told
  nothing failed WebGames' combination lock hunting for the file): `run` waits up to `DOWNLOAD_WAIT` after each step
  while a download the tab's `downloads.Watcher` heard is still in progress (`../chrome/`).
- **chrome-devtools-mcp's words are replaced where they mislead.** `run` gives `LOST_PAGE` for its "No page found",
  and adds why to a click or fill whose element "did not become interactive" (`_not_interactive`).
- **Text agents read repeats some of these numbers and lines.** `../tools.py`'s `QUEUE_HELP` and `STEPS_HELP` say
  300 characters (`short.URL_MOST`), half size (`screenshot.SCALE`), 5s (`dialogs.LATE`, `NAME_WAIT`, `settle.CAP`), 1s
  (`NAME_STILL`) and 100 characters (where chrome-devtools-mcp's `fill` sets a value by script), name the steps that
  only read (`READS`), and describe the report's lines and a view's marks;
  `../../tests/checks/steps.py` matches those lines word for word, and `queue_steps` acts on `LOST_PAGE`. Change them
  together.
