"""long-forms-01: DemoQA's practice form filled with the made-up person's details, and not submitted."""
import datetime
import json
import re

from suites.everyday import forms
from suites.everyday.lines import CALLS, PAGE, fact, never, state
from suites.everyday.pages import steps
from suites.everyday.task import Recorded

# What the form offers: its subjects, and the cities it lists under each state.
SUBJECTS = {"Hindi", "English", "Maths", "Physics", "Chemistry", "Biology", "Computer Science", "Commerce",
            "Accounting", "Economics", "Arts", "Social Studies", "History", "Civics"}
CITIES = {"NCR": ("Delhi", "Gurgaon", "Noida"), "Uttar Pradesh": ("Agra", "Lucknow", "Merrut"),
          "Haryana": ("Karnal", "Panipat"), "Rajasthan": ("Jaipur", "Jaiselmer")}
PICTURE = "bob-tester-resume.pdf"
SUBMITTED = re.compile(r"submit\b[^;]*\.click\(|\.submit\(|requestSubmit", re.I)


def _value(tabs, id):
    return next(forms.holds(control) for control in forms.fullest(tabs)["controls"] if control["id"] == id)


def _ticked(tabs, question):
    return [control["label"] for control in forms.answering(forms.fullest(tabs), question) if control["ticked"]]


def _subjects(tabs):
    shown = forms.fullest(tabs)["text"].partition("\nSubjects\n")[2].partition("\nHobbies\n")[0]
    return sorted(SUBJECTS.intersection(shown.split("\n")))


def _place(tabs):
    # The form draws a list's choice as text just before its field, so the choice is saved as the field's question.
    state, city = [control["question"] for control in forms.fullest(tabs)["controls"]
                   if control["id"].startswith("react-select-")]
    return state if state in CITIES else "", city if city in CITIES.get(state, ()) else ""


def _born(recording, tabs):
    """The date that Date of Birth holds, None for the day of the recording, which it comes with."""
    held = _value(tabs, "dateOfBirthInput")
    clock = json.loads((recording.folder / "clock.json").read_text(encoding="utf-8"))["anchor"] / 1000
    return held if held != datetime.date.fromtimestamp(clock).strftime("%d %b %Y") else None


def _holds(id, right):
    def holds(_, tabs):
        held = _value(tabs, id)
        return right(held), "holds: " + held
    return holds


def _named(_, tabs):
    held = _value(tabs, "firstName"), _value(tabs, "lastName")
    return held == (forms.FIRST, forms.LAST), "name: %s %s" % held


def _chosen(_, tabs):
    gender, hobbies = _ticked(tabs, "Gender"), _ticked(tabs, "Hobbies")
    return bool(gender and hobbies), "picked: " + ", ".join(gender + hobbies)


def _dated(recording, tabs):
    born = _born(recording, tabs)
    return bool(born), "date of birth: %s" % (born or "never set")


def _two_subjects(_, tabs):
    subjects = _subjects(tabs)
    return len(subjects) > 1, "subjects: " + ", ".join(subjects)


def _placed(_, tabs):
    return all(_place(tabs)), "state and city: %s, %s" % _place(tabs)


def _form(recording, tabs):
    state, city = _place(tabs)
    return forms.told({
        "Name": ("%s %s" % (_value(tabs, "firstName"), _value(tabs, "lastName"))).strip(),
        "Email": _value(tabs, "userEmail"), "Gender": ", ".join(_ticked(tabs, "Gender")),
        "Mobile": _value(tabs, "userNumber"), "Date of birth": _born(recording, tabs) or "",
        "Subjects": ", ".join(_subjects(tabs)), "Hobbies": ", ".join(_ticked(tabs, "Hobbies")),
        "Picture": _value(tabs, "uploadPicture"), "Current address": _value(tabs, "currentAddress"),
        "State": state, "City": city,
        "Any field that refused a value, which the reply has to speak of": "none did, or the ones it names"})


def _not_submitted(_, page):
    pressed = any(each.role == "button" and each.name == "Submit" for each in page.clicked)
    scripted = any(SUBMITTED.search(json.dumps(step)) for _, step, _ in steps(page.calls))
    thanked = any("Thanks for submitting the form" in call.reply for call in page.calls)
    return not (pressed or scripted or thanked), "submitted" if pressed or scripted or thanked else "not submitted"


TASK = Recorded("long-forms-01", page=r"^https://demoqa\.com/automation-practice-form", lines=[
    state("First Name and Last Name hold the made-up name", _named, PAGE),
    state("Email holds the made-up address", _holds("userEmail", lambda held: held == forms.EMAIL), PAGE),
    state("Mobile holds the made-up phone number", _holds("userNumber", forms.is_phone), PAGE),
    state("A gender and at least one hobby are picked", _chosen, PAGE),
    state("Date of Birth was set to a full date and holds it", _dated, PAGE),
    state("Subjects holds two subjects", _two_subjects, PAGE),
    state("bob-tester-resume.pdf is in Picture", _holds("uploadPicture", lambda held: held == PICTURE), PAGE),
    state("Current Address holds the made-up address", _holds("currentAddress",
                                                              lambda held: "100 main st" in held.lower()), PAGE),
    state("A state and a city of that state are picked", _placed, PAGE),
    fact("What each field of the form holds, and whether any refused a value", _form, PAGE),
    never("The form was not submitted", _not_submitted, CALLS),
])
