# Pictures and thinking: what browserd can do about each

Pictures: yes, browserd can save. The 5.6 models leave out the `scale` option and so get full size; making half size the
default would save 0.70 to 0.98 cents a run on Sonnet 5.6 and 1.40 to 1.89 on Opus 5.6, and in 40 pictures I looked at,
half size held everything the agent took. Thinking: no. It rose by about 300 tokens a run on all three tools, so it is
the model, and it does not grow with pictures and hardly with text. The larger part of the output is the calls
themselves, and half of a browserd call's words are its fixed frame, the session and tab ids included.

Words used: **full** is a 1200x836 picture of the window (1,322 tokens), **half** is `scale: 0.5`, 600x418 (362 tokens).
**Beside text** means page text of the same page state came in the same reply. **Nothing taken** means no later step
used a point or a name that only the picture showed. Cents are list prices; ranges in brackets are 95%, from drawing the
tasks again. A Sonnet 5.6 run costs 15.6 cents, an Opus 5.6 run about 31.

## What browserd can take from this

| Idea | Worth at most, cents a run: Sonnet / Opus | How sure | Smallest test |
|---|---|---|---|
| 1. Half size when `scale` is left out; `scale: 1` asks for full | 0.98 (0.61 to 1.39) / 1.89 (1.29 to 2.52). If agents still ask for full wherever they took a point or a name: 0.70 / 1.40 | The price is **shown**. That nothing breaks is **likely** | 12 tasks that press off pictures (`web-app-records-05`, `-06`, `docs-sheets-05`, `-06`, `calendar-02`, `email-03`, `shop-filter-04`, `job-search-13`, `job-apply-08`, `price-compare-07`, `maps-places-01`, `catalog-to-draft-05`) x 3 on Sonnet: 36 runs. Watch passes, refused presses, pictures taken again larger |
| 2. Cut the line sent beside each picture from about 155 tokens to 30 | 0.25 / 0.65; only leaving out where the file is saved: 0.12 / 0.32 | **Shown** that no call named a saved picture in 342 runs | None beyond the runs for idea 1. Name the folder once, in the `session_start` reply |
| 1 and 2 together | 1.24 / 2.55, 8% of a run on both | as above | the same 36 runs |
| 3. No picture beside text when nothing would be taken from it | 1.00 (0.65 to 1.39) / 2.76 (1.98 to 3.58), after paying for the 7% that would be missed. With the rest at half size: 1.47 / 3.42 | **Likely** as a price, a **guess** that words make a model do it | The "one look, not two" wording test already planned. Overlaps idea 1: do not add them |
| 4. Drop the `session` argument from `queue`: the tab id already belongs to one session | 100 to 190 tokens on Sonnet, 75 to 145 on Opus: 0.14 to 0.27 / 0.21 to 0.41, and 0.5 to 0.9 seconds | **Likely**: the 113-token frame of a call is shown, this argument's share of it is not exact | Count one call's tokens with and without it (Anthropic's token counter, no run). Then a few runs with two sessions open |
| 5. Send only the part of the page that changed | 0.11 / 0.27 on top of half size | **Shown** to be small | Not worth one |

Seconds: pictures cost about 1 second a run, so ideas 1 to 3 save money, not time. On Haiku 5.5 all of a run's pictures
cost 0.04 cents: nothing to gain, nothing to lose.

## What the runs show

### Would half size have served? (40 pictures looked at in both sizes)

A script drew 46 full pictures at random (seed 29) out of the 533 that Sonnet 5.6 and Opus 5.6 asked browserd for, from
four piles by what was taken. I made half and one-third copies of each, looked at 40 of them at half and full size, and
at 32 at one third. For the 16 pressed ones I wrote down my own aim from the small copy before I saw where the agent had
pressed.

| Taken from it | Of the 533 | Looked at | Half served | Notes |
|---|---|---|---|---|
| A point to press or hover | 124 | 14 (all 16 aimed at) | all | On the 14 narrow targets my aim off the half copy was within 1 pixel of the agent's off the full one |
| A name no text had shown | 19 | 4 | all | Two were buttons of cookie notices; one, a time of day, was on neither size |
| Nothing, text beside it | 314 | 12 | all | |
| Nothing, no text beside it | 76 | 10 | all | One was a loading spinner on a blank page |

- **Small print is the one loss at half size.** Of about 60 small figures I read off half copies before seeing the full
  ones, 1 was wrong (an "options from" price in 12-pixel type; no agent used it).
- **One third is too small.** Aiming still worked (within 6 pixels sideways, 3 up or down), but about 8 of 24 small
  figures were wrong: a price, a pay range, a postcode, a product number, rating counts. It would save 1.31 / 2.68.
- These are one reader's eyes, and that reader is Opus 5.6. I aimed off the third first, so the half-size aims were not
  a fresh try. Three of the 16 aims were on nearly the same page. No target was under about 20 pixels high.

### Presses aimed off half and full pictures, from the runs (shown)

| browserd, four models | Presses | Refused by browserd | Landed on another thing | Pressed again close by |
|---|---|---|---|---|
| Off a full picture | 208 | 21 (10.1%) | 8 | 8 |
| Off a half picture | 223 | 24 (10.8%) | 7 | 5 |

- Where runs pressed the same named thing off both sizes, half-size presses fell a median of 1 pixel from the middle of
  the full-size ones, at worst 3 up or down (53 presses).
- 30 of the 49 refusals (4 were off sizes in between) say "nothing browserd could name", often for the same labels off
  both sizes. That is browserd's check, not the aim. I read all 49 messages: three look like true misses, two by 1 or 2
  pixels off a 0.7-size picture and one off a half one (Haiku). In four I cannot tell (three off half, one off full).
- After a smaller picture, agents took a larger one at once 4 times in 525 (earlier study). Halving pays as long as
  fewer than about 37% are taken again.
- Agents only partly pick the size on purpose: full in 75% / 71% of the pictures they pressed off (Sonnet / Opus), and
  still in 54% / 42% of those nothing was taken from.

### Which pictures were taken for nothing, by moment

| When | Sonnet 5.6: a run | nothing taken | cents | Opus 5.6: a run | nothing taken | cents |
|---|---|---|---|---|---|---|
| After an action, beside text | 1.44 | 83% | 0.73 | 2.39 | 81% | 2.24 |
| On opening a page, beside text | 0.69 | 86% | 0.34 | 1.40 | 84% | 1.14 |
| No action before it, beside text | 0.55 | 90% | 0.26 | 0.61 | 79% | 0.61 |
| After an action, alone | 0.95 | 64% | 0.49 | 0.54 | 79% | 0.44 |
| On opening a page, alone | 0.30 | 71% | 0.16 | 0.08 | 100% | 0.08 |
| No action before it, alone | 0.11 | 31% | 0.06 | 0.03 | 100% | 0.03 |
| browserd's own, after a refused press | 0.11 | not judged | 0.03 | 0.03 | not judged | 0.01 |

Cents hold the picture, its line and the step the agent wrote for it. What dropping the "nothing taken" ones beside text
saves, missed ones charged: after an action 0.54 / 1.55, on opening 0.26 / 0.78, no action before 0.20 / 0.43. A picture
that came **alone** should be halved, not dropped: the page text that would replace it runs to about 1,300 tokens, more
than three half pictures.

### Tokens and shape

A picture costs one token for each square of 28 pixels it touches, rounded up both ways (Anthropic's rule), plus 32
measured here. File type and quality change bytes, not tokens.

| Scale of 1200x836 | 1 | 0.7 | 0.6 | 0.5 | 0.4667 (560x390) | 0.4 | 0.3333 |
|---|---|---|---|---|---|---|---|
| Tokens | 1,322 | 662 | 500 | 362 | 312 | 248 | 182 |
| Paid squares filled | 99% | 99% | 99% | 97% | 99% | 95% | 95% |

The shape is already good. The one step near half size worth knowing is 0.4667, 50 tokens less: 0.09 / 0.22 cents a run
if every picture were half. Larger windows cost more: 1728x1000 is 2,264 full and 590 at half.

**Only the changed part?** Of 247 (Sonnet) and 314 (Opus) pictures after an action that followed another of the same
tab, the box round everything that changed filled over three quarters of the window in 61%, and under a quarter in 13%
and 14%. The next press was inside the box 119 of 125 times, so a crop would be safe, but it saves little. A picture of
one element could not be judged: browserd returns only a file name for those, and agents asked once.

### Thinking (shown, except where marked)

The transcripts hold no thinking text, but each thought carries a sealed copy whose length gives its tokens (fit against
each run's true total: R2 0.97 to 0.99).

| Tokens a run, Sonnet 5.5 to 5.6 | browserd | Playwright MCP | Claude in Chrome |
|---|---|---|---|
| Thinking | 221 to 560, +339 (+252 to +434) | 248 to 537, +289 (+208 to +376) | 257 to 538, +280 (+198 to +370) |
| Everything else written | 2,277 to 2,307, +30 (-166 to +220) | 2,398 to 2,263, -134 (-386 to +130) | 3,715 to 3,123, -591 (-965 to -243) |

| Sonnet 5.6, thinking tokens in a request that had just got | browserd | Playwright MCP | Claude in Chrome |
|---|---|---|---|
| the task (first request) | 0 | 0 | 0 |
| a picture only | 23 | 36 | 38 |
| page text only | 91 | 66 | 68 |
| both | 70 | 70 | 54 |
| its last reply, before writing the answer | 140 | 143 | 110 |

- **There is no first plan.** Thought comes after a look and before the answer. The answer alone is 114 of browserd's
  339 extra tokens.
- **More looks, not longer ones.** On browserd each page state that comes back adds 29 tokens (17 to 45). 1,000 more
  tokens of page text add 2 (-2 to +6), one more picture -14 (-31 to +1).
- After a look the new model thinks more often (38% to 70% of the time on browserd) and longer (79 to 119 tokens). It
  also thinks more often on the other two.
- Opus 5.6 thinks little: 170, 154 and 158 tokens a run. All of browserd's thinking costs about 0.7 cents a run on
  Sonnet, 0.5 on Opus.

### The agent's own words

| Sonnet 5.6 on browserd, output a run | Tokens | |
|---|---|---|
| Fixed frame of the calls | 959 | 113 to 116 for a `queue` before its first step; two thirds of that is `session`, `tab` and `steps` with their wrapping (likely) |
| Thinking | 560 | |
| Final answer | 421 | the same on all three tools |
| Values: addresses, search patterns, typed text | 339 | about 0.56 a character |
| Step names | 319 | 14 a step, 22.6 steps a run |
| Scripts | 242 | Playwright's agents write about 690. Option names and element ids: 25 more |

- The ids and frame cost because each argument is wrapped anew in each call. One short argument measured 24 to 32 tokens
  on Playwright (14 to 24 by a fit over runs) and at most 7 on Claude in Chrome, so idea 4 has a wide range.
- 80% of Sonnet's queues and 66% of Opus's go to the tab of the call before. A `tab` that could be left out would be
  worth about as much as `session`, at the risk of acting on the wrong tab. I would not do it.
- The step lists are not long: 2.8 steps a call on Sonnet, 3.5 on Opus. Step names 5 tokens shorter would save about
  0.15 cents (a guess).

### Time

| Seconds, browserd | Sonnet 5.6 | Opus 5.6 |
|---|---|---|
| Taking a run's pictures | 0.5 | 0.6 |
| Model reading them | 0.1 | 0.2 |
| Writing the steps that ask for them (estimate) | 0.4 | 0.6 |
| Model reading all new page text | 0.1 | 0.2 |
| Thinking | 4.1 | 1.5 |
| Writing calls and the answer | 10.8 | 14.0 |

Reading is almost free in time; writing is not: 100 tokens of calls take 0.48 seconds on Sonnet and 0.64 on Opus, and
each request 0.7 more whatever it holds. A picture costs Claude in Chrome far more time, in the waits its agents put
before it.

## What did not hold up

- **"Thinking is something browserd causes"**: no. All three tools rose alike. **"More to look at means more
  thinking"**: only by the number of looks.
- **"Pictures slow a run"**: about 1 second of 40. **"Crop to what changed"**: most actions change something across most
  of the window.
- The 0.37 cents put down to thinking is all output. Thinking is 0.34 of it, and about 0.10 more when it is read back
  from the cache.

## Still open

- Whether 5.6 models, given half by default, ask for full too often. The break-even is about one in three.
- Aiming at things under about 16 pixels, for which browserd's own text asks for full size. None was in my sample, so
  that advice is neither confirmed nor refuted.
- Pictures that hold the only copy of a small figure: at most 12 of 228 runs wrote a number no text held (earlier
  study), some of them already read off half pictures.
- The false refusals: 11 of Sonnet's 13 refused presses said "nothing browserd could name" of words the agent read on
  screen ("Add a comment", "Show results", "Archive"). Over all four models 10 of 30 such presses were repeated at the
  same spot without the check and went through. Under 0.1 cents a run, but each costs a request.
- Every saving here is a price put on stored runs. No changed browserd was run.

## Where the numbers come from

- browserd: `2026-12-24_19-35-03_86adc34` (Sonnet 5.5), `2026-12-26_00-59-18_ec9178d` (Sonnet 5.6),
  `2026-12-26_07-17-13_ec9178d` (Opus 5.6), `2026-12-26_04-10-08_ec9178d` (Haiku 5.5). Playwright MCP and Claude in
  Chrome: their batches of the same two dates. 38 tasks x 3 runs a batch (`account-chores-04` and `listings-filter-07`
  left out); files written after 12-26 were not read.
- Scripts, in the data folder under `analysis-2026-12-29/pictures-and-thinking/`: `pics.py` (one row a picture),
  `sample.py`, `blind.py`, `aimed.py`, `aim_spread.py`, `number.py`, `crop.py`, `shape.py`, `times.py`, `calib.py`,
  `think.py`, `think_grow.py`, `words.py`, `ids.py`, `param.py`, `seconds.py`, `more.py`.
