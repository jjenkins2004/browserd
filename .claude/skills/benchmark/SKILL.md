---
name: benchmark
description: Rerun browserd's retired public benchmarks against Playwright MCP, chrome-devtools-mcp and Claude in Chrome (MCP-Universe, FormFactory, botwall, and more) and score them. Use when asked to rerun those benchmarks or compare browser MCP servers on them; never to measure a browserd change, which is the everyday suite's job (bench/README.md).
---

# Rerun the retired benchmarks

`bench/README.md` (the runner, the arms and the rules) and `bench/retired/README.md` (these suites and their scoring)
are the contract. Read them first. These are the steps, in order. `<data>` is the data folder, `../browserd-bench`
beside the repo unless `$BROWSERD_BENCH_DATA` says otherwise. `python` is Python 3: `python3` where `python` is not on
PATH.

## 1. Before anything

- Run one batch at a time: `run.py` checks neither memory nor other `claude -p` batches, and other agents on browserd
  (a batch of job applications, say) load the same machine.
- Never restart the main server on 9230. Never delete a run: set it aside in `<data>/_invalid/`.
- Look in `<data>/results/` first: what already has a result is not run again (`bench/README.md`, "Results").
- Ask the user which suites and arms, and say the cost first. On 2026-09-29 (`final2`), MCP-Universe cost $0.45 a run
  on average ($0.33 Playwright to $0.68 agent-browser; $87 for 4 arms × 48 runs), FormFactory $0.47 a form ($0.19
  browserd to $1.21 agent-browser; $95 for 4 arms × 50) and WebGames $0.65 a run ($0.56 Playwright to $0.77
  agent-browser; $133 for 4 arms × 51); MCP-Universe and FormFactory about 70 to 80 minutes each for 4
  arms, 2 runs at a time, WebGames about 2.5 hours; one at a time, as now, allow about twice that.

## 2. Set up (once, and after a pull)

- `python bench/retired/setup.py` fills the data folder; it skips what is there.
- `npm ci` in the repo root, for the devtools arm. The playwright, devtools and claudechrome arms run on the main
  server's profiles lt-capex, lt-parks and lt-trip (`bench/README.md`, "An arm"): their Chromes running,
  lt-trip's signed in to the Claude extension, its device id in the long-tasks data folder's `claude-devices.json`.

## 3. To run a commit other than the main server's, serve it (the `next` arm, named in place of `browserd`)

- Use a worktree of its own, never the main checkout (`nextserver.py` refuses one):
  - an existing bench worktree: `git -C <tree> switch --detach <commit>`;
  - or a new one: `git worktree add ../browserd-bench-tree <commit>`, then link its `node_modules` to the main
    checkout's (its browserd runs chrome-devtools-mcp from there): `ln -s "$PWD/node_modules"
    ../browserd-bench-tree/node_modules`, or on Windows `mklink /J ..\browserd-bench-tree\node_modules node_modules`.
    Before removing such a worktree, remove that link alone (`rm` the link, `rmdir` the junction): a recursive delete
    goes through it and empties the main checkout's `node_modules`. Then once
    `python bench/nextserver.py --tree ../browserd-bench-tree --profile Bench`, which takes over the
    Chrome-Bench folder an earlier worktree made.
- Stop the `nextserver.py` already on 9250, if any, since it keeps running the code it started with:
  `kill $(lsof -tiTCP:9250 -sTCP:LISTEN)` on macOS and Linux, which quits its Bench Chrome too; on Windows
  `taskkill /PID <pid> /T /F`, the pid from `netstat -ano | findstr :9250`, which ends the Bench Chrome it started too;
  quit by hand a Bench Chrome an earlier server started, which is outside its tree. A second bench server beside the first takes ports of its own: `--port`,
  and `--from` for its profile's Chrome.
- Serve it detached, so a closed window does not stop it:
  `python -c "import subprocess, sys; sys.path.insert(0, 'bench'); import procs; subprocess.Popen([sys.executable, 'bench/nextserver.py', '--tree', '<tree>'], stdin=subprocess.DEVNULL, stdout=open('<data>/nextserver.log', 'a'), stderr=subprocess.STDOUT, **procs.DETACHED)"`,
  then wait for `curl -s http://127.0.0.1:9251/` to answer and check `<data>/nextserver.log`'s last line.

## 4. Run

- `python bench/retired/sites.py start` for a suite with a local site (formfactory, webgames, miniwob, clicks, haystack,
  traps).
- For each arm in turn, once the last chain is done:
  `python bench/chain.py <browser version> <arm> "<suite>[:<run.py args>]"...`, for example
  `python bench/chain.py playwright-0.0.82 playwright "mcpuniverse:--k 2" formfactory webgames`. The version is the
  commit a browserd arm's server runs, or the other server's name and version. Each suite gets a new folder in
  `<data>/results/`, its runs' lines in `log.txt` there. It detaches itself; the chain's own progress is in
  `<data>/chain.log`.
- Check the arm's first run reached a browser: `python bench/report.py <folder>` after a few runs, and
  read one transcript's last line. A batch whose runs all end in seconds with no tool call is broken, not fast.

## 5. While it runs

- `stopped (try 1)` in `chain.log` resumes by itself 2 minutes later: leave it. A halt (`the chain halts`): read the
  folder's `log.txt` for the line with "the batch stops" and fix the cause. What is missing, the chain's later suites
  included, then goes in a new batch of those tasks alone (`--tasks`), once the user says so.
- Runs that reached no browser ("no browser call succeeded"), that an outage (wifi, a site down) hit, or that the plan's
  session limit cut off part way ("You've hit your session limit") count as done: set them aside, as
  `bench/README.md`, "The stops", says.
- The machine short on memory: stop the batch (stop the chain, its `run.py`, and each `claude -p` run's process tree
  with `procs.stop_tree`), close the cut-off runs' browserd sessions with
  `run.close_sessions(browserd_call.SESSION.findall(<transcript>), <page>)`.

## 6. Score and report

- For each suite, with the folder of every arm: `python bench/report.py <folder> <folder>...`;
  `python bench/tools/paired.py <folder> <folder>...` for sign tests of the first against each other one (and
  `--key lenient <folder> <folder>...` on MCP-Universe); `python bench/tools/analyze.py <folder>...` for tool use.
- Report per arm: passed (and the lenient score on MCP-Universe), fields right on FormFactory, median time, turns,
  input tokens, cost, tool errors, and the sign tests. Say plainly when a difference is within noise.
- Write the results into `experiments/findings/benchmark.md`, then `python bench/retired/sites.py stop` and stop the bench server
  (as in step 3) when done.
