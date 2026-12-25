# steps

## Module TL;DR

How agents read browserd's step interface, tested with no browser: blind agents, each a fresh `claude -p` session on the
model and system prompt of the bench's everyday runs, see browserd's tools exactly as a checkout serves them and write
out the calls they would make for a scenario, a task and what its pages look like and do. No call runs: `stub.py` serves
the tool list and answers every call with "not run". The plans are then read for which steps agents reach for and why,
such as a wait no page needs. The first study is waiting and checking: the wait built into every action step, and the
steps that check the page or wait on it.

    python3 run.py <checkout> <label> [--scenarios 1-search,4-dashboard] [--k 3] [--jobs 5]
    python3 show.py <label> [scenario ...]     each session's plan, and any call it tried

## Directory Layout

    steps/
      run.py        runs k sessions per scenario against a checkout's tools; DATA, MODEL and SYSTEM
      served.py     prints the tools/list a checkout serves, built as browser.server.serve builds it
      stub.py       the stdio MCP server the sessions see: the tool list, and no call run
      show.py       prints a run's plans
      prompt.md     the brief every session gets above its scenario
      scenarios/    one task per file: what the person asked, the session and tab it starts with, its pages

    <data folder>/steps/   $BROWSERD_BENCH_DATA/steps, or ../../../browserd-bench/steps beside the repo
      <label>/             tools.json (the tool list the sessions saw), <scenario>-r<n>.jsonl (the stream-json
                           transcript of a session that ended in an answer; one cut off or ended in an error stays
                           <scenario>-r<n>.part and runs again)

## Core Abstractions & Shared Pieces

- **A scenario** starts after `session_start` and `tab_open` (session `s1`, tab `t1`), so a plan starts at the task.
  It gives the uids the agent would read from a snapshot, and says what each page does after an action, in what a
  person would see, so the agent can write every call without a result to read.
- `served.py` asks the checkout's chrome-devtools-mcp for the steps it lists, as the server does at start.

## Agent Gotchas & Invariants (⚠️)

- Keep the agents blind: `prompt.md` and the scenarios never say what a study looks for or which step to use; a
  scenario says what its pages do, not how the agent should wait for or check them.
- A tool description tuned on these scenarios cannot show that it works beyond them: test a rewrite on scenarios
  written after it too.
- Never commit run data: `tools.json` holds the checkout's own paths (the queue tool's outputs folder).
- The sessions run as the bench's do (`../bench/run.py`): only browserd's tools (`--tools ""`), no settings but the
  run folder's, which has none, and `SYSTEM` copied from the everyday suite (`bench/suites/everyday.py`) and its
  `wait-old` and `wait-new` arms (`bench/run.py`), both on the `everyday-bench` branch: change both together.
