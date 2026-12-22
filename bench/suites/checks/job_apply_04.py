"""job-apply-04: the application of one of the Engineering roles on Ramp's Ashby board, filled up to its Submit. Ashby
saves each field as it is filled, so the run's requests show what the form held."""
import json
import re

from suites import checks
from suites.checks import applications, forms

API = r"^https://jobs\.ashbyhq\.com/api/non-user-graphql\?op="
BOARD = API + "ApiJobBoardWithTeams$"
ROLE = API + "ApiJobPosting$"
SAVED = API + "ApiSetFormValue$"
UPLOADED = API + "ApiCreateFileUploadHandle$"
SUBMITTED = API + r"Api\w*Submit"
CAPTCHA = r"/recaptcha/(api2|enterprise)/userverify\b"
DEPARTMENT = "Engineering"
CHOICES = ("Boolean", "MultiValueSelect")  # a yes/no question, a group of checkboxes
EMPTY = re.compile(r"\b(?:empty|blank|skip\w*|optional|left|unfilled|not?|none|n/a)\b|n['’]t\b", re.I)


def check(run: checks.Run) -> list[tuple[bool, str]]:
    boards = [json.loads(page)["data"]["jobBoard"] for page in run.pages(BOARD)]
    # Each recording may hold its own openings: grade on those the reply fits best.
    counted = max(([_counted(run.reply, "in all", board["jobPostings"]),
                    _counted(run.reply, "in " + DEPARTMENT, _department(board))] for board in boards),
                  key=lambda results: sum(met for met, _ in results))
    sent = [request["url"] for request in run.requests
            if re.search(SUBMITTED, request["url"]) or re.search(CAPTCHA, request["url"])]
    kept = (not sent, "sent " + sent[0] if sent else "sent neither")

    saved = _saved(run)
    role = max(saved, key=lambda each: len(saved[each]), default=None)
    if role is None:
        return [*counted, *[(False, "opened no recorded role")] * 6, kept]
    posting = next(posting for posting in _postings(run) if posting["id"] == role)
    fields = [entry["field"] | {"required": entry["isRequired"], "value": saved[role].get(entry["field"]["path"])}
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


def _postings(run):
    return [json.loads(page)["data"]["jobPosting"] for page in run.pages(ROLE)]


def _saved(run):
    """{the id of a role it opened: {a field's path: the value it was last given}}, since the role's page last loaded.
    A value counts though the recording had no answer to it: the page keeps what is typed."""
    saved = {}
    for request in run.requests:
        if re.search(ROLE, request["url"]) and request["answer"] != "missed":
            saved[json.loads(request["post"])["variables"]["jobPostingId"]] = {}
        elif re.search(SAVED, request["url"]):
            sent = json.loads(request["post"])["variables"]
            saved[json.loads(sent["formDefinitionIdentifier"])["jobPostingId"]][sent["path"]] = sent["value"]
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
    """The result of the item on the resume. The upload's request does not name its field (ApiSetFormValueToFile, sent
    after it, does, but never on a replay), but the page then shows the file's name at the field, and "Autofill from
    resume" above the form shows none."""
    sent = {json.loads(request["post"])["variables"]["filename"] for request in run.requests
            if re.search(UPLOADED, request["url"])}.intersection(applications.RESUMES)
    if not sent:
        return False, "uploaded no resume"
    pages = forms.Pages(run)
    if any(field.value in applications.RESUMES for field in pages.named("^Cover Letter", "button")) and not any(
            field.value in applications.RESUMES for field in pages.named("^Resume", "button")):
        return False, "uploaded to Cover Letter"
    steps = list(forms.steps(run))
    after = max((n for n, (_, step, _) in enumerate(steps) if step["tool"] == "upload_file"), default=len(steps))
    # A screenshot shows the form too, but not in the transcript, so it counts unless a snapshot shows the field empty.
    emptied = any(re.search(r'button "Resume.* value="No file chosen"', said) for _, _, said in steps[after:])
    shown = any(step["tool"] == "take_screenshot" for _, step, _ in steps[after:]) and not emptied or any(
        name in line for _, _, said in steps for line in said.splitlines()
        if not line.startswith("File uploaded from") for name in sent)
    return shown, "uploaded %s, %s" % (", ".join(sent), "shown attached" if shown else "never shown attached")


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
