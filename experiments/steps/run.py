"""Blind agents plan a task's browserd calls without running any: for each scenario, k fresh claude -p sessions see the
tools a checkout serves, through stub.py, and write out the calls they would make.

    python3 run.py <checkout> <label> [--scenarios 1-search,4-dashboard] [--k 3] [--jobs 5]

The label's folder in DATA keeps tools.json, the tool list its sessions saw, written by served.py from the checkout's
working tree, uncommitted edits included, the first time the label runs and reused after, and each session's stream-json
transcript, <scenario>-r<n>.jsonl, once it ends in an answer: one cut off or ended in an error stays
<scenario>-r<n>.part and runs again next time. show.py prints the plans.
"""
import argparse
import concurrent.futures
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("BROWSERD_BENCH_DATA", HERE.parents[2] / "browserd-bench")).expanduser().resolve() / "steps"
MODEL = "claude-sonnet-5-5"  # the model the bench's everyday runs were given (--model)
# The bench's own system prompt: the everyday suite's (../../bench/suites/everyday/__init__.py) and its wait arms'
# (wait-old, wait-new).
SYSTEM = ("You are an agent for browser automation, doing a task for a person who asked for it. "
          "Your browser is browserd; its profile is Testbed.")
# As the bench's env (../../bench/claude.py): a parent Claude Code session's own variables (its effort among them) would
# carry over to each session, and one that does not wait for its MCP server begins with no browserd tools.
ENV = dict({key: value for key, value in os.environ.items() if not key.startswith(("CLAUDE", "MCP_CONNECTION"))},
           MCP_CONNECTION_NONBLOCKING="false", DISABLE_AUTOUPDATER="1", CLAUDE_CODE_DISABLE_CLAUDE_MDS="1",
           CLAUDE_CODE_DISABLE_AUTO_MEMORY="1")


def plan(folder, scenario, rep):
    """Run one session on one scenario, its transcript written to folder; return a line saying how it went."""
    out = folder / ("%s-r%d.jsonl" % (scenario.stem, rep))
    if out.exists() and out.stat().st_size:
        return "%s: already done" % out.name
    mcp = {"mcpServers": {"browserd": {"command": sys.executable,
                                       "args": [str(HERE / "stub.py"), str(folder / "tools.json")]}}}
    prompt = (HERE / "prompt.md").read_text() + scenario.read_text()
    part = out.with_suffix(".part")  # renamed to out once the session ends in an answer, so a cut-off one runs again
    with part.open("w") as handle:
        # Only browserd's tools, and no settings but the run folder's, which has none: as the bench runs its agents.
        try:
            subprocess.run(["claude", "-p", "--model", MODEL, "--output-format", "stream-json", "--verbose",
                            "--mcp-config", json.dumps(mcp), "--strict-mcp-config", "--tools", "",
                            "--permission-mode", "bypassPermissions", "--setting-sources", "project",
                            "--no-session-persistence", "--max-turns", "4", "--append-system-prompt", SYSTEM,
                            prompt], stdout=handle, stderr=subprocess.DEVNULL, cwd=folder, env=ENV, timeout=600)
        except subprocess.TimeoutExpired:
            return "%s: cut off at 600s; runs again next time" % out.name
    try:
        events = [json.loads(line) for line in part.read_text().splitlines()]
    except ValueError:  # claude stopped mid-write, so before any result
        events = []
    result = next((event for event in events if event.get("type") == "result"), None)
    if result is None or result.get("is_error"):
        return "%s: failed (%s); runs again next time" % (out.name, (result or {}).get("result", "no result"))
    part.rename(out)
    return "%s: done" % out.name


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("checkout", help="the browserd checkout whose tools the agents see")
    parser.add_argument("label", help="the run's name: its folder in DATA")
    parser.add_argument("--scenarios", help="comma-separated scenario names (default: every one in scenarios/)")
    parser.add_argument("--k", type=int, default=3, help="sessions per scenario")
    parser.add_argument("--jobs", type=int, default=5, help="sessions at once")
    args = parser.parse_args()
    scenarios = sorted((HERE / "scenarios").glob("*.md"))
    if args.scenarios:
        scenarios = [HERE / "scenarios" / ("%s.md" % name) for name in args.scenarios.split(",")]
    folder = DATA / args.label
    folder.mkdir(parents=True, exist_ok=True)
    if not (folder / "tools.json").exists():
        listed = subprocess.run([sys.executable, str(HERE / "served.py"), args.checkout],
                                stdout=subprocess.PIPE, text=True, check=True).stdout
        (folder / "tools.json").write_text(listed)
    jobs = [(scenario, rep) for scenario in scenarios for rep in range(1, args.k + 1)]
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        for line in pool.map(lambda job: plan(folder, *job), jobs):
            print(line, flush=True)


if __name__ == "__main__":
    main()
