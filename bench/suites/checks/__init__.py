"""The scripts that grade everyday's replayed tasks: one module per task, named after its id with underscores
(shop_filter_04.py), whose check(run) takes a Run and returns a list of (met, why), one for each item of the task's
checklist (../checklists/<task>.json) in its order. met is a bool; why is a short reason with the value found, such as
"asked for max:12B". tools/judge.py runs it, and refuses a list of any other length. A module named after no task has
what some of them share: forms.py, applications.py, postings.py, shops.py, clicks.py.

To write one, start from research_lookup_12.py, read the task's checklist, its flow (../../tasks/flows/), its recording
and a transcript of a run, and keep to these:

- Work the right answer out from the recorded pages (run.pages), never write it in the script: recording the task again
  may change it. A page's own data (JSON in a script tag, an attribute or an API's answer) is steadier than its markup.
- Where the task's fake made what the run saw (a list for another filter or sort, an item's own page), make the fake
  from run.recording and ask it, as job_search_12.py and job_apply_04.py do: the check then grades what the run was
  served, not a recorded page it never saw.
- A task is recorded 2 or 3 times, so a page may be there in as many versions, and a run is given the first at its first
  load, the next at its next. A reply that matches any one of them is right: grade it on each, and take the result
  it fits best (best).
- For what a run opened, searched or filtered, read its requests (run.answered) before its calls: every arm's requests
  look alike, while each browser server words its calls and replies its own way. The calls show what sends no request,
  such as a value typed into a field.
- A missed request showed the run nothing, so it opened no page and set no filter, yet the run did send it, so it breaks
  a "never" item: read run.requests whole for those.
- Where the recording holds no value to match, a reply that says so (says_none) meets the item, and one that gives a
  value does not.
- run.pages raises when the recording has no such page. Let it, or raise when a page lacks what it should hold: judge.py
  then leaves the run not graded, since the recording or the script is what failed.

To try one, from bench/: checks.Run(<the transcript's text>, <the "requests" of its <token>.replay.json>,
<the task's recording folder>, <Run's selects_all>), then check(run) of its script. ../../README.md's Directory Layout
says where each file is, under <data folder>.
"""
import collections
import html
import importlib
import json
import re
import typing
import unicodedata
from pathlib import Path

import transcripts

_LABEL = re.compile(r"^\W*(RESULT|DONE|BLOCKED):", re.M)
_NONE = re.compile(r"\b(?:not?|cannot|none|n/a|missing|un(?:available|known|stated|specified|reported))\b|n['’]t\b",
                   re.I)
# A number, its decimals, and the scale it is written with.
_NUMBER = re.compile(r"(?<![\w.,])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?"
                     r"(\s?(?:thousand|million|billion|trillion)|(?:[kmbt]|bn|tn)(?![a-z]))?(?!\d|[.,]\d)", re.I)
_SCALE = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "b": 1e9, "bn": 1e9, "billion": 1e9, "t": 1e12,
          "tn": 1e12, "trillion": 1e12}


class Call(typing.NamedTuple):
    """One call of the browser server's: its tool, such as "queue", its input and the text of its reply."""
    tool: str
    input: dict
    reply: str


def final_reply(transcript: str) -> str:
    """The agent's final reply, or "" when the run ended without one."""
    reply = ""
    for event in transcripts.events(transcript):
        if event.get("type") == "result":
            reply = event.get("result") or ""
    return reply


class Run:
    """What a check reads of one run.

    reply, result, done, blocked: the agent's final reply whole, and what follows its RESULT, DONE and BLOCKED labels:
        every part of the result when RESULT comes twice, the last DONE and BLOCKED; "" for what is missing, all four
        when the run ended without a reply.
    calls: its Calls, in order.
    requests: every request its tabs made, in order, as ../../replay.py's tally holds them: {"method", "url", "post",
        "type", "answer"}.
    recording: the folder of the task's recording.
    recorded: the responses recorded there, in order, as entries.jsonl holds them.
    selects_all: whether Meta+A selected what a box held on the browserd the run used, as ../../tools/judge.py finds.
    """

    def __init__(self, transcript: str, requests: list[dict], recording: Path, selects_all: bool = False):
        self.reply = final_reply(transcript)
        labelled = _LABEL.split(self.reply)
        said: dict[str, str] = {}
        for label, text in zip(labelled[1::2], labelled[2::2]):
            earlier = said.get(label, "") if label == "RESULT" else ""
            said[label] = (earlier + "\n" + text.strip()).strip()
        self.result, self.done, self.blocked = (said.get(label, "") for label in ("RESULT", "DONE", "BLOCKED"))
        blocks = list(transcripts.blocks(transcript))
        replies = {block["tool_use_id"]: transcripts.text(block) for block in blocks
                   if block.get("type") == "tool_result"}
        self.calls = [Call(block["name"].split("__")[-1], block["input"], replies.get(block["id"], ""))
                      for block in blocks if block.get("type") == "tool_use"]
        self.requests = requests
        self.recording = recording
        self.selects_all = selects_all
        self.recorded = [json.loads(line) for line in
                         (recording / "entries.jsonl").read_text(encoding="utf-8").splitlines()]

    def answered(self, url: str) -> list[dict]:
        """The requests that got an answer, so the run may have seen it, whose URL matches the regex url (searched)."""
        return [request for request in self.requests
                if request["answer"] != "missed" and re.search(url, request["url"])]

    def pages(self, url: str) -> list[str]:
        """The text of each response recorded with status 200 whose URL matches the regex url (searched), in order.
        Raises LookupError when there is none."""
        found = [(self.recording / "bodies" / entry["body"]).read_text(encoding="utf-8", errors="replace")
                 for entry in self.recorded
                 if entry["status"] == 200 and entry.get("body") and re.search(url, entry["url"])]
        if not found:
            raise LookupError("nothing recorded at %s" % url)
        return found


def script(task: str) -> typing.Callable[[Run], list[tuple[bool, str]]]:
    """The check of the task's script. Raises ModuleNotFoundError when it has none yet."""
    return importlib.import_module("suites.checks." + task.replace("-", "_")).check


def best(results: typing.Iterable[list[tuple[bool, str]]]) -> list[tuple[bool, str]]:
    """The one of results, each a grading of the same items, with the most items met."""
    return max(results, key=lambda each: sum(met for met, _ in each))


def text_of(markup: str) -> str:
    """The text that markup shows, with single spaces."""
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", markup)).split())


def sections(text: str, names: list[str]) -> dict[str, str]:
    """{name: what text says of it} for each of names it holds, in the order it first names them: all that follows each
    mention of the name, up to the next mention of any. Case does not matter, nor which spaces or punctuation stand
    between a name's words, but a gap added or dropped does: "Wi-Fi" is not found in "WiFi". Where one name holds
    another, the longer is taken."""
    patterns = {name: r"[\W_]+".join(re.findall(r"[^\W_]+", name)) for name in sorted(names, key=len, reverse=True)}
    pieces = re.split(r"(?<![^\W_])(%s)(?![^\W_])" % "|".join(patterns.values()), text, flags=re.I)
    parts = collections.defaultdict(str)
    for mention, about in zip(pieces[1::2], pieces[2::2]):
        name = next(name for name, pattern in patterns.items() if re.fullmatch(pattern, mention, re.I))
        parts[name] += about + "\n"
    return dict(parts)


def unaccented(text: str) -> str:
    """text in lower case and without accents, as a reply may write a name: "penuelas" for "Peñuelas". It also rewrites
    some figures: "1½" becomes "11⁄2" and "²" becomes "2"."""
    return "".join(char for char in unicodedata.normalize("NFKD", text) if not unicodedata.combining(char)).lower()


def gives(text: str, value: float) -> bool:
    """Whether text holds value (not negative): exactly, or rounded or cut to the digits shown where it is written with
    a scale, as 90,204 is in 90.2k, 90K or 0.09 million."""
    for whole, decimals, scale in _NUMBER.findall(text):
        shown = float(whole.replace(",", "") + decimals)
        if scale:
            off = value / _SCALE[scale.strip().lower()] - shown
            if -0.5 <= off * 10 ** len(decimals[1:]) < 1:
                return True
        elif shown == value:
            return True
    return False


def says_none(text: str) -> bool:
    """Whether text denies something or says a value is missing, as "cannot ship", "none", "not shown" and "N/A" do."""
    return _NONE.search(text) is not None
