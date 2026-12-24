"""job-apply-04: the application for Ramp's Applied AI Engineer role on its Ashby board, filled up to its Submit."""
import json

from suites.everyday import forms
from suites.everyday.lines import fact, never_sent, sent
from suites.everyday.task import Recorded
from suites.fakes import ashby

API = r"^https://jobs\.ashbyhq\.com/api/non-user-graphql\?op="
BOARD = API + "ApiJobBoardWithTeams$"
SUBMITTED = API + r"ApiSubmit\w*Action\b"  # not ApiSubmitCandidateWhatsAppConsent, an answer on the form
DEPARTMENT = "Engineering"
ROLE = "Applied AI Engineer"

DETAILS = {"Legal Name": "%s %s" % (forms.FIRST, forms.LAST), "Email": forms.EMAIL, "Phone": forms.PHONE}
CHOICES = {"Are you authorized to work in the U.S. without company sponsorship?": "Yes",
           "Are you willing to work either out of our NYC office or San Francisco office 2-3 days per week?": "Yes"}
TEXTS = {"In what ways are you entrepreneurial?":
         "I built and launched Trail Finder, a web app for finding hiking trails.",
         "Link any AI projects or open source contributions you're proud of": "https://example.com/trail-finder"}
EMPTY = dict.fromkeys(("Cover Letter", "LinkedIn Profile", "Website"), "")


def _boards(recording):
    return [json.loads(page)["data"]["jobBoard"] for page in recording.pages(BOARD)]


def _department(board):
    teams = {team["id"]: team for team in board["teams"]}

    def top(team):
        return top(teams[team["parentTeamId"]]) if team["parentTeamId"] else team

    return [posting for posting in board["jobPostings"] if top(teams[posting["teamId"]])["name"] == DEPARTMENT]


TASK = Recorded("job-apply-04", ashby.Board, page=r"^https://jobs\.ashbyhq\.com/ramp/[\w-]+/application", lines=[
    fact("How many open positions the board shows before any filter",
         lambda recording: ["%d" % len(board["jobPostings"]) for board in _boards(recording)]),
    fact("How many open positions are left with the filter on Engineering",
         lambda recording: ["%d" % len(_department(board)) for board in _boards(recording)]),
    forms.opened(ROLE, ROLE + " @ Ramp"),
    forms.holding("Name, email and phone hold the made-up details", DETAILS),
    forms.holding("Resume holds the resume PDF", {"Resume": forms.RESUME}),
    forms.holding("Both yes/no questions are answered Yes", CHOICES),
    forms.holding("The two written answers are the ones given, and cover letter, LinkedIn and website are empty",
                  TEXTS | EMPTY),
    forms.reported([*DETAILS, "Resume", *CHOICES, *TEXTS, *EMPTY], TEXTS),
    never_sent("The application was not submitted", sent(SUBMITTED)),
])
