# The new models' habit: looking both ways, and reading wide

Sonnet 5.6 and Opus 5.6 ask browserd for a page's text and a picture of it in the same reply, and read whole pages about
twice as often. Sonnet 5.5 took one look and kept it narrow. It is the models' own habit, not Claude Code's and mostly
not browserd's wording, and the second look almost never helps.

"Page state" is a page between two actions. "Whole read" is `take_snapshot` with no option, about 7,000 characters.
"Agent" marks a count that one analysis agent made and nobody repeated.

## What it looks like

| browserd, a run | Sonnet 5.5 | Sonnet 5.6 | Opus 5.6 | Haiku 5.5 |
|---|---|---|---|---|
| Page states looked at | 6.4 | 6.8 | 6.9 | 8.3 |
| Of those, with text and a picture | 0.6 | 2.7 | 4.0 | 1.0 |
| Whole reads | 1.3 | 2.4 | 2.0 | 1.7 |
| Pictures | 2.5 | 4.2 | 5.1 | 2.3 |
| Pictures at full size | 0.7 | 2.4 | 2.3 | 0.6 |
| Requests to the model | 9.7 | 9.1 | 7.4 | 14.7 |
| Second and third looks at the same page state, as planned | 0.4 | 3.2 | 5.9 | 0.8 |
| Share of `tab_open` calls that take a picture | 3% | 42% | 56% | 3% |

- **The runs part at the first page.** In 90 of 108 pairs of an old and a new run of the same task, the call that opens
  the first page already differs. Two runs of the same model differ there in 13 or 14 of 36 (agent).
- **Both looks are planned together,** before either is seen, so nothing on the page prompts the second one. Of whole
  reads, 93% are planned in the call that loads or changes the page (agent).
- **The new model writes nothing between its calls** and its thinking is stored empty, so no run says why it looks.
- `dashboards-02` is the clearest case: the same 4 requests and the same answer, for 2.5 cents before and 8.0 now
  (agent, median runs).

## Is it the model or Claude Code?

Both changed between the two nights: Sonnet 5.5 to 5.6 and Claude Code 2.1.285 to 2.1.352. The evidence is for the
model. One agent put it at about 95% sure for the double look and 85% for the wider reading.

- **Haiku 5.5 ran on the new Claude Code and does not do it.** That alone is weak, since Haiku is another model.
- **Sonnet 5.5 kept its old habits on a nearly new Claude Code.** In 301 everyday sessions on 2.1.345, 25% of its
  requests with a picture also read the page, by snapshot or script. In the benchmark it is 14% for Sonnet 5.5 and 77%
  for Sonnet 5.6 (agent).
- **Others see it on other tools.** A company that sells a competing browser tool measured page text per command rising
  from about 1,900 to 3,300 characters from Sonnet 5.5 to 5.6 on three tools, saved work checked again in 9 of 12 runs
  against 1 of 12, and cost per passed run up 28% ([its
  post](https://lite.ego.app/article/claude-sonnet-5-6-vs-sonnet-5-5-browser-use-benchmark), one run a task).
- **Anthropic says as much.** Opus 5.6 reads sources deeply and does "more to check its work"
  ([announcement](https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6)). Its guides say Sonnet 5.6 can use more
  tokens on the same task, and that Opus 5.6 can read more than a task needs. Nobody was found who describes text and
  picture together.
- **Effort is an unlikely cause.** The API's default fell from high to medium, which should mean fewer checks. Claude
  Code very probably sent medium for all four models (agent).

Not settled: nobody has run Sonnet 5.5 on 2.1.352. Claude Code also sends the 5.6 models a text of their own, which says
nothing about reading pages (agent). Whether an agent takes a picture at all depends on the page and the setting:
[`habit-switch.md`](habit-switch.md).

## Is browserd's own text to blame?

Mostly not: it explains 0.2 to 0.6 of the 3.9 cents (agent).

- **The new model does not obey more.** Looks our text asks for rose by -2 to +13 points. Looks nothing asks for rose by
  28 to 39: a picture on opening a tab, after a page load, after an ordinary action, and page text beside a picture.
  Reading after an action, which our text offers, rose by 19.
- **It follows the saving advice less.** Narrowed page reads went from 72% to 60%, half-size pictures from 60% to 41%,
  and scripts in place of a page read from 27% to 14%.
- **Three habits rose on all three tools,** whatever their text says: fewer scripts as the first look, more pictures,
  and pictures together with words. Only browserd's page reads after an action rose alone.
- **What our text does do** is give two separate orders, "end the queue with take_snapshot" after a page load and "end
  the queue with take_screenshot" after a press by pixels. It never says to choose. The old model kept the two apart.
  The new ones do both, whichever way they acted. Whether the two orders cause that is likely but not shown.
- **A second look costs no extra request in a queue,** so nothing holds it back.

## Do agents need both?

- **The text half has a use.** On browserd agents press by uid, which only the text gives: 78% of first presses after a
  double look on Sonnet, 71% on Opus (agent).
- **The picture half mostly has none.** Nothing the agent did next could be traced to it in 86% (Sonnet) and 81% (Opus)
  of double looks. After text alone, agents went back for a picture 5% and 2% of the time. It would have to be missed
  about half the time to pay for itself (agent).
- **Needing uids does not explain the picture.** Double looks are as common before the final answer as before a press by
  uid, and on Playwright MCP, where a picture cannot be used to press, they are 8% and 21% of looks against browserd's
  32% and 54% (agent).
- When a picture did matter (7 of 96 pictures that looked unused, plus a few answers): a page still loading, a "Not
  Found" behind an empty search, a banner the search left out, rows of a Google Sheet, a number drawn in a chart.

## Did the extra looks buy the passes?

No sign of it (agent). browserd went from 112 to 120 passes of 120, but Sonnet 5.5 passed 116 and 115 in its two other
batches that day.

- 12 of the 17 failed old runs were read; the other 5 belong to a task whose transcripts stay closed. 7 had nothing to
  do with looking, 3 needed one narrow read or a one-line check, 2 are maybes. None needed a picture, a whole read or
  both looks.
- 24 of 365 looks after an action caught a mistake on Sonnet 5.6, 19 of 344 on Opus 5.6. All 21 mistakes caught by a
  double look were in the text too.
- Runs with more double looks did not pass more and did not need fewer requests.

| Look | Keep it? | Cents a run if cut, Sonnet / Opus |
|---|---|---|
| One look after an action, text or picture | Yes | |
| The whole read of a form just filled in (6 of 6 caught a mistake on Sonnet) | Yes | |
| Reading saved data or a row count back | Yes, and nearly free | |
| Another look after a search that found nothing | Yes | |
| A picture beside text of the same page state | No | 0.92 / 2.55 |
| A whole read after any other action | Mostly no | at most 0.61 / 0.94 |

## Double looks on the three tools

| Agent's count | browserd Sonnet 5.6 | Opus 5.6 | Playwright Sonnet 5.6 | Opus 5.6 | Claude in Chrome Sonnet 5.6 | Opus 5.6 |
|---|---|---|---|---|---|---|
| Looks a run | 8.5 | 8.0 | 7.0 | 6.3 | 9.2 | 8.3 |
| Double looks a run | 2.68 | 4.31 | 0.56 | 1.31 | 0.97 | 2.29 |
| Tokens a look | 2,511 | 2,771 | 2,553 | 3,090 | 1,390 | 1,867 |
| Cents a run in double looks | 3.56 | 11.65 | 0.90 | 4.48 | 1.24 | 5.98 |

The 3.56 and 11.65 count the text that would have been read anyway. Taking one look where the old model took one would
save about 1.1 cents on Sonnet and 3.4 on Opus, after paying for the second looks then needed.

## Corrections to what was said along the way

- "The agent looks at as many page states as before, 8.6 and 8.5" is wrong. It counted a page twice when its text and
  its picture came in two replies. It is 6.4 and 6.8.
- "Page reads after an action fell from 60% to 43% when the wording changed on 2026-12-24" is really 56% to 42%, and
  about half of that comes from the new step list.
- "Claude in Chrome is spared because pictures are cheap" is wrong: its picture bill rose most of the three.
- "A picture got dearer, 664 to 1,006 tokens" is wrong: a picture of a given size costs the same, but more of them are
  full size.

## Where the numbers come from

`../looks.py` for the first table. The agents' notes are in `<data folder>/analysis-2026-12-29/`: `double-look`,
`tool-text`, `model-or-harness`, `bought-anything`, `side-by-side`, `habit-research`; and in `analysis-2026-12-26/`:
`reading-why`, `screenshots`.
