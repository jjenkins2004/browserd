"""What a run is graded on, but for the tabs it left open and the account's snapshot (task.py): its final reply, its
requests and the recording it ran on."""
import functools
import html
import json
import re

import transcripts


def final_reply(transcript: str) -> str:
    reply = ""
    for event in transcripts.events(transcript):
        if event.get("type") == "result":
            reply = event.get("result") or ""
    return reply


def text_of(markup: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", markup)).split())


def found(pattern: str, page: str) -> tuple:
    match = re.search(pattern, page, re.S)
    if not match:
        raise ValueError("a recorded page shows nothing like %s" % pattern)
    return match.groups()


class Requests(list):
    def answered(self, url: str) -> list[dict]:
        return [request for request in self if request["answer"] != "missed" and re.search(url, request["url"])]


class Recording:
    def __init__(self, folder):
        self.folder = folder

    @functools.cached_property
    def entries(self) -> list[dict]:
        return [json.loads(line) for line in (self.folder / "entries.jsonl").read_text(encoding="utf-8").splitlines()]

    def body(self, entry) -> str:
        return (self.folder / "bodies" / entry["body"]).read_text(encoding="utf-8", errors="replace")

    def pages(self, url: str) -> list[str]:
        found = [self.body(entry) for entry in self.entries
                 if entry["status"] == 200 and entry.get("body") and re.search(url, entry["url"])]
        if not found:
            raise LookupError("nothing recorded at %s" % url)
        return found
