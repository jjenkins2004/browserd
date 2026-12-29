# What has to be known before browserd moves to an extension

Every row is answered in a real Chrome profile the user browses with, never in a throwaway one. `Who` is `auto` when a
script can judge it and `user` when it takes the user's eyes or hands. Results go in the last column, with the numbers
in a write-up in `../findings/`.

## A. Attaching to tabs

| # | Unknown | Test | Fine if | Who | Result |
|---|---|---|---|---|---|
| A1 | The bar Chrome shows while an extension debugs a tab: which windows get it, does it move the user's pages, does it come back | Attach to one background tab and look at every window; close the bar | It can be lived with all day | user | |
| A2 | Closing that bar mid-task | Press Cancel while a queue runs | The session hears of it and can attach again | user | |
| A3 | Other extensions' frames in a page (password managers, Grammarly): Chrome may refuse to attach, or detach, over a frame another extension owns | Local and real login pages with the profile's own extensions on | Attached throughout, or attached again without losing the step | auto | Attached again in under 40 ms with a stand-in, 3 of 3 runs; never lost on 8 real sign-in pages (2026-12-23) |
| A4 | Two debuggers on one tab: DevTools open on it, or Claude in Chrome attached | Attach with each already there, and the other way round | Both work, or a clear error | auto, user | |
| A5 | Pages that cannot be debugged: chrome://, the Web Store, another extension's page, file://, the PDF viewer, view-source: | Open each, and navigate to and from each | A clear error, and the tab works again afterwards | auto | |
| A6 | Chrome discarding or freezing a background tab (Memory Saver, Energy Saver) | Leave attached tabs in the background for 2 hours; also chrome.tabs.discard | An attached tab is never dropped, or browserd notices | auto | |
| A7 | A renderer crash, and a navigation that moves the page to another process | Page.crash on an own tab; cross-site navigations | The session goes on, or fails clearly | auto | |

## B. Staying in the background

| # | Unknown | Test | Fine if | Who | Result |
|---|---|---|---|---|---|
| B1 | Does any step bring the browser, a window or a tab to the front | Before and after every step kind, compare the app in front, the focused window and each window's active tab | Never changes | auto | Never, over 37 kinds of step, with another app in front, Chrome minimized, or Chrome in front (2026-12-23) |
| B2 | Pages that take the focus themselves: target=_blank, window.open with and without a size, alert, print, a file chooser | One page for each | The tab opens in the background, or the focus can be put back | auto | 4 of 13 come in front. Plain links and `window.open` do not when the session opens the tab itself (`b2f`); a `window.open` with a size or a name still does, and was put back within 640 ms (2026-12-23) |
| B3 | The first click and key press in a tab never shown. browserd starts Chrome with `--allow-pre-commit-input` since without it 40 of 40 first key presses were dropped; an extension cannot | 40 fresh tabs for each of click and key, with and without focus emulation | 40 of 40 arrive | auto | On an element, all. Sent at once, 33 of 240 lost, and none once the page has drawn a frame (`b3f`, 2026-12-23) |
| B4 | Timers, animation frames, IntersectionObserver and lazy images in a tab not shown | A page that counts each for 3 s, with and without focus emulation | As fast as a shown tab | auto | |
| B5 | B3 and B4 again by where the tab is: beside the tab in use, in a covered window, a minimized one, on another Space, with the screen locked | The same pages in each place | The same | auto, user | |
| B6 | Screenshots of a tab not shown | 20 pages in each place of B5: right pixels, and the time each takes | Right, under 1 s | auto | |
| B7 | Where a new tab goes: which window, beside what, and with no window open | Open tabs with 0, 1 and 3 windows, one of them full screen | Predictable, and never a new window over the user's work | auto | |
| B8 | The user typing in the address bar or a page while an agent types in another tab | The user types a set paragraph as a queue runs | No key goes astray either way | user | |
| B8a | The user's cursor in a field of their own page while an agent types and clicks in another tab | The user clicks in a box, then an agent fills, types, clicks and presses Enter beside it | The box keeps its focus and its text, and the agent's field gets all of its own | user | |

## C. What Playwright can do through the relay

| # | Unknown | Test | Fine if | Who | Result |
|---|---|---|---|---|---|
| C1 | Each action: click, double click, right click, fill, type, press, select all, copy and paste, pick from a list, check, hover, scroll, drag (HTML5 and pointer), modifier keys | A local page for each, which reports what reached it | All work as they do over a debugging port | auto | |
| C2 | Frames: same site, another site, nested, added late; open and closed shadow roots | Local pages on 127.0.0.1 and localhost, which are different sites | Read and clicked like the page | auto | |
| C3 | Snapshots: time and completeness on large pages | 10 real pages, against today's browserd | No slower, nothing missing | auto | |
| C4 | Uploads from a local path, with the extension's file access on and off (off is likely what a Web Store install gets) | 1 KB, 40 MB and 200 MB; one file and several; a chooser opened by script | Works with it off, or the setup step is known | auto, user | |
| C5 | Downloads: Playwright cannot set the folder here, so where does a file go, does browserd hear of it, and what does "ask where to save" do | A link, a blob, a PDF and a refused download, with the profile's own settings | The path is known when it ends, with no window | auto | |
| C6 | Dialogs: alert, confirm, prompt, beforeunload, HTTP sign-in | One page for each | Answered in the background | auto | |
| C7 | The browser's own boxes: save password, autofill, translate, passkeys, notifications, location, camera, clipboard | One page for each, in the profile as it is | None blocks a step, or each is listed as needing the user | auto, user | |
| C8 | Does connecting change a page: size, zoom, colour scheme, language, user agent, touch | Compare what a page sees before and after, with noDefaults on and off | Nothing changes | auto | |
| C9 | Navigation: HTTP status, redirects, errors, certificate warnings, back and forward cache | Local endpoints for each | Reported as they are | auto | |
| C10 | Playwright's "significantly lower fidelity" over CDP: what else is missing | Playwright's own page tests run through the relay, each failure explained | Every gap known | auto | |
| C11 | Does every step browserd has today have an equivalent: its own, and each chrome-devtools-mcp tool a queue can name | Map each onto Playwright and run it through the relay; console messages need Runtime.enable (D1) | Each kept, replaced or dropped on purpose | auto | |

## D. Being taken for a bot

What a site can see, and what the user has to do where it refuses an agent. Nothing here hides the agent from a site: a
challenge that appears is written down, never solved or worked round.

| # | Unknown | Test | Fine if | Who | Result |
|---|---|---|---|---|---|
| D1 | Which signs a page can see: Runtime.enable, navigator.webdriver, injected scripts and bindings, the bar's effect on window size | A local page that looks for each, with the extension loaded, attached and driving | None, or a known list | auto | None of the extension. Of Playwright: `Runtime.enable`, and `UtilityScript` in a stack; once the debugger lets go, a hidden page that has the focus (2026-12-23) |
| D2 | Can the user finish a form an agent filled, where a site refuses agents | The debugger lets go of the tab, the user passes any check and submits | What was typed is kept and the form submits | user | |
| D3 | Do real sites treat the profile differently with an agent driving | Load 12 sites browserd's agents use most, plain (opened by the extension, with no debugger on it) and driven, 3 times each. Then on 10 of them follow a link by a click and by its address (`d3d`). The searches and pages join the user's history, there and in the browser | The same page both ways | auto | None of the 12 stricter with the driven tab, nor any of the 8 whose link opened both by click and by address; clicks on Best Buy, Target, Walmart and Amazon not settled (2026-12-23) |

## E. Staying connected

| # | Unknown | Test | Fine if | Who | Result |
|---|---|---|---|---|---|
| E1 | Does Chrome stop the service worker during a long task, with and without the 20 s ping | 2 hours connected, quiet for 10 minutes at a time | Never stops with the ping | auto | With the ping, never in 2 hours; without it, not run yet (2026-12-23) |
| E2 | A service worker that is killed with sessions open | Stop it from chrome://serviceworker-internals | Tabs survive, and the session finds them again | user | |
| E3 | The relay restarting, the Mac sleeping, the browser restarting or updating | Each, with a session open | Connected again within 30 s, and what was lost is known | auto, user | |
| E4 | Chrome asking the user before an extension may reach 127.0.0.1 | The first connection in a fresh profile, and after a restart | No question, or one at setup | user | |
| E5 | Several sessions at once | 1, 3, 6 and 12 sessions running the same queue | Each as fast as one alone, up to 6 | auto | No: with 6, each took 2.7 and 2.8 times as long as one alone, in two runs; over a port to an empty headless Chrome, 1.8 and 2.0 (2026-12-23) |
| E6 | Large messages | Screenshots of long pages, a 50 MB response body, a 30,000-element snapshot | Nothing dropped | auto | |
| E7 | Several profiles connected at once, and how each is told apart, since an extension cannot read its profile's name | Two Chrome profiles together | Each request reaches the right one | auto, user | |

## F. Sharing the browser with the user

| # | Unknown | Test | Fine if | Who | Result |
|---|---|---|---|---|---|
| F1 | The user closing, moving, reloading or typing in an agent's tab | Each, while a queue runs on it | The queue stops with a clear reason, or goes on | user | |
| F2 | Can an agent reach a tab it did not open | Ask for the user's tabs by every command that lists or attaches | Refused, every way | auto | Refused, all 293 ways; `f2g`, by hand, not run yet (2026-12-22, [extension.md](../findings/extension.md)) |
| F3 | needs_input: the badge, a mark in the title, a system notification, and bringing the tab forward from it | Raise each, with the browser in front, behind and minimized | The user notices, and one click gets there | user | |
| F4 | Two sessions on one site sharing its login | Both signed in, one signing out (test account) | Known, and no worse than today | auto | |

## H. Moving browserd's own parts

| # | Unknown | Test | Fine if | Who | Result |
|---|---|---|---|---|---|
| H1 | The delay the extension adds to each command | 1,000 small commands through the extension and over a debugging port | Under 2 ms more at the median | auto | 0.1 ms more (2026-12-23) |
| H2 | The wait after each action needs events in order and on time | `tests/h/wait/`'s cases through the relay, scored as they are now | The same verdicts | auto | |
| H3 | The recorder and Playwright on one connection, where today each has its own | Both at once on the cases of H2 | Neither misses or slows the other | auto | |
| H4 | Is it faster or cheaper than today's browserd | The everyday bench's tasks (`everyday-bench` branch) on both, once that bench is frozen | Measured, whatever it says | auto | |

## Vivaldi is out

Dropped by the user on 2026-12-22, for what a throwaway copy of Vivaldi 8.3 showed. Its window is one page with the tabs
inside it, and text sent to a tab over the debugger goes to whatever has the focus in that page. With the user's tab in
front and an agent in a background tab, text the agent filled, or typed without clicking first, landed in the user's own
field, or in the address bar when that had the focus, while the command said it had worked; and an agent's click took
the focus from the user's field. Chrome passed the same test: all of the text in the agent's field, the user's focus
kept.

## Not answerable here

- **Windows.** All of it again on the user's Windows 11 machine.
- **The Web Store's review** of an extension with debugger access to every site: known only on submitting one.
