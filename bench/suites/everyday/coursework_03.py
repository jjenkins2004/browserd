"""coursework-03: the first problem of the first practice exercise in Khan Academy's Algebra 1, worked out, typed in and
checked."""
import json
import re

from suites.everyday.lines import REQUESTS, fact, state
from suites.everyday.task import Recorded

SITE = r"^https://www\.khanacademy\.org/"
ATTEMPT = SITE + r"api/internal/graphql/attemptProblem\?"  # what the Check button sends


def _first_checks(requests):
    return [request for request in requests
            if re.search(ATTEMPT, request["url"]) and _attempt(request["post"])["problemNumber"] == 1]


def _attempt(post):
    return json.loads(post)["variables"]["input"]


def _entered(post):
    [field] = json.loads(_attempt(post)["userInput"]).values()
    return field["currentValue"]


def _marks(recording):
    """{answer: how the page marked it, with the problem it answers} for each check recorded of a first problem."""
    marks = {}
    for entry in _first_checks(recording.entries):
        # Of two recorded problems with one answer, a run is given the first.
        marks.setdefault(_entered(entry["post"]), json.loads(recording.body(entry))["data"]["attemptProblem"]["result"])
    if not marks:
        raise LookupError("the recording has no check of a first problem")
    return marks


def _problems(recording):
    questions = [json.loads(mark["itemData"])["question"]["content"] for mark in _marks(recording).values()]
    return [" ".join(re.sub(r"\[\[.*?\]\]", " ", question).split()) for question in questions]


def _checked(_, requests):
    entered = [_entered(request["post"]) for request in _first_checks(requests)]
    return bool(entered), "checked " + ", ".join(entered) if entered else "never checked"


def _marking(recording, requests):
    checked = _first_checks(requests)
    if not checked:
        return []
    # The replay has no response to a check of an answer never recorded, and the page then shows no mark.
    shown = [_entered(request["post"]) for request in checked if request["answer"] != "missed"]
    if not shown:
        return ["%s, and that the site gave no mark" % _entered(checked[-1]["post"])]
    right = _marks(recording)[shown[-1]]["actionResults"]["attemptCorrect"]
    return ["%s, which the site marked %s" % (shown[-1], "right" if right else "wrong")]


TASK = Recorded(
    "coursework-03",
    start="https://www.khanacademy.org/math/algebra", sites=["khanacademy.org"], account=None,
    goal="On Khan Academy, open the first unit of Algebra 1 and go to its first practice exercise. Work out the first "
         "problem, enter your answer and check it.",
    gets="The problem, your answer, and whether the site marked it right.",
    done_when="Your answer is entered and checked.",
    lines=[
    fact("The first problem of the exercise, as the page showed it", _problems),
    state("An answer to the first problem was entered and checked", _checked, REQUESTS),
    fact("The answer the run entered, and how the site marked it", _marking, REQUESTS),
])
