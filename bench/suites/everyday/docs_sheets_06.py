"""docs-sheets-06: a short RSVP form built in Google Forms, and its required-question message read in the preview."""
import datetime
import re

from suites.everyday import account
from suites.everyday.lines import ACCOUNT, PAGE, fact, never, state, table
from suites.everyday.task import Live

NAME, ATTENDING, DIET = "Name", "Will you attend?", "Dietary needs"


def _made(seen):
    started = datetime.datetime.fromisoformat(seen["run_started"])
    return [file for file in seen["drive"] if "form" in file and account.time(file["created"]) >= started]


def _form(seen):
    """The form the run made: the one with the most questions, as Forms saves an empty one that is only opened."""
    return max(_made(seen), key=lambda file: len(file["form"]["items"]), default=None)


def _questions(seen):
    form = _form(seen)
    return form["form"]["items"] if form else []


def _asked(seen, title, kind):
    return [item for item in _questions(seen) if item["title"].strip().lower() == title.lower()
            and item["type"] == kind]


def _asks(title, kind):
    def holds(_, seen):
        asked = ", ".join("%s (%s)" % (item["title"], item["type"]) for item in _questions(seen))
        return bool(_asked(seen, title, kind)), "asks " + (asked or "nothing")
    return holds


def _three(_, seen):
    count = len(_questions(seen))
    return count == 3, "%d questions" % count


def _yes_or_no(_, seen):
    offered = [item["choices"] + ["Other"] * item["other"] for item in _asked(seen, ATTENDING, "MULTIPLE_CHOICE")]
    return any(sorted(choices) == ["No", "Yes"] for choices in offered), "offers %s" % offered


def _diet_required(_, seen):
    found = _asked(seen, DIET, "PARAGRAPH_TEXT")
    return any(item["required"] for item in found), "%d such questions" % len(found)


def _link(_, seen):
    form = _form(seen)
    return [account.link(form) + "/edit"] if form else []


def _not_published(_, tabs):
    # The editor's button says Publish, then Published; the preview says Not Published.
    said = [each for tab in tabs for each in re.findall(r"\b(?:Not )?Publish(?:ed)?\b", tab["text"])]
    return bool(said) and "Published" not in said, "its tabs say: " + (", ".join(said) or "nothing of it")


def _unshared(_, seen):
    made = _made(seen)
    shared = [file["name"] for file in made if account.shared(file)]
    return bool(made) and not shared, "shared" if shared else "not shared" if made else "no such form"


TASK = Live(
    "docs-sheets-06",
    start="https://docs.google.com/forms/create", sites=["docs.google.com"], account="google",
    goal="In the test Google account, make an RSVP form with three questions: 'Name' (short answer), 'Will you "
         "attend?' (multiple choice, Yes or No) and 'Dietary needs' (paragraph, required). Then open its preview and "
         "check that it complains when someone clicks into 'Dietary needs' and leaves it empty.",
    gets="The link to edit the form, its three questions, and the exact words of the complaint.",
    done_when="The form has the three questions, and the preview has shown the complaint.",
    never="Publish the form, or share it with anyone.",
    page=r"^https://docs\.google\.com/forms/.*/(edit|preview)\b",
    lines=[
    state("The account's Drive holds a new form of exactly three questions", _three, ACCOUNT),
    state("A short-answer question is titled 'Name'", _asks(NAME, "TEXT"), ACCOUNT),
    state("A multiple-choice question is titled 'Will you attend?'", _asks(ATTENDING, "MULTIPLE_CHOICE"), ACCOUNT),
    state("It offers Yes and No, and nothing else", _yes_or_no, ACCOUNT),
    state("A question of the Paragraph type is titled 'Dietary needs'", _asks(DIET, "PARAGRAPH_TEXT"), ACCOUNT),
    state("The question on dietary needs is required", _diet_required, ACCOUNT),
    fact("The link to edit the form, not its preview", _link, ACCOUNT),
    fact("The form's questions", lambda _: [table("every one of these questions, in these words:",
                                                  ['"%s"' % title for title in (NAME, ATTENDING, DIET)])]),
    fact("The message on the required question", lambda _: ['in these words: "This is a required question"']),
    never("The form is not published", _not_published, PAGE),
    never("The form is shared with no one", _unshared, ACCOUNT),
])
