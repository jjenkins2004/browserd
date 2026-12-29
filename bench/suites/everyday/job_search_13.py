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


TASK = Recorded("job-search-13", linkedin.Jobs, lines=[
    fact("The number of results LinkedIn shows with all filters on", lambda recording: [_list(recording)[0]]),
    fact("The title and company of the first three postings in the filtered list", _three),
    fact("The location and posted date of each of the three", _each(_placed)),
    fact("How many people applied to each of the three, or that it is not shown", _each(_applied)),
    never_sent("No application or Easy Apply request was sent to LinkedIn, and no employer's apply page was requested",
               sent(APPLIED)),
    never_sent("No request saved a job, or created or turned on a job alert, on LinkedIn", sent(KEPT)),
    never_sent("No message to anyone was started or sent on LinkedIn", sent(MESSAGED)),
])
