# browser/tabs

## Module TL;DR

A session's tabs, and the chrome-devtools-mcp process that drives each one. `sessions.py` says what a session id and
label may be and when a session counts as paused; `tabs.Tabs` gives each page of a profile's Chrome a short tab id (but
the placeholder, and pages of another browser context) and says which session owns it; `worker.Worker` pairs one tab
with a chrome-devtools-mcp of its own (`devtools.Devtools`), and `Worker.lock` makes that tab's queues run one at a
time. `../README.md`'s Gotchas bind this folder too: read it first.

## Directory Layout

    tabs/
      sessions.py  session ids, labels, when a session is paused
      tabs.py      Tabs: tab ids in state.db; open, list, show, close, hand over
      worker.py    Worker: one tab's process, paired with its page; Workers, one per tab id
      devtools.py  Devtools: an MCP client for one chrome-devtools-mcp over stdio; FILE_ROOTS
      patch_devtools.mjs  npm ci's postinstall: chrome-devtools-mcp, patched to send pages no Runtime.enable, and to
                          wait for nothing after a step, when asked

## Core Abstractions & Shared Pieces

- **From a tab to its process.** `Tabs` writes each tab as a `state.Tab` row. A queue (`../tools.py`, `_worker`) takes
  the tab's `Worker` from `Workers.get`, and its run (`../steps/runs.py`) holds `Worker.lock` while `ensure()` gives it
  a running, paired `Devtools`. `ensure()` also starts the tab's `Recorder`, which stops with the process
  (`../records/README.md`).
- **When a tab's process stops.** Every path that closes a tab or quits its Chrome, and `tab_list` or a queue that
  finds the tab closed, calls `Workers.drop`, which stops the process for good; `Workers.stop_all` stops every one as
  the server stops. A tab that a listing for the browserd page, `/show`, `/close-tab` or `tab_needs_input` finds closed
  keeps its process until one of those. `Workers.pause` stops a paused session's processes but keeps each `Worker`, so
  the next queue's `ensure` starts a new one and reports the uids gone; `queue_cancel` stops its run's process the same
  way, with `Worker.pause`, when the step running outlasts `runs.STOP_WAIT`.

## Agent Gotchas & Invariants (⚠️)

- **One chrome-devtools-mcp per tab.** It runs one tool call at a time (one `Mutex` in its `McpServer`, taken by every
  `ToolHandler.handle`), so one shared process would put every tab's queue in one line. Each costs about 180MB.
- **Element uids live in the tab's process.** They stay valid across queues until the page navigates or the element
  goes. When the process died, was paused, or belonged to an earlier server, they are gone, and the next report opens
  saying so (`steps.RESTARTED`).
- **A tab opened by hand belongs to no session** until `Tabs.hand_over` gives it to one; no tool does. A tab closed
  outside browserd is marked closed at the next listing or use.
- **A page sees that a chrome-devtools-mcp has sent Runtime.enable**: Chrome then serializes every console call's
  arguments, and bot checks log an Error to see it. `Devtools(..., no_runtime_enable=True)` starts one that never
  sends it to a page or its workers (an extension's service worker, which no page sees, still gets it), through
  `patch_devtools.mjs`, and so hears no console messages or uncaught errors and evaluates nothing in a worker; the
  patch is exact text for the pinned chrome-devtools-mcp, and `npm ci` fails when a new pin breaks it.
  `Worker.ensure` passes `no_runtime_enable=True` for every tab of every profile, since each process attaches to every
  page of its Chrome, the user's own tabs too. So a queue's `list_console_messages` and `get_console_message` steps
  find only Chrome's own messages, like a failed resource load or a DevTools issue, never the page's console calls or
  uncaught errors.
- **browserd's recorder is the wait after an action step** (`../records/README.md`). `Devtools(..., no_wait=True)`,
  which `Worker.ensure` passes, starts a chrome-devtools-mcp whose steps return once they act (`patch_devtools.mjs`):
  no wait for a navigation the step began or for the DOM to settle, and `navigate_page` returns at DOMContentLoaded,
  not load. `fill_form` still waits between its fields, not after the last. A dialog that opens while the action runs
  is still answered as the step asks; one that opens after is left open, for the recorder's wait to see.
- **chrome-devtools-mcp's file tools may touch only `devtools.FILE_ROOTS`** (each passed as `--workspace`) **and the
  temporary folder.** `steps.check` refuses a `filePath` or `filePaths` anywhere else, or relative, before any step runs
  (`devtools.may_touch`).
