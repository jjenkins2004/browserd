# Findings: the flow run of 2026-12-14

176 of the 178 flows in [`../../bench/tasks/flows/`](../../bench/tasks/flows/) ran on the Testbed profile on the evening
of 2026-12-14, one Sonnet subagent per flow, at most three at a time, through browserd at 1a679aa. Each agent got its
brief from `../wait/use/brief.py` and reported what it got, whether it was done, the waits it noticed, its friction and
what blocked it. The pilot ran at 19:23 and the other 175 from 19:55 to 20:48 PST. This file sums up those reports and
the session logs. Nothing here is scored against the benchmark's rules yet: that comes later, from the logs.

Step counts come from the session logs and are exact. Flow counts come from the agents' reports, so the counts of
waits and friction are lower bounds: an agent reports one only when it noticed it. A flow can count under several
headings.

## What is where

The run data is in the wait benchmark's data folder ([`../wait/README.md`](../wait/README.md)):

- `<data folder>/wait/2026-12-14-use-run/logs/`: the 176 session logs, 33 MB, copied from browserd's log folder. Each
  file is `<session>-<flow id>.jsonl`, and each action step's line carries the `page` record of what the page did
  after it.
- `<data folder>/wait/2026-12-14-use-run/notes.md`: the run notes, one entry per flow, condensed from each agent's
  report.

The logs hold 1,971 action steps with a page record, among them 538 clicks, 446 `evaluate_script`, 282
`navigate_page`, 141 `fill`, 128 `press_key`, 99 `type_text`, 269 pixel steps (`move_at`, `click_down`, `click_up`), 26
`pick`, 10 `upload_file` and 10 `paste`. They also hold 512 `wait` steps. 485 `still` waits ended with the page still:
a median of 2.4 s, 90% within 5.2 s, and the longest 26.5 s. 10 `still` waits timed out, 6 of 9 failed `gone` waits had
nothing to wait for, and 3 `navigate_page` steps timed out at 30 s on pages that had loaded.

## Outcomes

153 flows were done, 20 partly and 3 not. email-06 and email-07 did not run: they need Outlook, and the Testbed
Microsoft account seems to have no Outlook mailbox. It is signed in, but outlook.live.com shows its signed-out page.

What blocked flows, by site:

- **Amazon** showed its "I am human" check in 3 flows (grocery-cart-01, shop-filter-07, price-compare-08), the last two
  in a row near the end of the run. Three other Amazon flows passed (catalog-to-draft-03, price-compare-01,
  price-compare-05). Its "Request your data" page wanted a fresh sign-in (account-chores-06).
- **eBay** showed "Pardon Our Interruption" on catalog-to-draft-02's first load. price-compare-05 used it 25 minutes
  later without trouble.
- **Alibaba** showed a captcha (catalog-to-draft-04), **Open Library** sent page 2 to `/verify_human` (collect-rows-05)
  and one bookstore's site showed a Cloudflare check (lead-research-08, which used another store).
- **Microsoft**: outlook.live.com shows its signed-out page (calendar-03), and account.microsoft.com/privacy asks to
  verify by a code to the account's email (account-chores-05). Excel, Word and Copilot worked signed in
  (docs-sheets-07, docs-sheets-08, research-lookup-14).
- **Sign-in walls and paywalls**: Indeed's second page of results (job-search-01), Instacart's per-store search
  (grocery-cart-04), Trivago's lowest price (travel-search-05), and the New York Times and Le Monde articles, read only
  above the wall (summarize-media-05, summarize-media-06).
- **Site faults**: npmtrends.com threw a client-side exception (dashboards-05), workatastartup.com was down for
  maintenance (job-search-11), and Etsy answered one search with 429 and the next normally (catalog-to-draft-01).

The other partly-done flows fell short on the task itself: a search that ignored the topic (social-read-draft-01), a
site without the filter or field asked for (job-search-02, travel-search-06, long-forms-06), a row without a website
(lead-research-03), a stale start URL (maps-places-04), a search page that rendered blank (maps-places-05), a page whose
URL the agent guessed (coursework-05), a Forms preview that cannot be submitted (docs-sheets-06), and terms boxes left
unticked as the brief says (job-apply-05).

## What the pages did after an action

**The call returned before the page had its content: 23 flows.** After `tab_open` or `navigate_page` the first read
found an empty page, an app shell, "Loading…" text or a blank render: email-01, dashboards-01, app-qa-02,
lead-research-02, maps-places-02, dashboards-03, grocery-cart-03, maps-places-03, travel-search-03, travel-search-04,
listings-filter-04, calendar-02, lead-research-05, summarize-media-05, research-lookup-09, job-search-12, app-qa-06,
job-apply-06 and docs-sheets-08, whose Word start page held only its root element. Twice the snapshot right after
`tab_open` failed outright, with "Requesting main frame too early" (price-compare-04) and a DOM node error
(catalog-to-draft-01). A click on a link that navigated did the same (listings-filter-05), and the longest was such a
click: Excel, opened in a new tab from a template link, stayed blank for about 20 s (docs-sheets-07).

**A challenge page counted as loaded: 6 flows.** `tab_open` or `navigate_page` returned on a bot check or splash page
that went on to redirect: Cloudflare on npmjs.com and Stack Overflow (research-lookup-01, social-read-draft-06),
Trustpilot's and Mercado Libre's own checks (lead-research-07, catalog-to-draft-06), DataDome on Reuters
(research-lookup-10) and Outlook's splash (calendar-03). In five of them the real page came 4 to 8 s later with no
action; on Trustpilot the agent left the check page at once and found the page missing on return. On Mercado Libre two
scripts failed with "Execution context was destroyed" while the redirect ran.

**An action on the page reported success before its effect: 24 flows.**

- Filters and searches that update results in place: the next read still showed the old list or count (job-apply-01,
  job-search-03, coursework-06) or showed a blank page, "loading…" or no events yet (price-compare-07,
  listings-filter-06, calendar-04), the update took 2 to 6 s (shop-filter-01, shop-filter-08, app-qa-06), a paging
  script read pages before they redrew (collect-rows-03), or a result list was swapped for another after the first
  read (travel-search-07).
- Submits and route changes: GitHub's "Create repository" took 4.7 s to reach the repo page (web-app-records-01), a
  single-page app's route change came after the click returned (app-qa-02), a date picker's Done reloaded the page late
  (travel-search-05), and a new Word document took 8 s (docs-sheets-08).
- Server round trips that show interim text: "Deleting…" (calendar-02), "Getting started…" and "Creating…"
  (coursework-01), a Check button's spinner (coursework-03), "Saving…" before "Saved" (docs-sheets-03), "Draft saved"
  about 2 s after typing (email-04), "Searching for the best fares…" (travel-search-03), and a résumé parse filling the
  form after the upload, within 3 s in job-apply-03 and about 8 s in job-apply-09.
- An effect still pending at the next step: leaving a Calendar event right after Save raised a beforeunload dialog
  (calendar-01).

Once no wait could help, because the delay was on the server: Slack's search found nothing for a message posted
seconds before, still after 8 s, until a reload (web-app-records-06).

**Pages that never went still, or streamed for many seconds.** 10 `still` waits timed out, in 6 flows: Amazon
(grocery-cart-01, shop-filter-07), Walmart (grocery-cart-02), LeetCode (coursework-06), Agoda (travel-search-07) and
Google Flights (travel-search-09) kept changing. `navigate_page` timed out at 30 s on Amazon, Screener.in and
Ticketmaster pages that had loaded (grocery-cart-01, dashboards-03, listings-filter-04). Flight and hotel searches
streamed results for 6 to 27 s, with prices moving while the agent read: Google Flights (travel-search-01,
travel-search-09), Kayak at "75% complete" and Cheapflights (travel-search-02), Trivago (travel-search-05) and Kiwi
(travel-search-08). Tripadvisor, Best Buy and finviz took 5 to 14 s to settle (maps-places-05, price-compare-01,
dashboards-03), and chat answers from Gemini and Copilot streamed for up to 21 s (research-lookup-13,
research-lookup-14). Some pages change forever by design: a live population counter (dashboards-06) and a public inbox
(email-09).

**A click or key reported success and did nothing: 12 flows.** A dialog the click itself raised held it (email-01's
Send raised Gmail's "forgot to attach" confirm), an overlay or dialog that arrived late took it (calendar-01,
maps-places-01, shop-filter-05, shop-filter-08), an open suggestion list took it (web-app-records-07,
web-app-records-08), the control was still disabled (job-apply-08), or nothing visible happened until a second try
(price-compare-02, maps-places-06, web-app-records-04). A Demoblaze alert arrived after the step and had to be accepted
again later (app-qa-07).

**Waiting on text went wrong in 10 flows.** Six `gone` waits failed because the text had already gone when the wait
began (dashboards-01, app-qa-02, docs-sheets-04, job-apply-06, listings-filter-06, travel-search-09). Two waited on
text that never leaves the page (web-app-records-01, calendar-01), and one `wait_for` matched text already in hidden
markup, returning at 0.0 s while the page still said "Loading…" (app-qa-03). A `wait_for "Closed"` timed out on a
GitHub issue whose page never shows that word, before or after a reload (web-app-records-02).

**Re-renders moved the controls: 10 flows.** A list re-rendered after a filter, an upload or opening an item and gave
its controls new uids, so a click on an old uid failed or the list had to be read again (app-qa-01, lead-research-02,
maps-places-02, shop-filter-02, shop-filter-03, job-apply-05, calendar-04) or the snapshot held stale copies
(shop-filter-01, travel-search-07). Reddit's comment box became a different control once clicked
(social-read-draft-08).

**Skeletons, scrolling and suggestion lists.**

- Skeleton placeholders read as loaded content on Etsy, Notion (about 7 s) and GitLab (shop-filter-03,
  web-app-records-04, web-app-records-08).
- Content arrived only on scroll in 8 flows: lazy prices and cards (price-compare-01, price-compare-03, maps-places-03,
  travel-search-06, lead-research-04), a virtualized list that dropped earlier rows (lead-research-03), an IMDb list
  showing 25 of 250 (collect-rows-04), and AliExpress stalling at about 34 cards (catalog-to-draft-04).
- Suggestion lists lagged the typing in 5 flows (travel-search-01, grocery-cart-02, long-forms-05, job-apply-08,
  maps-places-02), and on Google Maps and MapQuest they showed in screenshots but not in snapshots (maps-places-01,
  maps-places-02).

**New tabs the page opened were not reported** by the action that opened them: Google Shopping's offer links
(price-compare-02), a Drive double-click whose tab opened late (account-chores-04), a popup from MapQuest
(maps-places-02), and three carnival.com ad tabs, found at the 20:48 sweep, that some flow's page opened and no agent
saw.

## What the page records measured

[`../wait/use/measure.py`](../wait/use/measure.py) reads the `page` records in the logs. A recording closed at the
agent's next action step, 10 s after its own step ended, or when the recorder stopped. No real page has a ground truth,
so a change after a quiet spell may be the action's effect or the page's own noise, and the quiet figures are upper
bounds.

- **Quiet spells, then more change.** The main frame went quiet for 500 ms or more and then changed again after 19% of
  clicks, 35% of navigations, and 7 to 14% of typing, key, script and pixel steps. A quiet of 1 s or more came after 9%
  of clicks and 16% of navigations. The benchmark's `GAPS` had stopped at 100 ms.
- **How long pages took.** When the page then stayed still for 2 s or more, its last change came a median of 0.85 s
  after a click (90% within 3.25 s) and 2.65 s after a navigation (90% within 6.4 s). DOMContentLoaded came a median of
  0.57 s after a navigation started (90% within 1.7 s), and load 1 s (90% within 2.4 s).
- **Most requests were short.** 47,321 fetch, XHR, document, script and stylesheet requests sent after actions finished
  before their recording closed. Fetch and XHR took a median of about 0.1 s and 99% of them finished within 1 s. But a
  request of those kinds was still open 5 s after it was sent, finished later or not, in 59 of 282 navigations and 22 of
  538 clicks. A rule that waits on requests, as `../wait/rules/signals.ts` does, holds for 5 s on each of these.
- **Noise.** Elements that changed 6 or more times over 2 s or more, leaving out those whose changes mostly came within
  10 ms of each other, had a median of 271 ms between changes. A quarter changed about once a second (clocks and
  counters), and a quarter more often than every 70 ms. A step's record keeps only the 400 elements that changed first,
  so these lean toward elements that began changing early. At least 5,195 infinite animations (spinners and loops)
  started, beside at least 6,387 finite ones (median 250 ms, 90% within 700 ms).
- **New tabs and dialogs came fast.** Tabs opened 50 to 160 ms after the action, once 1.4 s. Dialogs opened 100 to
  360 ms after it.

So `../wait/cases.ts` gained a 500 ms gap, a 1 s request and wait length and noise that changes every 1 s. The 5 and
10 s lengths stay: whole pages took that long, and some requests were still open 5 s after they were sent.

## browserd problems that are not waits

- **In 12 flows, typing into a field that held text added to it instead of replacing it**, because Meta+A did not
  select the text or a rename box opened with its text unselected (a rename gave "Untitled spbrowserd job
  trackerreadsheet"): app-qa-01, catalog-to-draft-01, docs-sheets-01, travel-search-01, docs-sheets-02,
  grocery-cart-02, docs-sheets-03, catalog-to-draft-05, web-app-records-04, email-08, lead-research-08 and
  travel-search-09. Agents worked round it with `fill` or the `type` step.
- `fill` reported success on three multi-line text boxes that stayed empty; `type` worked (job-apply-07).
- In Office online's cross-site frame, `paste` was refused and clicks by name or uid did not reach the document
  (docs-sheets-08), and the click check refused a pixel press on the Name Box it could not see into (docs-sheets-07).
- Radio buttons, checkboxes and one list option reported hidden or zero-size in 8 flows, so agents clicked their labels
  or pixels (app-qa-06, docs-sheets-06, long-forms-04, long-forms-06, price-compare-07, shop-filter-02, shop-filter-05,
  shop-filter-06).
- A name matched several controls, or none, in 8 flows (app-qa-04, job-apply-01, shop-filter-06, shop-filter-07,
  web-app-records-01, web-app-records-04, web-app-records-05, web-app-records-07). Agents clicked by pixel in 26 flows.
- Snapshots were cut short (about 242 uids on Indeed in job-search-01, about 200 lines on Tumblr in
  social-read-draft-07) or ran past 1,000 lines on Walmart (shop-filter-04).
- The three 30 s `navigate_page` timeouts are logged with outcome `ok` and the timeout only in the reply.
- Agents' malformed calls were all refused before running: unknown step names in 16 flows, several of them
  placeholders such as `key_placeholder`, bad arguments in 5 more, `navigate_page` called as a tool rather than a step
  (dashboards-02), and a wrong tab id (long-forms-02).

## How the agents worked

- About 20 flows went round the page's controls, setting filters in the URL or reading the page with a script, which
  leaves fewer actions in the logs to learn from.
- Two agents ticked a consent box on a form they did not send (job-apply-04's SMS consent, job-apply-08's privacy
  policy), against the brief's "accept no other terms"; job-apply-05 left its terms boxes unticked. On Workable, the
  job description told applicants to open with a phrase, and the agent left it alone (job-apply-07).
- Agents declined cookie banners, or turned optional cookies off, when a banner blocked the page, as the brief says.
