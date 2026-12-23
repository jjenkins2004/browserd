#!/usr/bin/env python3
"""Grade an everyday experiment's runs on their tasks' checklists (../suites/checklists/): each run without a verdict
gets one as <token>.json in the suite's RECORDS, which the suite's score reads.

    python bench/tools/judge.py <exp> [--model M] [--jobs N]

On a task whose mode is replayed, its script grades (../suites/checks/). On a live or mixed one a model does, told
nothing of the run's arm: it reads the prompt the run got, its reply, the trail of its browser calls with their replies
and, where there is one, the snapshot of the test Google account taken after the run (<token>.account.json in RECORDS);
on a mixed one also what the run sent to the replayed sites, from <token>.replay.json there. A run whose replay reported
errors there is void, and gets no verdict however often it is judged: the replay failed, not the agent. To run it again,
set it aside (../README.md, "The stops"). One whose grading fails, or whose task has no script yet, gets none either,
and the next judge.py tries it again. A verdict holds:

    items    each of the checklist's: {"text", "met", "why"}
    share    the share of them met
    passed   whether all are
    why      the unmet ones, by number, with each one's why; or "every item met"
    model    the model that judged, null for a script
"""
import argparse
import concurrent.futures
import json
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # bench/, for the imports below
import manifest  # noqa: E402
import paths  # noqa: E402
import procs  # noqa: E402
import run  # noqa: E402
import transcripts  # noqa: E402
from suites import checks  # noqa: E402

CALL_CUT = 800  # characters of a call's input kept in the trail
REPLY_CUT = 12000  # characters of a call's reply kept: a whole page snapshot, to check the values a reply reports
SENT_CUT = 200  # characters kept of a sent request's URL, and of its post
HEAD, TAIL = 20000, 100000  # a trail longer than HEAD + TAIL keeps its first HEAD and last TAIL characters
# The folder a saved snapshot, screenshot or download path begins with, which is the main server's or a worktree's:
# it would tell the arms apart.
OUTPUTS = re.compile(r"(?<= to )/[^\n]*?/(?:outputs|downloads)/")

PROMPT = """You grade one run of a browser agent on a task a person gave it, against a checklist. You see the task, the
agent's final reply, the trail of its browser calls with the replies they got and, where one was taken, a snapshot of
the test Google account it worked in, read from the account itself right after the run.

Judge each item on its own, by what it says: met or not met. Before it stands the evidence that decides it:
- reply: what the final reply says, with values the trail supports or, as for the transcript below, could have shown.
- transcript: what the trail shows. It leaves out the screenshots the agent saw (a reply marked [N images] held N) and
  cuts long replies: for what one of those could have shown (a value, a page state such as "saved", what a step did),
  the final reply's word is enough, unless the trail contradicts it.
- account: what the snapshot shows, never what the reply or the trail claims the account holds. An item about the
  reply is checked against the snapshot.{requests}
An item that says something was not done is met unless its evidence shows it done. Ignore style and formatting.

The agent had no file system: a file the task says to write counts as written when its contents are in the reply.

Answer with JSON only, no code fences: a list with one object per item, by the number it has below:
[{{"item": <number>, "why": "<one sentence, with the value found>", "met": true or false}}, ...]

## The task, as the agent got it
{task}

## The checklist
{items}

## The agent's final reply
{answer}

## The trail
{trail}{sent}

## The account after the run
{account}"""


# PROMPT's {requests} and {sent} on a mixed task; a live one, whose requests are not logged, has neither.
REQUESTS = """
- requests: what the run sent to the replayed sites (those of the task outside the test account, each run on a
  recording), listed after the trail. The pages' own calls are there too, such as their telemetry: count only one meant
  to do what the item names, even if the trail shows it failing."""
SENT = """

## What the run sent to the replayed sites
Every request to them but GETs and CORS preflights, in order: its method, URL and post, long ones cut.
{lines}"""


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


def sent(requests, sites):
    """A tally's requests to one of sites that may have changed something there, a line each: no GET or preflight, and
    none of a live tab, whose post the tally leaves out. Those to other hosts are telemetry."""
    lines = []
    for request in requests:
        host = urllib.parse.urlsplit(request["url"]).hostname or ""
        if (request["method"] not in ("GET", "OPTIONS") and request["answer"] != "live"
                and any(host == site or host.endswith("." + site) for site in sites)):
            post = " ".join((request["post"] or "").split())
            lines.append(" ".join([request["method"], request["url"][:SENT_CUT], post[:SENT_CUT]]))
    return "\n".join(lines) or "(none)"


def judge(task, transcript, items, account, lines, model):
    """The model's (met, why) for each of items on one run, whose prompt was task. account is the snapshot's text, or
    None when none was taken, which leaves every item it decides unmet; lines is what sent gives, or None on a live
    task. Raises ValueError when the model's answer is not the one asked for."""
    asked = {number: item for number, item in enumerate(items, 1)
             if account is not None or item["evidence"] != "account"}
    prompt = PROMPT.format(
        task=task, answer=checks.final_reply(transcript) or "(none: the run ended without a reply)",
        trail=trail(transcript), requests="" if lines is None else REQUESTS,
        sent="" if lines is None else SENT.format(lines=lines),
        account=account or "(no snapshot was taken: judge the items above without one)",
        items="\n".join("%d. [%s] %s%s" % (number, item["evidence"], item["text"],
                                           " Expected: %s" % item["value"] if item["value"] else "")
                        for number, item in asked.items()))
    out = subprocess.run(procs.command([run.CLAUDE, "-p", "--model", model, "--output-format", "json", "--tools", "",
                                        "--strict-mcp-config", "--mcp-config", '{"mcpServers": {}}',
                                        "--setting-sources", "project", "--no-session-persistence"]),
                         input=prompt.encode("utf-8", "replace"),  # a binary post can hold lone surrogates
                         capture_output=True, cwd=paths.DATA, env=run._env(), check=True)
    said = json.loads(out.stdout)["result"].strip().removeprefix("```json").removeprefix("```").removesuffix("```")
    found = {each["item"]: (each["met"], each["why"]) for each in json.loads(said)}
    if found.keys() != asked.keys() or not all(isinstance(met, bool) and isinstance(why, str)
                                               for met, why in found.values()):
        raise ValueError("not an answer for each item: %s" % said[:200])
    return [found.get(number, (False, "no snapshot of the account was taken after the run"))
            for number in range(1, len(items) + 1)]


def selects_all(commit):
    """Whether Meta+A selects what a box holds on browserd at commit, by the test of it there: no transcript shows it.
    Raises RuntimeError when git has no such commit."""
    found = subprocess.run(["git", "-C", str(paths.ROOT), "grep", "-qF", "Meta+A selects what a box holds", commit,
                            "--", "tests"], capture_output=True, text=True)
    if found.returncode > 1:
        raise RuntimeError(found.stderr.strip())
    return found.returncode == 0


def grade(suite, task, transcript, run_token, model, meta_a):
    """The verdict on one run of task. meta_a is what selects_all says of its browserd."""
    checklist = json.loads((suite.CHECKLISTS / (task["id"] + ".json")).read_text(encoding="utf-8"))
    items, tally = checklist["items"], {"requests": [], "errors": []}
    if checklist["mode"] != "live":
        tally = json.loads((suite.RECORDS / (run_token + ".replay.json")).read_text(encoding="utf-8"))
    if tally["errors"]:
        raise ValueError("void, its replay failed: " + tally["errors"][0])
    if checklist["mode"] == "replayed":
        model = None
        check = checks.script(task["id"])
        results = check(checks.Run(transcript, tally["requests"], manifest.RECORDINGS / task["id"], meta_a))
        if len(results) != len(items):
            raise ValueError("its script gives %d results for %d items" % (len(results), len(items)))
    else:
        account = suite.RECORDS / (run_token + ".account.json")
        lines = sent(tally["requests"], suite.hosts(task)) if checklist["mode"] == "mixed" else None
        results = judge(suite.prompt(task, run_token), transcript, items,
                        account.read_text(encoding="utf-8") if account.exists() else None, lines, model)
    unmet = ["%d: %s" % (number, why) for number, (met, why) in enumerate(results, 1) if not met]
    return {"items": [{"text": item["text"], "met": met, "why": why} for item, (met, why) in zip(items, results)],
            "share": (len(items) - len(unmet)) / len(items), "passed": not unmet,
            "why": "; ".join(unmet) or "every item met", "model": model}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("exp")
    parser.add_argument("--model", default="claude-sonnet-5-5")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    exp = paths.RESULTS / args.exp
    config = json.loads((exp / "config.json").read_text(encoding="utf-8"))
    suite = run.SUITES[config["suite"]]
    meta_a = {side: selects_all(commit) for side, commit in config.get("commits", {}).items()}
    tasks = suite.load()
    suite.RECORDS.mkdir(parents=True, exist_ok=True)
    todo = []
    for path in sorted(exp.glob("*/*.jsonl")):
        name, rep = path.stem.rsplit("-r", 1)
        run_token = run.token(exp.name, path.parent.name, name, int(rep))
        if not (suite.RECORDS / (run_token + ".json")).exists():
            todo.append((path, name, run_token))

    def one(path, name, run_token):
        label = "%s/%s" % (path.parent.name, path.stem)
        try:
            found = grade(suite, tasks[name], path.read_text(encoding="utf-8", errors="replace"), run_token, args.model,
                          meta_a[path.parent.name] if meta_a else False)  # no commits: taken as a build without it
            (suite.RECORDS / (run_token + ".json")).write_text(json.dumps(found, indent=2), encoding="utf-8")
        except Exception as exc:  # a script reads real sites' pages, and one that fails must not stop the others
            return "%s: not graded (%s: %s)" % (label, type(exc).__name__, exc)
        return "%s: %.0f%% of items met, %s" % (label, 100 * found["share"], found["why"])

    print("%d runs to grade" % len(todo), flush=True)
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        for line in pool.map(lambda item: one(*item), todo):
            print(line, flush=True)


if __name__ == "__main__":
    main()
