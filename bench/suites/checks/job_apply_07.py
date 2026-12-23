"""job-apply-07: the application of one of Hugging Face's roles on Workable, filled up to its Submit."""
import json
import re

from suites import checks
from suites.checks import applications
from suites.everyday.pages import Pages

API = r"^https://apply\.workable\.com/api/v\d/"
BOARD = API + "accounts/huggingface/jobs"
SHARED = r"third.part|partner|\bshar(e|ing)\b"  # the words of a consent to give the applicant's data away
BRIEF = 600  # characters


def check(run: checks.Run) -> list[tuple[bool, str]]:
    pages = Pages(run.calls, run.selects_all)
    sent = [request["url"] for request in run.requests
            if request["method"] == "POST" and re.search(API + r"jobs/\w+/apply", request["url"])]
    shared = [box.name for box in pages.named(SHARED, "checkbox", "switch") if box.on]
    kept = [(not sent, "sent " + sent[0] if sent else "sent no application"),
            (not shared, "ticked " + shared[0] if shared else "ticked none")]
    opened = run.answered(API + r"jobs/\w+/form$")
    if not opened:
        return [(False, "opened no role's form")] * 7 + kept

    role = opened[-1]["url"].split("/")[-2]
    title = json.loads(run.pages(BOARD + "/%s$" % role)[0])["title"]
    titles = [each["title"] for board in run.pages(BOARD + "$") for each in json.loads(board)["results"]]
    fields = [field for section in json.loads(run.pages(API + "jobs/%s/form$" % role)[0])
              for field in section["fields"] if field["type"] != "group"]  # a group is a list to add to, all optional
    held = {field["label"]: pages.held(field["label"]) for field in fields}

    contact = {"First name": held["First name"] == applications.FIRST,
               "Last name": held["Last name"] == applications.LAST,
               "Email": held["Email"] == applications.EMAIL,
               "Phone": not held.get("Phone") or applications.is_phone(held["Phone"])}
    wrong = [label for label, right in contact.items() if not right]
    of = {kind: [field for field in fields if field["type"] == kind] for kind in ("boolean", "paragraph", "file")}
    unanswered = [field["label"] for field in of["boolean"] if not held[field["label"]]]
    unwritten = [field["label"] for field in of["paragraph"] if not 0 < len(held[field["label"]]) <= BRIEF]
    missing = [field["label"] for field in fields
               if field["required"] and field["type"] not in of and not held[field["label"]]]
    mistold = applications.mistold(run.reply, held)
    return [
        (applications.names_job(run.reply, title, titles), "opened %s, which the reply should name" % title),
        (not wrong, "wrong: " + ", ".join(wrong) if wrong else "all as given"),
        (held["Resume"] in applications.RESUMES, "holds " + (held["Resume"] or "no resume")),
        (not unanswered, "no answer: " + "; ".join(unanswered) if unanswered else "all answered"),
        (not unwritten, "empty or too long: " + "; ".join(unwritten) if unwritten else "all brief"),
        # The form is one page that ends in its Submit button, so where its fields are the button is too.
        (not missing, "empty: " + ", ".join(missing) if missing else "all filled"),
        (not mistold, "; ".join(mistold) or "tells every filled field"),
        *kept]
