# request-ends

## Module TL;DR

Shows, on local pages in a headless throwaway Chrome, which requests Chrome never tells a tab the end of, and for a
replaced page's what browserd makes of them. Such a request would hold browserd's wait after an action to its 5 s limit.
`pages.py` takes the requests a page leaves behind when it is replaced, `workers.py` web workers' own scripts. What came
out is in `../findings/replaced-pages.md` and `../findings/web-workers.md`.

## Directory Layout

    request-ends/
      pages.py    ways a page, frame or tab can go with a request open, and a few where the page stays: how long
                  browserd's wait took and what its recorder still follows
      workers.py  scripts started as a page's own, a worker's or a worklet's: what the tab hears of each request, and
                  whose id it has

## Core Abstractions & Shared Pieces

- **Both** serve their own pages and borrow `chrome` (a headless Chrome on a throwaway folder) and `Tab` from
  `../adaptive-wait/live/record.py`. Neither takes arguments; each prints one table.
- **`pages.CASES`** has a row per case: the pages to open, the script that sends the requests (`ask`), how many must
  then be open, and the script that makes the page go (`act`). A frame's page sends its own, so its `ask` is empty.
  browserd's `Recorder` runs on the tab, and its wait starts after `act`.
- **`workers.SETUPS`** has the code that starts each kind of script. No recorder runs: the table is what Chrome says on
  the tab.

## Agent Gotchas & Invariants (⚠️)

- `pages.py` reads the recorder's private `_attached`, `_requests` and `_latest`; renaming one there breaks it here.
- To see the fault, copy `pages.py` to the same place in a checkout of `fd03a55`, the commit before the fix.
- `pages.py` times its waits, so run it on an idle machine.
- pyright cannot resolve `import record`, which is found by path as the script starts.
