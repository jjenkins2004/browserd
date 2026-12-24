#!/usr/bin/env python3
"""Score the runs in results folders, and compare the folders side by side:

    python bench/report.py <folder> [more folders...]

Writes scores.json in each folder and prints what each ran, a summary of each and a pass table, a column per folder.
Both leave a run without a verdict, printed as "not graded" (not judged yet, or void because its replay failed), out of
the passes and give the mean share of its task's lines met beside them, when the suite scores one. Under the table come
the gaps: each page an everyday run asked for that neither its recording nor its fake answered. The folder's config.json
names its suite, which scores each run (README.md, Scoring).
"""
import collections
import json
import statistics
import sys

import paths
import run
import transcripts


def read_run(path):
    """What one transcript says: the final answer and the run's cost, turns, time, tokens and tool calls."""
    run = {"answer": None, "end": "no result", "turns": None, "cost": 0.0, "seconds": None,
           "tokens_in": 0, "tokens_out": 0, "tool_calls": 0, "tool_errors": 0}
    for event in transcripts.events(path.read_text(encoding="utf-8", errors="replace")):
        content = (event.get("message") or {}).get("content")
        if isinstance(content, list):
            for block in content:
                if block.get("type") == "tool_use":
                    run["tool_calls"] += 1
                elif block.get("type") == "tool_result" and transcripts.failed(block):
                    run["tool_errors"] += 1
        if event.get("type") == "result":
            usage = event.get("usage") or {}
            run.update(answer=event.get("result"), end=event.get("subtype"), turns=event.get("num_turns"),
                       cost=event.get("total_cost_usd") or 0.0, seconds=(event.get("duration_ms") or 0) / 1000,
                       tokens_in=sum(usage.get(k) or 0 for k in
                                     ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")),
                       tokens_out=usage.get("output_tokens") or 0)
    return run


def _median(values):
    values = [v for v in values if v is not None]
    return statistics.median(values) if values else float("nan")


def _mean_share(runs):
    """The runs' mean share of items met, as "71%", or "" when none has a share."""
    shares = [r["share"] for r in runs if r.get("share") is not None]
    return "%.0f%%" % (100 * statistics.mean(shares)) if shares else ""


def score(folder):
    config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
    suite = run.SUITES[config["benchmark"]]
    tasks, runs = suite.load(), []
    for path in sorted(folder.glob("*.jsonl")):
        name, rep = path.stem.rsplit("-r", 1)
        one = dict(read_run(path), task=name, rep=int(rep))
        if suite is run.everyday:
            one.update(suite.score(path))
        else:
            token = run.token(folder.name, config["arm"], name, int(rep))
            one.update(suite.score(tasks[name], one["answer"], token))
        runs.append(one)
    (folder / "scores.json").write_text(json.dumps(runs, indent=2))
    return config, runs


def main():
    columns = {}
    for number, name in enumerate(sys.argv[1:], 1):
        config, runs = score(paths.RESULTS / name)
        heading = "%d: %s" % (number, config["browser_version"])
        columns[heading] = runs
        print("%s  %s %s, %s, started %s" % (heading, config["benchmark"], config["benchmark_version"],
                                             config.get("commit_title") or config["arm"], config["started"]))
    width = max([11, *map(len, columns)])
    print()

    print("%-*s %9s %7s %8s %8s %9s %9s %9s %8s %7s %8s %s" % (
        width, "browser", "passed", "rate", "med.s", "med.turn", "med.calls", "med.tokIn", "med.tokOut", "cost$",
        "toolErr", "noBrowse", "ends"))
    for heading, mine in columns.items():
        graded = [r for r in mine if r["passed"] is not None]
        wins = sum(r["passed"] for r in graded)
        rate = 100 * wins / len(graded) if graded else float("nan")
        ends = {}
        for r in mine:
            ends[r["end"]] = ends.get(r["end"], 0) + 1
        print("%-*s %5d/%-3d %6.0f%% %8.0f %8.0f %9.0f %9.0f %9.0f %8.2f %7d %8d %s" % (
            width, heading, wins, len(graded), rate, _median(r["seconds"] for r in mine),
            _median(r["turns"] for r in mine), _median(r["tool_calls"] for r in mine),
            _median(r["tokens_in"] for r in mine), _median(r["tokens_out"] for r in mine),
            sum(r["cost"] for r in mine), sum(r["tool_errors"] for r in mine),
            sum(r["tool_calls"] == 0 for r in mine), ends))
        share = _mean_share(graded)
        if share:
            print("%-11s items met %s, a run's mean share of its task's lines" % ("", share))
        if len(graded) < len(mine):
            print("%-11s not graded %d, left out of passed and items met" % ("", len(mine) - len(graded)))
        judged = [r["lenient"] for r in mine if r.get("lenient") is not None]
        if judged:
            print("%-11s lenient %d/%d (%.0f%%), formatting forgiven, NO_LENIENT left out (mcpuniverse.lenient)" % (
                "", sum(judged), len(judged), 100 * sum(judged) / len(judged)))
        if mine and "fields" in mine[0]:
            print("%-11s fields right %d/%d (%.0f%%), submitted %d/%d" % (
                "", sum(r["right"] for r in mine), sum(r["fields"] for r in mine),
                100 * sum(r["right"] for r in mine) / max(1, sum(r["fields"] for r in mine)),
                sum(r["submitted"] for r in mine), len(mine)))

    print()
    print("%-34s %s" % ("task", "  ".join(heading.ljust(width) for heading in columns)))
    for name in sorted({r["task"] for runs in columns.values() for r in runs}):
        cells = []
        for runs in columns.values():
            mine = [r for r in runs if r["task"] == name]
            graded = [r for r in mine if r["passed"] is not None]
            if graded:
                cell = "%d/%d %s" % (sum(r["passed"] for r in graded), len(graded), _mean_share(graded))
            elif mine:
                cell = "not graded"
            else:
                cell = "-"
            cells.append(cell.ljust(width))
        print("%-34s %s" % (name.replace("playwright_", ""), "  ".join(cells)))

    gaps = [(heading, r) for heading, runs in columns.items() for r in runs if r.get("gaps")]
    if gaps:
        print()
        print("pages a run asked for that neither its recording nor its fake answered (each got replay.NOT_FOUND):")
        for heading, r in gaps:
            for url, times in collections.Counter(r["gaps"]).items():
                print("%-*s %s r%d  %dx %s" % (width, heading, r["task"], r["rep"], times, url))


if __name__ == "__main__":
    main()
