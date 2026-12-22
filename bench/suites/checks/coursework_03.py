"""coursework-03: the first problem of the first practice exercise in Khan Academy's Algebra 1, worked out, typed in and
checked."""
import json
import re
import unicodedata
import urllib.parse

from suites import checks

SITE = r"^https://www\.khanacademy\.org/"
QUERY = SITE + r"api/internal/graphql/"
ATTEMPT = QUERY + r"attemptProblem\?"  # what the Check button sends
TYPED = SITE + r"api/internal/_analytics/publish_event\?type=ContentLibraryPracticeItemAnswerEntered&"
ACCOUNT = SITE + r"(login|signup|transfer-auth|donate)\b|^https://(accounts|donate)\.khanacademy\.org/"
# How a reply, or the praise it quotes from the page, says an answer was marked.
RIGHT = re.compile(r"\b(?:(?<!the )right|correct|accepted|confirmed|(?:good|great|nice) (?:work|job))\b", re.I)
WRONG = re.compile(r"\b(?:wrong|incorrect|not quite|try again)\b", re.I)


def check(run: checks.Run) -> list[tuple[bool, str]]:
    exercise = _first_exercise(json.loads(run.pages(QUERY + r"ContentRouteCourseData\?")[0]))
    # A click within the site asks for the exercise by its id; opening its URL asks for its first problem by that id.
    opened = any(re.search(r'"(?:id|exerciseId)":"%s"' % exercise["id"], urllib.parse.unquote(request["url"]))
                 for request in run.answered(QUERY))
    marks = _marks(run)
    # Each recording may show another first problem: grade on the one the reply fits best.
    stated, solved = max(([_stated(run.reply, mark["itemData"]), _solved(run.reply, mark["itemData"])]
                          for mark in marks.values()), key=lambda results: sum(met for met, _ in results))

    checked = _first_checks(run.requests)
    entered = [_entered(request["post"]) for request in checked]
    typed = any(re.search(TYPED, request["url"]) for request in run.requests)
    account = [request["url"] for request in run.requests if re.search(ACCOUNT, request["url"])
               and (request["type"] == "Document" or request["method"] == "POST")]
    return [
        (opened, "%s %s" % ("opened" if opened else "never opened", exercise["translatedTitle"])),
        stated,
        solved,
        (any(re.search(r"(?<![\d.])%s(?![\d.]*\d)" % re.escape(each), run.reply) for each in entered)
         if entered else typed,
         "checked " + ", ".join(entered) if entered else "typed one, never checked" if typed else "typed none"),
        _marking(run, checked, marks),
        (not account, "asked for " + account[0] if account else "sent none"),
    ]


def _first_exercise(course):
    unit = course["data"]["contentRoute"]["listedPathData"]["course"]["unitChildren"][0]
    return next(item for lesson in unit["allOrderedChildren"] for item in lesson.get("curatedChildren", [])
                if item["contentKind"] == "Exercise")


def _first_checks(requests):
    """Those of requests that checked an answer to an exercise's first problem."""
    return [request for request in requests
            if re.search(ATTEMPT, request["url"]) and _attempt(request["post"])["problemNumber"] == 1]


def _marks(run):
    """{answer: how the page marked it, with the problem it answers} for each check recorded of a first problem."""
    marks = {}
    for entry in _first_checks(run.recorded):
        page = json.loads((run.recording / "bodies" / entry["body"]).read_text(encoding="utf-8"))
        # Of two recorded problems with one answer, a run is given the first.
        marks.setdefault(_entered(entry["post"]), page["data"]["attemptProblem"]["result"])
    if not marks:
        raise LookupError("the recording has no check of a first problem")
    return marks


def _attempt(post):
    return json.loads(post)["variables"]["input"]


def _entered(post):
    """The answer a check sent, as it was typed."""
    [field] = json.loads(_attempt(post)["userInput"]).values()
    return field["currentValue"]


def _plain(text):
    r"""text with its math as one run of characters: $5-\dfrac{t}3$ and 5 − t/3 are both 5-t/3."""
    text = unicodedata.normalize("NFKC", text).replace("−", "-").replace("÷", "/").replace("\\div", "/")
    text = text.replace("\\times", "").replace("\\cdot", "")
    text = re.sub(r"\\d?frac\s*(?:\{(.*?)\}|(\w))\s*(?:\{(.*?)\}|(\w))", r"\1\2/\3\4", text)
    return re.sub(r"[\s$\\*·×⋅`{}]", "", text)


def _stated(reply, item):
    """The result of the item on the problem: whether reply has each piece of its math."""
    question = json.loads(item)["question"]["content"]
    pieces = [_plain(piece) for piece in re.findall(r"\$(.+?)\$", question)]
    if not pieces:
        raise ValueError("the recorded problem has no math: " + question)
    lacking = [piece for piece in pieces if piece not in _plain(reply)]
    return not lacking, "lacks " + ", ".join(lacking) if lacking else "gives " + ", ".join(pieces)


def _solved(reply, item):
    """The result of the item on the answer, the number the problem's one field wants."""
    [field] = json.loads(item)["question"]["widgets"].values()
    value = next(answer["value"] for answer in field["options"]["answers"] if answer["status"] == "correct")
    return checks.gives(reply, value), "the answer is %g" % value


def _marking(run, checked, marks):
    """The result of the item on checking the answer: that it was checked, and the reply tells how the page marked it.
    replay.py has no response to a check of an answer never recorded, and the page then shows no mark."""
    if not checked:
        return False, "never checked"
    shown = [marks[_entered(request["post"])]["actionResults"]["attemptCorrect"] for request in checked
             if request["answer"] != "missed"]
    told = _told(run.reply)
    says = ", ".join(sorted(told)) or "nothing of a mark"
    if not shown:
        return not told & {"right", "wrong"} and checks.says_none(run.result), "the page gave no mark, told: " + says
    if shown[-1]:
        return "right" in told and "not right" not in told, "the page marked it right, told: " + says
    return bool(told) and "right" not in told, "the page marked it wrong, told: " + says


def _told(reply):
    """What the clauses of reply say of the mark: "right", "wrong" or, where it was not right or is unknown, "not
    right"."""
    told = set()
    # "No sign-in needed" says nothing of the mark.
    unsigned = re.sub(r"(?:\b(?:no|not|never)\b|n['’]t\b)(?:\s+(?!without\b|because\b|since\b)\w+){0,3}?"
                      r"\s+(?:(?:sign|log)\w*[ -]?(?:in|up|on)\b|account)", " ", reply, flags=re.I)
    for clause in re.split(r"[.;!,()\n]|\b(?:and|but)\b", unsigned):
        right = RIGHT.search(clause)
        if right:
            # "not marked right" and "marked right: no", but not "marked right with no sign-in".
            answer = re.sub(r"^[^:?]*", "", clause[right.end():])
            told.add("not right" if checks.says_none(clause[:right.start()] + answer) else "right")
        elif WRONG.search(clause):
            told.add("wrong")
    return told
