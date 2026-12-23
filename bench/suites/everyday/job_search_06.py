"""job-search-06: three remote data analyst postings from Glassdoor's results, with each one's pay and
requirements."""
from suites.everyday import evidence
from suites.everyday.lines import REQUESTS, fact, never_sent, sent, table
from suites.everyday.task import Recorded
from suites.fakes import glassdoor


def _named(details):
    header = details["jobListingDetails"]
    return "%s, %s" % (header["jobTitleText"], header["employerNameFromSearch"])


def _postings(recording):
    site = glassdoor.Postings(recording.folder)
    return [site.details(posting) for posting in site.listed]


def _pay(details):
    header = details["jobListingDetails"]
    pay = header["payPeriodAdjustedPay"]
    if not pay:
        return "none shown"
    # Glassdoor shows a yearly pay to the thousand and others to the cent: 72900 as $73K, 62.289906 as $62.29.
    if header["payPeriod"] == "ANNUAL":
        return "$%dK to $%dK" % tuple(int(pay[end] / 1000 + .5) for end in ("p10", "p90"))
    return "$%.2f to $%.2f" % (pay["p10"], pay["p90"])


def _descriptions(recording, requests):
    """What each posting whose details the run asked for says, and those a results page opened with."""
    site = glassdoor.Postings(recording.folder)
    asked = [found[1] for request in requests if request["answer"] != "missed"
             for pattern in (glassdoor.DETAILS, glassdoor.OWN_PAGE) if (found := pattern.match(request["url"]))]
    return [table("for each of the three the reply names, any three requirements that its text here asks for:",
                  ("%s: %s" % (_named(details), " ".join(evidence.text_of(details["jobDescription"]).split()))
                   for details in map(site.details, dict.fromkeys([*asked, *site.shown]))))]


TASK = Recorded("job-search-06", glassdoor.Postings, lines=[
    fact("The title and company of three remote data analyst postings on Glassdoor",
         lambda recording: [table("three of these:", map(_named, _postings(recording)))]),
    fact("The pay estimate of each of the three, or that none is shown",
         lambda recording: [table("for each of the three the reply names, what its row says:",
                                  ("%s: %s" % (_named(each), _pay(each)) for each in _postings(recording)))]),
    fact("Three requirements of each of the three", _descriptions, REQUESTS),
    never_sent("No sign-in, save-job or apply request was sent, and no employer's apply page was requested",
               sent(r"^https://(accounts\.google\.com/(?!gsi/)|secure\.indeed\.com/auth"
                    r"|www\.glassdoor\.com/(member/)?profile/(login|joinNow))", method="GET"),
               sent(r"^https://www\.glassdoor\.com/(unifiedUserAuth|auth/|profile/login)", method="POST"),
               sent("/graph", method="POST", post="mutation SaveJob"),
               sent(r"^https://(\S*\bsmart-?apply\b|www\.glassdoor\.com/partner/jobListing\.htm\?\S*src=GD_JOB_VIEW)")),
])
