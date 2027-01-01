#!/usr/bin/env python3
"""Score the runs in everyday's results folders, and show a folder's results or several folders' side by side:

    python bench/report.py <folder> [more folders...]

show writes scores.json in each folder and prints what each ran, a summary of each and a pass table, a column per
folder. Several folders are summed up on the runs that all of them have, then once more without those that in any folder
asked for a page nothing could answer; folders of two benchmark versions, models or machines are refused. A run without
a verdict, printed as "not graded" (not judged yet, or void because its replay failed), is left out of the passes; the
mean share of its task's lines a run met stands beside them, when its verdict holds one. Under a task come its gaps:
each page a run asked for that neither its recording nor its fake answered. Under two folders comes compare.py's verdict
on the second against the first.
"""
import argparse
import collections
import json
import math
import statistics

import compare
import paths
import state
import transcripts
from harness import TOOLS
from suites import everyday

# Dollars a million tokens: input, one-hour cache write, cache read, output. From
# platform.claude.com/docs/en/about-claude/pricing on 2026-12-29.
PRICES = {"claude-sonnet-5-5": (2, 4, 0.10, 10),
          "claude-sonnet-5-6": (2, 4, 0.10, 10),
          "claude-opus-5-6": (4, 8, 0.20, 20),
          "claude-haiku-5-5": (0.10, 0.20, 0.01, 0.50)}
LONG = {"claude-haiku-5-5": (100_000, (0.50, 1, 0.05, 2.50))}  # what a request with a longer prompt than that costs


def cents(requests, tokens_out, model):
    if model not in PRICES:
        raise SystemExit("report.py has no prices for %s: add them to PRICES, from "
                         "platform.claude.com/docs/en/about-claude/pricing" % model)
    limit, long = LONG.get(model, (math.inf, PRICES[model]))
    cached = billed = 0
    for number, used in enumerate(requests):
        if used["cache_creation"]["ephemeral_5m_input_tokens"]:
            raise SystemExit("report.py prices one-hour cache writes only, and a run made five-minute ones")
        fresh, written, reread = (used[kind] for kind in (
            "input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        new, write, read, out = long if fresh + written + reread > limit else PRICES[model]
        # A transcript tells the run's output, not each request's, so each counts for an equal part of it.
        alike = fresh * new + reread * read + tokens_out / len(requests) * out
        cached += alike + written * (write if number else read)
        billed += alike + written * write
    return cached / 10_000, billed / 10_000


def read_run(path, model, tool):
    run = {"answer": None, "end": "timed out", "turns": None, "cents": None, "cents_billed": None, "billed": 0.0,
           "seconds": state.TIMEOUT, "ended": None, "tokens_in": 0, "tokens_out": 0, "tool_calls": 0, "tool_errors": 0}
    requests = {}
    for event in transcripts.events(path.read_text(encoding="utf-8", errors="replace")):
        message = event.get("message") or {}
        run["ended"] = event.get("_t", run["ended"])
        if event.get("type") == "assistant":
            requests.setdefault(message["id"], message["usage"])
        content = message.get("content")
        if isinstance(content, list):
            for block in content:
                if block.get("type") == "tool_use":
                    run["tool_calls"] += 1
                elif block.get("type") == "tool_result":
                    run["tool_errors"] += bool(block.get("is_error")) or tool.failed(transcripts.text(block))
        if event.get("type") == "result":
            usage = event.get("usage") or {}
            run.update(answer=event.get("result"), end=event.get("subtype"), turns=event.get("num_turns"),
                       billed=event.get("total_cost_usd") or 0.0, seconds=(event.get("duration_ms") or 0) / 1000,
                       tokens_in=sum(usage.get(k) or 0 for k in
                                     ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")),
                       tokens_out=usage.get("output_tokens") or 0)
            run["cents"], run["cents_billed"] = cents(requests.values(), run["tokens_out"], model)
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


def alike(folders):
    configs = [read_config(folder) for folder in folders]
    for key, what in (("benchmark_version", "versions of the benchmark"), ("model", "models"),
                      ("machine", "machines")):  # no folder from before V6 names its machine
        if len({config.get(key) for config in configs}) > 1:
            raise SystemExit("these folders are of different %s, so they do not compare:\n%s" % (what, "\n".join(
                "  %s: %s" % (folder.name, config.get(key)) for folder, config in zip(folders, configs))))
    return configs


def score(folder):
    config, runs = read_config(folder), []
    # Until V6 the arms had other names. browserd's rule for a failed call is the only one, and fits no other's results.
    tool = TOOLS.get(config["arm"], TOOLS["browserd"])
    for path in sorted(folder.glob("*.jsonl")):
        name, rep = path.stem.rsplit("-r", 1)
        run = dict(read_run(path, config["model"], tool), task=name, rep=int(rep), **everyday.score(path))
        if run["end"] == "timed out":  # whatever lines it met by then
            run["passed"] = False
        runs.append(run)
    (folder / "scores.json").write_text(json.dumps(runs, indent=2), encoding="utf-8")
    return runs


def shared(columns):
    return set.intersection(*({(run["task"], run["rep"]) for run in runs} for runs in columns))


def aside(folder):
    return sum(path.suffix in (".jsonl", ".part") for path in paths.INVALID.glob(folder.name + "-*/*"))


def _standing(folder, config):
    if "plan" in config:  # no folder from before 2026-12-30 has one
        if state.left(folder):
            yield "UNFINISHED: " + state.summary(folder)
    if runs := aside(folder):
        yield "%d run%s set aside, in %s" % (runs, "s" * (runs > 1), paths.INVALID)


def _summary(columns, wanted, width):
    print("%-*s %9s %7s %8s %8s %9s %8s %8s %9s %9s %9s %7s %8s %s" % (
        width, "browser", "passed", "rate", "cents", "asBilled", "billed$", "med.s", "med.turn", "med.calls",
        "med.tokIn", "med.tokOut", "toolErr", "noBrowse", "ends"))
    for heading, runs in columns.items():
        mine = [r for r in runs if (r["task"], r["rep"]) in wanted]
        graded = [r for r in mine if r["passed"] is not None]
        priced = [r for r in mine if r["cents"] is not None]
        wins = sum(r["passed"] for r in graded)
        rate = 100 * wins / len(graded) if graded else float("nan")
        cached, billed = (statistics.fmean(r[price] for r in priced) if priced else float("nan")
                          for price in ("cents", "cents_billed"))
        print("%-*s %5d/%-3d %6.0f%% %8.2f %8.2f %9.2f %8.0f %8.0f %9.0f %9.0f %9.0f %7d %8d %s" % (
            width, heading, wins, len(graded), rate, cached, billed, sum(r["billed"] for r in mine),
            _median(r["seconds"] for r in mine), _median(r["turns"] for r in mine),
            _median(r["tool_calls"] for r in mine), _median(r["tokens_in"] for r in mine),
            _median(r["tokens_out"] for r in mine), sum(r["tool_errors"] for r in mine),
            sum(r["tool_calls"] == 0 for r in mine), dict(collections.Counter(r["end"] for r in mine))))
        share = _mean_share(graded)
        if share:
            print("%-*s items met %s, a run's mean share of its task's lines" % (width, "", share))
        if len(graded) < len(mine):
            print("%-*s not graded %d, left out of passed and items met" % (width, "", len(mine) - len(graded)))
        if len(priced) < len(mine):
            print("%-*s no price for %d that timed out, left out of cents" % (width, "", len(mine) - len(priced)))


def show(folders):
    configs = alike(folders)
    columns = {}
    for number, (folder, config) in enumerate(zip(folders, configs), 1):
        heading = "%d: %s" % (number, config["browser_version"])
        columns[heading] = score(folder)
        print("%s  %s %s, %s, %s, started %s" % (heading, config["benchmark"], config["benchmark_version"],
                                                 config["model"], config.get("commit_title") or config["arm"],
                                                 config["started"]))
        for line in _standing(folder, config):
            print("   " + line)
    width = max([11, *map(len, columns)])
    both = shared(columns.values())
    if len(folders) > 1:
        print("\nsummed up on the %d runs that every folder has, of their %s" % (
            len(both), " and ".join(str(len(runs)) for runs in columns.values())))
    print()

    _summary(columns, both, width)
    gapped = {(run["task"], run["rep"]) for runs in columns.values() for run in runs if run["gaps"]} & both
    if len(folders) > 1 and gapped:
        print("\nthe same without the %d run%s that in any folder asked for a page nothing could answer\n" % (
            len(gapped), "s" * (len(gapped) > 1)))
        _summary(columns, both - gapped, width)
    print("cents: a run's mean at list prices, its first request priced as if the cache held it; asBilled: priced as "
          "it was. billed$: what all of them cost by Claude Code's own count")

    print()
    print("%-34s %s" % ("task", "  ".join(heading.ljust(width) for heading in columns)))
    for name in sorted({r["task"] for runs in columns.values() for r in runs}):
        cells, gaps = [], []
        for heading, runs in columns.items():
            mine = [r for r in runs if r["task"] == name]
            graded = [r for r in mine if r["passed"] is not None]
            if graded:
                cell = "%d/%d %s" % (sum(r["passed"] for r in graded), len(graded), _mean_share(graded))
            elif mine:
                cell = "not graded"
            else:
                cell = "-"
            cells.append(cell.ljust(width))
            gaps += ["    %s r%d asked for a page its recording lacks, %dx %s" % (heading, r["rep"], times, url)
                     for r in mine for url, times in collections.Counter(r["gaps"]).items()]
        print("%-34s %s" % (name, "  ".join(cells)))
        for gap in gaps:
            print(gap)

    if len(folders) == 2:
        print("\n" + "\n".join(compare.verdict(configs, columns.values())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folders", nargs="+", metavar="folder")
    show([paths.RESULTS / name for name in parser.parse_args().folders])
