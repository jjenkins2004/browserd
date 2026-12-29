# What 351 agents said about three changes

**Half-size pictures: yes. The shorter print: yes, without its "as before" rule and with the menu marks and headings
given back. A words-only read: no, not on top of the shorter print.**

On 2026-12-29 the 351 benchmark agents that had used browserd on 2026-12-26 (117 each on Sonnet 5.6, Opus 5.6 and Haiku
5.5; not `account-chores-04`) were woken and asked. Their sessions had not been saved, so each was rebuilt from its
transcript, pictures and thinking included, and opened again with a browserd that refuses every call. Each was shown its
own pictures at half size, one of its own page reads in the new print, and a page it had read as plain words. An agent
with none of its own got another agent's.

What an agent says is not a fact, so four analysis agents read every answer, one part each, and checked the claims
against the pages. Cents are replay of stored runs. "S / O / H" is Sonnet, Opus and Haiku.

## The count

| Agents | Sonnet 5.6 | Opus 5.6 | Haiku 5.5 |
|---|---|---|---|
| Half size by default: good, bad, no difference | 107, 8, 2 | 117, 0, 0 | 78, 39, 0 |
| Prefer the shorter print | 112 of 117 | 105 of 117 | 78 of 115 |
| It gives the same information, less | 106, 11 | 87, 30 | 59, 56 |
| A words-only read is useful: yes, a little, no | 15, 101, 1 | 26, 91, 0 | 5, 111, 1 |
| Would have used it for none of their own reads | 54 | 58 | 33 |

(Two Haiku answers were not valid JSON. They were read as text and are in the first and last two rows.)

## Half-size pictures

- **Still there in 412 of 424 pictures** that Sonnet and Opus had taken something from. Really lost: a green percentage
  on a blue button, which every agent also had as text; pale chart-axis numbers nobody used; and a few aims where 1 or 2
  pixels decide (a calendar drag, a column's edge).
- **Agents who had seen the full picture may answer from memory, so fresh ones were quizzed too:** 94 pictures, 8
  questions each, off the half and the full copy. Right at half and full: Sonnet 98.9% and 99.6%, Opus 99.7% and 100%,
  Haiku 91.1% and 90.3%.
- **Haiku's 39 "bad" are nearly always about small text.** In 5 of the 39 the size had cost something. Apart from those,
  16 of all 117 Haiku agents read the tool text's "no scale to read small text or aim at anything under about 16 CSS
  pixels" as a limit for text.
- **222 of 234 Sonnet and Opus agents warn that a point read off a half picture must be doubled.** In 271 real presses
  and hovers off smaller pictures nobody forgot. `click_at` stays as it is.

## The shorter print

| Mark or loss | What the check found | So |
|---|---|---|
| "(24 as before)" in place of lines already shown | 75 of the 76 agents shown it stopped at it. It hid a fill that had failed, two Submit buttons and fields that had to stay empty. Alone it saves 0.34 / 0.50 cents, and one extra look every two to six runs eats that | left out |
| `expandable` and `haspopup` gone | 149 agents (35 / 71 / 43) miss them, and all are right: a press opens a menu | given back |
| Headings under a cut | 26 agents, all right: 40 became 0 to 8 on shops | the first 20 given back |
| A link whose address was left out | 132 stopped, most reading "it has none". 92% of such links have one | `url=1_49` for the same address as line 1_49, `url="#main"` for a place on the page |
| "…12", lines left out by a search | In 576 of 1,908 places it hid a line the search did match | counts only what did not match |
| A bare quoted line | 23 Haiku agents took it for a possible button. All 49 checked are plain text | said in the tool text |
| `checked`, `disabled`, `value` gone | 32 Haiku agents say so. In no pair did a printed line lose one | nothing to do |

- With these changes the print takes 39% / 38% / 42% off page reads, not 47% / 45% / 50%, and saves about 2.6 cents on
  Sonnet and 4.2 on Opus by replay.
- By one agent's judgement 80 of the 99 who say "less" (the two answers read as text included) would have nothing that
  matters left to name in a design that also gave back heading levels and where a title ends. The print that was built
  does not.
- The first design also stopped 9 of 484 cut reads, all 9 of them searches, earlier than today's print does.

## A words-only read

- Had each agent swapped the reads it named, it would save 0.8 / 1.3 cents a run over today's print, but only 0.08
  (-0.07 to 0.25) and 0.26 (-0.05 to 0.61) over the shorter print. On Haiku nothing.
- Sonnet and Opus choose well looking back: 5 and 0 of the reads they named had needed a uid. Haiku 35 of 172.
- Agents who said "a little" mean: the next step was a press, or a search was smaller already.

## Found on the way, not fixed

| Fault or idea | Evidence |
|---|---|
| **`after` skips lines.** `_after` in `browser/steps/steps.py` places a line by the first line with its uid, and a page can give many pieces of text one uid | Read in the code. 40 of 150 reads with `after` lost lines, mostly icons, some words |
| **`fill` says "Successfully filled out" for a box that did not take the text** | Two agents' runs (`long-forms-01`, `job-apply-07`) |
| **A search finds a label and not the value beside it:** "Nov 2026:" without the 4.0 | 6 of 7 searches on one page. Printing the two lines after a short label costs about 0.1 cents a run |
| An open dialog can fall below the cut | 8 cases checked, in both prints |

## Where the numbers come from

`<data folder>/analysis-2026-12-29/ask-the-agents/`: `ask.py` (the wake-up and the exact questions), `blind.py` (the
quiz), `answers/`, and one folder a part in `coded/`, each with its `findings.md`. Asking them cost 58 dollars at list
prices, the quiz 8.
