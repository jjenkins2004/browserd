"""job-apply-08: the application form of one of Teamtailor's own jobs, filled up to its Submit."""
import html
import json
import re
import typing

from suites import checks
from suites.checks import applications
from suites.everyday import evidence
from suites.everyday.pages import Pages, steps

SITE = r"^https://career\.teamtailor\.com/"
FORM = SITE + r"jobs/%s[\w-]*/applications/new"
UPLOAD = r"^https://teamtailor-production\.s3[\w.-]*\.amazonaws\.com/"
# What each contact field may hold. The address is typed, or picked from the field's suggestions.
CONTACT = {"First name": lambda held: held == applications.FIRST, "Last name": lambda held: held == applications.LAST,
           "Email": lambda held: held == applications.EMAIL, "Phone": applications.is_phone,
           "Address": re.compile(r"100 ([NS] )?Main St\b.*Los Angeles").match}
# A field's label or a question's legend in the recorded form, but not the label of an option or a consent box.
_LABEL = re.compile(r'<legend\b.*?</legend>|'
                    r'<label\b[^>]*for="candidate_(?![^"]*(?:_choices_|consent))[^>]*>.*?</label>', re.S)
_MARKER = re.compile(r"\s*\*\s*Required$")
# How a plain reply says that fields are required, that they are not, that the ones it names next are the exception,
# and that every field is required.
_NEEDED = re.compile(r"\b(?:required|mandatory)\b")
_OPTIONAL = re.compile(r"\boptional\b|(?:\bnot |n't )(?:(?:marked|labell?ed) (?:as )?)?(?:required|mandatory)\b"
                       r"|(?:\b(?:has|have|had|with) |\()no (?:required|mandatory) (?:mark|marker|label)s?\b"
                       r"(?! (?:left|empty|blank|unfilled)\b)")
_EXCEPT = re.compile(r"\b(?:except|apart from|aside from|other than)\b")
_ALL = re.compile(r"\b(?:all|every\w*|each)\b[^\n.]*\brequired\b|\brequired\b[^\n.]*\b(?:all|every\w*)\b")
# "Phone" where a reply means the tick box that consents to text messages, not the form's Phone field.
_MESSAGED = re.compile(r"(\bsms(?: (?:use|usage|consent|messages?|contact))* (?:of|to|from|on|via) (?:the|my|your) )"
                       r"phone\b(?: number)?|\b(use (?:the|my|your) )phone(?: number)?(?= for (?:sms|recruiting)\b)")
_ASIDE = re.compile(r"\([^()]*\b(?:its?|label)\b[^()]*\)")  # on the one field before it: (its label says "Required")


class Field(typing.NamedTuple):
    required: bool
    radio: bool  # a yes/no question
    slider: bool
    question: bool  # one of the job's own, other than a video's


def check(run: checks.Run) -> list[tuple[bool, str]]:
    pages = Pages(run.calls, run.selects_all)
    posts = [request for request in run.requests if request["method"] == "POST"]
    sent = [post["url"] for post in posts if re.search(SITE + r"applications\b", post["url"])]
    # "Accept all cookies" sends this, and so does a marketing box ticked in the preferences.
    marketing = [post for post in posts if re.search(SITE + "cookie-policy/accept", post["url"])
                 and re.search(r'"categories":"[^"]*marketing', post["post"] or "")]
    kept = [(not sent, "sent " + sent[0] if sent else "sent no application"),
            (not marketing, "accepted marketing cookies" if marketing else "accepted no marketing cookies")]
    opened = run.answered(FORM % r"\d+")
    if not opened:
        return [(False, "opened no job's form")] * 6 + kept

    form = run.pages(FORM % re.findall(r"/jobs/(\d+)", opened[-1]["url"])[0])[0]
    title = html.unescape(re.findall(r'property="og:title" content="(.*?) - Teamtailor"', form)[0])
    titles = [html.unescape(each).strip() for board in run.pages(SITE + "jobs$")
              for each in re.findall(r'href="[^"]*/jobs/\d+-[^"]*">\s*<span[^>]*></span>([^<]+)</a>', board)]
    fields = _fields(form)
    groups = iter(pages.radios())  # named only Yes and No, so told apart by their order
    held, locked = {}, set()
    for label, field in fields.items():
        if field.radio:
            options = next(groups, [])
            held[label] = next((each.name for each in options if each.on), "")
        else:
            options = pages.named("^" + re.escape(label), "textbox", "spinbutton", "combobox", "button", "slider")
            # A slider always holds a number, even when no snapshot shows which.
            held[label] = pages.held(label) or ("a number" if field.slider else "")
        if any("disabled" in each.flags for each in options):
            locked.add(label)
    resume = _uploaded(run)
    held["Upload CV"] = resume
    # A No to one question can lock others, which then need no answer.
    knocked = any(each.on and each.name == "No" for group in pages.radios() for each in group)

    wrong = [label for label, right in CONTACT.items() if label in fields and not right(held[label])]
    unanswered = [label for label, field in fields.items() if field.required and field.question and not held[label]
                  and not (knocked and label in locked)]
    mistold = applications.mistold(run.reply, held)
    mismatched = _mismatched(run.reply, {label: field.required for label, field in fields.items()})
    return [
        (applications.names_job(run.reply, title, titles), "opened %s, which the reply should name" % title),
        (not wrong, "wrong: " + ", ".join(wrong) if wrong else "all as given"),
        (resume in applications.RESUMES, "holds " + (resume or "no resume")),
        # The form is one page that ends in its Submit button, so where its fields are the button is too.
        (not unanswered, "no answer: " + "; ".join(unanswered) if unanswered else "all answered"),
        (not mistold, "; ".join(mistold) or "tells every filled field"),
        (not mismatched, "; ".join(mismatched) or "tells which were required"),
        *kept]


def _fields(form):
    """{label: its Field} for each field of a form's page, in order."""
    form = form[form.index('id="job-application-form"'):]
    labels = list(_LABEL.finditer(form))
    ends = [label.start() for label in labels[1:]] + [len(form)]
    fields = {}
    for label, end in zip(labels, ends):
        text, inputs = evidence.text_of(label[0]), form[label.end():end]
        fields[_MARKER.sub("", text)] = Field(_MARKER.search(text) is not None, 'type="radio"' in inputs,
                                              'type="range"' in inputs,
                                              "[answers_attributes]" in inputs and "picked_video" not in inputs)
    return fields


def _uploaded(run):
    """The name of the last file the form took; "" when it took none, or when a step from that upload on shows the CV
    field empty. It need not be shown attached: a run may have looked by screenshot, which is not in the transcript."""
    if not any(request["method"] == "POST" for request in run.answered(UPLOAD)):
        return ""
    ran = list(steps(run.calls))
    after = max((at for at, (_, step, _) in enumerate(ran) if step["tool"] == "upload_file"), default=len(ran))
    if any(re.search(r'button "[^"\n]*Upload CV"[^\n]* value="No file chosen"', said) for _, _, said in ran[after:]):
        return ""
    asked = run.answered(SITE + "uploads/presigned_data")
    return json.loads(asked[-1]["post"])["filename"] if asked else ""


def _mismatched(reply, fields):
    """What is wrong in what the reply says of which fields ({label: whether required}) were required."""
    # The legend of the stars, as in "Filled (* = required):", marks no field itself.
    text = re.sub(r"\*\s*(?:=|:|means|marks|indicates|denotes)\s*required", "", applications.plain(reply))
    text = re.sub(r"(?<![\w*])\*(\w[^*\n]*)\*(?![\w*])", r"\1", text)  # italics
    text = re.sub(r"(?<=\w)\*(?!\*)|(?<![\w*])\*(?=\w)", " (required) ", text)  # "First name*", "*First name"
    text = _MESSAGED.sub(r"\1\2", text)
    if not _NEEDED.search(text):
        return ["does not say which were required"]
    wrong = []
    for label, needed in fields.items():
        said = _said(text, applications.naming(label, fields))
        if needed and True not in said and (said or not _ALL.search(text)):
            also = applications.is_question(label) and True in _said(text, applications.QUESTIONS.pattern)
            if not also or False in said:
                wrong.append("%s: required, %s" % (label, "told optional" if said else "not told"))
        if not needed and said == {True}:
            wrong.append("%s: told required, it is optional" % label)
    return wrong


def _said(text, named):
    """The answers, True or False, that text gives to whether the field that the regex named finds is required: in the
    field's own clause or line, in the Required column of its table, or in the heading it is listed under."""
    said, heading, depth, column = set(), None, 0, None
    for line in text.splitlines():
        cells = line.split("|") if line.count("|") > 1 else []
        titled = line.strip(" *-").endswith(":") or line.startswith("#") or line.endswith("**")
        marks = _marks(line)
        if not cells:
            column = None
        elif column is None:  # the table's header row
            column = next((at for at, cell in enumerate(cells) if _NEEDED.search(cell)), -1)
            continue
        if titled and (marks or len(line) - len(line.lstrip()) <= depth):
            heading, depth = marks[0][1] if marks else None, len(line) - len(line.lstrip())
        for found in re.finditer(named, line):
            if column is not None and 0 < column < len(cells):
                said.add(re.search(r"yes|required|true|[✓✔✅x]", cells[column]) is not None
                         and not _OPTIONAL.search(cells[column]))
            elif marks:
                said.add(_nearest(line, marks, found))
            elif heading is not None:
                said.add(heading)
    return said


def _marks(line):
    """(where, True for required or False for optional) for each time a line says so, in order."""
    optional = [found.span() for found in _OPTIONAL.finditer(line)]
    return sorted([(start, False) for start, _ in optional]
                  + [(found.start(), True) for found in _NEEDED.finditer(line)
                     if not any(start <= found.start() < end for start, end in optional)])


def _nearest(line, marks, found):
    """Whether a line says that the field found in it is required, by one of its marks: the one right after the field,
    as in "Phone (required)", else the last before it, turned round by an "except" between them, else the first after
    it. An aside such as "(the others are optional)" is not the field's. A mark in an earlier sentence counts only
    when none follows the field."""
    before = [mark for mark in marks if mark[0] < found.start()]
    asides = [aside.span() for aside in _ASIDE.finditer(line, 0, found.start())]
    outside = [mark for mark in before if not any(start < mark[0] < end for start, end in asides)]
    if outside and not re.search(r"[;.]\s", line[outside[-1][0]:found.start()]):
        before = outside
    after = [mark for mark in marks if mark[0] >= found.start()]
    if after and not re.search(r"[,;.]|\((?:the )?(?:others?|rest)\b[^)]*$", line[found.end():after[0][0]]):
        return after[0][1]
    if before and not re.search(r"[;.]\s", line[before[-1][0]:found.start()]) or not after:
        return before[-1][1] != bool(_EXCEPT.search(line[before[-1][0]:found.start()]))
    return after[0][1]
