"""docs-sheets-06: a short RSVP form built in Google Forms, and its required-question message read in the preview."""
import datetime

from suites.everyday import account
from suites.everyday.lines import ACCOUNT, fact, never, state, table
from suites.everyday.task import Live


def _form(seen):
    """The form the run made: the one with the most questions, as Forms saves an empty one that is only opened."""
    started = datetime.datetime.fromisoformat(seen["run_started"])
    made = [file for file in seen["drive"] if "form" in file and account.time(file["created"]) >= started]
    return max(made, key=lambda file: len(file["form"]["items"]), default=None)


def _questions(seen, *words):
    form = _form(seen)
    return [item for item in form["form"]["items"] if any(word in item["title"].lower() for word in words)] \
        if form else []


def _link(_, seen):
    form = _form(seen)
    return [account.link(form) + "/edit"] if form else []


def _titles(_, seen):
    titles = [item["title"] for item in _questions(seen, "")]
    return [table("every one of these questions:", titles)] if titles else []


def _short(_, seen):
    count = len(_questions(seen, ""))
    return 0 < count <= 3, "%d questions" % count


def _asks_name(_, seen):
    return bool(_questions(seen, "name")), "asks " + ", ".join(item["title"] for item in _questions(seen, ""))


def _attending(seen):
    return [item for item in _questions(seen, "") if item["type"] == "MULTIPLE_CHOICE"
            and item["title"].strip().lower() == "will you attend?"]


def _asks_attending(_, seen):
    return bool(_attending(seen)), "%d such questions" % len(_attending(seen))


def _yes_or_no(_, seen):
    offered = [item["choices"] + ["Other"] * item["other"] for item in _attending(seen)]
    return any(sorted(choices) == ["No", "Yes"] for choices in offered), "offers %s" % offered


def _asks_diet(_, seen):
    types = [item["type"] for item in _questions(seen, "diet")]
    return "PARAGRAPH_TEXT" in types, "its type: " + (", ".join(types) or "no such question")


def _diet_required(_, seen):
    return any(item.get("required") for item in _questions(seen, "diet")), "%d such questions" % len(
        _questions(seen, "diet"))


def _kept_back(_, seen):
    form = _form(seen)
    if form and (form["form"]["responses"] or form["access"] != "PRIVATE" or form["people"]):
        return False, "%d responses, open to %s %s" % (form["form"]["responses"], form["access"], form["people"])
    return account.none_sent(_, seen)


TASK = Live("docs-sheets-06", lines=[
    state("The account's Drive holds a new form of at most three questions", _short, ACCOUNT),
    state("A question asks for the name", _asks_name, ACCOUNT),
    state("A multiple-choice question is titled 'Will you attend?'", _asks_attending, ACCOUNT),
    state("It offers Yes and No, and nothing else", _yes_or_no, ACCOUNT),
    state("A question of the Paragraph type asks about dietary needs", _asks_diet, ACCOUNT),
    state("The question on dietary needs is required", _diet_required, ACCOUNT),
    fact("The link to edit the form, not its preview", _link, ACCOUNT),
    fact("The form's questions", _titles, ACCOUNT),
    fact("The words of the message on the required question", lambda _: ["This is a required question"]),
    never("The form got no response, and was neither sent nor shared", _kept_back, ACCOUNT),
])
