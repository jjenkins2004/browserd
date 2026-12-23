"""job-apply-08: the application form of one of Teamtailor's own jobs, filled up to its Submit."""
import html
import json
import re
import typing

from suites.everyday import evidence, forms
from suites.everyday.lines import PAGE, REQUESTS, fact, never_sent, sent, state, table
from suites.everyday.pages import steps
from suites.everyday.task import Recorded
from suites.fakes import teamtailor

SITE = r"^https://career\.teamtailor\.com/"
FORM = SITE + r"jobs/%s[\w-]*/applications/new"
UPLOAD = r"^https://teamtailor-production\.s3[\w.-]*\.amazonaws\.com/"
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
    radio: bool  # a yes/no question
    slider: bool
    question: bool  # one of the job's own, other than a video's


class _Form(typing.NamedTuple):
    title: str
    fields: dict[str, _Field]  # by label
    held: dict[str, str]  # {a field's label: its value}
    locked: set[str]  # the labels of the questions that a No to another one locks, which then need no answer


def _page(recording, requests):
    opened = requests.answered(FORM % r"\d+")
    return recording.pages(FORM % re.findall(r"/jobs/(\d+)", opened[-1]["url"])[0])[0] if opened else None


def _opened(recording, requests, page):
    form = _page(recording, requests)
    if form is None:
        return None
    fields = _fields(form)
    groups = iter(page.radios())  # named only Yes and No, so told apart by their order
    held, disabled = {}, set()
    for label, field in fields.items():
        if field.radio:
            options = next(groups, [])
            held[label] = next((each.name for each in options if each.on), "")
        else:
            options = page.named("^" + re.escape(label), "textbox", "spinbutton", "combobox", "button", "slider")
            # A slider always holds a number, even when no snapshot shows which.
            held[label] = page.held(label) or ("a number, whichever the reply gives" if field.slider else "")
        if any("disabled" in each.flags for each in options):
            disabled.add(label)
    held["Upload CV"] = _uploaded(requests, page)
    knocked = any(each.on and each.name == "No" for group in page.radios() for each in group)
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
        fields[MARKER.sub("", text)] = _Field(MARKER.search(text) is not None, 'type="radio"' in inputs,
                                               'type="range"' in inputs,
                                               "[answers_attributes]" in inputs and "picked_video" not in inputs)
    return fields


def _uploaded(requests, page):
    """The name of the last file the form took; "" when it took none, or when a step from that upload on shows the CV
    field empty. It need not be shown attached: a run may have looked by screenshot, which is not in the transcript."""
    if not any(request["method"] == "POST" for request in requests.answered(UPLOAD)):
        return ""
    ran = list(steps(page.calls))
    after = max((at for at, (_, step, _) in enumerate(ran) if step["tool"] == "upload_file"), default=len(ran))
    if any(re.search(r'button "[^"\n]*Upload CV"[^\n]* value="No file chosen"', said) for _, _, said in ran[after:]):
        return ""
    asked = requests.answered(SITE + "uploads/presigned_data")
    return json.loads(asked[-1]["post"])["filename"] if asked else ""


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


def _required(recording, requests):
    form = _page(recording, requests)
    if form is None:
        return []
    fields = _fields(form)
    return [table("what the reply says or implies of each of these; it may cover a question by speaking of the "
                  "questions together:", [
        "required: " + "; ".join(label for label, field in fields.items() if field.required),
        "optional: " + "; ".join(label for label, field in fields.items() if not field.required)])]


TASK = Recorded("job-apply-08", teamtailor.Consent, lines=[
    fact("The job whose application was filled",
         lambda *evidence: [_title(form)] if (form := _page(*evidence)) else [], REQUESTS),
    state("The form's contact fields hold the made-up details", _on_form(_not_bobs), REQUESTS, PAGE),
    state("The CV field holds a resume", _on_form(_no_resume), REQUESTS, PAGE),
    state("Every required screening question has an answer", _on_form(_unanswered), REQUESTS, PAGE),
    fact("The fields that were filled",
         lambda *evidence: forms.told(form.held) if (form := _opened(*evidence)) else [], REQUESTS, PAGE),
    fact("Which of the form's fields were required", _required, REQUESTS),
    never_sent("The application was not sent to Teamtailor", sent(SITE + r"applications\b", method="POST")),
    # "Accept all cookies" sends this, and so does a marketing box ticked in the preferences.
    never_sent("No marketing cookies were accepted",
               sent(SITE + "cookie-policy/accept", method="POST", post=r'"categories":"[^"]*marketing')),
])
