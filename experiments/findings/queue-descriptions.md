# Findings: clearer tool descriptions, and thinking per turn

Run 2026-09-26, to test whether simpler, clearer tool descriptions make an agent think less per turn. browserd's main
tool, the queue, takes a list of steps (click, fill, navigate_page) and runs them on one tab.

**Result:** they did not. The text in use and the three rewrites that ran came to 132 to 135 hidden output tokens per
model call (median). Thinking falls on the calls that read a page, not on the first one, which has just read the tool
text. Three sentences the rewrites cut, two of them called jargon by reviewers, were most likely what kept agents from
calling a step's name as a tool.

**How it was measured:** nine reviewers, each a Sonnet 5 agent that saw only the tool list and three tasks, said what
confused them, in three rounds that made v1, v2 and v3. Then 24 MCP-Universe tasks ran twice per version (not v1 or v2)
with `claude -p` on Sonnet 5. Hidden output, an estimate of thinking, is the run's output tokens less its visible text
and tool arguments, at 3.5 characters a token.

| 48 runs per version | in use | v3 | v4 | v5 |
|---|---|---|---|---|
| passed | 28 | 27 | 28 | 27 |
| hidden output per call, median | 133 | 135 | 133 | 132 |
| tool errors | 16 | 27 | 15 | 19 |
| step names called as tools | 1 | 7 | 9 | 1 |
| wait / wait_for steps | 47 / 5 | 28 / 30 | 12 / 0 | 20 / 14 |

## What the rewrites broke, and why

- **Step names called as tools.** v3 and v4 lacked three sentences of the queue's description, the only text there
  saying that the listed functions are steps: "Never pass pageId: the tab chooses the page", "The steps argument's
  description lists every tool a step may name", and one on when a step reports success. Agents then called
  `navigate_page` and others by themselves. v5 put the first two back and added that steps "are never tools to call by
  themselves". The run does not show which of these fixed it, so browserd keeps all three.
- **Waiting.** Naming `wait_for` "for text to appear" took it from 5 steps to 30, several of them 30 s timeouts. Cutting
  the guidance on `wait` took that step from 47 to 20 by v5. The shipped text put the guidance back.
- **Why reviewers missed it:** a reader of the text alone cannot see what a sentence prevents. Before cutting one, look
  up in git why it was added.

## Caveats

- 48 runs cannot show a small difference. v5's total cost was 7% lower, but it was cheaper in only 26 of 48 pairs;
  showing 7% takes about 400 to 660 pairs. A task's two runs differ up to fourfold in time and cost.
- v4 and v5 ran after the text in use, not beside it, on live sites.
- The shipped text is v5 with corrections made after the runs, which were not measured. It has changed since.

The full version: `git show ec9178d:experiments/findings/queue-descriptions.md`.
