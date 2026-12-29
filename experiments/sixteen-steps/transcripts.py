"""Reads a batch of the everyday benchmark: each run's grade, result and steps, off its transcript."""
import json
import os
import re
import sys
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("BROWSERD_BENCH_DATA", HERE.parents[2] / "browserd-bench")).expanduser().resolve()
RESULTS = DATA / "results"
STEP = re.compile(r"^--- (\d+) \w+ (ok|FAILED) [\d.]+s\n(.*?)(?=^--- \d+ \w+ (?:ok|FAILED) [\d.]+s\n|\Z)", re.M | re.S)


class Step(NamedTuple):
    reply: int
    tab: str
    sent: dict
    ended: str
    said: str

    @property
    def press(self):
        if self.sent["tool"] == "click":
            return "by name" if "name" in self.sent else "by uid"
        return "at a point" if self.sent["tool"] in ("click_at", "click_down") else None


class Run(NamedTuple):
    task: str
    number: str
    passed: bool
    result: dict
    replies: int
    steps: list[Step]


def steps_of(call, reply, answer):
    ran = {int(place): (ended, said) for place, ended, said in STEP.findall(answer)}
    opened_tab = answer.partition(" ")[0]
    tab = call.get("tab") or opened_tab
    return [Step(reply, tab, step, *ran.get(place, ("not run", ""))) for place, step in enumerate(call["steps"], 1)]


def read_run(transcript):
    events = [json.loads(line) for line in transcript.read_text(encoding="utf-8").splitlines()]
    replies, calls, answers = {}, [], {}
    for event in events:
        if event["type"] not in ("assistant", "user"):
            continue
        message = event["message"]
        if event["type"] == "assistant":
            replies.setdefault(message["id"], len(replies) + 1)
        for block in message["content"]:
            if block["type"] == "tool_use" and "steps" in block["input"]:
                calls.append((block["id"], block["input"], replies[message["id"]]))
            elif block["type"] == "tool_result":
                content = block["content"]
                answers[block["tool_use_id"]] = content if isinstance(content, str) else "\n".join(
                    part["text"] for part in content if part["type"] == "text")
    task, number = transcript.stem.rsplit("-r", 1)
    grade = json.loads(transcript.with_suffix(".grade.json").read_text(encoding="utf-8"))
    steps = [step for key, call, reply in calls for step in steps_of(call, reply, answers[key])]
    return Run(task, number, grade["passed"], events[-1], len(replies), steps)


def read_batch(folder):
    transcripts = sorted((RESULTS / folder).glob("*.jsonl"))
    if not transcripts:
        sys.exit("no transcripts in %s" % (RESULTS / folder))
    return [read_run(transcript) for transcript in transcripts]
