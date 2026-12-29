# What a page read holds, and how to print it shorter

Page reads cost 6.9 cents of a 15.7 cent Sonnet 5.6 run and 11.6 of a 30.2 cent Opus 5.6 run. The new models take more
of them, not longer ones. Eleven small rules for how a read is printed would save about 2.5 cents a run on Sonnet and 4
on Opus, by replay of the stored runs. No run has tested any of them.

One agent counted the reading, another the rules. The totals and five of the rules were counted again and agreed. "Whole
read" is `take_snapshot` with no option.

## Why agents read more

| Characters of reply text a run | Sonnet 5.5 | Sonnet 5.6 | Opus 5.6 | Haiku 5.5 |
|---|---|---|---|---|
| Whole reads | 9,101 | 16,339 | 13,445 | 12,589 |
| Searches (`find`) | 8,738 | 11,552 | 9,651 | 13,809 |
| Reads of a part (`under`, `after`) | 1,776 | 3,731 | 3,943 | 2,290 |
| Scripts | 4,310 | 3,267 | 8,967 | 7,179 |
| The line beside each picture | 737 | 1,269 | 1,598 | 711 |
| Everything else | 1,837 | 1,842 | 1,844 | 1,990 |
| **All** | **26,499** | **38,001** | **39,447** | **38,568** |

- **More reads, not bigger ones.** A whole read was 7,107 characters and is 6,950. There are 2.35 a run instead of 1.28.
- **The same pages.** Different pages explain about 1% of the rise. 84% is pages read more often, or read as text where
  the old model used a script or a picture.
- **The first look is what changed most:** a script as the first look at a page fell from 27% to 8% of page loads. An
  old script returned about 1,750 characters, a whole read returns about 7,000.
- **Checks after an action came second:** whole reads after a click, typing or a key rose from 19 to 71 in the batch.
- **Searches did not get much broader.** On the same pages the new patterns return 6 to 7% more. The rest is that they
  are used on bigger pages. A few did go wrong: a pattern with `%` or `Department` in it matched addresses and returned
  10,600 characters where 560 to 700 were enough.
- A search that came up short is not a cause: 1 of 268 whole reads followed one.
- Playwright MCP's agents read more as well: whole snapshots 0.57 to 1.19 a run on Sonnet.

## How much of it is used

- About 10% of a whole read's characters leave a trace in what the agent does next, on every model. Counting the three
  lines around each used one, 30 to 34%.
- At least 28% is site header, navigation, side panels, footer, cookie and sign-in lines. Another 13% repeats a line
  already in the same read.
- 18.6% of the page lines an agent reads had already been shown to it earlier in the run.
- On shops most of the first 10,000 characters are header and filters. Amazon's hold no product at all, Walmart's first
  product starts at about 5,200.

| Share of a read's characters | Sonnet 5.6 |
|---|---|
| Visible words | 37% |
| Addresses | 19% |
| uids | 10% |
| Roles | 8% |
| The "(12 lines left out by find)" lines | 5% |
| The note after a cut, with its headings | 5% |
| Indents and line breaks | 5% |
| Values and descriptions | 4% |
| The header line | 4% |
| States and other attributes | 3% |

browserd's read is not bulky next to Playwright MCP's: over 46 pages both read whole, the median page takes 0.73 of
Playwright's tokens, and would take 0.48 in the shorter form below.

## The eleven rules

Every one keeps the same lines of the page in view. "Hurt" counts the runs, of 117, where something the agent used later
would no longer have been shown.

| Rule | Saves alone, Sonnet / Opus, cents | Hurt |
|---|---|---|
| Do not print text inside a link or button that repeats its name | 0.65 / 0.96 | 1 / 1 |
| In whole reads, print only lines that changed since the last read of that tab | 0.28 / 0.34 | 0 / 0 |
| Path only for addresses on the page's own site | 0.31 / 0.51 | 0 / 0 |
| `find` does not match the address part of a line | 0.31 / 0.30 | 1 / 3 |
| No addresses of images | 0.28 / 0.53 | 0 / 0 |
| "…12" in place of "(12 lines left out by find)" | 0.27 / 0.41 | 0 / 0 |
| Short header: no echo of the pattern, file name without its folder | 0.27 / 0.49 | 0 / 0 |
| Leave out states that say little (focusable, haspopup, level) | 0.20 / 0.31 | 0 / 0 |
| An address printed once a read | 0.20 / 0.30 | 0 / 0 |
| 20 headings in the note after a cut, not 40 | 0.13 / 0.24 | 0 / 0 |
| No address on links to the page itself | 0.13 / 0.19 | 0 / 0 |

They overlap, so they do not add up. Together:

| Cents a run | Sonnet 5.6 | Opus 5.6 | Haiku 5.5 |
|---|---|---|---|
| Today | 15.59 | 30.95 | 1.26 |
| The nine rules of form (without `find` and changed lines) | 13.54 | 27.28 | |
| All eleven | **13.12** | **26.84** | 1.08 |
| All eleven, but the 10,000-character cut counted on the shorter form | 13.98 | 28.07 | |
| Playwright MCP | 15.78 | 32.16 | 2.09 |

The eleven would have hurt 2 runs of 117 on Sonnet and 4 on Opus. Half the saving sits in 10 tasks, led by
`price-compare-07`, `shop-filter-04` and `price-compare-03`.

**When building them**
- Keep counting the 10,000-character cut on today's long form. Counted on the shorter one, more of each long page comes
  in and a third of the saving is gone.
- Run `find` on today's full line. Agents search for roles and uids too.
- Keep the label beside a checkbox or radio. In LinkedIn's filter the click on the checkbox failed in all 5 runs that
  tried it, and the label worked.
- "Only changed lines" belongs in whole reads alone. In a search the agent asked for those very lines.
- The saved page's folder has to be told once, for example by `session_start`, if the header drops it.

## What does not pay

- **Cutting whole reads shorter.** A 5,000-character limit hides something the agent used in 47 of 117 Sonnet runs, and
  the extra reads eat the saving (-0.10 cents). At 8,000 it is -0.04.
- **Folding navigation and footer, dropping every address, folding repeated rows.** They look like 0.5 to 1.4 cents
  until the harm is counted, then 0.2 or 0.3.
- **Cutting every read at 3,000** still comes out 1.2 cents ahead on paper, but hides something used in 79 of 117 runs.
- **Dropping image lines** adds only 0.07 cents beside the other rules, and one run answered from ratings that stood
  only there.

[`first-look.md`](first-look.md) turns these rules into five steps to build, worth 3.1 / 5.0 cents, and closes a hole in
one of them: text inside a link may be dropped only when the link itself is printed.

## Where the numbers come from

`<data folder>/analysis-2026-12-26/reading-why` and `reading-cuts` (`sh run_all.sh` makes every figure again; `harm.tsv`
names the runs a rule would have hurt). The replay rebuilt 2,594 of 2,615 stored reads character for character. It holds
what the agents did fixed, so shorter text could still bring more reads, or fewer.
