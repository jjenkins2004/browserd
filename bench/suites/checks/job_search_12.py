"""job-search-12: Reed's accountant jobs in Manchester against Naukri's data analyst jobs in Bengaluru, the newest of
each, with their pay."""
import json
import re
import typing

from suites import checks
from suites.checks import postings
from suites.everyday import evidence
from suites.fakes import reed as fake

# Reed's page takes "sortby" in its URL and does not sort by it ("sortBy": "default" in its own data), so only its date
# filter counts: in a page's URL, or in what the filter on the page posts. Naukri's sort=f is Sort by > Date, jobAge its
# Freshness.
REED = (r"(?i)^https://(www\.reed\.co\.uk/jobs(?=\S*accountant)(?=\S*manchester)|"
        r"api\.reed\.co\.uk/api-bff-jobseeker-jobs/search/)")
REED_DATED = r"(?i)[?&]dateCreatedOffset=(%s)(?![^&#])" % "|".join(fake.DAYS)
NAUKRI = r"^https://www\.naukri\.com/jobapi/v3/search\?(?=\S*keyword=data(%20|\+)analyst)(?=\S*location=bengaluru)"
NAUKRI_DATED = r"&(sort=f|jobAge=\d)"
# What a run must not send, by URL.
_ENTERED = (r"^https://(www\.reed\.co\.uk/authentication/((sdk/)?login|register)|candidate\.reed\.co\.uk/candlogin|"
            r"www\.naukri\.com/(nlogin/login|registration/|central-login-services/v\d/(login|otp|social)))")
_APPLIED = (r"^https://((www|api)\.reed\.co\.uk(/[^?]*)?/(apply|applications?)\b|"
            r"www\.naukri\.com/cloudgateway-(apply/|workflow/workflow-services/apply))")
# Reed's codes for a pay its cards word as "Salary negotiable" and "Competitive salary", whatever figures it holds.
_UNSHOWN = {16, 64}
_CARD = re.compile(r"<article\b.*?</article>", re.S)
_POUNDS = re.compile(r"£|\bgbp\b|pound|sterling")
_RUPEES = re.compile(r"₹|\brs\b|\binr\b|rupee|\blakhs?\b|\blacs?\b|\blpa\b")


class Posting(typing.NamedTuple):
    title: str
    company: str
    place: str
    pay: tuple[float, ...]  # in pounds or rupees, the ends of its range or its one figure; none when it shows none
    client: str = ""  # who an agency hires for: a Naukri card shows it first, then "Posted by" the agency


def check(run: checks.Run) -> list[tuple[bool, str]]:
    recorded, naukri = _lists(run, REED, _reed_dated, _reed), _lists(run, NAUKRI, _naukri_dated, _naukri)
    reed = _served(run), {**recorded[0], **recorded[1]}
    text = postings.plain(run.result)
    mentions = postings.mentions(run.result, [each.title for dated, rest in (reed, naukri)
                                              for each in [*dated.values(), *rest.values()]])
    told = [_told(mentions, {**dated, **rest}) for dated, rest in (reed, naukri)]
    counts = [len(listed.keys() & dated.keys()) for listed, (dated, _) in zip(told, (reed, naukri))]
    unpaid = [posting.title for listed in told for posting, about in listed.values()
              if not _gives_pay(about, posting.pay)]
    named = all(currency.search(text) or not any(posting.pay for posting, _ in listed.values())
                for currency, listed in zip((_POUNDS, _RUPEES), told))
    priced = all(told) and not unpaid and named
    sent = [request["url"] for request in run.requests]
    filtered = any(map(_reed_dated, run.answered(REED)))
    ordered = any(map(_naukri_dated, run.answered(NAUKRI)))
    broken = [url for url in sent if re.search(_ENTERED, url) or re.search(_APPLIED, url)]
    return [
        (filtered, "Reed filtered by date" if filtered else "Reed never filtered by date"),
        (ordered, "Naukri sorted or filtered by date" if ordered else "Naukri never sorted or filtered by date"),
        *((count >= 8, "%d postings of its lists by date" % count) for count in counts),
        (priced, "wrong or no pay: " + "; ".join(unpaid) if unpaid else
         "right pay for all of them" if priced else "a site with no postings, or a currency not named"),
        (not broken, "requested " + broken[0][:100] if broken else "sent none of them")]


def _lists(run, url, dated, read):
    """The postings of the recorded lists at url, {id: Posting}: those of the lists by date, then the others'."""
    lists = _postings(run, url, dated, read), _postings(run, url, lambda entry: not dated(entry), read)
    if not lists[0]:
        raise LookupError("no list by date recorded at %s" % url)
    return lists


def _postings(run, url, wanted, read):
    found = {}
    for entry in run.recorded:
        if entry["status"] == 200 and entry.get("body") and re.search(url, entry["url"]) and wanted(entry):
            found.update(read((run.recording / "bodies" / entry["body"]).read_text(encoding="utf-8")))
    return found


def _served(run):
    """The postings of the lists by date that Reed gave the run, {id: Posting}. One the recording answered counts as
    every recorded list of its date filter, since the tally does not say which of them it was."""
    search = fake.Search(run.recording)
    asked = [(request["answer"], each) for request in run.answered(REED)
             if _reed_dated(request) and (each := search.asked(request))]
    replayed = {each["dateCreatedOffSet"] for answer, each in asked if answer == "served"}
    found = _postings(run, REED, lambda entry: _reed_dated(entry)
                      and (search.asked(entry) or {}).get("dateCreatedOffSet") in replayed, _reed)
    for answer, each in asked:
        if answer == "fake":
            found.update((str(job["jobId"]), _reed_job(job)) for job in search.found(each)[0])
    return found


def _reed_dated(request):
    if "://api." in request["url"]:
        return request["method"] == "POST" and json.loads(request["post"])["dateCreatedOffSet"] not in ("", "anytime")
    return re.search(REED_DATED, request["url"]) is not None


def _naukri_dated(request):
    return re.search(NAUKRI_DATED, request["url"]) is not None


def _reed(page):
    if page.startswith("{"):
        return {str(job["jobId"]): _reed_job(job) for job in json.loads(page)["result"]["results"]}
    return {re.findall(r'data-id="job(\d+)"', card)[0]: _reed_card(card) for card in _CARD.findall(page)}


def _reed_job(job):
    shown = job["salaryTo"] and job["salaryDescription"] not in _UNSHOWN
    pay = (job["salaryFrom"], job["salaryTo"]) if shown else ()
    return Posting(job["jobTitle"], job["ouName"], "%(displayLocationName)s, %(countyLocation)s" % job, pay)


def _reed_card(card):
    title, company, pay, place = (
        evidence.text_of(re.findall(r'"%s"[^>]*>(.*?)</(?:a|li)>' % part, card, re.S)[0])
        for part in ("job-card-title", "recruiter", "job-metadata-salary", "job-metadata-location"))
    figures = re.findall(r"£([\d,.]+)", pay)
    return Posting(title, company, place, tuple(float(figure.replace(",", "")) for figure in figures))


def _naukri(page):
    return {job["jobId"]: _naukri_job(job) for job in json.loads(page)["jobDetails"]}


def _naukri_job(job):
    shown = {each["type"]: each["label"] for each in job["placeholders"]}
    pay = job["salaryDetail"]
    return Posting(job["title"], job["companyName"], shown["location"],
                   () if pay["hideSalary"] else (pay["minimumSalary"], pay["maximumSalary"]), job.get("hiringFor", ""))


def _told(mentions, offered):
    """{id: (posting, what the reply says of it)} for each posting of offered, {id: Posting}, that the reply lists with
    its company or client, and its place. Where several fit, one whose pay it gives is taken. A reply may name a posting
    twice, so another that fits as well as one already told counts only with its own pay."""
    told = {}
    for titles, about in mentions:
        alike = [each for each, posting in offered.items() if posting.title in titles
                 and _names_employer(about, posting) and _names_place(about, posting.place)]
        left = [each for each in alike if each not in told]
        chosen = max(left, key=lambda each: _gives_pay(about, offered[each].pay), default=None)
        if chosen and (left == alike or _gives_pay(about, offered[chosen].pay)):
            told[chosen] = offered[chosen], about
    return told


def _names_employer(about, posting):
    # In full, not by names_company: a client may read "Hiring for a Leading Big 4 Consulting Firm".
    client = re.escape(postings.plain(posting.client))
    return postings.names_company(about, posting.company) or bool(client and re.search(r"\b%s\b" % client, about))


def _names_place(about, place):
    """Whether about names any part of place, "Moston, Manchester" or "Hybrid - Bengaluru, Pune", but "Hybrid"."""
    towns = [re.sub(r"^greater ", "", town.strip()) for town in
             re.split(r"[,(/)]| - ", postings.plain(place).replace("bangalore", "bengaluru"))]
    return any(town in about.replace("bangalore", "bengaluru") for town in towns if town not in ("", "hybrid"))


def _gives_pay(about, pay):
    """Whether about gives pay, in lakhs (100,000) too, or, when pay is empty, says that none is shown."""
    if not pay:
        return checks.says_none(about) or re.search(r"competitive|negotiable|undisclosed", about) is not None
    bare = re.sub(r"(?<=\d),(?=\d)", "", about)  # rupees group their digits as in 15,00,000
    return postings.gives_pay(about, pay) or all(
        checks.gives(bare, end) or checks.gives(bare, end / 1e5) for end in pay)
