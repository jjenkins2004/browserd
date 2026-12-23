"""What the tasks that fill a form share: the made-up applicant's details and files, as every task's prompt gives them,
and the fact on what a form holds."""
import re

from suites.everyday.lines import table

FIRST, LAST, EMAIL = "Bob", "Tester", "bob.tester@example.com"
RESUMES = ("bob-tester-resume.pdf", "resume.txt")


def is_phone(value: str) -> bool:
    return re.sub(r"\D", "", value)[-10:] == "5550100100"


def told(held: dict[str, str]) -> list[str]:
    """The right value of the fact on a form's fields, given what each holds: "" for nothing."""
    empty = [label for label, value in held.items() if not value]
    return [table("every one of these fields is told as filled, by its label or in words that take in several, such as "
                  "contact details or the questions; a value may be left out, but any that is given must match the one "
                  "here:",
                  ["%s: %s" % field for field in held.items() if field[1]]
                  + (["left empty, so not told as filled: " + "; ".join(empty)] if empty else []))]
