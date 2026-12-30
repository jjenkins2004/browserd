# browser/steps

## Module TL;DR

What a `queue` call runs: its steps, on a thread of their own, and the report they make. A step is one of
chrome-devtools-mcp's tools, sent to the tab's process (`../tabs/`), or one of browserd's own: the checked steps
(`pick`, `expect`), the pointer steps (`click_at`, `move_at`), and a `take_screenshot` of the viewport.
`../README.md`'s Gotchas bind this folder too: read it first.

## Directory Layout

    steps/
      plan.py        what a queue may hold: load, describe and check its steps
      steps.py       run, which sends a queue's steps to the tab in turn, and the report they make
      view.py        a snapshot read into elements, and cut to what an agent reads
      names.py       which control a step's name means
      runs.py        Run, a queue's steps on a thread of their own, and Runs, by id, for queue_wait and queue_cancel
      checked.py     the checked steps; Fills, which judges a fill before it runs
      pointer.py     click_at, move_at: mouse input over browserd's own connection
      hit.py         what a press lands on, and whether it carries the words the step's on names; fit, which a step's
                     name is matched by too
      screenshot.py  a viewport take_screenshot in CSS pixels; keeps a queue's tab drawn
      dialogs.py     answers a dialog the moment it opens, for a handle_dialog step

## Core Abstractions & Shared Pieces

- **A queue** is `plan.load` (the steps, or a file of them) → `plan.check` (every step, before any runs) →
  `steps.run`, which hands each step to `_send` and passes its reply through `view.view` and `_capped`, one report
  section per step and one line of the session's log (`record.Call.step`); a step neither in `READS` nor named by
  `READ_PREFIXES` is an action: it opens a recording of what the page does after it, for its line, and once it has acted
  waits until the page has settled from it (`Recorder.settle`, `../records/README.md`); `_waited` gives the report's
  line for what that wait saw. Every file a step saves (a screenshot without a filePath, given one by
  `_placed`, a whole snapshot, a reply too long for the report) is a new file from `record.Call.save`, named by an
  id. A queue stops at the first failed step, or before a step once its run is cancelled; its report then names the
  steps not run and ends with where the page now is saved, unless queue_cancel stopped the step's
  chrome-devtools-mcp, and after a refused press a screenshot of the page (`_after_stop` says why). The report's
  first line then begins with `STOPPED`, so no agent takes a stopped queue for a finished one.
- **browserd's own steps.** `checked.py` and `pointer.py` each give `STEPS` (each step, with the arguments it takes;
  `check` refuses any other), `problem` (what else `check` refuses), `HELP` (their lines of the `steps` argument's
  description) and `run`; `check` and `_dispatch` look a step up in `STEPS`. A new step needs all four.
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
- **A viewport `take_screenshot` is browserd's own**, one image pixel per CSS pixel (fewer past `screenshot.LONGEST`
  or with `scale`), the coordinates the pointer steps take; chrome-devtools-mcp's is in device pixels, twice CSS pixels
  on a Retina Mac. Chrome does not draw a tab in a minimized window, nor reliably a background one, so `run` keeps its
  tab drawn while it runs (`screenshot.drawing`).
- **A `click_at` names what it presses, in `on`** (checked at the first press of a double or triple click). Just before
  the press goes out, `hit.read` reads what is at the point; a press there that does not carry those words
  (`hit.carries`), or that `hit.read` could not read, is not sent, and the queue stops. So a popup, a reload, or a layer
  the screenshot did not show (one at opacity 0) stops the press. `on: ""` presses what has no words, and checks
  nothing. Keys are never checked.
- **A step may give name instead of uid** when its chrome-devtools-mcp tool needs a uid (`click`, `fill`,
  `upload_file`): `names.named` finds the control in snapshots taken up to `NAME_WAIT`, preferring one inside a
  popup open over the page (`POPUPS`; `_with_popups` says which are open), and `_send` runs the step on its
  uid. The control whose name is those words fits best, then one whose name begins with them, then one that carries
  them further in (`hit.fit`); a text box's value counts only when no control's name fits. When several fit equally
  well the step fails, so it never acts on a guess.
- **Every snapshot a report holds is a view** (`view.view`), the lines that carry words and every control, each indented
  under the kept lines it sits under, or with `full: true` its lines as written; either is cut at `VIEW_MOST`. In a view
  a native select or a date or time input is one line unless `under` names it, a run of one-word texts always is, and a
  url over `URL_MOST`, but for the page's own, ends at its ? or #. The whole snapshot is saved in the session's outputs
  folder, and the header names the file.
- **A step that begins a download says where it went**, since chrome-devtools-mcp's reply never does (an agent told
  nothing failed WebGames' combination lock hunting for the file): `run` waits up to `DOWNLOAD_WAIT` after each step
  while a download the tab's `downloads.Watcher` heard is still in progress (`../chrome/`).
- **chrome-devtools-mcp's words are replaced where they mislead.** `run` gives `LOST_PAGE` for its "No page found",
  and adds why to a click or fill whose element "did not become interactive" (`_not_interactive`).
- **Text agents read repeats some of these numbers and lines.** `../queue_tools.py`'s `QUEUE_HELP` and `STEPS_HELP` say
  10,000 characters (`VIEW_MOST`), 300 characters (`URL_MOST`), 5s (`dialogs.LATE`, `NAME_WAIT`, `settle.CAP`), 1s
  (`NAME_STILL`) and 100 characters (where chrome-devtools-mcp's `fill` sets a value by script), name the steps that
  only read (`READS`), and describe the report's lines;
  `../../tests/checks/` matches those lines word for word, and `queue_tools._run_steps` acts on `LOST_PAGE`. Change them
  together.
