# adaptive-wait

## Module TL;DR

Looks for wait limits that fit the connection and the computer: how long one unanswered request may hold browserd's
wait after an action, how long the whole wait may take, and how long the page must be still. Real waits of the
everyday benchmark are rewritten as they would have gone on five kinds of internet and on an overloaded computer, and
formulas for the limits are scored on them. What came out, and why no limit was taken from it, is in
`../findings/adaptive-wait.md`. Nothing here is in browserd.

## Directory Layout

    adaptive-wait/
      cases.py          the benchmark's step records as cases: each wait's requests, page changes and navigations
      connections.json  the six connections, in ms and bytes per ms
      labels.json       which requests a page needs: regular expressions on host and path, the first that fits decides
      network.py        a case rewritten for a connection
      judge.py          browserd's wait run over a case with a formula's limits, and against what the page needed
      contest.py        builds the rewritten cases, scores formulas on them and prints the table
      formulas/         a file per family of formulas; finalists.py holds the best of each beside the fixed limits
        still.py        the rules for the pause; it scores itself
      research/         why requests on one page differ on bad Wi-Fi, the sources of connections.json, and how other
                        systems set their timeouts
      lab/              recorded pages loaded in a real Chrome with chosen answers delayed, which gave network.py its
                        rule for what a page does later when an answer comes later
      live/             record.py records real sites on a slowed Chrome; score.py ends those recordings by each finalist

## Core Abstractions & Shared Pieces

- **A formula** is a `judge.Today` with some of its methods replaced: how long one open request may hold the wait, how
  long the whole wait may take, and how long the page must be still. A fresh one starts each wait with a `judge.History`
  and hears each answer as it comes; it may use nothing else about the case. Its times are ms from the action's end, and
  `silent` is how long the page has neither changed nor had an answer.
- **`judge.History`** is what a wait starts out knowing: the answers of the tab's earlier waits (`earlier`, at below 0)
  and of other tabs (`elsewhere`), the places this tab asked without an answer (`unanswered`), and how soon the page
  changed after an answer (`reactions`).
- **What a page does later** (`network.Page`): what the HTML asks for waits for the HTML; everything after waits for the
  last script or stylesheet the HTML asked for. In a wait without a new page, an event waits for the last answer if that
  came within `REACTS` ms before it.
- **Cost** is in seconds a session: the time waited, plus `NEEDED_CUT` for a wait cut off with a needed request or a
  navigation open, plus `OTHER_CUT` for any other cut-off wait; averaged by site, then over the connections.
- **Needed or not** was labelled before any formula was scored. A request `labels.json` is unsure of counts as needed.
- **`tune` and `check`** are the two parts of the sites (`contest.held_back`). Formulas are made on `tune` alone;
  `--check` is for the last comparison.

## Agent Gotchas & Invariants (⚠️)

- The data (`cases.DATA`) stays outside the repo: it holds recorded pages and answers. `cases.py` reads the benchmark
  night's step records, then `contest.py build` writes what every score is made from. Run both after a change to
  `cases.py`, and the second after one to `network.py`, `connections.json`, `judge.py` or `labels.json`.
- `contest.py` scores a wait that takes under `EASY` ms with no limit once, for all formulas, so it holds only for
  limits over `EASY`, and not for a formula that changes the pause.
- A request keeps its recorded time, and the connection changes it only by how it differs from the recordings' own. A
  connection like that one must give the recorded waits back exactly; check that after any change to `network.py`.
- The records cut addresses to host and path, so which requests the real wait skipped as repeats is worked out from
  how it ended (`cases.match_ending`).
- `lab/slowload.py` and `lab/step.py` need a checkout of the `everyday-bench` branch in `BROWSERD_EVERYDAY`; the replay
  code is not on this one.
- `lost`, most lengths of spells and most rates of freezes in `connections.json` are judgment, not measurement
  (`research/scenarios.md`).
