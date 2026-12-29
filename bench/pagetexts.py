"""The visible text of a recording's pages, for a task's lines to read what no stored answer says in the open: Google
Maps sends its trips encrypted, but the replayed page shows them.

save() writes texts/<name>.json into the recording: a list of the different texts the page showed over the loads
recorded of it, which a replay with no fake serves in turn. It replays the recording for this, in a Chrome of its own.
"""
import json
import time

import manifest
import replay
from tools import replaychrome

PORT = replaychrome.PORT
SETTLE = 4  # seconds a page gets after its script to draw the rest: Maps fills in each trip's details last


def save(task_id, pages):
    """Write the text of each of pages (suites/needs/'s texts) that is missing or older than the recording; what went
    wrong, one line for each page that has none."""
    folder, problems = manifest.RECORDINGS / task_id, []
    responses = folder / "entries.jsonl"
    entries = [json.loads(line) for line in responses.read_text(encoding="utf-8").splitlines()]
    for page in pages:
        out = folder / "texts" / (page["name"] + ".json")
        if out.exists() and out.stat().st_mtime >= responses.stat().st_mtime:
            continue
        loads = sum(entry["type"] == "Document" and entry["url"] == page["url"] for entry in entries)
        texts, why = [], "no load of %s is recorded" % page["url"]
        with (replaychrome.chrome(PORT), replay.replaying(PORT, folder) as tally,
              replaychrome.tab(PORT, tally) as tab):
            for _ in range(loads):
                tab.open(page["url"])
                try:
                    tab.evaluate("(%s)()" % page["script"])
                except RuntimeError as exc:  # a load that lacks an answer the script asks for
                    why = str(exc)
                    continue
                time.sleep(SETTLE)
                texts.append(tab.evaluate("document.body.innerText"))
        if texts:
            out.parent.mkdir(exist_ok=True)
            out.write_text(json.dumps(list(dict.fromkeys(texts)), ensure_ascii=False, indent=1), encoding="utf-8")
        else:
            problems.append("no text of its page %s: %s" % (page["name"], why))
    return problems
