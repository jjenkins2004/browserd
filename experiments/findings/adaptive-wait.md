# Findings: wait limits that fit the connection

Run 2026-12-24 with [../adaptive-wait/](../adaptive-wait/). None of the limits is built into browserd.

## The question

After an action, browserd waits until no request it counts is unanswered and the page has been still for 50 ms, but at
most 5 seconds. One request that never answers costs all 5. A shorter limit saves that, but could cut off real loading
on slow internet. Is there a limit that is short on fast internet and long on slow, and does it beat a fixed one?

## The answer

No. Today's three numbers stay: no limit on one request, 5 s in all, a pause of 50 ms. Of 323 other combinations tried on
browserd's own records, two did no worse on any count below, and the better one saves 4 ms a wait.

What cost the time was a fault, mended since (781f012). Chrome does not say how a request ended once the page that sent
it is replaced, so the old page's requests held the wait to 5 s, as web workers' own scripts did
([../../browser/records/README.md](../../browser/records/README.md), Gotchas). Replayed under browserd's rule, 3,942
waits from its own records of agents' browsing on 317 sites:

| | ms a wait | cut off, in 1,000 | ended before the page asked for something it needs, in 1,000 |
|---|---|---|---|
| before the fix | 343 | 1.5 | 183 |
| **with the fix** | **286** | **1.3** | **189** |
| and 4 s a request | 279 | 1.8 | 189 |
| and 3 s a request | 272 | 2.8 | 189 |
| and 2 s a request | 265 | 3.8 | 191 |
| and 4 s in all | 276 | 2.8 | 189 |
| and 7 s in all | 302 | 1.3 | 189 |
| and a pause of 25 ms | 209 | 1.3 | 221 |
| and a pause of 100 ms | 396 | 1.3 | 158 |

The fix shortens 53 waits, from 5.0 s to 0.8 on average. 43% of them then end before the page asks for something it
needs, against 33% of other page loads.

**Why the contest below, 12 rules scored on simulated connections, picked limits all the same:** those connections lose
requests at a guessed rate, 1 in 1,000 at home and up to 1 in 50 on a train, and a limit gains most on a lost one. In the
records 1 in 39,000 needed requests got no answer in 10 s, or 1 in 1,700 counting scripts and trackers that never
answered anywhere. On all 51 sites, with the fix, 2 s a request saves 0.46 s a session at home at the guessed rate, and
0.19 s with none lost.

The scripts behind this section are not kept here; the contest's are.

## When to come back to it

An adapting limit is a possible fix for later, not now: it pays on internet that loses many requests, and no record
shows that yet. Come back if browserd's records do, or if waits still often reach the full 5 s with the fix. Then score
the rules below again on those records, with their real share of lost requests in place of the guess.

## What the contest picked

The best of the 12 rules compared at the end, by a little:

- **One request** holds the wait for 1.5 times the slowest of the tab's last 20 answers, but at least 2 s and at most
  3 s; 3 s while the tab has had no answer. Cached answers (under 10 ms) and those of images, fonts and media do not
  count.
- **The whole wait** ends at 3 s, or at 10 s as long as any answer, cached and image ones too, came within the last
  second.
- **The pause** stays at 50 ms.

## How it was measured

- 1,951 waits from 157 sessions on 51 sites, recorded in one night of the everyday benchmark (blank pages and local
  files count as two of the sites). Each was rewritten as it would have gone on five kinds of internet and on an
  overloaded computer ([../adaptive-wait/connections.json](../adaptive-wait/connections.json)), three times each.
- Whether a page needed a request was labelled by address
  ([../adaptive-wait/labels.json](../adaptive-wait/labels.json)) before any rule was scored.
- Rules were made on 35 sites. The other 16 (548 waits, 66 sessions) were scored at the end, and again after two
  faults in the simulation were mended; no rule changed in between.
- Cost, in seconds a session, averaged by site (the seconds waited below are not): the time waited, plus 5 for a wait
  cut off before a needed answer or new page came, plus 1 for any other cut-off wait. The second cost counts 10
  instead of 5.

## Results on the 16 held-back sites

Mean cost over the six connections:

| rule | cost | cost at 10 |
|---|---|---|
| today: no limit on a request, 5 s in all | 4.37 | 4.47 |
| 2 s a request | 3.70 | 3.95 |
| 3 s a request | 3.88 | 4.03 |
| slowest x1.5, 2 to 3 s | 3.68 | 3.86 |
| 2 s a request; 3 s in all, 10 while answered | 3.65 | 3.89 |
| **slowest x1.5, 2 to 3 s; 3 s in all, 10 while answered** | **3.62** | **3.80** |

Seconds waited a session, and waits in 1,000 cut off before a needed answer or new page came:

| connection | today | 2 s a request | the best rule |
|---|---|---|---|
| fast fibre | 4.36 s, 0.0 | 4.13 s, 1.8 | 3.98 s, 1.8 |
| ordinary home Wi-Fi | 4.51 s, 0.0 | 4.26 s, 1.8 | 4.11 s, 1.8 |
| busy cafe, hotel or campus | 6.41 s, 0.6 | 5.18 s, 9.1 | 5.16 s, 4.3 |
| weak Wi-Fi signal | 7.84 s, 7.3 | 5.89 s, 17.6 | 5.91 s, 14.6 |
| moving: train Wi-Fi or hotspot | 9.72 s, 9.1 | 6.52 s, 19.5 | 6.56 s, 17.0 |
| overloaded computer | 4.72 s, 2.4 | 4.42 s, 4.9 | 4.48 s, 2.4 |

**Longer pauses did not pay.** On the 35 sites at home, 100 ms instead of 50 adds 0.97 s a session, and the waits that
end before a needed request is sent fall only from 114 to 94 in 1,000. A pause that grows with a measured slowness of
the computer adds only 0.01 s at home. On an overloaded computer it adds 2.57 s to bring those waits from 180 to 139 in
1,000, and browserd has no such measurement.

## The check on real sites

72 recordings of 16 public sites, loaded live at full speed and slowed to the weak and moving connections: 48 page
loads, 9 clicks and 15 typed searches. A mean wait went from 0.85 to 0.73 s at full speed, all of it from one
Wikipedia search, from 1.10 to 1.01 on weak Wi-Fi and from 1.46 to 1.14 moving.

The best rule ended over 50 ms sooner than today in 6 recordings. In 5 of them the text the page had 20 s later was
already there, but for one clock. In the sixth, a Wikipedia article on the moving connection, it gave up on three
scripts that then added the appearance menu and the map's switch; today's rule waited for them.

## What this does not show

- **The slow connections are simulated.** In browserd's records of agents' browsing, 0.23% of 60,362 needed
  answers took over 2 s and 0.10% over 3 s, and no stretch looked like bad internet. The rows rest mostly on judgment
  ([../adaptive-wait/research/scenarios.md](../adaptive-wait/research/scenarios.md)).
- **1,591 of the 1,951 waits are of replayed recordings,** which give an answer at the time its last byte came, where
  browserd stops waiting at the first. So the contest's slow answers are too slow, and its cut-offs too many.
- **The contest's gain hangs on how many requests are lost.** On the 35 sites, with none lost the best rule costs 4.55
  against today's 4.76; with ten times as many, 6.59 against 8.99.
- **2 s is no special number.** At home the cut-offs between 1.9 and 2 s are one request of one site, in four sessions.
- **The order of the best rules is not settled.** The five with a 3 s to 10 s total lie within 0.1 of each other, too
  close to tell apart on 16 sites.
- **The overloaded computer rests on 13 answers** from 15 minutes of real overload. browserd's own calls hanging then
  had another cause, which no wait limit mends.
- **No agent has worked with these limits,** so what a cut-off wait costs an agent is the assumed 5 or 10 s.
