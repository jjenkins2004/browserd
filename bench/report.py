#!/usr/bin/env python3
"""Score the runs in everyday's results folders, and compare the folders side by side:

    python bench/report.py <folder> [more folders...]

Writes scores.json in each folder and prints what each ran, a summary of each and a pass table, a column per folder.
Both leave a run without a verdict, printed as "not graded" (not judged yet, or void because its replay failed), out of
the passes and give the mean share of its task's lines met beside them, when its verdict holds one. Under the table come
the gaps: each page a run asked for that neither its recording nor its fake answered. It refuses a folder of another
benchmark, whose scores.json would lose its passes.
"""
import collections
import json
import statistics
import sys

import paths
import run  # noqa: F401: it puts the repo on the import path, which the suite needs
import transcripts
from suites import everyday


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


def read_config(folder):
    config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
    if config.get("benchmark") != "everyday":
        raise SystemExit("report.py scores only everyday's batches, and the config.json of %s names %s"
                         % (folder, config.get("benchmark")))
    return config


def score(folder):
    runs = []
    for path in sorted(folder.glob("*.jsonl")):
        name, rep = path.stem.rsplit("-r", 1)
        runs.append(dict(read_run(path), task=name, rep=int(rep), **everyday.score(path)))
    (folder / "scores.json").write_text(json.dumps(runs, indent=2))
    return runs


def main():
    folders = [paths.RESULTS / name for name in sys.argv[1:]]
    configs = [read_config(folder) for folder in folders]
    columns = {}
    for number, (folder, config) in enumerate(zip(folders, configs), 1):
        heading = "%d: %s" % (number, config["browser_version"])
        columns[heading] = score(folder)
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
        print("%-34s %s" % (name, "  ".join(cells)))

    gaps = [(heading, r) for heading, runs in columns.items() for r in runs if r.get("gaps")]
    if gaps:
        print()
        print("pages a run asked for that neither its recording nor its fake answered (each got matching.NOT_FOUND):")
        for heading, r in gaps:
            for url, times in collections.Counter(r["gaps"]).items():
                print("%-*s %s r%d  %dx %s" % (width, heading, r["task"], r["rep"], times, url))


if __name__ == "__main__":
    main()
