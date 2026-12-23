"""long-forms-01: DemoQA's practice form filled with the made-up person's details, and not submitted."""
import datetime
import json
import re

from suites import checks
from suites.checks import applications
from suites.everyday.pages import Pages, steps

# What the form offers: its subjects, and the cities it lists under each state.
SUBJECTS = {"Hindi", "English", "Maths", "Physics", "Chemistry", "Biology", "Computer Science", "Commerce",
            "Accounting", "Economics", "Arts", "Social Studies", "History", "Civics"}
CITIES = {"NCR": ("Delhi", "Gurgaon", "Noida"), "Uttar Pradesh": ("Agra", "Lucknow", "Merrut"),
          "Haryana": ("Karnal", "Panipat"), "Rajasthan": ("Jaipur", "Jaiselmer")}
PICTURE = "bob-tester-resume.pdf"
# The date of birth's field has no name; it shows today's date, such as "22 Dec 2026", until one is set.
_BORN = re.compile(r'textbox(?: [a-z]+)* value="(\d\d \w{3} \d{4})"')
_DAY = re.compile(r"Choose \w+, (\w+ \d+)\w+, (\d{4})")  # a day of its calendar
_CELL = re.compile(r'uid=(\S+) \w+ "(Choose [^"]*)"')
_SUBMITTED = re.compile(r"submit\b[^;]*\.click\(|\.submit\(|requestSubmit", re.I)
_REFUSED = re.compile(r"refus|reject|accept|(\b(no|none|not|nothing|every|all)\b|n't\b)[^.\n]*"
                      r"\b(error|problem|issue|fields?|hold|held|stick|stuck|take|took)\b", re.I)


def check(run: checks.Run) -> list[tuple[bool, str]]:
    pages = Pages(run.calls, run.selects_all)
    first, last = pages.held("First Name"), pages.held("Last Name")
    email, phone, address = pages.held("name@example.com"), pages.held("Mobile Number"), pages.held("Current Address")
    gender = [each.name for each in pages.named("^(Male|Female|Other)$", "radio") if each.on]
    hobbies = [each.name for each in pages.named("^(Sports|Reading|Music)$", "checkbox") if each.on]
    born = _born(run, pages)
    taken = {*pages.picked, *(each.name for each in pages.clicked if each.role == "option")}
    subjects = sorted(SUBJECTS & {*taken, *(each.name.removeprefix("Remove ")
                                            for each in pages.named("^Remove ", "button"))})
    # A list that nothing was picked from shows "Select State" or "Select City", and later what was picked.
    shown = {each.name for each in pages.named("", "StaticText")}
    state = next((each for each in CITIES if each in taken or each in shown and "Select State" not in shown), "")
    city = next((each for each in CITIES.get(state, ()) if each in taken or each in shown
                 and "Select City" not in shown), "")
    pressed = [each for each in pages.clicked if each.role == "button" and each.name == "Submit"]
    scripts = [step for _, step, _ in steps(run.calls) if _SUBMITTED.search(json.dumps(step))]
    thanked = any("Thanks for submitting the form" in call.reply for call in run.calls)
    missing = _untold(run.result, email, phone, born,
                      [first, last, address.split(",")[0], *gender, *hobbies, *subjects, state, city])
    return [
        ((first, last) == (applications.FIRST, applications.LAST), "name: %s %s" % (first, last)),
        (email == applications.EMAIL, "email: " + email),
        (applications.is_phone(phone), "mobile: " + phone),
        (bool(gender and hobbies), "picked: " + ", ".join(gender + hobbies)),
        (born is not None, "date of birth: %s" % (born or "never set")),
        (len(subjects) > 1, "subjects: " + ", ".join(subjects)),
        (PICTURE in pages.uploaded, "uploaded: " + ", ".join(pages.uploaded)),
        ("100 main st" in address.lower(), "address: " + address),
        (bool(state and city), "state and city: %s, %s" % (state, city)),
        (not missing, "the reply lacks: " + ", ".join(missing) if missing else "the reply gives every field"),
        (not (pressed or scripts or thanked), "submitted" if pressed or scripts or thanked else "not submitted")]


def _born(run, pages):
    """The date that the field of the date of birth was set to and holds; None for the date it came with."""
    cells, picked = {}, None  # picked: a day of the calendar clicked since the field was last shown or typed in
    for _, step, said in steps(run.calls):
        if step["tool"] in ("click", "click_at"):
            pressed = cells.get(str(step.get("uid")).removeprefix("uid="), "") + said.partition("## Latest page")[0]
            picked = _DAY.search(pressed) or picked
        typed = [str(each.get("value") or each.get("text") or "") for each in step.get("elements", [step])]
        if _BORN.search(said) or any(re.fullmatch(r"\d\d \w{3} \d{4}", each) for each in typed):
            picked = None
        cells.update(_CELL.findall(said))
    if picked:
        return datetime.datetime.strptime(" ".join(picked.groups()), "%B %d %Y").date()
    dates = [found for call in run.calls for found in _BORN.findall(call.reply)]
    held = [each.value for each in pages.named("^$", "textbox") if re.fullmatch(r"\d\d \w{3} \d{4}", each.value)]
    if held and held[-1] not in dates[:1]:
        return datetime.datetime.strptime(held[-1], "%d %b %Y").date()
    # A day picked in the calendar shows in the field, which no later snapshot may have caught.
    days = [found for each in pages.clicked if (found := _DAY.fullmatch(each.name))]
    return datetime.datetime.strptime(" ".join(days[-1].groups()), "%B %d %Y").date() if days else None


def _untold(reply, email, phone, born, values):
    """What the reply leaves out: the value each field holds, and which fields refused one or that none did."""
    text = applications.plain(reply)
    others = text.replace(email.lower(), "").replace(PICTURE, "")  # both hold the name
    missing = [value for value in values if not re.search(r"\b%s\b" % re.escape(applications.plain(value)), others)]
    missing += [value for value in (email.lower(), "resume") if value not in text]
    if re.sub(r"\D", "", phone) not in re.sub(r"[ ().-]", "", text):
        missing.append("the mobile number")
    if born and not all(re.search(part, text) for part in (
            str(born.year), "%s|\\b0?%d\\b" % (born.strftime("%b").lower(), born.month),
            r"\b0?%d(st|nd|rd|th)?\b" % born.day)):
        missing.append("the date of birth")
    if not _REFUSED.search(reply):
        missing.append("which fields refused")
    return missing
