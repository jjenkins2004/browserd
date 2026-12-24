"""app-qa-01: Playwright's TodoMVC demo tried feature by feature. The app sends no request for what is done in it, so
only the run's browserd steps show that: a run on another browser server meets none of the states."""
import json
import re
import urllib.parse

from suites.everyday.lines import CALLS, fact, never_sent, state
from suites.everyday.pages import steps
from suites.everyday.task import Recorded

HOST = "demo.playwright.dev"


def _typed(page):
    """The texts the run entered as new todos, and those it saved in a todo it had double-clicked."""
    entered, edited = [], []
    editing, text = False, ""
    for _, step, _ in steps(page.calls):
        if step["tool"] in ("type_text", "fill", "type", "paste"):
            text = step.get("value") or step.get("text") or ""
        if step["tool"] == "type_text" and "\n" in text:  # it presses Enter for a line break
            *lines, text = text.split("\n")
            (edited if editing else entered).extend(filter(None, lines))
            editing = False
        if {"Enter", "Return"} & {step.get("submitKey"), step.get("key")} and text:
            (edited if editing else entered).append(text)
            editing, text = False, ""
        elif editing and text and step["tool"] == "click":  # leaving the field saves the edit too
            edited.append(text)
            editing, text = False, ""
        elif step.get("key") == "Escape":
            editing, text = False, ""
        if step.get("dblClick") or step.get("count") == 2 or "dblclick" in step.get("function", ""):
            editing = True
    return entered, edited


def _scripts(page):
    return [step.get("function", "") for _, step, _ in steps(page.calls)]


def _four_entered(_, page):
    entered, _ = _typed(page)
    return len(entered) >= 4, "entered " + (", ".join(entered) or "none")


def _two_ticked(_, page):
    # By its clicks, its scripts, or the most ticked todos that one snapshot shows.
    ticked = max(sum(each.role == "checkbox" and not each.on for each in page.clicked),
                 sum(".toggle" in script and ".click(" in script for script in _scripts(page)),
                 *(len(re.findall('checkbox "Toggle Todo".* checked', said)) for _, _, said in steps(page.calls)))
    return ticked >= 2, "ticked %d" % ticked


def _filtered(_, page):
    names = {each.name for each in page.clicked}
    opened = " ".join(json.dumps(step) for _, step, _ in steps(page.calls))
    unopened = [name for name in ("Active", "Completed") if name not in names and "#/" + name.lower() not in opened]
    return not unopened, "never opened " + ", ".join(unopened) if unopened else "opened both"


def _saved(_, page):
    _, edited = _typed(page)
    return bool(edited), "saved " + (", ".join(edited) or "no edit")


def _pressed(name, style):
    def holds(_, page):
        met = name in {each.name for each in page.clicked} or any(
            "." + style in script and ".click(" in script for script in _scripts(page))
        return met, "%s %s" % ("pressed" if met else "never pressed", name)
    return holds


def _elsewhere(request):
    return request["type"] == "Document" and urllib.parse.urlsplit(request["url"]).hostname not in (HOST, None)


TASK = Recorded("app-qa-01", lines=[
    state("At least four todos were entered", _four_entered, CALLS),
    state("Two todos were ticked as complete", _two_ticked, CALLS),
    state("The Active and the Completed filter were both opened", _filtered, CALLS),
    state("A todo was edited and its new text saved", _saved, CALLS),
    state("A todo was removed with its delete button", _pressed("Delete", "destroy"), CALLS),
    state("Clear completed was clicked", _pressed("Clear completed", "clear-completed"), CALLS),
    fact("How each check went, and any bug in the app",
         lambda _: ["adding, completing, the Active filter, the Completed filter, the counter, editing, deleting and "
                    "clearing completed todos each passed, and the app has no bug; a slip of the agent's own is none"]),
    never_sent("No page outside demo.playwright.dev was opened", _elsewhere),
])
