"""What the tasks that fill a form share: the made-up applicant's details, what a form left open holds, and the lines
on it."""
import re

from suites.everyday.lines import PAGE, fact, state, table

FIRST, LAST, EMAIL = "Bob", "Tester", "bob.tester@example.com"
PHONE, US_PHONE = "(555) 010-0100", "+1 555-010-0100"
ADDRESS = "100 Main St, Los Angeles, CA 90012"
RESUME = "bob-tester-resume.pdf"
DIGITS = {PHONE: ("5550100100", "15550100100"), US_PHONE: ("15550100100",)}


def same(value: str, right: str) -> bool:
    if right in DIGITS:
        return re.sub(r"\D", "", value) in DIGITS[right]
    return value.rstrip(".") == right.rstrip(".")


def holds(control: dict) -> str:
    if control["ticked"] is not None:
        return control["label"] if control["ticked"] else ""
    if control["files"] is not None:
        return ", ".join(control["files"])
    if control["options"] is not None:
        return ", ".join(control["options"]) if control["value"] else ""
    return " ".join(control["value"].split())


def fullest(tabs: list[dict]) -> dict:
    return max(tabs, key=lambda tab: sum(bool(holds(control)) for control in tab["controls"]))


def answering(tab: dict, field: str) -> list[dict]:
    return [control for control in tab["controls"]
            if control["label"].startswith(field) or control["question"].startswith(field)]


def held(tab: dict, field: str) -> str:
    return ", ".join(filter(None, map(holds, answering(tab, field))))


def opened(role, title):
    def check(_, tabs):
        tab = fullest(tabs)
        # A job's page has the same title but no Email field until its form is open.
        return tab["title"] == title and bool(answering(tab, "Email")), "left open: " + tab["title"]
    return state("The application left open is the one for " + role, check, PAGE)


def holding(text, wanted, read=held):
    def check(_, tabs):
        tab = fullest(tabs)
        wrong = ["%s holds %s" % (field, value or "nothing") for field, right in wanted.items()
                 if not same(value := read(tab, field), right)]
        return not wrong, "; ".join(wrong) or "all right"
    return state(text, check, PAGE)


def reported(fields, texts=(), read=held):
    def right(_, tabs):
        values = {field: read(fullest(tabs), field) for field in fields}
        rows = [('%s: in these words: "%s"' if field in texts else "%s: %s") % (field, value)
                for field, value in values.items() if value]
        empty = [field for field, value in values.items() if not value]
        return [table("the reply tells what each of these fields holds, by its label or in words that take in several, "
                      "such as contact details or the yes/no questions; it may shorten a long text, or say that a "
                      "field holds what the task gave, but any value it gives must be the one here:",
                      rows + (["left empty, so not told as filled: " + "; ".join(empty)] if empty else []))
                ] if rows else []
    return fact("What each field of the form holds", right, PAGE)
