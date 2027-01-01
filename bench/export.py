#!/usr/bin/env python3
"""Writes one tool's finished batches, at one version, into results/, with no word of an agent's or a page's. The
benchmark-results skill says how to use it, and what goes where the write-up has TO WRITE."""
import argparse
import itertools
import json
import re
import time
from datetime import datetime

import paths
import report
import state
import transcripts
from harness import TOOLS
from suites import everyday

OUT = paths.BENCH / "results"
HOW = {
    "runs": "a line for each run, then a line for each of its requests to the model",
    "run": "its task and try. missed: the lines of its task it did not meet, by their place, from 0. seconds: from "
           "start to end. cents: at list prices. out: the tokens the model wrote. Both are null where not known. "
           "missing_pages: how often it asked for a page the recording lacks",
    "request": "[tokens sent uncached, tokens written to the cache, tokens read from it, then what the model made]",
    "think": "['think', start, seconds]",
    "say": "['say', when its text was whole]",
    "call": "[name, start, seconds until its answer, the steps inside it]. The seconds can include a wait for an "
            "earlier call of the same request",
    "step": "[name, seconds], or the name alone where the answer tells no time. They ran one after another, and the "
            "last ended about when the call's answer came. A queue can answer while a step still runs: a queue_wait "
            "then tells that step again, with all its seconds",
    "name": "unlisted if it is none of the tool's; after @ the site it opens, elsewhere if that is none of the task's; "
            "after ! how it ended, where not well",
    "start": "in seconds after the run's start; a run's own is a date and time"}
RUN = ("run", "model", "result", "missed", "start", "seconds", "cents", "out", "missing_pages")
PAGE = """\
# {tool}, benchmark {version}, {day}

{tasks} web tasks ([what each one asks](../../suites/everyday/)), {repeats} runs of each on {models}: {runs} runs.
[results.json](results.json) has every run step by step.

{batches}
Spent is at list prices. The times are {zone}.

- **What it is:** TO WRITE
- **Machine:** {machine}: TO WRITE. Claude Code {claude}, Chrome {chromes}
- **How it ran:** {replayed} tasks ran on a saved copy of their sites and {live} in the real apps of a test
  account.{left_out} Runs set aside and done again: {aside}. TO WRITE

## What went wrong

TO WRITE

A task has {least} to {most} lines, the things that must be right at its end, and a run passes when it meets them all.
{failures}
## Each run

Its seconds and its cost in cents, with ✗ if it failed. Under them, where the seconds went: to the agent, which thinks
and writes, and to its tool calls, while it waited for their answers.

{each}"""


def tool_name(config):
    return ("browserd " if config["arm"] == "browserd" else "") + config["browser_version"]


def model_name(model):
    return model.removeprefix("claude-").replace("-", " ", 1).replace("-", ".").capitalize()


def moment(event):
    return datetime.fromisoformat(event.get("timestamp") or event["written_at"])


def site(url, sites):
    if not url:
        return ""
    return "@" + next((site for site in sites if re.match(
        r"(https?://)?([\w-]+\.)*%s([/?#:]|$)" % re.escape(site), url)), "elsewhere")


def requests(events, tool, sites):
    def since(event):
        return (moment(event) - moment(events[0])).total_seconds()

    def label(step):
        return (step.name if step.name in tool.names else "unlisted") + site(step.url, sites) + (
            "!" + step.ended if step.ended else "")

    answers = {block["tool_use_id"]: (since(event), block) for event in events if event["type"] == "user"
               for block in event["message"]["content"] if block["type"] == "tool_result"}
    found = {}
    for event in (event for event in events if event["type"] == "assistant"):
        used, at = event["message"]["usage"], since(event)
        made = found.setdefault(event["message"]["id"], [used[kind] for kind in (
            "input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")])
        for block in event["message"]["content"]:
            if block["type"] == "thinking":
                took = event.get("thinking_duration_ms", 0) / 1000
                made.append(["think", round(at - took, 2), round(took, 2)])
            elif block["type"] == "text":
                made.append(["say", round(at, 2)])
            else:
                end, answer = answers.get(block["id"], (None, {}))
                text, error = None if end is None else transcripts.text(answer), bool(answer.get("is_error"))
                call, *steps = tool.steps(block["name"].rpartition("__")[2], block["input"], text, error)
                made.append([label(call), round(at, 2), None if end is None else round(end - at, 2)])
                if steps:
                    made[-1].append([label(step) if step.seconds is None else [label(step), step.seconds]
                                     for step in steps])
    return list(found.values())


def waited(run):
    total = 0
    for _, _, _, *made in run["requests"]:
        wrote = max(start + (rest[0] if kind == "think" else 0) for kind, start, *rest in made)
        answered = [run["seconds"] if rest[0] is None else start + rest[0] for kind, start, *rest in made
                    if kind not in ("think", "say")]
        total += max([wrote, *answered]) - wrote
    return total


def runs_of(folder, config):
    tasks = everyday.load()
    for run in report.score(folder):
        name, late = "%s-r%d" % (run["task"], run["rep"]), run["end"] == "timed out"
        if not (verdict := state.verdict(folder, name)):
            raise SystemExit("%s of %s is not graded" % (name, folder.name))
        events = list(transcripts.events((folder / (name + ".jsonl")).read_text(encoding="utf-8", errors="replace")))
        yield {"run": name, "task": run["task"], "model": config["model"], "ended": run["ended"],
               "start": moment(events[0]).astimezone().isoformat(" ", "seconds"),
               "result": "timed out" if late else "passed" if run["passed"] else "failed",
               "lines": [line["text"] for line in verdict["items"]],
               "missed": [place for place, line in enumerate(verdict["items"]) if not line["met"]],
               "seconds": run["seconds"], "cents": None if late else round(run["cents_billed"], 4),
               "out": None if late else run["tokens_out"], "missing_pages": len(run["gaps"]),
               "requests": requests(events, TOOLS[config["arm"]], tasks[run["task"]].sites)}


def price(model):
    kinds = "uncached", "written to the cache", "read from the cache", "out"
    told = {"dollars_a_million_tokens": dict(zip(kinds, report.PRICES[model]))}
    if model in report.LONG:
        limit, prices = report.LONG[model]
        told["in_a_request_over_%d_tokens" % limit] = dict(zip(kinds, prices))
    return told


def data(batches):
    def small(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    runs, [one, *_] = [run for _, _, its in batches for run in its], [config for _, config, _ in batches]
    top = {"benchmark": "%s %s" % (one["benchmark"], one["benchmark_version"]), "tool": tool_name(one),
           "machine": one["machine"], "claude_code": one["pins"]["claude_code"],
           "models": {config["model"]: {"batch": folder.name, "starts": [
               {"time": start["time"], "benchmark_commit": start["commit"], "chrome": start["chrome"]}
               for start in config["starts"]], **price(config["model"])} for folder, config, _ in batches},
           "how_to_read": HOW, "tasks": {run["task"]: run["lines"] for run in runs}}
    return "%s,\n \"runs\": [\n%s\n]}\n" % (json.dumps(top, ensure_ascii=False, indent=1)[:-2], ",\n".join(
        "%s,\"requests\":[\n%s]}" % (small({key: run[key] for key in RUN})[:-1],
                                     ",\n".join(map(small, run["requests"]))) for run in runs))


def table(words, head, lines):
    return "".join("| %s |\n" % " | ".join(map(str, line)) for line in [
        head, ["---"] * words + ["--:"] * (len(head) - words), *lines])


def when(config, runs):
    times = [start["time"] for start in config["starts"]]
    ends = [time.strftime(state.CLOCK, time.localtime(run["ended"])) for run in runs]
    spans = [(began, [end for end in ends if began <= end < until])
             for began, until in zip(times, [*times[1:], "9999"])]
    return ", ".join("%s to %s" % (began[11:16], max(ended)[11:16]) for began, ended in spans if ended)


def failures(runs):
    failed = [[model_name(run["model"]), run["run"], "%d of %d%s" % (
        len(run["lines"]) - len(run["missed"]), len(run["lines"]), ", timed out" * (run["result"] == "timed out"))]
        for run in runs if run["result"] != "passed"]
    return "These runs did not:\n\n" + table(2, ["Model", "Run", "Lines met"], failed) if failed else "All did.\n"


def cell(run):
    tools, cost = round(waited(run)), "cost unknown" if run["cents"] is None else "%.2f¢" % run["cents"]
    text = "%.0fs · %s" % (run["seconds"], cost)
    return "%s<br><sub>agent %d · tools %d</sub>" % (
        text if run["result"] == "passed" else "**✗ %s**" % text, round(run["seconds"]) - tools, tools)


def each(model, runs):
    rows = [[task, *map(cell, its)] for task, its in itertools.groupby(runs, lambda run: run["task"])]
    return "### %s\n\n%s" % (model_name(model), table(1, ["Task", *(
        "Run %d" % number for number in range(1, max(map(len, rows))))], rows).replace(" · ", "\xa0·\xa0"))


def page(day, batches):
    runs, configs = [run for _, _, its in batches for run in its], [config for _, config, _ in batches]
    tasks, one = {run["task"]: everyday.load()[run["task"]] for run in runs}, configs[0]
    live, left_out = sum(task.signed_in for task in tasks.values()), sorted(set(everyday.TASKS) - set(tasks))
    return PAGE.format(
        tool=tool_name(one), version=one["benchmark_version"], day=day, tasks=len(tasks), runs=len(runs),
        repeats=max(max(config["plan"].values()) for config in configs),
        models=", ".join(model_name(config["model"]) for config in configs),
        batches=table(3, ["Model", "When", "Benchmark's commit", "Passed", "Spent"], [[
            model_name(config["model"]), when(config, its),
            ", ".join(dict.fromkeys("`%s`" % start["commit"] for start in config["starts"])),
            "%d of %d" % (sum(run["result"] == "passed" for run in its), len(its)),
            "$%.2f" % (sum(run["cents"] or 0 for run in its) / 100)] for _, config, its in batches]),
        zone=time.strftime("%Z", time.localtime(runs[0]["ended"])), machine=one["machine"],
        claude=one["pins"]["claude_code"],
        chromes=" and ".join(sorted({start["chrome"] for config in configs for start in config["starts"]})),
        replayed=len(tasks) - live, live=live, left_out="".join(" It never ran `%s`." % task for task in left_out),
        aside=sum(report.aside(folder) for folder, _, _ in batches),
        least=min(len(run["lines"]) for run in runs), most=max(len(run["lines"]) for run in runs),
        failures=failures(runs), each="\n".join(each(config["model"], its) for _, config, its in batches))


def write(folders):
    configs = [report.read_config(folder) for folder in folders]
    for what, value in (("tool at one version", tool_name), ("machine", lambda config: config["machine"]),
                        ("version of the benchmark", lambda config: config["benchmark_version"]),
                        ("Claude Code", lambda config: config["pins"]["claude_code"])):
        if len(found := {value(config) for config in configs}) > 1:
            raise SystemExit("one folder of results is for one %s, and these batches have %s" % (
                what, " and ".join(sorted(found))))
    if len({config["model"] for config in configs}) < len(configs):
        raise SystemExit("two of these batches are on one model: they take a folder each")
    for folder in folders:
        if state.left(folder):
            raise SystemExit("%s is not finished: %s" % (folder.name, state.summary(folder)))
    day = min(config["started"] for config in configs)[:10]
    out = OUT / "_".join([day, configs[0]["benchmark_version"], tool_name(configs[0]).replace(" ", "-")])
    batches = [(folder, config, list(runs_of(folder, config))) for folder, config in zip(folders, configs)]
    texts = {"results.json": data(batches), "write-up.md": page(day, batches)}
    out.mkdir(parents=True)
    for name, text in texts.items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")
    print("wrote %s" % out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folders", nargs="+", metavar="folder", help="a batch, by its name in the data's results/")
    write([paths.RESULTS / folder for folder in parser.parse_args().folders])
