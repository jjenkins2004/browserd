"""How browserd's agents looked at pages in one batch of the everyday benchmark against another, and where the cents
went: python3 looks.py <results folder A> <results folder B> [--skip <task> ...]"""
import argparse
import json
import math
import os
import random
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("BROWSERD_BENCH_DATA", HERE.parents[2] / "browserd-bench")).expanduser().resolve()
RESULTS = DATA / "results"
DOLLARS_A_MILLION = {
    "claude-sonnet-5-5": (2, 4, 0.10, 10), "claude-sonnet-5-6": (2, 4, 0.10, 10),
    "claude-opus-5-6": (4, 8, 0.20, 20), "claude-haiku-5-5": (0.10, 0.20, 0.01, 0.50)}
TOKENS_A_CHARACTER = 0.484  # fitted on how prompts grew over 2,899 replies of browserd's that hold only text
SECTION = re.compile(r"^--- (\d+) (\w+) (?:ok|FAILED|stopped)", re.M)
PICTURE = re.compile(r"^Took a screenshot of the viewport, (\d+)x(\d+) px, (one pixel per)?", re.M)
TEXT_LOOKS = {"take_snapshot", "evaluate_script"}
RESAMPLES = 4000
LOOKING = ("page states looked at", "  as text", "  as a picture", "  both ways", "whole reads", "pictures",
           "  full size", "requests")
SPENT = ("  page text", "  pictures and their line", "  output", "  first request and its re-reads")
MEASURES = (*LOOKING, "cents", *SPENT, "  everything else")


def picture_tokens(width, height):
    return math.ceil(width / 28) * math.ceil(height / 28) + 32


def sections(reply):
    marks = list(SECTION.finditer(reply))
    ends = [mark.start() for mark in marks[1:]] + [len(reply)]
    return [(int(mark[1]), mark[2], reply[mark.start():end]) for mark, end in zip(marks, ends)]


def read_transcript(path):
    events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    requests, calls, planned, replies = {}, {}, {}, []
    for event in events:
        if event["type"] not in ("assistant", "user"):
            continue
        message = event["message"]
        if event["type"] == "assistant":
            requests.setdefault(message["id"], message["usage"])
        for block in message["content"]:
            if block["type"] == "tool_use":
                given = block["input"]
                tab = given.get("tab") or given.get("run", "").rsplit("-", 1)[0]  # a run's id begins with its tab's
                calls[block["id"]] = (len(requests), tab, given.get("steps"))
            elif block["type"] == "tool_result":
                content = block["content"]
                text = content if isinstance(content, str) else "".join(
                    part["text"] for part in content if part["type"] == "text")
                asked_in, tab, steps = calls[block["tool_use_id"]]
                tab = tab or text.split(" ", 1)[0]  # tab_open's reply begins with the new tab's id
                if steps and not block.get("is_error"):  # a refused queue ran none of its steps
                    planned[tab] = steps
                replies.append((asked_in, tab, planned.get(tab, []), text))  # queue_wait's steps were asked for before
    return list(requests.values()), replies, events[-1]["modelUsage"]


def add_looks(found, steps, reply, price, seen):
    for place, tool, said in sections(reply):
        if tool in TEXT_LOOKS:
            look = "  as text"
            found["whole reads"] += tool == "take_snapshot" and not {"find", "under", "after"} & set(steps[place - 1])
            found["  page text"] += len(said) * TOKENS_A_CHARACTER * price
        elif tool == "take_screenshot" and PICTURE.search(said):
            look = "  as a picture"
            found["  pictures and their line"] += len(said) * TOKENS_A_CHARACTER * price
        else:
            if tool not in ("take_screenshot", "expect"):
                seen.clear()
            continue
        if look not in seen:
            found["page states looked at"] += not seen
            found["  both ways"] += bool(seen)
            found[look] += 1
            seen.add(look)
    for width, height, full_size in PICTURE.findall(reply):
        found["pictures"] += 1
        found["  full size"] += bool(full_size)
        found["  pictures and their line"] += picture_tokens(int(width), int(height)) * price


def measure(path):
    requests, replies, by_model = read_transcript(path)
    (model, used), = by_model.items()
    fresh, write, again, output = (dollars / 10_000 for dollars in DOLLARS_A_MILLION[model])
    first = requests[0]
    prompt = first["cache_creation_input_tokens"] + first["cache_read_input_tokens"]
    found = dict.fromkeys(MEASURES, 0.0)
    found["requests"] = len(requests)
    found["  output"] = used["outputTokens"] * output
    found["  first request and its re-reads"] = (
        first["cache_creation_input_tokens"] * write + first["cache_read_input_tokens"] * again
        + prompt * again * (len(requests) - 1))
    found["cents"] = (used["inputTokens"] * fresh + used["cacheCreationInputTokens"] * write
                      + used["cacheReadInputTokens"] * again + found["  output"])
    seen = defaultdict(set)
    for asked_in, tab, steps, reply in replies:
        re_reads = len(requests) - asked_in - 1
        add_looks(found, steps, reply, write + again * re_reads if re_reads >= 0 else 0, seen[tab])
    found["  everything else"] = found["cents"] - sum(found[name] for name in SPENT)
    return found


def read_batch(folder, skip):
    tasks = {}
    for path in sorted((RESULTS / folder).glob("*.jsonl")):
        task = path.stem.rsplit("-r", 1)[0]
        if task not in skip:
            tasks.setdefault(task, []).append(measure(path))
    if not tasks:
        sys.exit("no transcripts in %s" % (RESULTS / folder))
    return {task: {name: statistics.fmean(run[name] for run in runs) for name in MEASURES}
            for task, runs in tasks.items()}


def likely_range(changes):
    resampled = [statistics.fmean(random.choices(changes, k=len(changes))) for _ in range(RESAMPLES)]
    low, *_, high = statistics.quantiles(resampled, n=40)
    return low, high


def split(before, after, looks, cents):
    count, spent = before[looks], before[cents]
    count_after, spent_after = after[looks], after[cents]
    if not count or not count_after:
        return spent_after - spent, 0.0
    each, each_after = spent / count, spent_after / count_after
    return (count_after - count) * (each + each_after) / 2, (each_after - each) * (count + count_after) / 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("--skip", nargs="*", default=[], metavar="TASK")
    given = parser.parse_args()
    before, after = (read_batch(folder, given.skip) for folder in (given.before, given.after))
    tasks = sorted(before.keys() & after.keys())
    random.seed(1)
    means = [{name: statistics.fmean(batch[task][name] for task in tasks) for name in MEASURES}
             for batch in (before, after)]
    print("%d tasks in both; a run's mean, and the change with its 95%% range over tasks" % len(tasks))
    for name in MEASURES:
        low, high = likely_range([after[task][name] - before[task][name] for task in tasks])
        print("%-34s %8.2f %8.2f %+8.2f  %+.2f to %+.2f" % (
            name, means[0][name], means[1][name], means[1][name] - means[0][name], low, high))
    print("\nthe change in cents, by what changed")
    for looks, cents, more, dearer in (
            ("  as text", "  page text", "more page states read as text", "each of them costs more"),
            ("  as a picture", "  pictures and their line", "more page states pictured", "each of them costs more")):
        by_count, by_size = split(means[0], means[1], looks, cents)
        print("%-34s %+.2f" % (more, by_count))
        print("%-34s %+.2f" % (dearer, by_size))


if __name__ == "__main__":
    main()
