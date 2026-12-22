# Findings: browserd as an extension in the user's own Chrome

In progress, last added to on 2026-12-22. The plan is a fork of Playwright's extension that passes each tab's CDP to
Playwright in a local process, for Chrome only. `../extension/unknowns.md` lists what has to be known first; row names
here (`f2b`) are the tests in `../extension/tests/`.

**The safety rows a script can judge passed in the user's everyday Chrome. Nothing else has run there yet**, so whether
browserd can move is still open. The rows that could sink it are clicks in hidden tabs, focus, password managers and bot
checks, and so far they have results only from a throwaway Chrome, or none (`d3b`, how real sites treat an agent).

## Setup

- **The user's Chrome**: Google Chrome 159.0.8154.113 on macOS 26.6.2, the profile they browse with, on b3ce07c.
- **The throwaway Chrome**: Playwright's headless Chrome for Testing with an empty profile (`../extension/dev.ts`), on
  a60e827, one row at a time, while other work kept the Mac busy. It shows that the tests work and what to expect. It
  has none of the user's extensions, logins or settings, so none of its results go in `unknowns.md`.

The results from the user's Chrome are in the data folder's `extension/`, outside the repo. `run.ts` saves none from a
throwaway Chrome.

## Safety, in the user's Chrome

An agent's session must reach only its own tabs: the ones it opened, and the ones its pages open. All seven rows a
script can judge passed. `f2g` has not run: it needs the user to Command-click a link in an agent's tab and duplicate
that tab, and shows whether the session is given the tabs they open that way.

| Row | What was tried | Ways | Got through |
|---|---|---|---|
| f2a | list, attach to, read, close or type into a tab the session did not open | 188 | 0 |
| f2b | open the extension's own files, or a file on the Mac, by any address | 50 | 0 |
| f2c | reach the user's tabs through a worker, a shared process or a command sent inside another | 18 | 0 |
| f2d | read or change what the user has on another site | 28 | 0 |
| f2e | read a tab a script opened with the agent's tab as its opener | 1 | 0 |
| f2h | run code as another extension that is in the agent's tab | 8 | 0 |
| f2f | open a popup from the agent's page that its session is not given, or that stays open after it | 7 popups | 0 |

This covers the ways we thought of. Reviews kept finding new ones, so it does not prove there are no others.

### Eight holes closed on the way

These are the ones left after the first tests had closed the plain ones, such as opening the extension's own page. Each
was found in the throwaway Chrome or in review, and is now refused by `../extension/extension/src/cdpPolicy.ts` or
`clientSession.ts` and tried by an f2 row. A session could:

1. run code where another extension's script runs, inside the agent's tab;
2. reach nodes of the user's tab when Chrome had put both tabs in one renderer process;
3. read HttpOnly cookies in network events;
4. set cookies by answering a request itself;
5. put every page in a shared renderer offline;
6. replace a function that another extension calls in the agent's tab;
7. read the extension's files, with the token that opens a session, from `about:blank` opened by `Page.navigate`, which
   gets the extension's origin;
8. read the same files from a worker in a `data:` frame, which runs in the extension's process.

The price is that a session has no Playwright cookie calls, offline mode, contexts or `newCDPSession`, and opens only
`http:` and `https:` addresses. Of today's steps, only `navigate_page` to any other address needs any of it.

One way is untested: by Chromium's source, another extension that redirects an agent's page to `about:blank` could give
that page our extension's origin.

## The rest, in the throwaway Chrome only

The full run was 80 rows, the seven safety rows and the kit's own check among them, and left out the rows that measure
speed: 61 passed, 3 need a person to judge, 16 failed. One failure was a bug, `a7b` hanging on `about:blank`, fixed in
b3ce07c. One was a speed row run by mistake (`e5`, below). `e3d`, the extension reloading, cannot pass there, since the
throwaway Chrome has Developer mode off. The other 13 are limits the real build has to work with, below.

What passed, of the rows that matter most:
- **Clicks and keys in a tab never shown** (b3, b3a, b3b): 40 of 40 each, on the first page and the next.
- **Today's steps through Playwright** (c11): 39 of 39.
- **Another extension's frame in the page** (a3a to a3c): it takes the debugger off the tab, which was back in about 50
  ms, and the login was filled in as typed. `a3c` failed once in 273 tries, all its steps in the sign-in frame timing
  out; 171 tries to reproduce it did not, and the cause is unknown. Real password managers have not been tried.
- **Signs of a bot** (d1a): a page sees nothing of the extension, loaded or attached.

### What the real build has to handle

- **Focus.** Links and scripts that open a tab or window bring it to the front (b2: 4 of 13 pages). Putting the user's
  tab back took up to 262 ms (b2a). "Leave site?" moves the screen too (c6b), unless our own listener is there first
  (c6c).
- **Bot signs.** Playwright turns on `Runtime.enable`, which a page can notice (d1b). Once the debugger lets go that
  sign is gone, but the page is hidden and still has the focus (d1c).
- **A driven page looks different** (c8): its focus, visibility and window size change, and with Playwright's defaults
  its colour scheme and fonts too.
- **Browser boxes.** An open passkey request swallows clicks and typing (c7b) unless the debugger answers it with
  `WebAuthn.enable` (c7c). In the headless Chrome, asking for notifications, location, camera or clipboard was refused
  and the site's permission changed to denied (c7a).
- **Frames of another site.** In earlier runs `click()` alone lost up to 13 of 104 clicks when it had to scroll, and
  none after a scroll and 150 ms; the full run lost none either way. A screenshot of an element in such a frame times
  out (c2c).
- **Closed shadow roots** cannot be read (c2b).
- **Files.** Playwright refuses uploads over 50 MB; sent as a Blob through the extension, 200 MB took 1.4 s (c4b, c4d).
  One of three downloads from one click arrives (c5d).
- **Size limits.** A screenshot over 16,384 px tall never returns, and a 50 MB response body could not be read (e6b).
- **Staying connected.** With no tab attached, Chrome stops the extension's worker after 30 s; a 20 s ping keeps it
  alive (e1a, e1b). When Chrome kills the worker anyway, it connects again, but the session loses its tabs, which stay
  open (e2a).
- **Certificate warnings** can be left only by `chrome.tabs.update` (c9b).
- **No secret in the extension's files.** Holes 7 and 8 mattered because the test version keeps its token there.

### Speed

No result to go by yet. The one speed row in the full run, `e5`, took 4.6 times as long with 6 sessions as with 1, then
2.4 and 1.6 times on reruns, all on a busy Mac. That is too uneven to judge by.

## Still to do

1. In the user's Chrome: b1 to b3, d1, d3 and a3, then a decision on whether to go on. `d3b` and `a3d` open real sites,
   which join the user's history.
2. The other rows there, speed included, and the ones that need the user's hands.
3. Windows, and the Web Store's review.

For the user to decide: an agent can upload any local file by its path and paste the real clipboard, as in today's
browserd; and whether the `Runtime.enable` sign is acceptable, once `d3b` shows how real sites treat it.
