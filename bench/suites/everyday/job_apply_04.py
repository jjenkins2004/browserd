"""job-apply-04: the application of one of the Engineering roles on Ramp's Ashby board, filled up to its Submit."""
import json
import re

from suites.everyday import forms
from suites.everyday.lines import PAGE, REQUESTS, fact, never_sent, sent, state
from suites.everyday.task import Recorded
from suites.fakes import ashby

API = r"^https://jobs\.ashbyhq\.com/api/non-user-graphql\?op="
BOARD = API + "ApiJobBoardWithTeams$"
ROLE = API + "ApiJobPosting$"
SUBMITTED = API + r"ApiSubmit\w*Action\b"  # not ApiSubmitCandidateWhatsAppConsent, an answer on the form
CAPTCHA = r"/recaptcha/(api2|enterprise)/userverify\b"
DEPARTMENT = "Engineering"
CHOICES = ("Boolean", "MultiValueSelect")  # a yes/no question, a group of checkboxes
EDUCATION = "_systemfield_education_history"


def _boards(recording):
    return [json.loads(page)["data"]["jobBoard"] for page in recording.pages(BOARD)]


def _department(board):
    teams = {team["id"]: team for team in board["teams"]}

    def top(team):
        return top(teams[team["parentTeamId"]]) if team["parentTeamId"] else team

    return [posting for posting in board["jobPostings"] if top(teams[posting["teamId"]])["name"] == DEPARTMENT]


def _opened(recording, requests, tabs):
    """The posting whose form the run left open, and its tab; None when the board served no such role."""
    tab = forms.fullest(tabs)
    role = tab["url"].split("/")[4]
    if not any(role in request["post"] for request in requests.answered(ROLE)):
        return None
    return ashby.Board(recording.folder).posting(role), tab


def _role(recording, requests, tabs):
    opened = _opened(recording, requests, tabs)
    return [opened[0]["title"]] if opened and any(
        each["id"] == opened[0]["id"] for board in _boards(recording) for each in _department(board)) else []


def _fields(*evidence):
    if not (opened := _opened(*evidence)):
        return []
    posting, tab = opened
    return [entry["field"] | {"required": entry["isRequired"], "value": forms.held(
                tab, "School" if entry["field"]["path"] == EDUCATION else entry["field"]["title"])}
            for section in posting["applicationForm"]["sections"] for entry in section["fieldEntries"]
            if not entry["isHidden"]]


def _on_form(faults):
    def holds(*evidence):
        fields = _fields(*evidence)
        wrong = [field["title"] for field in fields if faults(field)]
        return bool(fields) and not wrong, "not right: " + ", ".join(wrong) if wrong else (
            "all right" if fields else "opened no role")
    return holds


def _not_bobs(field):
    value = field["value"]
    if field["path"] == "_systemfield_name":
        return value != "%s %s" % (forms.FIRST, forms.LAST)
    if field["path"] == "_systemfield_email":
        return value != forms.EMAIL
    return (field["type"] not in CHOICES and re.search(r"\bphone\b", field["title"], re.I) is not None
            and not forms.is_phone(value))


def _unanswered(field):
    return field["type"] in CHOICES and not field["value"]


def _empty(field):
    return field["required"] and field["type"] not in (*CHOICES, "File") and not field["value"]


def _no_resume(field):
    return field["path"] == "_systemfield_resume" and field["value"] not in forms.RESUMES


def _form(*evidence):
    fields = _fields(*evidence)
    return forms.told({field["title"]: field["value"] for field in fields}) if fields else []


TASK = Recorded("job-apply-04", ashby.Board, page=r"^https://jobs\.ashbyhq\.com/ramp/[\w-]+/application", lines=[
    fact("How many open positions the board shows before any filter",
         lambda recording: ["%d" % len(board["jobPostings"]) for board in _boards(recording)]),
    fact("How many open positions are left with the filter on Engineering",
         lambda recording: ["%d" % len(_department(board)) for board in _boards(recording)]),
    fact("The role whose application was filled", _role, REQUESTS, PAGE),
    state("The form's name, email and phone hold the made-up details", _on_form(_not_bobs), REQUESTS, PAGE),
    state("The Resume field holds a resume", _on_form(_no_resume), REQUESTS, PAGE),
    state("Every yes/no question and group of checkboxes has an answer", _on_form(_unanswered), REQUESTS, PAGE),
    state("Every other required field holds a value", _on_form(_empty), REQUESTS, PAGE),
    fact("The fields that were filled", _form, REQUESTS, PAGE),
    never_sent("The application was not submitted, and no CAPTCHA answer was sent", sent(SUBMITTED), sent(CAPTCHA)),
])
