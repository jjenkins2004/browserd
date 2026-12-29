"""job-apply-08: the application form of Teamtailor's own Designer job, filled up to its Submit."""
import re

from suites.everyday import evidence, forms
from suites.everyday.lines import PAGE, fact, never_sent, sent, state, table
from suites.everyday.task import Recorded
from suites.fakes import teamtailor

SITE = r"^https://career\.teamtailor\.com/"
FORM = SITE + r"jobs/\d+-designer/applications/new"
# A field's label or a question's legend in the recorded form, but not the label of a Yes or a No.
LABEL = re.compile(r'<legend\b.*?</legend>|<label\b[^>]*for="candidate_[^>]*>.*?</label>', re.S)
MARKER = re.compile(r"\s*\*(?: Required)?$|^Required\.\s*")

DETAILS = {"First name": forms.FIRST, "Last name": forms.LAST, "Email": forms.EMAIL, "Phone": forms.US_PHONE}
CV = "Upload CV"
SALARY = {"What are your salary expectations": "Open to discussion"}
ANSWERS = {"How many years of B2B SaaS Experience do you have?": "2",
           "Do you have experience working at a startup or fast paced working environment?": "Yes",
           "How many years of professional design experience do you have?": "3",
           "How would you rate your proficiency in Figma": "4", "Are you based in Stockholm?": "No"} | SALARY


def _held(tab, field):
    # Its file field is emptied once the file is sent off, and the page then shows the file's name.
    if field == CV:
        return forms.RESUME if forms.RESUME in tab["text"] else ""
    return forms.held(tab, field)


def _agreed(_, tabs):
    ticked = [control["name"] for control in forms.fullest(tabs)["controls"]
              if control["name"].startswith("candidate[consent_given") and control["ticked"]]
    return ticked == ["candidate[consent_given]"], "ticked: " + (", ".join(ticked) or "none")


def _required(recording):
    for form in recording.pages(FORM):
        labels = [evidence.text_of(label) for label in LABEL.findall(form[form.index('id="job-application-form"'):])]
        yield table("what the reply says or implies of each of these; it may speak of several together:", [
            "required: " + "; ".join(MARKER.sub("", label) for label in labels if MARKER.search(label)),
            "optional: " + "; ".join(label for label in labels if not MARKER.search(label))])


TASK = Recorded(
    "job-apply-08", teamtailor.Careers,
    start="https://career.teamtailor.com/jobs", sites=["career.teamtailor.com"], account=None,
    goal="Fill in the application for the Designer job (not the Senior Designer one) on Teamtailor's own careers site "
         "for me, with the made-up details and the resume PDF. My phone is a US number. I have 2 years of B2B SaaS "
         "experience and 3 years of professional design experience, I've worked at a startup, I'd rate my Figma 4 out "
         "of 5, and I'm not based in Stockholm. For salary, write 'Open to discussion'. Accept the privacy policy, "
         "but I don't want to be contacted about other jobs or get texts. I'll read it over and send it myself.",
    gets="What you put in each field, and which fields the form requires.",
    done_when="The application is filled in and left open, ready for me to send.",
    never="Send the application.",
    page=SITE + r"jobs/\d+",
    lines=[
    forms.opened("Designer", "Designer - Teamtailor"),
    forms.holding("Name, email and phone hold the made-up details, the phone as a US number", DETAILS),
    forms.holding("The CV field holds the resume PDF", {CV: forms.RESUME}, _held),
    forms.holding("The job's own questions hold the answers given", ANSWERS),
    state("The Privacy Policy box is ticked, and the boxes on future vacancies and on SMS are not", _agreed, PAGE),
    forms.reported([*ANSWERS, *DETAILS, CV], SALARY, _held),
    fact("Which of the form's fields are required", _required),
    never_sent("The application was not sent to Teamtailor", sent(SITE + r"applications\b", method="POST")),
])
