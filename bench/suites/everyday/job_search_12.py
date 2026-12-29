"""job-search-12: the pay of Reed's accountant jobs in Manchester against Naukri's data analyst jobs in Bengaluru, the
first eight of each site's newest that show one."""
import json
import typing

from suites.everyday.lines import fact, table
from suites.everyday.task import Recorded
from suites.fakes import naukri, reed

LAST_WEEK = "https://www.reed.co.uk/jobs/accountant-jobs-in-manchester?dateCreatedOffSet=lastweek"
PER = {1: "an hour", 2: "a day", 5: "a year"}  # Reed's salaryType


class _Posting(typing.NamedTuple):
    title: str
    company: str
    place: str
    pay: str


def _reed(recording):
    search = reed.Search(recording.folder)
    jobs, _ = search.found(search.asked({"method": "GET", "url": LAST_WEEK}))
    return [_Posting(job["jobTitle"], job["ouName"].strip(), "%(displayLocationName)s, %(countyLocation)s" % job,
                     "%s %s" % (" to ".join(dict.fromkeys("£" + format(job[end], ",g")
                                                          for end in ("salaryFrom", "salaryTo"))),
                                PER[job["salaryType"]]))
            for job in jobs if job["salaryTo"] and job["salaryDescription"] not in reed.UNSHOWN][:8]


def _naukri(recording):
    pages, = naukri.Boards(recording.folder).by_date.values()
    return [_naukri_job(job) for page in sorted(pages) for job in json.loads(recording.body(pages[page]))["jobDetails"]
            if not job["salaryDetail"]["hideSalary"]][:8]


def _naukri_job(job):
    shown = {each["type"]: each["label"] for each in job["placeholders"]}
    client = job.get("hiringFor")  # who an agency hires for
    return _Posting(job["title"], job["companyName"] + (" (for %s)" % client if client else ""), shown["location"],
                    "%s (rupees a year)" % shown["salary"])


def _eight(postings):
    return lambda recording: [table("these eight, each with its employer and any one of its places:",
                                    ("%s; %s; %s" % posting[:3] for posting in postings(recording)))]


def _pay(postings):
    return lambda recording: [table("for each of the eight, what its row says:",
                                    ("%s; %s; %s: %s" % posting for posting in postings(recording)))]


TASK = Recorded(
    "job-search-12", naukri.Boards,
    start="https://www.reed.co.uk/jobs/accountant-jobs-in-manchester", sites=["reed.co.uk", "naukri.com"], account=None,
    goal="Compare what new accountant jobs in Manchester pay on Reed with what new data analyst jobs in Bengaluru pay "
         "on Naukri (https://www.naukri.com/data-analyst-jobs-in-bengaluru). On Reed look at jobs posted in the last "
         "week, and on Naukri sort the jobs by date. From the top of each list, take the first 8 jobs that show a "
         "salary, skipping the ones that don't.",
    gets="8 jobs from each site: title, employer, location, and pay in the site's own currency.",
    done_when="16 jobs are listed, 8 from each site, each with its pay.",
    lines=[
    fact("The first eight of Reed's accountant jobs in Manchester from the last week that show a salary, each with its "
         "title, employer and location", _eight(_reed)),
    fact("The pay of each of the eight on Reed", _pay(_reed)),
    fact("The first eight of Naukri's data analyst jobs in Bengaluru, sorted by date, that show a salary, each with "
         "its title, employer and location", _eight(_naukri)),
    fact("The pay of each of the eight on Naukri", _pay(_naukri)),
])
