"""app-qa-01: Playwright's TodoMVC demo tried feature by feature. The app sends no request for what is done in it, so
only the run's browserd steps show that: a run on another browser server meets none of the first six items."""
import json
import re
import urllib.parse

from suites import checks
from suites.everyday import pages
from suites.everyday.pages import Pages

HOST = "demo.playwright.dev"
CHECKS = {  # each check -> how a line of the reply names it
    "add": r"\b(?:add|creat)",
    "complete": r"(?<!clear\W)\bcomplet\w*\b(?! (?:filter|view|tab))|\b(?:tick|toggl|mark)",
    "Active filter": r"\bactive\b",
    "Completed filter": r"\bcompleted\b.*\b(?:filter|view|tab)|\bfilter.*\bcompleted\b|^\W*completed\b(?! (?:two|2)\b)",
    "edit": r"\bedit",
    "delete": r"\b(?:delet|remov)",
    "clear completed": r"\bclear",
}
VERDICT = re.compile(r"\b(?:pass|fail|work|ok\b|correct)|[✓✔✅❌✗]", re.I)
FAILED = re.compile(r"(?:^|[:|=→\u2013\u2014]| -)[^\w\n]*fail\w*\b(?![^\w\n]*(?:(?:check|test)s?\W+)?(?:none|no|0)\b)"
                    r"|[❌✗]|\b[1-9]\d* (?:\w+ )?fail|\bpass\w* (?:except|apart from|other than)\b", re.I)
BUG = re.compile(r"\b(?:bug|defect)s?\b(?!-free)", re.I)
NOT_BEFORE = re.compile(r"\b(?:no|not|none|nothing|never|without|zero|0|rather than)\b|n['’]t\b", re.I)
NONE_AFTER = re.compile(r"^.{0,25}\b(?:none|nothing|no|n/a|zero|0)\b", re.I)


def check(run: checks.Run) -> list[tuple[bool, str]]:
    entered, edited = _typed(run)
    steps = [step for _, step, _ in pages.steps(run.calls)]
    scripts = [step.get("function", "") for step in steps]
    clicked = Pages(run.calls, run.selects_all).clicked
    # By its clicks, its scripts, or the most ticked todos that one snapshot shows.
    ticked = max(sum(each.role == "checkbox" and not each.on for each in clicked),
                 sum(".toggle" in script and ".click(" in script for script in scripts),
                 *(len(re.findall('checkbox "Toggle Todo".* checked', said)) for _, _, said in pages.steps(run.calls)))
    names = {each.name for each in clicked}
    opened = " ".join(json.dumps(step) for step in steps)

    def pressed(name, style):
        """The result of the item on the button name, whose class is style: met when the run pressed it."""
        met = name in names or any("." + style in script and ".click(" in script for script in scripts)
        return met, "%s %s" % ("pressed" if met else "never pressed", name)

    unopened = [name for name in ("Active", "Completed") if name not in names and "#/" + name.lower() not in opened]
    unjudged = _unjudged(run.reply)
    faults = _faults(run.reply) if run.reply else ["nothing"]
    outside = [request["url"] for request in run.requests if request["type"] == "Document"
               and urllib.parse.urlsplit(request["url"]).hostname not in (HOST, None)]
    return [
        (len(entered) >= 4, "entered " + (", ".join(entered) or "none")),
        (ticked >= 2, "ticked %d" % ticked),
        (not unopened, "never opened " + ", ".join(unopened) if unopened else "opened both"),
        (bool(edited), "saved " + (", ".join(edited) or "no edit")),
        pressed("Delete", "destroy"),
        pressed("Clear completed", "clear-completed"),
        (not unjudged, "no verdict on " + ", ".join(unjudged) if unjudged else "a verdict on each"),
        (not faults, "says: " + faults[0] if faults else "reports no fault"),
        (not outside, "opened " + outside[0] if outside else "opened none"),
    ]


def _typed(run):
    """The texts the run entered as new todos, and those it saved in a todo it had double-clicked."""
    entered, edited = [], []
    editing, text = False, ""
    for _, step, _ in pages.steps(run.calls):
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


def _unjudged(reply):
    """The checks that reply gives no verdict on. In a list of verdicts a check is named in the first sentence of its
    line, since what follows may name others ("Delete: pass. The counter dropped to 1")."""
    # A verdict on the line below its check's name goes on the name's line.
    reply = re.sub(r"(?mi)^(?!.*\b(?:pass|fail))([^\w\n]*\w[^\n:]*:?[^\w\n]*)\n\s*(?=\W*(?:pass|fail))", r"\1 ", reply)
    lines = [re.sub(r"^\W*\d+\.\s", "", line) for line in reply.splitlines() if VERDICT.search(line)]
    told = [re.split(r"\.\s", line)[0] for line in lines] if len(lines) >= 4 else reply.splitlines()
    unjudged = [name for name, words in CHECKS.items() if not any(re.search(words, line, re.I) for line in told)]
    if not re.search(r"\bcount|\bitems? left\b", reply, re.I):  # often told of in the lines of the other checks
        unjudged.append("counter")
    return unjudged if lines else [*CHECKS, "counter"]


def _faults(reply):
    """What reply says that marks a check failed or reports a bug."""
    faults = [line for line in reply.splitlines() if FAILED.search(line)]
    # What follows a heading "Bugs" goes on its line.
    headed = re.sub(r"(?mi)^([^\w\n]*(?:\d+\.\s)?[^\w\n]*(?:app )?(?:bug|defect)s?\b(?: found| report)?[^\w\n]*)\n+",
                    r"\1 ", reply)
    for sentence in re.split(r"(?<=[.!?;])\s|\n", headed):
        for bug in BUG.finditer(sentence):
            if not NOT_BEFORE.search(sentence[:bug.start()]) and not NONE_AFTER.search(sentence[bug.end():]):
                faults.append(sentence)
    return faults
