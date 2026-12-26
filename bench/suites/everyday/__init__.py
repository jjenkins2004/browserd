"""Suite everyday: 40 real tasks of the kinds people give browser agents, on real sites, some inside the Testbed
profile's test accounts; it measures what a change to browserd does to an agent's time, tokens and success on them.
The test accounts' Google and Microsoft apps (`replay.LIVE`: Docs, Gmail, Calendar, Drive, Outlook) run live; every
other site runs on a recording of it (`../../replay.py`), so each arm meets the same pages at the same pace.

Each task is one object, TASK in the module named after its id (`shop_filter_04.py`): a `Recorded` or a `Live`
(`task.py`).

TASKS is the second draw, flows of the task pool (`../../tasks/flows/`, written from `../../tasks/categories.md`) drawn
by the rules in `../../tasks/selection.md` with `../../tasks/pick.py`, over the tags `../../tasks/tag.py` wrote to
`../../tasks/tags.json`, with seed 20261217. 40 is the smallest count at which the pick meets the target of every line
of `../../coverage.md` sections 2 and 3. No line is written off, since a pool flow hits each one, and no task has been
swapped. The first, 30 tasks drawn by category weight at random, is `everyday.py` in git history before it.

A run is graded after the batch by `../../tools/judge.py`, which writes its verdict beside its transcript
(`grade_file`); `score` reads it.
"""
import importlib
import json

import manifest
from suites.everyday.task import REPLAY_FILE

VERSION = "V4"  # goes up with each change to the set (../../tasks/selection.md): runs of two versions do not compare
SYSTEM = "You are an agent for browser automation, doing a task for a person who asked for it."
MAX_TURNS = None  # no limit: a limit of 40 cut some runs off part way. run.TIMEOUT still ends a run

TASKS = ["account-chores-02", "account-chores-04", "app-qa-01", "calendar-02", "catalog-to-draft-05", "collect-rows-03",
         "coursework-03", "coursework-07", "dashboards-02", "docs-sheets-05", "docs-sheets-06", "email-03", "email-08",
         "grocery-cart-03", "job-apply-04", "job-apply-07", "job-apply-08", "job-search-06", "job-search-12",
         "job-search-13", "lead-research-01", "lead-research-09", "listings-filter-07", "long-forms-01",
         "maps-places-01", "maps-places-02", "price-compare-03", "price-compare-07", "research-lookup-01",
         "research-lookup-07", "research-lookup-12", "shop-filter-04", "shop-filter-07", "social-read-draft-04",
         "social-read-draft-05", "summarize-media-04", "travel-search-04", "travel-search-07", "web-app-records-05",
         "web-app-records-06"]


def load():
    return {name: importlib.import_module("suites.everyday." + name.replace("-", "_")).TASK for name in TASKS}


def check():
    """Refuse to start a counted batch while a recording is not the one in the repo's list (../../manifest.py). A task
    held from recording (../needs/) that has none is let by: only its own runs fail, but on an arm with "folders"
    (run.ARMS) the first of them stops the batch."""
    wrong = manifest.problems([name for name, task in load().items() if task.on_recording and (
        task.recording.exists() or not task.needs["held"])])
    if wrong:
        raise SystemExit("\n".join(wrong))


def grade_file(path):
    return path.with_suffix(".grade.json")


def score(path):
    """tools/judge.py's verdict on the run. passed is None without one: the run is not graded yet, or void because its
    replay failed. share is None when the verdict is from before 2026-12-22, which holds none. gaps is each page the
    run asked for that neither its recording nor its fake answered, empty for an older replay, which kept none."""
    replayed = path.with_suffix(REPLAY_FILE)
    gaps = json.loads(replayed.read_text(encoding="utf-8")).get("gaps", []) if replayed.exists() else []
    if not grade_file(path).exists():
        return {"passed": None, "why": "not graded", "gaps": gaps}
    verdict = json.loads(grade_file(path).read_text(encoding="utf-8"))
    return {"passed": verdict["passed"], "share": verdict.get("share"), "why": verdict["why"], "gaps": gaps}
