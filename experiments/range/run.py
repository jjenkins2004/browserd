"""Run agents on a setup, one on each version of each page, then print a table of every setup run so far:
python3 run.py today, or another setup. With --final, three on each version.
Each start makes a new folder in results/, as the benchmark's do (../../bench/README.md, "Results")."""
import argparse
import concurrent.futures
import json
import os
import re
import subprocess
import time

import localsite
import serve  # before browser: it puts the checkout on the import path
import tasks
from bench.paths import RESULTS, new_folder
from browser.chrome import cdp
from browser.protocol import mcp

VERSION = "V1"  # goes up with each change to the pages or what they ask: runs of two versions do not compare
MODEL = "claude-sonnet-5-5"
SYSTEM = ("You are an agent for browser automation, doing a task for a person who asked for it. "
          "Your browser is browserd; its profile is Check.")
AT_ONCE = 6  # each takes about 2 GB: an agent, a browserd and a Chrome
FREE = 15  # percent of memory; under it a run waits to start, since other work shares this Mac
MAX_TURNS = 60
# The same as env in ../../bench/claude.py, which says why.
ENV = dict({key: value for key, value in os.environ.items() if not key.startswith(("CLAUDE", "MCP_CONNECTION"))},
           MCP_CONNECTION_NONBLOCKING="false", DISABLE_AUTOUPDATER="1", CLAUDE_CODE_DISABLE_CLAUDE_MDS="1",
           CLAUDE_CODE_DISABLE_AUTO_MEMORY="1")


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


def wait_for_memory():
    while int(re.findall(r"(\d+)%", subprocess.check_output(["memory_pressure", "-Q"], text=True))[0]) < FREE:
        time.sleep(10)


def attempt(folder, setup, page, number):
    run = "%s-r%d" % (page, number)
    wait_for_memory()
    site, task = localsite.Site(), tasks.PAGES[page](tasks.VERSIONS[(number - 1) % len(tasks.VERSIONS)])
    prompt = task.prompt.format(url=site.add(run, page, task))
    result = None
    try:
        with serve.browserd(setup) as httpd:
            endpoint = "http://127.0.0.1:%d%s" % (httpd.server_address[1], mcp.PATH)
            result = agent_result(prompt, endpoint, folder / ("%s.jsonl" % run))
    except cdp.CdpError as exc:  # its Chrome did not start, or did not quit once the agent was done
        print("%s: %s" % (run, exc), flush=True)
    if result is None or (result["is_error"] and result["subtype"] != "error_max_turns"):
        return "%s: not scored (%s)" % (run, (result or {}).get("result", "cut off"))
    items = task.score(site.states[run], result.get("result", ""))
    (folder / ("%s.grade.json" % run)).write_text(
        json.dumps({"page": page, "items": items, "turns": result["num_turns"]}, indent=1))
    return "%s: %d of %d in %d turns" % (run, sum(items.values()), len(items), result["num_turns"])


def in_its_own_process(job):
    with concurrent.futures.ProcessPoolExecutor(1) as process:
        return process.submit(attempt, *job).result()


def cells(runs):
    if not runs:
        return {}
    done = {item: "%d of %d" % (sum(run["items"][item] for run in runs), len(runs)) for item in runs[0]["items"]}
    return dict(done, turns="%.1f" % (sum(run["turns"] for run in runs) / len(runs)))


def table():
    names, batches = [], []
    for config in sorted(RESULTS.glob("*/config.json")):
        about = json.loads(config.read_text(encoding="utf-8"))
        if about["benchmark"] == "range" and about["benchmark_version"] == VERSION:
            names.append(about["browser_version"])
            batches.append([json.loads(path.read_text()) for path in sorted(config.parent.glob("*.grade.json"))])
    lines = ["%-34s" % "" + "".join("%30s" % name for name in names)]
    for page in tasks.PAGES:
        columns = [cells([run for run in runs if run["page"] == page]) for runs in batches]
        lines.append(page)
        for row in dict.fromkeys(row for column in columns for row in column):
            lines.append("  %-32s" % row + "".join("%30s" % column.get(row, "-") for column in columns))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    setups = sorted(steps.parent.name for steps in serve.SETUPS.glob("*/steps.md"))
    parser.add_argument("setup", choices=[serve.TODAY, *setups])
    parser.add_argument("--final", action="store_true", help="three runs on each version, to rule out luck")
    args = parser.parse_args()
    commit = subprocess.check_output(["git", "-C", str(serve.HERE), "rev-parse", "HEAD"], text=True)[:7]
    folder = new_folder("range", VERSION, commit if args.setup == serve.TODAY else "%s-%s" % (commit, args.setup),
                        setup=args.setup, model=MODEL)
    numbers = range(1, len(tasks.VERSIONS) * (3 if args.final else 1) + 1)
    jobs = [(folder, args.setup, page, number) for number in numbers for page in tasks.PAGES]
    with concurrent.futures.ThreadPoolExecutor(AT_ONCE) as pool:
        for line in pool.map(in_its_own_process, jobs):
            print(line, flush=True)
    print(table())


if __name__ == "__main__":
    main()
