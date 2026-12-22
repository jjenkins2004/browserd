"""Run one agent on each version of each page on a setup, then print a table of every setup run so far:
python3 run.py today, or another setup. A run whose score is kept is skipped, not run again."""
import concurrent.futures
import json
import os
import subprocess
import sys
from pathlib import Path

import localsite
import serve  # before browser: it puts the checkout on the import path
import tasks
from browser.protocol import mcp

DATA = Path(os.environ.get("BROWSERD_BENCH_DATA", serve.HERE.parents[2] / "browserd-bench")).expanduser().resolve() / "range"
MODEL = "claude-sonnet-5-5"
SYSTEM = ("You are an agent for browser automation, doing a task for a person who asked for it. "
          "Your browser is browserd; its profile is Check.")
AT_ONCE = 2
MAX_TURNS = 60
# The same as _env in ../../bench/run.py, which says why.
ENV = dict({key: value for key, value in os.environ.items() if not key.startswith(("CLAUDE", "MCP_CONNECTION"))},
           MCP_CONNECTION_NONBLOCKING="false", DISABLE_AUTOUPDATER="1")


def agent_result(prompt, endpoint, transcript):
    servers = {"mcpServers": {"browserd": {"type": "http", "url": endpoint}}}
    with transcript.open("w", encoding="utf-8") as handle:
        try:
            # "project" loads the settings of the folder it runs in, so it runs in the data folder, which has none.
            subprocess.run(["claude", "-p", "--model", MODEL, "--output-format", "stream-json", "--verbose",
                            "--mcp-config", json.dumps(servers), "--strict-mcp-config", "--tools", "",
                            "--permission-mode", "bypassPermissions", "--setting-sources", "project",
                            "--no-session-persistence", "--max-turns", str(MAX_TURNS),
                            "--append-system-prompt", SYSTEM, prompt],
                           stdout=handle, stderr=subprocess.DEVNULL, cwd=transcript.parent, env=ENV, timeout=600)
        except subprocess.TimeoutExpired:
            return None
    events = [json.loads(line) for line in transcript.read_text(encoding="utf-8").splitlines()]
    return next((event for event in events if event["type"] == "result"), None)


def attempt(folder, site, endpoint, page, version):
    run = "%s-%d" % (page, version)
    scored = folder / ("%s.json" % run)
    if scored.exists():
        return "%s: already done" % run
    task = tasks.PAGES[page](version)
    result = agent_result(task.prompt.format(url=site.add(run, page, task)), endpoint, folder / ("%s.jsonl" % run))
    if result is None or (result["is_error"] and result["subtype"] != "error_max_turns"):
        return "%s: not scored (%s); runs again next time" % (run, (result or {}).get("result", "cut off"))
    items = task.score(site.states[run], result.get("result", ""))
    scored.write_text(json.dumps({"page": page, "items": items, "turns": result["num_turns"]}, indent=1))
    return "%s: %d of %d in %d turns" % (run, sum(items.values()), len(items), result["num_turns"])


def cells(runs):
    if not runs:
        return {}
    done = {item: "%d of %d" % (sum(run["items"][item] for run in runs), len(runs)) for item in runs[0]["items"]}
    return dict(done, turns="%.1f" % (sum(run["turns"] for run in runs) / len(runs)))


def table():
    setups = {folder.name: [json.loads(path.read_text()) for path in sorted(folder.glob("*.json"))]
              for folder in sorted(DATA.iterdir()) if folder.is_dir()}
    lines = ["%-34s" % "" + "".join("%12s" % name for name in setups)]
    for page in tasks.PAGES:
        columns = [cells([run for run in runs if run["page"] == page]) for runs in setups.values()]
        lines.append(page)
        for row in dict.fromkeys(row for column in columns for row in column):
            lines.append("  %-32s" % row + "".join("%12s" % column.get(row, "-") for column in columns))
    return "\n".join(lines)


def main():
    setup = sys.argv[1]
    folder = DATA / setup
    site = localsite.Site()
    with serve.browserd(setup) as httpd, concurrent.futures.ThreadPoolExecutor(AT_ONCE) as pool:
        folder.mkdir(parents=True, exist_ok=True)
        endpoint = "http://127.0.0.1:%d%s" % (httpd.server_address[1], mcp.PATH)
        jobs = [(page, version) for version in tasks.VERSIONS for page in tasks.PAGES]
        for line in pool.map(lambda job: attempt(folder, site, endpoint, *job), jobs):
            print(line, flush=True)
    print(table())


if __name__ == "__main__":
    main()
