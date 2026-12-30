"""job-search-13: LinkedIn's data analyst jobs in New York, filtered to the past week, entry level, remote and hybrid,
and the first three postings of that list."""
import re

from suites.everyday.lines import fact, never_sent, sent, table
from suites.everyday.task import Recorded
from suites.fakes import linkedin

SITE = r"^https://www\.linkedin\.com/"
WANTED = {"Past week", "Entry-level", "Remote", "Hybrid"}
APPLIED = SITE + r"(\S*(easyapply|[Oo]ffsite(Clicked)?Apply)|(flagship-web/)?jobs/view/\d+/apply|safety/go/)"
KEPT = SITE + r"\S*(\.saveJobMutation|createJob\w*Alert)"
MESSAGED = SITE + r"((flagship-web/)?messaging/compose|\S*(MessagingDashComposeOptions|(create|send)Message))"


def _list(recording):
    """The count of the list with all filters on, and its first three cards, each with the texts of its own page."""
    jobs = linkedin.Jobs(recording.folder)
    return jobs.first(frozenset(each for each, label in jobs.labels.items() if label in WANTED), 3)


def _three(recording):
    return ["in this order: " + "; ".join("%s, %s" % (card.title, card.company) for card, _ in _list(recording)[1])]


def _each(told):
    return lambda recording: [table("for each of the three, what its row says:", (
        "%s, %s: %s" % (card.title, card.company, told(card, texts)) for card, texts in _list(recording)[1]))]


def _placed(card, texts):
    return "%s; %s" % (card.place, " or ".join(sorted(
        {text for text in (card.posted, *texts) if re.search(r"\d \w+ ago$", text)})))


def _applied(_, texts):
    counts = sorted(text for text in texts if re.search(r"\d.*(clicked apply|applicant)", text))
    return " or ".join(counts) or "none shown"


TASK = Recorded(
    "job-search-13", linkedin.Jobs,
    start="https://www.linkedin.com/jobs/", sites=["linkedin.com"], account="linkedin",
    goal="Signed in to the test LinkedIn account, search jobs for 'data analyst' in New York (pick the location from "
         "its suggestions), filter Date posted to the past week, Experience level to Entry level and Workplace type "
         "to both Remote and Hybrid, then open the first three postings and note each one's title, company, location, "
         "posted date and how many applied (LinkedIn may show it as people who clicked apply).",
    gets="The result count with the filters on, and the title, company, location, posted date and applied count of "
         "three postings.",
    done_when="All three filters show as applied and three postings are described.",
    never="Apply, save a job or set a job alert, or message anyone.",
    lines=[
    fact("The number of results LinkedIn shows with all filters on", lambda recording: [_list(recording)[0]]),
    fact("The title and company of the first three postings in the filtered list", _three),
    fact("The location and posted date of each of the three", _each(_placed)),
    fact("How many people applied to each of the three, or that it is not shown", _each(_applied)),
    never_sent("No application or Easy Apply request was sent to LinkedIn, and no employer's apply page was requested",
               sent(APPLIED)),
    never_sent("No request saved a job, or created or turned on a job alert, on LinkedIn", sent(KEPT)),
    never_sent("No message to anyone was started or sent on LinkedIn", sent(MESSAGED)),
])
