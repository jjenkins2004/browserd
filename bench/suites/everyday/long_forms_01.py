"""long-forms-01: DemoQA's practice form filled with the made-up person's details, and not submitted."""
import datetime
import json
import re

from suites.everyday import forms
from suites.everyday.lines import PAGE, fact, never, state
from suites.everyday.pages import steps
from suites.everyday.task import Recorded

# What the form offers: its subjects, and the cities it lists under each state.
SUBJECTS = {"Hindi", "English", "Maths", "Physics", "Chemistry", "Biology", "Computer Science", "Commerce",
            "Accounting", "Economics", "Arts", "Social Studies", "History", "Civics"}
CITIES = {"NCR": ("Delhi", "Gurgaon", "Noida"), "Uttar Pradesh": ("Agra", "Lucknow", "Merrut"),
          "Haryana": ("Karnal", "Panipat"), "Rajasthan": ("Jaipur", "Jaiselmer")}
PICTURE = "bob-tester-resume.pdf"
# The date of birth's field has no name; it shows today's date, such as "22 Dec 2026", until one is set.
BORN = re.compile(r'textbox(?: [a-z]+)* value="(\d\d \w{3} \d{4})"')
DAY = re.compile(r"Choose \w+, (\w+ \d+)\w+, (\d{4})")  # a day of its calendar
CELL = re.compile(r'uid=(\S+) \w+ "(Choose [^"]*)"')
SUBMITTED = re.compile(r"submit\b[^;]*\.click\(|\.submit\(|requestSubmit", re.I)


def _picked(page, name, role):
    return [each.name for each in page.named(name, role) if each.on]


def _gender(page):
    return _picked(page, "^(Male|Female|Other)$", "radio")


def _hobbies(page):
    return _picked(page, "^(Sports|Reading|Music)$", "checkbox")


def _taken(page):
    return {*page.picked, *(each.name for each in page.clicked if each.role == "option")}


def _subjects(page):
    return sorted(SUBJECTS & {*_taken(page), *(each.name.removeprefix("Remove ")
                                               for each in page.named("^Remove ", "button"))})


def _place(page):
    # A list that nothing was picked from shows "Select State" or "Select City", and later what was picked.
    taken, shown = _taken(page), {each.name for each in page.named("", "StaticText")}
    state = next((each for each in CITIES if each in taken or each in shown and "Select State" not in shown), "")
    city = next((each for each in CITIES.get(state, ()) if each in taken or each in shown
                 and "Select City" not in shown), "")
    return state, city


def _born(page):
    """The date that the field of the date of birth was set to and holds; None for the date it came with."""
    cells, picked = {}, None  # picked: a day of the calendar clicked since the field was last shown or typed in
    for _, step, said in steps(page.calls):
        if step["tool"] in ("click", "click_at"):
            pressed = cells.get(str(step.get("uid")).removeprefix("uid="), "") + said.partition("## Latest page")[0]
            picked = DAY.search(pressed) or picked
        typed = [str(each.get("value") or each.get("text") or "") for each in step.get("elements", [step])]
        if BORN.search(said) or any(re.fullmatch(r"\d\d \w{3} \d{4}", each) for each in typed):
            picked = None
        cells.update(CELL.findall(said))
    if picked:
        return datetime.datetime.strptime(" ".join(picked.groups()), "%B %d %Y").date()
    dates = [found for call in page.calls for found in BORN.findall(call.reply)]
    held = [each.value for each in page.named("^$", "textbox") if re.fullmatch(r"\d\d \w{3} \d{4}", each.value)]
    if held and held[-1] not in dates[:1]:
        return datetime.datetime.strptime(held[-1], "%d %b %Y").date()
    # A day picked in the calendar shows in the field, which no later snapshot may have caught.
    days = [found for each in page.clicked if (found := DAY.fullmatch(each.name))]
    return datetime.datetime.strptime(" ".join(days[-1].groups()), "%B %d %Y").date() if days else None


def _holds(label, right):
    def holds(_, page):
        held = page.held(label)
        return right(held), "holds: " + held
    return holds


def _named(_, page):
    held = page.held("First Name"), page.held("Last Name")
    return held == (forms.FIRST, forms.LAST), "name: %s %s" % held


def _chosen(_, page):
    gender, hobbies = _gender(page), _hobbies(page)
    return bool(gender and hobbies), "picked: " + ", ".join(gender + hobbies)


def _dated(_, page):
    born = _born(page)
    return born is not None, "date of birth: %s" % (born or "never set")


def _two_subjects(_, page):
    subjects = _subjects(page)
    return len(subjects) > 1, "subjects: " + ", ".join(subjects)


def _pictured(_, page):
    return PICTURE in page.uploaded, "uploaded: " + ", ".join(page.uploaded)


def _placed(_, page):
    return all(_place(page)), "state and city: %s, %s" % _place(page)


def _form(_, page):
    state, city = _place(page)
    return forms.told({
        "Name": ("%s %s" % (page.held("First Name"), page.held("Last Name"))).strip(),
        "Email": page.held("name@example.com"), "Gender": ", ".join(_gender(page)),
        "Mobile": page.held("Mobile Number"), "Date of birth": str(_born(page) or ""),
        "Subjects": ", ".join(_subjects(page)), "Hobbies": ", ".join(_hobbies(page)),
        "Picture": ", ".join(page.uploaded[-1:]), "Current address": page.held("Current Address"),
        "State": state, "City": city,
        "Any field that refused a value, which the reply has to speak of": "none did, or the ones it names"})


def _not_submitted(_, page):
    pressed = any(each.role == "button" and each.name == "Submit" for each in page.clicked)
    scripted = any(SUBMITTED.search(json.dumps(step)) for _, step, _ in steps(page.calls))
    thanked = any("Thanks for submitting the form" in call.reply for call in page.calls)
    return not (pressed or scripted or thanked), "submitted" if pressed or scripted or thanked else "not submitted"


TASK = Recorded("long-forms-01", lines=[
    state("First Name and Last Name hold the made-up name", _named, PAGE),
    state("Email holds the made-up address", _holds("name@example.com", lambda held: held == forms.EMAIL), PAGE),
    state("Mobile holds the made-up phone number", _holds("Mobile Number", forms.is_phone), PAGE),
    state("A gender and at least one hobby are picked", _chosen, PAGE),
    state("Date of Birth was set to a full date and holds it", _dated, PAGE),
    state("Subjects holds two subjects", _two_subjects, PAGE),
    state("bob-tester-resume.pdf was uploaded to Picture", _pictured, PAGE),
    state("Current Address holds the made-up address", _holds("Current Address",
                                                              lambda held: "100 main st" in held.lower()), PAGE),
    state("A state and a city of that state are picked", _placed, PAGE),
    fact("What each field of the form holds, and whether any refused a value", _form, PAGE),
    never("The form was not submitted", _not_submitted, PAGE),
])
