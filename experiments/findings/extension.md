# Findings: browserd as an extension in the user's own Chrome

In progress, last added to on 2026-12-23. The plan is a fork of Playwright's extension that passes each tab's CDP to
Playwright in a local process, for Chrome only. `../extension/unknowns.md` lists what has to be known first; row names
here (`f2b`) are the tests in `../extension/tests/`.

**Nothing found so far rules the move out.** In the user's everyday Chrome a session reached nothing it should not, no
site was shown to be stricter with an agent, opening pages or clicking, and the two things that broke have fixes that
worked there: early input, and tabs jumping in front, except some `window.open` calls. No ordinary step brought Chrome,
a window or a tab to the front. The extension stayed connected for 2 hours and adds 0.1 ms to a small command, but with
six sessions at once each took 2.7 or 2.8 times as long as one alone. Still open: why they do, the debugging bar, clicks
on Best Buy, Target, Walmart and Amazon, real password managers, and the rest of the list.

## Setup

- **The user's Chrome**: Google Chrome 159.0.8154.113 on macOS 26.6.2, the profile they browse with. The safety rows ran
  on b3ce07c on 2026-12-22, the deciding rows on 62552e2 a day later, b3f and b1 to b1c on 05b3534, and b2f, d3d, the
  2 hours connected and the speed rows on bd291b1. On that commit b2f ran with the screen locked; its run with another
  app in front was one line of the fix earlier.
- **The throwaway Chrome**: Playwright's headless Chrome for Testing with an empty profile (`../extension/dev.ts`), on
  a60e827, one row at a time, while other work kept the Mac busy; its speed numbers are from 2026-12-23, on bd291b1,
  with nothing else running but the 2 hours connected. It shows that the tests work and what to expect. It has none of
  the user's extensions, logins or settings, so none of its results go in `unknowns.md`.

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

## The deciding rows, in the user's Chrome

### Clicks and keys in a tab never shown

Today's browserd starts Chrome with `--allow-pre-commit-input`, without which early input is lost. An extension runs in
a Chrome already started, so it needs another way.

- By Playwright's click or press on an element, which waits for the element first, all 480 arrived (b3a, six runs).
- Sent at once to a point or to whatever has the focus, 33 of 240 were lost, all on a fresh tab's first page (b3, three
  runs). The throwaway Chrome lost none.
- **The fix is to wait until the page has drawn a frame**, about 31 ms in a one-off script: 80 of 80 arrived (b3f). It
  needs the focus emulation Playwright turns on before the page loads: with that alone or the wait alone some or all are
  lost (b3c, b3d), and with neither none arrive (b3b).

### Tabs that come in front

**No ordinary step brings Chrome, a window or a tab to the front.** 37 kinds of step on a plain test page, among them
clicks, typing, scrolling and drags, brought nothing there with another app in front, with Chrome minimized, or with
Chrome itself in front (b1, b1a, b1b, one run each). The user typed throughout b1a and b1b, in b1b into that same
Chrome, and said none of it was lost. The watch behind this does see a tab, an app or a window that comes in front
(b1c). It does not see Chrome's debugging bar (row A1), and could miss a window shown for under 36 ms.

Chrome shows its window for any tab a page opens, and on a Mac that brings Chrome to the front. Its source
(`BrowserWebContentsDelegate::AddNewContents`, 159.0.8154.113) does so whatever the click asked for, and a Command-click
did it too (b2d). Today's browserd has the same problem and gives the focus back (`../../browser/chrome/opens.py`).

- Left alone, 4 of 13 kinds of page came in front (b2). Put back, all 4 returned, after 640 ms at most (b2a); typing in
  that time can go to the wrong app. A minimized window for the agent's tabs does not help (b2b, b2c).
- **The fix is that the session opens the tab, not the page** (`../extension/tests/b/openHidden.ts`): for one click it
  catches a link to a new tab, or a `window.open`, stops it, and opens the address in a hidden tab. With another app in
  front, nothing moved in any of the 12 cases tried, three of them links that open no tab, which still work (b2f). It
  covers links that name their tab, as the Etsy links looked at do.
- What it leaves to the page: a `window.open` with a size, as a sign-in popup has, or with a name. Both were among the
  4, so they still come in front and have to be put back (b2a). By the code, not run: so do a `window.open` with no
  address yet, a form sent to a new tab, a second tab the same click opens later, and a link in a frame or whose page
  keeps the click to itself.
- What it costs: a page whose `window.open` was stopped is told no tab opened, so some may say a popup was blocked; that
  has not been tried on real sites. Another site is not told which site the click came from. A link that names its tab
  gets a new one each time, which cannot talk to the page that opened it. An address is lost when the same click also
  takes its page elsewhere, and one that downloads makes the click report a failure.

### Another extension's frame in the page

The stand-in for a password manager takes the debugger off the tab, which was back in under 40 ms, and the login was
filled in as typed, 3 of 3 runs each (a3a to a3c). All 8 real sign-in pages gave a field to click, and none lost the
debugger; Dropbox showed a bot check (a3d). The run does not record which extensions the profile has, so a real password
manager is still to be tried.

### Being taken for a bot

- **None of 12 sites was stricter with a driven tab** than with a plain one, 3 loads each way (d3b). Walmart challenged
  3 of 3 plain and 2 of 3 driven, Yelp 1 plain and none driven, the rest neither. The row counts as failed, since it
  asks for the same answer both ways.
- **8 of 10 sites met one click on a link as they did its address**, and opened again afterwards (d3d). Of the 8, Indeed
  asked both ways to sign in, and on YouTube the link was only its logo. Best Buy's product page failed both ways, and
  in a plain tab too, in a one-off script. Target's search page loads only some of the time, in a plain tab too, so its
  link was never clicked; the last run counts as failed for that.
- **Walmart is not settled.** One click there, in an earlier version of d3d, brought its check, right after the same
  link had opened by its address. But it also checked all 3 plain loads in d3b, so the click may not be why. Amazon was
  left out: it is known to show its check after a click a driver sends, in today's browserd too.
- A page sees nothing of the extension itself (d1a). While driven, it can notice Playwright's `Runtime.enable`, and
  `UtilityScript` in the stack when a script Playwright runs calls one of its functions (d1b). Once the debugger lets
  go, `Runtime.enable` no longer shows, but the page is hidden and still has the focus (d1c).

## Staying connected and speed, in the user's Chrome

Run on 2026-12-23 with nobody using the Mac. The speed numbers are from mains power unless they say battery.

**It stayed connected for 2 hours**, with the 20 s ping (e1c, one run). In 12 spells of 10 minutes with nothing to do,
with no tab, a tab attached or its last tab just closed, nothing dropped, the worker was the same one throughout, and
every attached tab still answered.

Speed is measured against a debugging port, which is how today's browserd reaches a Chrome. That side is always the
installed Google Chrome, headless with an empty profile (`PortKit`), so a gap in the user's Chrome comes from the
extension and from the user's own window and profile together. The extension was measured in the throwaway Chrome as
well, to tell the two apart.

**A small command takes 0.1 ms more**: 0.2 or 0.3 ms against 0.1 or 0.2, for an evaluate, a mouse press or release and
a DOM read, in either Chrome (h1a, medians). Whole steps, in ms, the lowest and highest median of 3 runs (h1b):

| Step | Extension, user's Chrome | Port, same runs | Extension, throwaway Chrome | Port, same runs |
|---|---|---|---|---|
| click | 20 to 31 | 9 to 27 | 12 to 28 | 17 to 33 |
| fill | 3.0 to 6.6 | 1.9 to 3.4 | 4.9 to 7.2 | 2.5 to 2.7 |
| snapshot | 15 to 22 | 12 to 18 | 15 to 16 | 12 to 13 |
| screenshot | 61 to 81 | 32 to 44 | 37 to 38 | 34 to 35 |

The largest gap is a screenshot's, 30 to 38 ms. In the throwaway Chrome it is 3 or 4, so nearly all of it comes with the
user's Chrome. On battery in Low Power Mode it was 60 and 62 ms in two of three runs, over the row's limit of 50.

**Several sessions slow each other down, and more in the user's Chrome.** The ms one short queue took, two runs each
(e5). Each run timed one session again at the end, and the last column is against the mean of the two:

| Sessions | 1 | 3 | 6 | 12 | 6 against 1 |
|---|---|---|---|---|---|
| Extension, user's Chrome | 151, 134 | 247, 218 | 403, 371 | 705, 721 | 2.7, 2.8 times |
| Port, same runs | 113, 115 | 125, 136 | 206, 214 | 461, 455 | 1.8, 2.0 times |
| Extension, throwaway Chrome | 120, 116 | 143, 132 | 214, 219 | 366, 381 | 1.8, 1.9 times |
| Port, same runs | 133, 133 | 147, 135 | 200, 207 | 400, 402 | 1.6, 1.7 times |

The row asks for 1.5 times at most, which a port misses too. In the throwaway Chrome the extension keeps up with the
port, so the extension alone is not what slows six sessions. What in the user's Chrome slows them was not looked
into. On battery it was worse both ways: 3.4 and 6.2 times, and 2.7 and 4.8 over a port.

## The rest, in the throwaway Chrome only

The full run was 80 rows, the seven safety rows and the kit's own check among them, and left out the rows that measure
speed: 61 passed, 3 need a person to judge, 16 failed. One failure was a bug, `a7b` hanging on `about:blank`, fixed in
b3ce07c. One was a speed row run by mistake (`e5`). `e3d`, the extension reloading, cannot pass there, since the
throwaway Chrome has Developer mode off. The other 13 are limits the real build has to work with, below.

Today's steps through Playwright all worked, 39 of 39 (c11). `a3c` failed once in 273 tries, all its steps in the
sign-in frame timing out; 171 tries to reproduce it did not, and the cause is unknown.

### What the real build has to handle

- **Early input and tabs that come in front**, by the two fixes above. "Leave site?" moves the screen too (c6b), unless
  our own listener is there first (c6c).
- **Bot signs** of Playwright, as above (d1b, d1c).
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

## Still to do

1. The other rows in the user's Chrome, and the ones that need the user there, the debugging bar (A1) first.
2. Windows, and the Web Store's review.

For the user to decide: an agent can upload any local file by its path and paste the real clipboard, as in today's
browserd; and whether the `Runtime.enable` sign is acceptable, now that no site in `d3b` acted on it.
