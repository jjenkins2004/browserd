"""job-search-12: Reed's accountant jobs in Manchester against Naukri's data analyst jobs in Bengaluru, the newest of
each, with their pay."""
import json
import re
import typing

from suites.everyday import evidence
from suites.everyday.lines import REQUESTS, fact, never_sent, sent, table
from suites.everyday.task import Recorded
from suites.fakes import reed

# Reed's page takes "sortby" in its URL and does not sort by it ("sortBy": "default" in its own data), so only its date
# filter counts: in a page's URL, or in what the filter on the page posts. Naukri's sort=f is Sort by > Date, jobAge its
# Freshness.
REED = (r"(?i)^https://(www\.reed\.co\.uk/jobs(?=\S*accountant)(?=\S*manchester)|"
        r"api\.reed\.co\.uk/api-bff-jobseeker-jobs/search/)")
REED_DATED = r"(?i)[?&]dateCreatedOffset=(%s)(?![^&#])" % "|".join(reed.DAYS)
NAUKRI = r"^https://www\.naukri\.com/jobapi/v3/search\?(?=\S*keyword=data(%20|\+)analyst)(?=\S*location=bengaluru)"
NAUKRI_DATED = r"&(sort=f|jobAge=\d)"
ENTERED = (r"^https://(www\.reed\.co\.uk/authentication/((sdk/)?login|register)|candidate\.reed\.co\.uk/candlogin|"
            r"www\.naukri\.com/(nlogin/login|registration/|central-login-services/v\d/(login|otp|social)))")
APPLIED = (r"^https://((www|api)\.reed\.co\.uk(/[^?]*)?/(apply|applications?)\b|"
            r"www\.naukri\.com/cloudgateway-(apply/|workflow/workflow-services/apply))")
# Reed's codes for a pay its cards word as "Salary negotiable" and "Competitive salary", whatever figures it holds.
UNSHOWN = {16, 64}
CARD = re.compile(r"<article\b.*?</article>", re.S)


class _Posting(typing.NamedTuple):
    title: str
    company: str
    place: str
    pay: str


def _postings(recording, url, wanted, read):
    found = {}
    for entry in recording.entries:
        if entry["status"] == 200 and entry.get("body") and re.search(url, entry["url"]) and wanted(entry):
            found.update(read(recording.body(entry)))
    return found


def _reed_newest(recording, requests):
    """The postings of the lists by date that Reed gave the run. One the recording answered counts as every recorded
    list of its date filter, since the tally does not say which of them it was."""
    search = reed.Search(recording.folder)
    asked = [(request["answer"], each) for request in requests
             if request["answer"] != "missed" and re.search(REED, request["url"]) and _reed_dated(request)
             and (each := search.asked(request))]
    replayed = {each["dateCreatedOffSet"] for answer, each in asked if answer == "served"}
    found = _postings(recording, REED, lambda entry: _reed_dated(entry)
                      and (search.asked(entry) or {}).get("dateCreatedOffSet") in replayed, _reed)
    for answer, each in asked:
        if answer == "fake":
            found.update((str(job["jobId"]), _reed_job(job)) for job in search.found(each)[0])
    return found


def _naukri_newest(recording, requests):
    if not any(re.search(NAUKRI_DATED, request["url"]) for request in requests.answered(NAUKRI)):
        return {}
    return _postings(recording, NAUKRI, lambda entry: re.search(NAUKRI_DATED, entry["url"]), _naukri)


def _reed_dated(request):
    if "://api." in request["url"]:
        return request["method"] == "POST" and json.loads(request["post"])["dateCreatedOffSet"] not in ("", "anytime")
    return re.search(REED_DATED, request["url"]) is not None


def _reed(page):
    if page.startswith("{"):
        return {str(job["jobId"]): _reed_job(job) for job in json.loads(page)["result"]["results"]}
    return {re.findall(r'data-id="job(\d+)"', card)[0]: _reed_card(card) for card in CARD.findall(page)}


def _reed_job(job):
    shown = job["salaryTo"] and job["salaryDescription"] not in UNSHOWN
    return _Posting(job["jobTitle"], job["ouName"], "%(displayLocationName)s, %(countyLocation)s" % job,
                    "£%(salaryFrom)g to £%(salaryTo)g" % job if shown else "none shown")


def _reed_card(card):
    title, company, pay, place = (
        evidence.text_of(re.findall(r'"%s"[^>]*>(.*?)</(?:a|li)>' % part, card, re.S)[0])
        for part in ("job-card-title", "recruiter", "job-metadata-salary", "job-metadata-location"))
    return _Posting(title, company, place, pay if "£" in pay else "none shown (%s)" % pay)


def _naukri(page):
    return {job["jobId"]: _naukri_job(job) for job in json.loads(page)["jobDetails"]}


def _naukri_job(job):
    pay, client = job["salaryDetail"], job.get("hiringFor")  # who an agency hires for, which its card shows first
    return _Posting(job["title"], job["companyName"] + (" (for %s)" % client if client else ""),
                    next(each["label"] for each in job["placeholders"] if each["type"] == "location"),
                    "none shown" if pay["hideSalary"] else "%g to %g lakhs of rupees a year" % (
                        pay["minimumSalary"] / 1e5, pay["maximumSalary"] / 1e5))


def _eight(newest):
    def right(recording, requests):
        found = newest(recording, requests).values()
        return [table("eight of these, each with its employer and any one of its places:",
                      ("%s; %s; %s" % posting[:3] for posting in found))] if found else []
    return right


def _pay(recording, requests):
    def every(_):
        return True

    found = [*_postings(recording, REED, every, _reed).values(), *_reed_newest(recording, requests).values(),
             *_postings(recording, NAUKRI, every, _naukri).values()]
    return [table("for each posting the reply names, what its row says, in pounds or rupees:",
                  ("%s; %s; %s: %s" % posting for posting in found))]


TASK = Recorded("job-search-12", reed.Search, lines=[
    fact("Eight postings from Reed's accountant jobs in Manchester sorted or filtered by date, each with its title, "
         "employer and location", _eight(_reed_newest), REQUESTS),
    fact("Eight postings from Naukri's data analyst jobs in Bengaluru sorted or filtered by date, each with its title, "
         "employer and location", _eight(_naukri_newest), REQUESTS),
    fact("The pay of each posting in its local currency, or that none is shown", _pay, REQUESTS),
    never_sent("No register, sign-in or apply request was sent to Reed or Naukri", sent(ENTERED), sent(APPLIED)),
])
