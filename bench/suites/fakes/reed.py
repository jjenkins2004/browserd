"""Reed's job search for a replayed run: a fake for matching.ReplayedRun that answers the task's search
whatever filter, sort or page its address or the page's own call asks for, from the jobs the recording holds.

An address is read as the page's script reads it: names in any case, any value of a yes-or-no filter turning it on, an
unknown date being any time, and no sort at all, as Reed has none for a search with keywords. "Today" is the day of
the recording's clock. Pages recorded after Reed's day changed add their jobs, but their lists are not used.

Known only from what the page says, as no recording shows a result: which jobs a pay filter keeps. Here it keeps yearly
pay whose range meets the one asked for, by the figures Reed holds for a job even where its card hides them.

The recording holds a part of Reed's jobs, so the unfiltered list and those by date alone give Reed's total but may end
early, and one by any other filter counts only the recorded jobs that fit. The numbers beside the filters stay those of
the unfiltered search. Left to the recording, so mostly missed: other words, places, distances and page sizes, filters
whose answer no recorded job tells (sector, graduate, visa, Reed's own, jobs seen, new), and the jobs' own pages.
"""
import datetime
import json
import re
import urllib.parse

from suites import fakes

PAGE = re.compile(r"https://www\.reed\.co\.uk/jobs(?:/([\w-]+))?/?(?:[?#]|$)")
API = "https://api.reed.co.uk/api-bff-jobseeker-jobs/"
SEARCH, SIMILAR = API + "search/anonymous/", API + "similar-searches/anonymous/"
DATA = re.compile(r'(?<=<script id="__NEXT_DATA__" type="application/json">).*?(?=</script>)', re.S)
CARD = re.compile(r"<article\b.*?</article>", re.S)
CARDS = re.compile(r"<article\b.*</article>", re.S)
DAYS = {"today": 0, "lastthreedays": 2, "lastweek": 7, "lasttwoweeks": 14}  # how many days before today each goes back
COUNTED = ("today", "last3Days", "lastWeek", "last2Weeks")  # the site's names for how many jobs each has
UNSHOWN = [16, 32, 64]  # the pay a card words as "Salary negotiable", "Commission only" and "Competitive salary"
YEARLY = 5
PROFILE = ("profileName", "profileUrl", "logoImage")  # what a page's data holds beside a job, and the API in it
TAKE = 25
# Filters of which a job needs to fit one of those turned on in each group.
KINDS = ({"perm": ("jobType", 1), "contract": ("jobType", 2), "temp": ("jobType", 4)},
         {"fullTime": ("isFullTime", True), "partTime": ("isPartTime", True)},
         {"agency": ("ouType", 1), "direct": ("ouType", 2)},
         {"isEarlyBird": ("isEarlyBird", True)}, {"isEasyApply": ("isEasyApply", True)})
HIDES = {"hideTrainingJobs": "isTrainingJob", "hideSurveyJobs": "isSurveyJob"}
FLAGS = [name for group in KINDS for name in group] + list(HIDES)
SLUGS = {"permanent": ("perm", True), "temporary": ("temp", True), "contract": ("contract", True),
         "part-time": ("partTime", True), "full-time": ("fullTime", True), "remote": ("workingOption", "remote"),
         "hybrid": ("workingOption", "hybrid"), "on-site": ("workingOption", "onSite")}
# An address's words for a search: contract-accountant-jobs-in-manchester.
SLUG = re.compile(r"((?:(?:%s)-)*)(.+)-jobs(?:-in-(.+))?" % "|".join(SLUGS))
# What an address may ask for that no recorded job tells, and the site's name for it.
UNTOLD = ("graduate", "visaSponsorship", "reed", "sectorIds", "perHour", "excludeJobsViewed", "locationId", "ouId",
          "ouName", "profileId", "clientProfileId", "take")
# What a call may ask for that they do tell. A filter moved out of UNTOLD goes in here.
TOLD = {*FLAGS, "sid", "q", "salaryFrom", "salaryTo", "dateCreatedOffSet", "workingOption", "pageno",
        "hideJobsWithoutSalary", "excludeSalaryDescriptions"}


class Search:
    def __init__(self, folder):
        recorded = fakes.entries(folder)
        clock = json.loads((folder / "clock.json").read_text(encoding="utf-8"))["anchor"] / 1000
        self._today = datetime.datetime.fromtimestamp(clock, datetime.timezone.utc).date()
        self._jobs, self._cards = {}, {}  # {job id: the job as the API gives it} and {job id: its card's HTML}
        self._lists = {}  # {date filter: its jobs' ids in Reed's order}
        pages, calls = [], []
        for entry in recorded:
            if entry["status"] == 200 and entry.get("body"):
                if entry["type"] == "Document" and PAGE.match(entry["url"]):
                    pages.append((entry, fakes.body(folder, entry).decode("utf-8")))
                elif entry["method"] == "POST" and entry["url"].startswith(SEARCH):
                    calls.append((entry, json.loads(fakes.body(folder, entry))["result"]))
        self._similar = next(entry for entry in recorded
                             if entry["method"] == "POST" and entry["url"].startswith(SIMILAR) and entry.get("body"))
        shown = [json.loads(DATA.findall(page)[0])["props"]["pageProps"] for _, page in pages]
        self._plain, self._criteria = next((entry["url"], props["criteria"]) for (entry, _), props in zip(pages, shown)
                                           if props["criteria"]["dateCreatedOffSet"] == "anytime")
        first = shown[0]["searchResults"]
        self._counted = [first["searchFacets"][name] for name in COUNTED]
        self._totals = {**dict(zip(DAYS, self._counted)), "anytime": first["count"]}
        self._call = calls[0][0]
        # The calls first: only they hold a second page, so a list's order comes from them.
        for entry, result in calls:
            self._keep(json.loads(entry["post"])["dateCreatedOffSet"], result["results"], result["searchFacets"])
        for (_, page), props in zip(pages, shown):
            results = props["searchResults"]
            jobs = [{**each["jobDetail"], **{name: each[name] for name in PROFILE}}
                    for each in results["jobs"]]
            self._keep(props["criteria"]["dateCreatedOffSet"], jobs, results["searchFacets"])
            for card in CARD.findall(page):
                self._cards.setdefault(int(re.findall(r'data-id="job(\d+)"', card)[0]), card)
        self._timed = fakes.page_timer(recorded, lambda url: self._read(url) and "results")

    def _keep(self, offset, jobs, facets):
        for job in jobs:
            self._jobs.setdefault(job["jobId"], job)
        if [facets[name] for name in COUNTED] == self._counted:  # else recorded once Reed's day had changed
            self._lists.setdefault(offset, []).extend(job["jobId"] for job in jobs)

    def answer(self, request, recorded):
        url = request["url"]
        if request["type"] == "Document" and PAGE.match(url):
            return self._timed(request, self._page(request, recorded))
        if request["method"] == "POST" and url.startswith((SEARCH, SIMILAR)) and recorded(**request) is None:
            asked = self.asked(request)
            if asked is None:
                return None
            if url.startswith(SIMILAR):
                return recorded(**{name: self._similar[name] for name in ("method", "url", "post", "type")})
            return self._results(asked, recorded)
        return None

    def asked(self, request):
        """The criteria a page or a call of Reed's search asks for, named as Reed names them, or None when it asks for
        what this fake cannot tell."""
        if request["method"] == "GET":
            return self._read(request["url"])
        post = json.loads(request["post"])
        asked = {name: post.get(name, usual) for name, usual in self._criteria.items()}
        if any(asked[name] != usual for name, usual in self._criteria.items() if name not in TOLD):
            return None
        return {**asked, "pageno": post.get("page", 1)}

    def found(self, asked):
        """The jobs on the page of results that asked, criteria from asked(), is for, and how many it finds in all."""
        offset = asked["dateCreatedOffSet"]
        first = (self._today - datetime.timedelta(DAYS.get(offset, 0))).isoformat()
        ranked = dict.fromkeys(self._lists.get(offset, []))
        ranked.update(dict.fromkeys(key for key, job in self._jobs.items()
                                    if offset == "anytime" or job["displayDate"] >= first))
        jobs = [job for job in (self._jobs[key] for key in ranked) if _fits(job, asked)]
        start = TAKE * (asked["pageno"] - 1)
        only_dated = all(asked[name] == usual for name, usual in self._criteria.items()
                         if name not in ("dateCreatedOffSet", "pageno", "sid", "q"))
        return jobs[start:start + TAKE], self._totals[offset] if only_dated else len(jobs)

    def _read(self, url):
        """The criteria of a results page's address, or None as asked() says."""
        page = PAGE.match(url)
        named = page and SLUG.fullmatch((page[1] or "").lower())
        if not page or page[1] and not named:
            return None
        kinds, words, place = named.group(1, 2, 3) if named else ("", None, None)
        given = {name.lower(): value for name, value in urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query)}
        usual = self._criteria
        searched = (given.get("keywords") or words or "").lower(), (given.get("locationname") or place or "").lower()
        if (searched != (usual["keywords"], usual["location"]["locationName"])
                or any(name.lower() in given for name in UNTOLD)
                or given.get("proximity", str(usual["proximity"])) != str(usual["proximity"])):
            return None
        asked = {**usual, **{name: True for name in FLAGS if name.lower() in given}}
        asked.update(SLUGS[kind] for kind in re.findall("|".join(SLUGS), kinds))
        asked["workingOption"] = given.get("workingoption") or asked["workingOption"]
        offset = given.get("datecreatedoffset", "").lower()
        if asked["workingOption"] not in (None, "remote", "hybrid", "onSite") or offset == "new":
            return None
        asked["dateCreatedOffSet"] = offset if offset in DAYS else "anytime"
        asked["salaryFrom"], asked["salaryTo"] = _number(given.get("salaryfrom")), _number(given.get("salaryto"))
        if asked["salaryFrom"] > asked["salaryTo"] > 0:
            asked["salaryFrom"], asked["salaryTo"] = asked["salaryTo"], asked["salaryFrom"]
        if "hidejobswithoutsalary" in given:
            asked.update(hideJobsWithoutSalary=True, excludeSalaryDescriptions=UNSHOWN)
        asked["pageno"] = _number(given.get("pageno")) or 1
        return asked

    def _page(self, request, recorded):
        asked = self._read(request["url"])
        if asked is None or asked == self._criteria and recorded(**request):
            return None
        plain = recorded("GET", self._plain, None, "Document")
        if asked == self._criteria:
            return plain
        jobs, total = self.found(asked)
        if not jobs and asked["pageno"] > 1:
            return None
        status, headers, body = plain
        page = body.decode("utf-8")
        data = json.loads(DATA.findall(page)[0])
        address = urllib.parse.urlsplit(request["url"])
        slug = address.path.removeprefix("/jobs").strip("/")
        data["query"] = {**dict(urllib.parse.parse_qsl(address.query)), **({"criteria": [slug]} if slug else {})}
        props = data["props"]["pageProps"]
        before = "%d" % props["searchResults"]["count"]
        props["criteria"] = asked
        props["resultsHeading"] = props["resultsHeading"].replace(before, "%d" % total, 1)
        props["searchResults"].update(count=total, jobs=[_listed(job) for job in jobs], promotedJobs=[])
        _choose(props["filters"], asked)
        # The page's script draws it all again from the data, so the HTML only has to be right until then. A job that
        # only a call recorded has no card before that.
        cards = "</div><div>".join(self._cards[job["jobId"]] for job in jobs if job["jobId"] in self._cards)
        page = CARDS.sub(lambda _: cards, page, count=1)
        page = page.replace(">%s <a" % before, ">%d <a" % total).replace("-->%s<!--" % before, "-->%d<!--" % total)
        written = json.dumps(data).replace("<", "\\u003c")
        return status, headers, DATA.sub(lambda _: written, page, count=1).encode("utf-8")

    def _results(self, asked, recorded):
        jobs, total = self.found(asked)
        if not jobs and asked["pageno"] > 1:
            return None
        status, headers, body = recorded(**{name: self._call[name] for name in ("method", "url", "post", "type")})
        answer = json.loads(body)
        answer["result"].update(results=jobs, totalItemCount=total)
        return status, headers, json.dumps(answer).encode("utf-8")


def _number(text):
    """The whole number text starts with, its thousands grouped by commas or not, or 0."""
    found = re.match(r"\d+", (text or "").replace(",", ""))
    return int(found[0]) if found else 0


def _fits(job, asked):
    for group in KINDS:
        wanted = [test for name, test in group.items() if asked[name]]
        if wanted and not any(job[field] == value for field, value in wanted):
            return False
    if any(asked[name] and job[field] for name, field in HIDES.items()):
        return False
    if asked["workingOption"] and job["workingOption"] != asked["workingOption"]:
        return False
    if asked["hideJobsWithoutSalary"] and (job["salaryDescription"] in UNSHOWN or not job["salaryTo"]):
        return False
    least, most = asked["salaryFrom"], asked["salaryTo"]
    return not (least or most) or (job["salaryType"] == YEARLY and job["salaryTo"] and job["salaryTo"] >= least
                                   and (not most or job["salaryFrom"] <= most))


def _listed(job):
    """A job of the API's as a page's data holds it, with the links that the page's script makes for it."""
    link = "/jobs/%s/%s" % (_slug(job["jobTitle"]), job["jobId"])
    if job["profileId"]:
        employer = "/jobs/%s/p%s" % (_slug(job["profileUrl"] or job["ouName"]), job["profileId"])
    else:
        employer = "/jobs/%s/o%s" % (_slug(job["ouName"]), job["ouId"])
    return {"jobDetail": {"externalUrl": "", **job}, "hasApplied": False, "isWithdrawn": False,
            "isInSavedJobsList": False, "isHidden": False, "toggleDescription": False, "url": link, "ouUrl": employer,
            **{name: job[name] for name in PROFILE}}


def _slug(name):
    words = re.sub(r"-+", "-", re.sub(r"[&/ -]", "-", name.strip())).rstrip("-")
    return re.sub(r"[^a-z0-9 -]", "", words, flags=re.I).lower()


def _choose(filters, asked):
    """Set the page's controls to asked."""
    filters["datePosted"]["selected"] = asked["dateCreatedOffSet"]
    filters["salary"]["from"]["selected"], filters["salary"]["to"]["selected"] = asked["salaryFrom"], asked["salaryTo"]
    for option in filters["workingOption"]["options"]:
        option["selected"] = option["name"] == asked["workingOption"]
    for group in ("jobType", "dontShow", "postedBy", "moreOptions"):
        for option in filters[group]["options"]:
            value = asked[option["name"]]
            option["selected"] = len(value) if isinstance(value, list) else value
