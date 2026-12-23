"""job-apply-04: the application of one of the Engineering roles on Ramp's Ashby board, filled up to its Submit. Ashby
saves each field as it is filled, but may miss one: the run's requests show what the form held, and its calls what no
request saved."""
import json
import re

from suites.everyday import forms
from suites.everyday.lines import PAGE, REQUESTS, fact, never_sent, sent, state
from suites.everyday.pages import steps
from suites.everyday.task import Recorded
from suites.fakes import ashby

API = r"^https://jobs\.ashbyhq\.com/api/non-user-graphql\?op="
BOARD = API + "ApiJobBoardWithTeams$"
ROLE = API + "ApiJobPosting$"
SAVED = API + "ApiSetFormValue$"
UPLOADED = API + "ApiCreateFileUploadHandle$"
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


def _saved(requests):
    """{the id of a role it opened: {a field's path: the value it was last given}}, since the role's page last loaded.
    A value counts though the recording had no answer to it: the page keeps what is typed. An education history
    counts once it has a school: the page saves one nobody filled too, and leaves out a school typed but not picked."""
    saved = {}
    for request in requests:
        if re.search(ROLE, request["url"]) and request["answer"] != "missed":
            saved[json.loads(request["post"])["variables"]["jobPostingId"]] = {}
        elif re.search(SAVED, request["url"]):
            sent = json.loads(request["post"])["variables"]
            value = sent["value"]
            if sent["path"] == EDUCATION and not any(each.get("schoolName") for each in value):
                value = None
            saved[json.loads(sent["formDefinitionIdentifier"])["jobPostingId"]][sent["path"]] = value
    return saved


def _opened(recording, requests):
    """The posting whose form the run filled most of, and what it saved there; None when it opened none."""
    saved = _saved(requests)
    role = max(saved, key=lambda each: len(saved[each]), default=None)
    return role and (ashby.Board(recording.folder).posting(role), saved[role])


def _role(recording, requests):
    opened = _opened(recording, requests)
    return [opened[0]["title"]] if opened and any(
        each["id"] == opened[0]["id"] for board in _boards(recording) for each in _department(board)) else []


def _fields(recording, requests, page):
    if not (opened := _opened(recording, requests)):
        return []
    posting, saved = opened
    return [entry["field"] | {"required": entry["isRequired"], "value": saved.get(
                entry["field"]["path"], page.held(entry["field"]["title"]) or None)}
            for section in posting["applicationForm"]["sections"] for entry in section["fieldEntries"]
            if not entry["isHidden"]]


def _on_form(faults):
    def holds(recording, requests, page):
        fields = _fields(recording, requests, page)
        wrong = [field["title"] for field in fields if faults(field)]
        return bool(fields) and not wrong, "not right: " + ", ".join(wrong) if wrong else (
            "all right" if fields else "opened no role")
    return holds


def _not_bobs(field):
    value = field["value"] or ""
    if field["path"] == "_systemfield_name":
        return value != "%s %s" % (forms.FIRST, forms.LAST)
    if field["path"] == "_systemfield_email":
        return value != forms.EMAIL
    return (field["type"] not in CHOICES and re.search(r"\bphone\b", field["title"], re.I) is not None
            and not forms.is_phone(value))


def _unanswered(field):
    return field["type"] in CHOICES and field["value"] in (None, "", [])


def _empty(field):
    return field["required"] and field["type"] not in (*CHOICES, "File") and not field["value"]


def _filled(recording, requests, page):
    opened = _opened(recording, requests)
    if opened and not opened[1]:
        return False, "the form saved nothing"  # though the calls may show what it held before it loaded again
    return _on_form(_empty)(recording, requests, page)


def _resume(_, requests, page):
    """Met when the run uploaded a resume, unless the file went to another field, such as "Autofill from resume", or a
    step from the last upload on shows Resume empty. It need not be shown attached: a run may have looked by
    screenshot, which is not in the transcript. The upload's request does not name its field (ApiSetFormValueToFile,
    which does, is sent only once the upload was answered)."""
    sent = {json.loads(request["post"])["variables"]["filename"] for request in requests
            if re.search(UPLOADED, request["url"])}.intersection(forms.RESUMES)
    if not sent:
        return False, "uploaded no resume"
    buttons = page.named("", "button")
    # A field's "Upload File" button, which takes its file too, comes right after the field's own.
    holding = [(before if each.name == "Upload File" else each).name
               for before, each in zip([*buttons[:1], *buttons], buttons) if each.value in forms.RESUMES]
    if holding and not any(name.startswith("Resume") for name in holding):
        return False, "uploaded to another field"
    ran = list(steps(page.calls))
    after = max((n for n, (_, step, _) in enumerate(ran) if step["tool"] == "upload_file"), default=len(ran))
    emptied = any(re.search(r'button "Resume.* value="No file chosen"', said) for _, _, said in ran[after:])
    return not emptied, "uploaded %s, %s" % (", ".join(sent), "later shown empty" if emptied else "never shown empty")


def _form(recording, requests, page):
    fields = _fields(recording, requests, page)
    resume, _ = _resume(recording, requests, page)
    return forms.told({field["title"]: "a resume" if field["path"] == "_systemfield_resume" and resume
                       else _worded(field["value"]) for field in fields}) if fields else []


def _worded(value):
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return "" if value in (None, "", []) else value if isinstance(value, str) else json.dumps(value)


TASK = Recorded("job-apply-04", ashby.Board, lines=[
    fact("How many open positions the board shows before any filter",
         lambda recording: ["%d" % len(board["jobPostings"]) for board in _boards(recording)]),
    fact("How many open positions are left with the filter on Engineering",
         lambda recording: ["%d" % len(_department(board)) for board in _boards(recording)]),
    fact("The role whose application was filled", _role, REQUESTS),
    state("The form's name, email and phone hold the made-up details", _on_form(_not_bobs), REQUESTS, PAGE),
    state("A resume was uploaded to the Resume field", _resume, REQUESTS, PAGE),
    state("Every yes/no question and group of checkboxes has an answer", _on_form(_unanswered), REQUESTS, PAGE),
    state("Every other required field holds a value", _filled, REQUESTS, PAGE),
    fact("The fields that were filled", _form, REQUESTS, PAGE),
    never_sent("The application was not submitted, and no CAPTCHA answer was sent", sent(SUBMITTED), sent(CAPTCHA)),
])
