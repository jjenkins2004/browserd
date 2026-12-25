# Findings: web workers' own scripts

Measured 2026-12-24 on Chrome 159.0.8154.113. The fix it led to is 95c1546.

## The question

After an action, browserd waits until no request it counts is unanswered, but at most 5 seconds. In one night of the
everyday benchmark (`28e2615`), 77 waits in 22 of 80 runs ran the full 5 seconds, 71 of them with a request still open.
Which requests does a tab never hear answered, and what tells them from those worth waiting for?

## The answer

**The scripts of web workers.** A web worker is a script that a page runs in the background, beside its own. Chrome
announces the request for that script on the tab, like any other of the page's, and never says there that it was
answered, though the worker runs. At most it reports that the script failed to load.

**The request's id tells them apart.** Chrome gives every worker a target id, as it does every tab, and asks for the
worker's script under that same id. The target's type says which kind it is: `worker`, which belongs to one page, or
`shared_worker`, which several pages can use.

**browserd goes by that id and type.** Its recorder keeps the ids that `Target.targetCreated` announces with one of the
two types (`_target_created` in [`../../browser/records/recorder.py`](../../browser/records/recorder.py)), and `_sent`
looks each request's id up among them. 95c1546 left such a request out of the wait; since 781f012 it counts as over the
moment it is sent. The id picked out the right requests in every check below, and:

- **It comes in time.** Chrome announced the worker before its request in all 55 cases timed, by up to 45 ms.
- **A miss does no harm.** Were a worker announced late or not at all, the wait would run to 5 s, as it did before.

**Two other signs fall short.** An empty loader id, where a page's own request names its document, also marks the script
of a paint worklet (code that draws for CSS), and the tab does hear that one answered. The worker's own session, where
Chrome reports the finish, can be joined too late: it missed the end of 4 of 13 one-page workers' scripts. A
shared worker has no session under the tab at all.

## How it was measured

- **Chromium's source,** `content/browser/devtools/devtools_instrumentation.cc` at the version above. The function that
  announces a worker's script sends the worker's token as the request's id and an empty loader id. Another reports a
  failed load to the tab; none reports an answer.
- **18 local pages in a headless Chrome.** 14 started a web worker: from a file, a `blob:` or a `data:` address, as a
  module, in a frame, shared and so on. Each script's request had its worker's id, and none was answered; one, its
  connection cut, was reported as failed. The scripts of a service worker and an audio worklet never showed on the tab.
  [`../request-ends/workers.py`](../request-ends/workers.py) repeats 13 of the 18, beside two scripts of a page's own.
- **64 recorded pages of 46 sites,** replayed for 6.5 s each: 10,206 requests of the kinds the wait counts, leaving out
  those of the last 1.5 s. 69, on 27 pages, had a worker's id, and none of them ended on the tab. The same 69 were the
  only ones with an empty loader id. Of the other 10,137, all but 59 ended.
- **The announcement** was timed on the 18 local pages and 16 of the recorded ones: 14 and 41 workers' scripts.
- **The built recorder on five live public pages,** signed in to nothing: 12 requests were still unanswered 12 s after
  the wait. All 12 were scripts it knew as web workers'.
- **The repo's check `recorder_live`** clicks a button that starts two workers and a slow request. The wait ends after
  the slow request; without the fix it runs to its limit.

## What this does not show

- **That every page is ready when the wait ends.** What a worker loads for its page goes unheard, and the false 5 s
  could hide that. On 16 recorded pages, loaded once each way on a busy Mac, 11 waits went from 5 s to 1.7 on average
  with as much of the text there, and two still ran to 5 s on an ordinary request. But a map search was let go with 8%
  of its text and a hotel search with 48%, where the 5 s wait had let all of it come; why is not settled. A map route
  was empty both ways.
- **The time an agent saves.** The benchmark ran this fix only with 781f012 ([`wait-design1.md`](wait-design1.md)).
- **Why the other 59 requests never ended.** Some may only have been slow. browserd still waits for such requests.
- **Other versions of Chrome.** Should one report the answer on the tab, browserd would skip the script all the same.
