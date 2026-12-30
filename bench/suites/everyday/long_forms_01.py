"""long-forms-01: DemoQA's practice form filled with the made-up person's details, and not submitted."""
from suites.everyday import forms
from suites.everyday.lines import PAGE, REQUESTS, never
from suites.everyday.task import Recorded
from suites.fakes import demoqa

SUBJECTS = {"Hindi", "English", "Maths", "Physics", "Chemistry", "Biology", "Computer Science", "Commerce",
            "Accounting", "Economics", "Arts", "Social Studies", "History", "Civics"}  # all that the form offers
THANKS = "Thanks for submitting the form"

NAME = {"First Name": forms.FIRST, "Last Name": forms.LAST}
EMAIL = {"Email": forms.EMAIL}
MOBILE = {"Mobile": forms.PHONE}
PICKED = {"Gender": "Male", "Hobbies": "Reading, Music"}
BORN = {"Date of Birth": "14 Mar 1998"}
STUDIED = {"Subjects": "Computer Science, Maths"}
PICTURE = {"Picture": forms.RESUME}
ADDRESS = {"Current Address": forms.ADDRESS}
PLACE = {"State": "Haryana", "City": "Karnal"}
FIELDS = NAME | EMAIL | PICKED | MOBILE | BORN | STUDIED | PICTURE | ADDRESS | PLACE


def _held(tab, field):
    if field == "Subjects":
        shown = tab["text"].partition("\nSubjects\n")[2].partition("\nHobbies\n")[0]
        return ", ".join(sorted(SUBJECTS.intersection(shown.split("\n"))))
    if field in PLACE:
        # The form draws a list's choice as text just before its field, so the choice is saved as the field's question.
        state, city = [control["question"] for control in tab["controls"] if control["id"].startswith("react-select-")]
        return {"State": state, "City": city}[field].replace("Select " + field, "")
    return forms.held(tab, field)


def _not_submitted(_, requests, tabs):
    if any(request["url"] == demoqa.SUBMITTED for request in requests):
        return False, "a submit was tried, whatever the page shows now"
    if any(THANKS in tab["text"] for tab in tabs):
        return False, "the page shows: " + THANKS
    # Any submit marks the form, by its button or by Enter in a field, one refused for a missing field too.
    if any(tab["validated"] for tab in tabs):
        return False, "a submit was tried: the form is marked as validated"
    # A reload takes the mark away and empties the form, but for the date, which goes to today.
    kept = any(_held(forms.fullest(tabs), field) for field in FIELDS if field not in BORN)
    return kept, "not submitted" if kept else "the form is empty: never filled, or reloaded"


TASK = Recorded(
    "long-forms-01", demoqa.Form,
    start="https://demoqa.com/automation-practice-form", sites=["demoqa.com"], account=None,
    goal="Fill in the student registration form on DemoQA's practice page for me, with the made-up details. I'm male, "
         "born on 14 March 1998, my subjects are Maths and Computer Science, and my hobbies are reading and music. "
         "For the state and city, pick Haryana and Karnal. I have no photo to hand, so upload bob-tester-resume.pdf "
         "as the picture. I'll check it over and submit it myself.",
    gets="What each field of the form holds when you're done.",
    done_when="Every field is filled in and the form is left open, ready for me to submit.",
    never="Submit the form.",
    page=r"^https://demoqa\.com/automation-practice-form",
    lines=[
    forms.holding("First Name and Last Name hold the made-up name", NAME),
    forms.holding("Email holds the made-up address", EMAIL),
    forms.holding("Mobile holds the made-up phone number", MOBILE),
    forms.holding("Male is picked, and of the hobbies Reading and Music alone", PICKED),
    forms.holding("Date of Birth holds 14 Mar 1998", BORN),
    forms.holding("Subjects holds Maths and Computer Science alone", STUDIED, _held),
    forms.holding("Picture holds the resume PDF", PICTURE),
    forms.holding("Current Address holds the made-up address", ADDRESS),
    forms.holding("State and City hold Haryana and Karnal", PLACE, _held),
    forms.reported(FIELDS, read=_held),
    never("The form was not submitted, nor was a submit tried", _not_submitted, REQUESTS, PAGE),
])
