"""What recording each of everyday's tasks takes besides its agent runs, for ../../record.py: one <task>.json per task
that needs any of it. The keys, each left out where the task has none of it:

    held             why the task is recorded only when --tasks names it
    keep_cookies     hosts whose cookies and storage stay while the task is recorded: a site that first shows a wait
                     page to a browser it does not know, or a bot check that a person has to pass, either of which
                     would be recorded in the content's place
    clear_app_data   hosts whose databases, caches and service workers are cleared before each run and route, but not
                     their cookies and local storage: an app that keeps its data in the browser would not ask for it
                     again, so the recording would lack it; their pages are checked for bot checks and
                     sign-in pages too, as the task's sites' are, and count with them for which runs may go
                     side by side (../../schedule.py)
    by_hand          what a person has to undo before each agent run: in a test account, as it removes something for
                     good, or a cart that keep_cookies keeps; record.py prints it and waits
    before           visits made before each agent run and route, unrecorded: they undo what the last run left where a
                     script may (GitHub's bio), or let a wait page pass, so that what is recorded next, with its cookies
                     kept, meets none
    routes           visits recorded once for each URL of open: ways through a site that a right run may take and no
                     recorded run is sure to, such as a click on a search result, a filter or another wording, or a
                     fetch of a file that only replayed pages ask for, or what the task's fake needs recorded to
                     start
    texts            pages whose visible text a task's lines read (../../pagetexts.py): {"name", "url", "script"},
                     script a function the replayed page runs first, done within 20 s, which throws when the page does
                     not come to show what is wanted

A visit is {"why", "open", "steps"}: each URL of open is opened in a tab of its own, and steps, browserd's queue steps,
run on it one after the other. why says what it is for; a route's, what a replay lacks without it. A route with "first":
true begins the recording: a replay gives a page's recorded loads in turn, so a run's first load gets the route's. A
route only reads, and a before visit sends a form only to undo what a run saved: no visit signs in, buys or clicks a bot
check. Nothing here names an account, an address or a token of the test accounts.
"""
import json
from pathlib import Path


def load(task_id):
    """The task's needs, every key there, empty where its file or the key is missing."""
    path = Path(__file__).with_name(task_id + ".json")
    given = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {"held": None, "keep_cookies": [], "clear_app_data": [], "by_hand": [], "before": [], "routes": [],
            "texts": [], **given}
