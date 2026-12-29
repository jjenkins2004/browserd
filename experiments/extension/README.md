# extension

## Module TL;DR

Can browserd run as an extension in the browser the user already has, in place of a Chrome per profile? This folder
answers that by testing each unknown (`unknowns.md`) in the user's real Chrome profile. The extension, cut down from
Playwright's own (Apache 2.0), opens tabs in the background, attaches `chrome.debugger` to them, and passes their CDP to
the relay (`relay.ts`), a local process that Playwright connects to.

    npm install && node build.ts    builds dist/, the folder to load unpacked
    node relay.ts                   the relay; leave it running
    node run.ts kit0                whether the kit works in every connected browser; other rows by name (run.ts's head)
    node dev.ts 9401 node run.ts …  the same against a throwaway headless Chrome, for writing a test

macOS only. `dev.ts` uses Playwright's Chrome for Testing: `npx playwright-core install chromium`. Rows h2a
and h2b use `tests/h/wait/`'s server (`../wait/`'s on the `wait` branch): `npm install` there too. Group B builds `tests/b/front.swift` with Xcode's command
line tools.

## Directory Layout

    extension/
      unknowns.md     every risk and unknown, how each is tested, and its result
      steps.md        each step of today's queue, and the Playwright call that replaces it (row C11)
      extension/      the extension's source
        manifest.json   its key fixes the extension id, so the relay can tell it from any other
        src/background.ts   browserd's own: the control socket, and a session for each client the relay names
        src/probes-*.ts     what each group of tests asks of the extension beyond that
        src/config.d.ts     what build.ts writes into dist/config.js
        src/*.ts            the rest is Playwright's, at microsoft/playwright 3e38e4b
        LICENSE, NOTICE     Playwright's
      build.ts        strips the types into dist/, and writes dist/config.js (the address, and a token made once)
      relay.ts        the relay; its head lists its addresses
      config.ts       which build is in use, and its address and token
      kit.ts          Kit, what a test is given: sessions, tabs, a local site, the screen; PortKit, the same over a
                      debugging port; and the shape of a test
      run.ts          runs tests by row, as many rounds as asked, and writes their results outside the repo
      dev.ts          a throwaway Chrome, extension build and relay for one command, all gone when it ends
      tests/          kit.ts checks the kit itself (`kit0`); a group of unknowns.md gets a file, or several (`c4.ts`
                      has C4 to C8). Every one exports `tests`, keyed by row in lower case, with a letter for each
                      part (`c4a`)
        b/              the watch on what this Mac shows in front, a click whose new tab opens hidden, and a CDP
                        client with no emulation of its own
        h/              browserd's recorder in Node, sharing Playwright's connection; wait/ is the wait study's cases,
                        pages, server and scoring, copied from experiments/wait/ at fb7e328
      pages/          the pages and scripts the tests serve, a folder per group
        a/frame-extension/  not served: an extension that a3a to a3c need loaded too, as `dev.ts` does

## Core Abstractions & Shared Pieces

- **A browser** is one profile with the extension loaded, known by a random id it keeps in its storage. `GET /browsers`
  lists the ones connected.
- **A session** is one client: `connectOverCDP` on `/cdp/<browser>` makes the relay ask the extension for a second
  socket, and the two are piped together with nothing read or changed. To Playwright it is a browser that holds only
  that session's tabs. When the client leaves, its tabs close.
- **`/ask/<browser>`** sends the extension one request: `screen` (which window has the focus and which tab each shows,
  by id) or `reload` (load the extension again from `dist/`, so a change to it needs no click from the user). It also
  reaches a test group's probes (`probes-*.ts`), which have the whole `chrome.*` API, so each must keep to the test's
  own tabs itself.

## Agent Gotchas & Invariants (⚠️)

- **These are the user's real profiles.** A test touches only the tabs it opened and the tabs those opened;
  group B also puts the user's own tab or window back in front after a test page takes its place.
  `ClientSession` keeps a session to them, and `cdpPolicy.ts` lists the only commands and addresses it may use; run the
  `f2` rows after any change to either (`f2g` needs a person). The extension looks at the user's tabs only for their ids
  and, in A1, the size of each shown page; nothing reads their pages, history or cookies, and nothing on a signed-in
  site is sent, bought, changed or deleted. A bot check that appears is written down, never solved.
- **Run rows `h2a`, `h2b`, `h2d` and `h3b` from the `wait` branch.** `tests/h/recorder.ts` copies the wait in that
  branch's `browser/records/settle.py` and needs its `world.js`. On this branch they still run, but count
  changes that show nothing on the page, so their results are wrong.
- **A file taken from Playwright keeps its header**, and one that is changed says so in a line under it, as its license
  asks.
- **`dist/` holds the token and is not committed.** The browser runs the extension from it, so deleting it breaks every
  profile that loaded it.
- **A throwaway Chrome only shows that the kit runs.** It has none of the user's extensions, logins, settings or windows,
  which are most of what `unknowns.md` asks about, so no row is answered from one; `--compare`'s (`PortKit`) is only a
  baseline.
