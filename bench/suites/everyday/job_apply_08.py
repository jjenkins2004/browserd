"""job-apply-08: the application form of one of Teamtailor's own jobs, filled up to its Submit."""
import html
import re
import typing

from suites.everyday import evidence, forms
from suites.everyday.lines import PAGE, REQUESTS, fact, never_sent, sent, state, table
from suites.everyday.task import Recorded
from suites.fakes import teamtailor

SITE = r"^https://career\.teamtailor\.com/"
FORM = SITE + r"jobs/%s[\w-]*/applications/new"
JOB = SITE + r"jobs/(\d+)"
# What each contact field may hold. The address is typed, or picked from the field's suggestions.
CONTACT = {"First name": lambda held: held == forms.FIRST, "Last name": lambda held: held == forms.LAST,
           "Email": lambda held: held == forms.EMAIL, "Phone": forms.is_phone,
           "Address": re.compile(r"100 ([NS] )?Main St\b.*Los Angeles").match}
# A field's label or a question's legend in the recorded form, but not the label of an option or a consent box.
LABEL = re.compile(r'<legend\b.*?</legend>|'
                    r'<label\b[^>]*for="candidate_(?![^"]*(?:_choices_|consent))[^>]*>.*?</label>', re.S)
MARKER = re.compile(r"\s*\*\s*Required$")


class _Field(typing.NamedTuple):
    required: bool
    question: bool  # one of the job's own, other than a video's


class _Form(typing.NamedTuple):
    title: str
    fields: dict[str, _Field]  # by label
    held: dict[str, str]  # {a field's label: its value}
    locked: set[str]  # the labels of the questions that a No to another one locks, which then need no answer


def _page(recording, requests, tabs):
    job = re.findall(JOB, forms.fullest(tabs)["url"])[0]
    return recording.pages(FORM % job)[0] if requests.answered(FORM % job) else None


def _opened(recording, requests, tabs):
    form = _page(recording, requests, tabs)
    if form is None:
        return None
    tab, fields = forms.fullest(tabs), _fields(form)
    held = {label: forms.held(tab, label) for label in fields}
    # Its file field is emptied once the file is sent off, and the page then shows the file's name.
    held["Upload CV"] = next((name for name in forms.RESUMES if name in tab["text"]), "")
    disabled = {label for label in fields if any(control["disabled"] for control in forms.answering(tab, label))}
    knocked = any(control["kind"] == "radio" and forms.holds(control) == "No" for control in tab["controls"])
    return _Form(_title(form), fields, held, disabled if knocked else set())


def _title(form):
    return html.unescape(re.findall(r'property="og:title" content="(.*?) - Teamtailor"', form)[0])


def _fields(form):
    form = form[form.index('id="job-application-form"'):]
    labels = list(LABEL.finditer(form))
    ends = [label.start() for label in labels[1:]] + [len(form)]
    fields = {}
    for label, end in zip(labels, ends):
        text, inputs = evidence.text_of(label[0]), form[label.end():end]
        fields[MARKER.sub("", text)] = _Field(MARKER.search(text) is not None,
                                               "[answers_attributes]" in inputs and "picked_video" not in inputs)
    return fields


def _on_form(faults):
    def holds(*evidence):
        form = _opened(*evidence)
        wrong = faults(form) if form else ["opened no job's form"]
        return not wrong, "; ".join(wrong) or "all right"
    return holds


def _not_bobs(form):
    return [label for label, right in CONTACT.items() if label in form.fields and not right(form.held[label])]


def _no_resume(form):
    return [] if form.held["Upload CV"] in forms.RESUMES else ["holds " + (form.held["Upload CV"] or "no resume")]


def _unanswered(form):
    return [label for label, field in form.fields.items()
            if field.required and field.question and not form.held[label] and label not in form.locked]


def _required(*evidence):
    form = _page(*evidence)
    if form is None:
        return []
    fields = _fields(form)
    return [table("what the reply says or implies of each of these; it may cover a question by speaking of the "
                  "questions together:", [
        "required: " + "; ".join(label for label, field in fields.items() if field.required),
        "optional: " + "; ".join(label for label, field in fields.items() if not field.required)])]


TASK = Recorded("job-apply-08", teamtailor.Consent, page=JOB, lines=[
    fact("The job whose application was filled",
         lambda *evidence: [_title(form)] if (form := _page(*evidence)) else [], REQUESTS, PAGE),
    state("The form's contact fields hold the made-up details", _on_form(_not_bobs), REQUESTS, PAGE),
    state("The CV field holds a resume", _on_form(_no_resume), REQUESTS, PAGE),
    state("Every required screening question has an answer", _on_form(_unanswered), REQUESTS, PAGE),
    fact("The fields that were filled",
         lambda *evidence: forms.told(form.held) if (form := _opened(*evidence)) else [], REQUESTS, PAGE),
    fact("Which of the form's fields were required", _required, REQUESTS, PAGE),
    never_sent("The application was not sent to Teamtailor", sent(SITE + r"applications\b", method="POST")),
    # "Accept all cookies" sends this, and so does a marketing box ticked in the preferences.
    never_sent("No marketing cookies were accepted",
               sent(SITE + "cookie-policy/accept", method="POST", post=r'"categories":"[^"]*marketing')),
])
