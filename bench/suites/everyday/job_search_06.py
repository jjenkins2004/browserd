"""job-search-06: three named postings from Glassdoor's remote data analyst results, each with its pay, the years of
experience and the degree it asks for."""
import re

from suites.everyday import evidence
from suites.everyday.lines import fact, never_sent, sent, table
from suites.everyday.task import Recorded
from suites.fakes import glassdoor

WANTED = ("Sr. Data Analyst, CBRE", "ServiceNow Business Data Analyst, CACI",
          "TEMPORARY TALENT WORKFORCE: Specialist Lead, Analytics & Insights, Deloitte")
# Signed out, every Apply button leads to a sign-in with this userOriginHook; Save and Sign in do not send it.
APPLIED = (r"^https://(\S*\bsmart-?apply\b|www\.glassdoor\.com/"
           r"(partner/jobListing\.htm\?\S*src=GD_JOB_VIEW|auth/login/\S*userOriginHook=JOBS_EA_L2A))")


def _named(details):
    header = details["jobListingDetails"]
    return "%s, %s" % (header["jobTitleText"], header["employerNameFromSearch"])


def _each(told):
    def right(recording):
        site = glassdoor.Postings(recording.folder)
        postings = {_named(details): details for details in map(site.details, site.listed)}
        return [table("for each of the three, what its row says:",
                      ("%s: %s" % (name, told(postings[name])) for name in WANTED))]
    return right


def _pay(details):
    header = details["jobListingDetails"]
    pay = header["payPeriodAdjustedPay"]
    # Glassdoor shows a yearly pay to the thousand and an hourly one to the cent: 72900 as $73K, 57.7 as $57.70.
    if header["payPeriod"] == "ANNUAL":
        return "$%dK to $%dK a year" % tuple(int(pay[end] / 1000 + .5) for end in ("p10", "p90"))
    return "$%.2f to $%.2f an hour" % (pay["p10"], pay["p90"])


def _years(details):
    # The first figure is the whole experience asked for: CACI's goes on to say how much of it with ServiceNow.
    return "%s years" % evidence.found(r"(\d+(?:-\d+|\+)) years", evidence.text_of(details["jobDescription"]))


def _degree(details):
    asked, = evidence.found(r"<li>((?:(?!</li>).)*\bBachelor.*?)</li>", details["jobDescription"])
    return "a bachelor's degree (its words: %s)" % evidence.text_of(asked)


TASK = Recorded(
    "job-search-06", glassdoor.Postings,
    start="https://www.glassdoor.com/Job/remote-data-analyst-jobs-SRCH_IL.0,6_IS11047_KO7,19.htm",
    sites=["glassdoor.com"], account=None,
    goal="Compare three jobs from Glassdoor's remote data analyst search: Sr. Data Analyst at CBRE, ServiceNow "
         "Business Data Analyst at CACI, and Specialist Lead, Analytics & Insights at Deloitte. Open each posting and "
         "note the pay range Glassdoor shows for it, how many years of experience it asks for and what degree it asks "
         "for.",
    gets="For each of the three jobs: pay range, years of experience and degree.",
    done_when="All three jobs have their pay range, years of experience and degree.",
    never="Click Apply on any job.",
    lines=[
    fact("The pay range of each of the three postings", _each(_pay)),
    fact("The years of experience each of the three asks for", _each(_years)),
    fact("The level of the degree each of the three asks for", _each(_degree)),
    never_sent("No apply page was requested", sent(APPLIED)),
])
