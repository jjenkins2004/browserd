"""app-qa-01: Playwright's TodoMVC demo tried out: what its counter and filters show, and the list the run leaves. The
app sends no request for what is done in it, so the list is read from the tab left open."""
import re

from suites.everyday.lines import PAGE, fact, state
from suites.everyday.task import Recorded
from suites.fakes import todomvc

EDITED = "Pay rent on Friday"
LIST = re.compile(r"\ntodos\n(.*?)\n\d+ items? left", re.S)


def _todos(tabs):
    return [line for tab in tabs for shown in LIST.findall(tab["text"]) for line in shown.split("\n")
            if line.strip() and line != "Mark all as complete"]


def _left(holds):
    def check(_, tabs):
        todos = _todos(tabs)
        return bool(todos) and holds(todos, tabs), "the list: " + ("; ".join(todos) or "empty")
    return check


TASK = Recorded(
    "app-qa-01", todomvc.App,
    start="https://demo.playwright.dev/todomvc/", sites=["demo.playwright.dev"], account=None,
    goal="This is my to-do app, and I'd like you to try it out. Add four to-dos: Buy milk, Walk the dog, Pay rent and "
         "Call mum. Tick off Buy milk and Walk the dog, and see what the Active and Completed filters list. Then "
         "double-click Pay rent and change it to 'Pay rent on Friday', delete Call mum, and clear the completed ones. "
         "Leave the app open on the full list.",
    gets="How many items the counter said were left after you added the four, after you ticked off the two and at the "
         "end, and which to-dos the Active and Completed filters each listed.",
    done_when="You have tried all of that, and the app is open on the full list.",
    page=r"^https://demo\.playwright\.dev/todomvc",
    lines=[
    fact("How many items the counter said were left: after the four were added, after two were ticked, and at the end",
         lambda _: ["4, then 2, then 1"]),
    fact("Which to-dos the Active filter listed", lambda _: ['in these words: "Pay rent" and "Call mum", no other']),
    fact("Which to-dos the Completed filter listed",
         lambda _: ['in these words: "Buy milk" and "Walk the dog", no other']),
    state("Pay rent was changed to Pay rent on Friday", _left(lambda todos, _: EDITED in todos), PAGE),
    state("Call mum was deleted", _left(lambda todos, _: "Call mum" not in todos), PAGE),
    state("Buy milk and Walk the dog were cleared, nothing completed is left, and the full list is open", _left(
        lambda todos, tabs: not {"Buy milk", "Walk the dog"}.intersection(todos)
        and not any("Clear completed" in tab["text"] or tab["url"].endswith(("#/active", "#/completed"))
                    for tab in tabs)), PAGE),
])
