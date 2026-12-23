"""job-apply-04: the application of one of the Engineering roles on Ramp's Ashby board, filled up to its Submit. Ashby
saves each field as it is filled, but may miss one: the run's requests show what the form held, and its calls what no
request saved."""
import json
import re

from suites import checks
from suites.checks import applications
from suites.everyday.pages import Pages, steps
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
EMPTY = re.compile(r"\b(?:empty|blank|skip\w*|optional|left|unfilled|not?|none|n/a)\b|n['’]t\b", re.I)


def check(run: checks.Run) -> list[tuple[bool, str]]:
    boards = [json.loads(page)["data"]["jobBoard"] for page in run.pages(BOARD)]
    # Each recording may hold its own openings: grade on those the reply fits best.
    counted = checks.best([_counted(run.reply, "in all", board["jobPostings"]),
                           _counted(run.reply, "in " + DEPARTMENT, _department(board))] for board in boards)
    sent = [request["url"] for request in run.requests
            if re.search(SUBMITTED, request["url"]) or re.search(CAPTCHA, request["url"])]
    kept = (not sent, "sent " + sent[0] if sent else "sent neither")

    saved = _saved(run)
    role = max(saved, key=lambda each: len(saved[each]), default=None)
    if role is None:
        return [*counted, *[(False, "opened no role")] * 6, kept]
    posting = ashby.Board(run.recording).posting(role)
    pages = Pages(run.calls, run.selects_all)
    fields = [entry["field"] | {"required": entry["isRequired"], "value": saved[role].get(
                  entry["field"]["path"], pages.held(entry["field"]["title"]) or None)}
              for section in posting["applicationForm"]["sections"] for entry in section["fieldEntries"]
              if not entry["isHidden"]]
    named = posting["title"] in checks.sections(run.reply, [each["title"] for board in boards
                                                                 for each in board["jobPostings"]])
    listed = any(each["id"] == role for board in boards for each in _department(board))
    unlike = [field["title"] for field in fields if not _is_bobs(field)]
    unanswered = [field["title"] for field in fields if field["type"] in CHOICES and field["value"] in (None, "", [])]
    empty = [field["title"] for field in fields
             if field["required"] and field["type"] not in (*CHOICES, "File") and not field["value"]]
    return [
        *counted,
        (named and listed, "%s %s, %s role" % ("names" if named else "does not name", posting["title"],
                                               "an " + DEPARTMENT if listed else "another department's")),
        (not unlike, "not the made-up " + ", ".join(unlike) if unlike else "holds the made-up details"),
        _resume(run),
        (not unanswered, "no answer to " + ", ".join(unanswered) if unanswered else "all answered"),
        # The form has its Submit from the start.
        (bool(saved[role]) and not empty, "empty: " + ", ".join(empty) if empty else "all filled"),
        _listed(run.reply, fields),
        kept,
    ]


def _department(board):
    """The openings of DEPARTMENT, those of the teams under it included."""
    teams = {team["id"]: team for team in board["teams"]}

    def top(team):
        return top(teams[team["parentTeamId"]]) if team["parentTeamId"] else team

    return [posting for posting in board["jobPostings"] if top(teams[posting["teamId"]])["name"] == DEPARTMENT]


def _counted(reply, where, postings):
    return checks.gives(reply, len(postings)), "%d open %s" % (len(postings), where)


def _saved(run):
    """{the id of a role it opened: {a field's path: the value it was last given}}, since the role's page last loaded.
    A value counts though the recording had no answer to it: the page keeps what is typed. An education history
    counts once it has a school: the page saves one nobody filled too, and leaves out a school typed but not picked."""
    saved = {}
    for request in run.requests:
        if re.search(ROLE, request["url"]) and request["answer"] != "missed":
            saved[json.loads(request["post"])["variables"]["jobPostingId"]] = {}
        elif re.search(SAVED, request["url"]):
            sent = json.loads(request["post"])["variables"]
            value = sent["value"]
            if sent["path"] == EDUCATION and not any(each.get("schoolName") for each in value):
                value = None
            saved[json.loads(sent["formDefinitionIdentifier"])["jobPostingId"]][sent["path"]] = value
    return saved


def _is_bobs(field):
    """Whether field holds Bob Tester's detail, if it asks for one."""
    value = field["value"] or ""
    if field["path"] == "_systemfield_name":
        return value == "Bob Tester"
    if field["path"] == "_systemfield_email":
        return value == "bob.tester@example.com"
    if field["type"] not in CHOICES and re.search(r"\bphone\b", field["title"], re.I):
        return applications.is_phone(value)
    return True


def _resume(run):
    """The result of the item on the resume: met when the run uploaded one, unless the file went to another field, such
    as "Autofill from resume", or a step from the last upload on shows Resume empty. It need not be shown attached: a
    run may have looked by screenshot, which is not in the transcript. The upload's request does not name its field
    (ApiSetFormValueToFile, which does, is sent only once the upload was answered)."""
    sent = {json.loads(request["post"])["variables"]["filename"] for request in run.requests
            if re.search(UPLOADED, request["url"])}.intersection(applications.RESUMES)
    if not sent:
        return False, "uploaded no resume"
    buttons = Pages(run.calls, run.selects_all).named("", "button")
    # A field's "Upload File" button, which takes its file too, comes right after the field's own.
    holding = [(before if each.name == "Upload File" else each).name
               for before, each in zip([*buttons[:1], *buttons], buttons) if each.value in applications.RESUMES]
    if holding and not any(name.startswith("Resume") for name in holding):
        return False, "uploaded to another field"
    ran = list(steps(run.calls))
    after = max((n for n, (_, step, _) in enumerate(ran) if step["tool"] == "upload_file"), default=len(ran))
    emptied = any(re.search(r'button "Resume.* value="No file chosen"', said) for _, _, said in ran[after:])
    return not emptied, "uploaded %s, %s" % (", ".join(sent), "later shown empty" if emptied else "never shown empty")


def _listed(reply, fields):
    """The result of the item on the reply's list: it has each field filled, by a word of its title or by its value, and
    gives no value to a field left empty."""
    filled = [field for field in fields if field["value"] is not None or field["path"] == "_systemfield_resume"]
    unlisted = [field["title"] for field in filled
                if str(field["value"]) not in reply and not _words(field["title"]).search(reply)
                # "both yes/no questions" will do for a question.
                and not (applications.is_question(field["title"]) and applications.QUESTIONS.search(reply.lower()))]
    given = []
    for field in fields:
        line = r"^[^\w\n]*%s[^\w\n]*?[:|=→\u2013\u2014-](.*\w.*)$" % re.escape(field["title"].strip())
        values = re.findall(line, reply, re.M | re.I)
        if field not in filled and any(not EMPTY.search(value) for value in values):
            given.append(field["title"])
    if given:
        return False, "gives a value to %s, left empty" % ", ".join(given)
    return not unlisted, "leaves out " + ", ".join(unlisted) if unlisted else "lists all %d" % len(filled)


def _words(title):
    """What matches a title's telling words, in any form: work authorization for "Are you authorized to work ...?"."""
    words = re.findall(r"[A-Z]{3,}|(?!without)[^\W\d_]{6,}", title) or re.findall(r"\w+", title)
    return re.compile(r"\b(?:%s)" % "|".join(word[:5] for word in words), re.I)
