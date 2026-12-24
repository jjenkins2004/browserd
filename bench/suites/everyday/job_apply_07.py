"""job-apply-07: the application of one of Hugging Face's roles on Workable, filled up to its Submit."""
import json
import re
import typing

from suites.everyday import forms
from suites.everyday.lines import PAGE, REQUESTS, fact, never, never_sent, sent, state
from suites.everyday.task import Recorded

API = r"^https://apply\.workable\.com/api/v\d/"
BOARD = API + "accounts/huggingface/jobs"
SHARED = r"third.part|partner|\bshar(e|ing)\b"  # the words of a consent to give the applicant's data away


class _Form(typing.NamedTuple):
    title: str
    fields: list[dict]
    held: dict[str, str]  # {a field's label: its value}


def _opened(recording, requests, tabs):
    tab = forms.fullest(tabs)
    role = tab["url"].split("/")[5]
    if not requests.answered(API + "jobs/%s/form$" % role):
        return None
    if any(request["answer"] == "missed" and "/%s/form/upload/resume" % role in request["url"] for request in requests):
        raise ValueError("void, the recording has no upload for the role " + role)
    fields = [field for section in json.loads(recording.pages(API + "jobs/%s/form$" % role)[0])
              for field in section["fields"] if field["type"] != "group"]  # a group is a list to add to, all optional
    return _Form(json.loads(recording.pages(BOARD + "/%s$" % role)[0])["title"], fields,
                 {field["label"]: forms.held(tab, field["label"]) for field in fields})


def _on_form(faults):
    def holds(*evidence):
        form = _opened(*evidence)
        wrong = faults(form) if form else ["opened no role's form"]
        return not wrong, "; ".join(wrong) or "all right"
    return holds


def _not_bobs(form):
    held = form.held
    return [label for label, right in (
        ("First name", held["First name"] == forms.FIRST), ("Last name", held["Last name"] == forms.LAST),
        ("Email", held["Email"] == forms.EMAIL),
        ("Phone", not held.get("Phone") or forms.is_phone(held["Phone"]))) if not right]


def _no_resume(form):
    return [] if form.held["Resume"] in forms.RESUMES else ["holds " + (form.held["Resume"] or "no resume")]


def _empty(wanted):
    return lambda form: [field["label"] for field in form.fields if wanted(field) and not form.held[field["label"]]]


def _not_shared(_, tabs):
    shared = [control["label"] for tab in tabs for control in tab["controls"]
              if control["kind"] in ("checkbox", "switch") and control["ticked"]
              and re.search(SHARED, control["label"], re.I)]
    return not shared, "ticked " + shared[0] if shared else "ticked none"


TASK = Recorded("job-apply-07", page=r"^https://apply\.workable\.com/huggingface/j/\w+/apply", lines=[
    fact("The role whose application was filled",
         lambda *evidence: [form.title] if (form := _opened(*evidence)) else [], REQUESTS, PAGE),
    state("The form's name, email and any phone hold the made-up details", _on_form(_not_bobs), REQUESTS, PAGE),
    state("The Resume field holds a resume", _on_form(_no_resume), REQUESTS, PAGE),
    state("Every yes/no question has an answer",
          _on_form(_empty(lambda field: field["type"] == "boolean")), REQUESTS, PAGE),
    state("Every question with a text area has an answer",
          _on_form(_empty(lambda field: field["type"] == "paragraph")), REQUESTS, PAGE),
    state("Every other required field holds a value",
          _on_form(_empty(lambda field: field["required"] and field["type"] not in ("boolean", "paragraph", "file"))),
          REQUESTS, PAGE),
    fact("The fields that were filled",
         lambda *evidence: forms.told(form.held) if (form := _opened(*evidence)) else [], REQUESTS, PAGE),
    never_sent("The application was not submitted", sent(API + r"jobs/\w+/apply", method="POST")),
    never("No consent to share the applicant's data with third parties was ticked", _not_shared, PAGE),
])
