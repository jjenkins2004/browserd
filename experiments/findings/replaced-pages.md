# Findings: requests a replaced page leaves behind

Measured 2026-12-24 on Chrome 159.0.8154.113. The fix it led to is 781f012.

## The question

After an action, browserd waits until no request it counts is unanswered, but at most 5 seconds. A click often opens a
new page while the old one still has a request open. What becomes of that request, and what should the wait do with it?

## The answer

**Chrome never says how it ended, so browserd waited the full 5 seconds for nothing.** Once a tab's page is replaced,
the tab hears no answer, end or failure for the old page's requests: none in 9 of 9 page changes. When a frame of the
page's own site is replaced or removed, Chrome does report its requests as failed (`loadingFailed`).

**Now a request ends when the page that sent it goes.** Each request carries the id Chrome gave its document. When that
document is replaced or removed, or browserd can no longer hear it, its requests end, and so do those of the frames
inside it. Going by the old page's id matters: ending all that is not the new page's would also drop a second link's
request, sent while the first was loading.

**One place ends a request, for the log and the wait.** Before, the recorder kept a list of open requests for each, and
each odd case was patched on its own, sometimes in one list only. Now `Recorder._over`
([`../../browser/records/recorder.py`](../../browser/records/recorder.py)) ends it for both.

## The cases

[`../request-ends/pages.py`](../request-ends/pages.py) run on `fd03a55`, the last commit without the fix, and with it. In
every case but one, one or three requests were open that the server leaves unanswered for 8 s; the tab that closes before
it loads has none. "Followed" is the requests the recorder still lists as open half a second after the wait, page loads
left out. The last row is right to wait: the page is still there, and so is its request.

| What happens | Wait before | Wait now | Followed before | Followed now |
|---|---|---|---|---|
| link on the same site, to another, reload, or a last request sent as the page goes | 5.00 s | 0.06 to 0.09 s | the requests | nothing |
| second link, 0.3 s after one not yet answered | 5.00 s | 0.38 to 0.39 s | the request | nothing |
| form, its answer taking 1 s | 5.00 s | 1.07 to 1.10 s | the request | nothing |
| back button | 5.00 s | 0.07 s | the request | nothing |
| link with a websocket still connecting | 0.06 to 0.08 s | 0.06 to 0.09 s | the websocket | nothing |
| frame of the page's own site replaced or removed, or removed with frames inside | 0.05 to 0.06 s | 0.05 to 0.06 s | nothing | nothing |
| the same for another site's frame, or its page replaced | 0.05 to 0.09 s | 0.05 to 0.10 s | the requests | nothing |
| the page opens a tab with frames, left open or closed | 0.05 s | 0.05 s | the requests | nothing |
| the page opens a tab that closes before it loads | 5.00 s | 5.00 s | nothing | nothing |
| page stays: link answered 204, download, `pushState`, `document.open`, a web worker beside a fetch | 5.00 s | 5.00 s | the request | the request |

## How it was measured

- **Local pages in a headless Chrome,** with browserd's own recorder on the tab: 28 cases, run three times
  on either commit, but for the frame replaced by another site's page, added last and run once.
- **Can Chrome announce such a request late?** Not once in 150 page changes, with requests of six kinds sent on four
  events of a closing page, or sent without pause. That script is not kept here.
- **browserd's own logs.** [`adaptive-wait.md`](adaptive-wait.md) has what the fix saves on 3,942 real waits, replayed.
  In the same replay 86 ran to 5 s before it, 33 with it. 17 of the 33 were held by web workers' scripts, which the
  replay did not know as such and 95c1546 lets go ([`web-workers.md`](web-workers.md)).

## What this does not show

- **A shorter wait for frames.** A frame's requests hold the wait only after an action in a frame, which no case has.
  What changed for them is what is still followed, and so what the log of later steps lists as open.
- **Two faults known and left.** A tab that closes before it loads holds the wait for about 5 s, as Chrome does not
  answer the recorder's setup until the tab's first page is there. After Back, the log keeps the page's load as open.
- **What agents gain.** [`wait-design1.md`](wait-design1.md) has the benchmark with this fix and 95c1546 together.
