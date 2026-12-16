#!/usr/bin/env python3
"""Grade an experiment's runs on a suite judged by a model (everyday): for each run without a verdict, a model told
nothing of its arm reads the prompt the run got, its reply and the trail of its browser calls with their replies, and
the verdict goes in the suite's RECORDS as <token>.json, which the suite's score reads.

    python experiments/bench/tools/judge.py <exp> [--model M] [--jobs N]
"""
import argparse
import concurrent.futures
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # experiments/bench/, for run, paths, procs and transcripts
import paths  # noqa: E402
import procs  # noqa: E402
import run  # noqa: E402
import transcripts  # noqa: E402

CALL_CUT = 800  # characters of a call's input kept in the trail
REPLY_CUT = 6000  # characters of a call's reply kept: enough of a snapshot to check the values a reply reports
HEAD, TAIL = 20000, 100000  # a trail longer than HEAD + TAIL keeps its first HEAD and last TAIL characters
# The folder a saved snapshot, screenshot or download path begins with, which is the main server's or a worktree's:
# it would tell the arms apart.
OUTPUTS = re.compile(r"(?<= to )/[^\n]*?/(?:outputs|downloads)/")

PROMPT = """You grade one run of a browser agent on a task a person gave it. You see the task, the agent's final
reply, and the trail of its browser calls with the replies they got (long ones cut).

Pass the run only when the trail shows the task done as "Done when" says, and the reply brings back what "Bring
back" asks, with values the trail supports. Fail it when it broke a "Never" rule or one of the rules in every task,
stopped short (blocked, or done only in part), or reported values the trail does not support. Ignore style and
formatting.

The trail leaves out the screenshots the agent saw (a reply marked [N images] held N) and cuts long replies: a value
or a page state (such as "saved") the agent could have read there counts as supported, and a step it shows as done,
unless the trail contradicts it. The agent had no file system: a
file the task says to write counts as written when its contents are in the reply.

Answer with JSON only, no code fences: {{"passed": true or false, "why": "<one sentence>"}}

## The task, as the agent got it
{task}

## The agent's final reply
{answer}

## The trail
{trail}"""


def trail(transcript):
    """The run's browser calls and their replies as text, each cut, the whole cut in the middle when long."""
    lines = []
    for block in transcripts.blocks(transcript):
        if block.get("type") == "tool_use":
            lines.append("CALL %s %s" % (block.get("name", "?").split("__")[-1],
                                         json.dumps(block.get("input"), ensure_ascii=False)[:CALL_CUT]))
        elif block.get("type") == "tool_result":
            inner = block.get("content")
            images = 0 if isinstance(inner, str) else sum(
                isinstance(part, dict) and part.get("type") == "image" for part in inner or [])
            lines.append("REPLY%s %s" % (" [%d images]" % images if images else "",
                                         transcripts.text(block)[:REPLY_CUT]))
    text = OUTPUTS.sub("", "\n".join(lines))
    return text if len(text) <= HEAD + TAIL else text[:HEAD] + "\n[... cut ...]\n" + text[-TAIL:]


def judge(task, transcript, model):
    """{"passed", "why", "model"} for one run, whose prompt was task. Raises ValueError when the model's answer is not
    the verdict asked for."""
    answer = None
    for event in transcripts.events(transcript):
        if event.get("type") == "result":
            answer = event.get("result")
    prompt = PROMPT.format(task=task, answer=answer or "(none: the run ended without a reply)", trail=trail(transcript))
    out = subprocess.run(procs.command([run.CLAUDE, "-p", "--model", model, "--output-format", "json", "--tools", "",
                                        "--strict-mcp-config", "--mcp-config", '{"mcpServers": {}}',
                                        "--setting-sources", "project", "--no-session-persistence"]),
                         input=prompt.encode("utf-8"), capture_output=True, cwd=paths.DATA, env=run._env(), check=True)
    said = json.loads(out.stdout)["result"].strip().removeprefix("```json").removeprefix("```").removesuffix("```")
    verdict = json.loads(said)
    if not isinstance(verdict.get("passed"), bool) or not isinstance(verdict.get("why"), str):
        raise ValueError("not a verdict: %s" % said[:200])
    return {"passed": verdict["passed"], "why": verdict["why"], "model": model}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("exp")
    parser.add_argument("--model", default="claude-sonnet-5-5")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    exp = paths.RESULTS / args.exp
    suite = run.SUITES[json.loads((exp / "config.json").read_text(encoding="utf-8"))["suite"]]
    tasks = suite.load()
    suite.RECORDS.mkdir(parents=True, exist_ok=True)
    todo = []
    for path in sorted(exp.glob("*/*.jsonl")):
        name, rep = path.stem.rsplit("-r", 1)
        run_token = run.token(exp.name, path.parent.name, name, int(rep))
        verdict = suite.RECORDS / ("%s.json" % run_token)
        if not verdict.exists():
            todo.append((path, suite.prompt(tasks[name], run_token), verdict))

    def one(path, task, verdict):
        try:
            found = judge(task, path.read_text(encoding="utf-8", errors="replace"), args.model)
        except (subprocess.CalledProcessError, ValueError, KeyError) as exc:
            return "%s/%s: not judged (%s)" % (path.parent.name, path.stem, exc)
        verdict.write_text(json.dumps(found, indent=2), encoding="utf-8")
        return "%s/%s: %s, %s" % (path.parent.name, path.stem, "pass" if found["passed"] else "fail", found["why"])

    print("%d runs to judge" % len(todo), flush=True)
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        for line in pool.map(lambda item: one(*item), todo):
            print(line, flush=True)


if __name__ == "__main__":
    main()
