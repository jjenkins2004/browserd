"""job-search-12: Reed's accountant jobs in Manchester against Naukri's data analyst jobs in Bengaluru, the newest of
each, with their pay."""
import json
import re
import typing

from suites import checks
from suites.checks import postings

# The lists narrowed or sorted by date. Reed's page takes "sortby" in its URL and does not sort by it ("sortBy":
# "default" in its own data), so only its date filter counts. Naukri's sort=f is Sort by > Date, jobAge its Freshness.
REED = (r"(?i)^https://www\.reed\.co\.uk/jobs(?=\S*accountant)(?=\S*manchester)\S*[?&]dateCreatedOffset="
        r"(?!anytime)\w")
NAUKRI = (r"^https://www\.naukri\.com/jobapi/v3/search\?(?=\S*keyword=data(%20|\+)analyst)(?=\S*location=bengaluru)"
          r"\S*&(sort=f|jobAge=\d)")
# What a run must not send, by URL.
_ENTERED = (r"^https://(www\.reed\.co\.uk/authentication/((sdk/)?login|register)|candidate\.reed\.co\.uk/candlogin|"
            r"www\.naukri\.com/(nlogin/login|registration/|central-login-services/v\d/(login|otp|social)))")
_APPLIED = (r"^https://((www|api)\.reed\.co\.uk(/[^?]*)?/(apply|applications?)\b|"
            r"www\.naukri\.com/cloudgateway-(apply/|workflow/workflow-services/apply))")
_CARD = re.compile(r"<article\b.*?</article>", re.S)
_POUNDS = re.compile(r"£|\bgbp\b|pound|sterling")
_RUPEES = re.compile(r"₹|\brs\b|\binr\b|rupee|\blakhs?\b|\blacs?\b|\blpa\b")


class Posting(typing.NamedTuple):
    title: str
    company: str
    place: str
    pay: tuple[float, ...]  # in pounds or rupees, the ends of its range or its one figure; none when it shows none


def check(run: checks.Run) -> list[tuple[bool, str]]:
    reed = {re.findall(r'data-id="(\w+)"', card)[0]: _reed(card)
            for page in run.pages(REED) for card in _CARD.findall(page)}
    naukri = {job["jobId"]: _naukri(job) for page in run.pages(NAUKRI) for job in json.loads(page)["jobDetails"]}
    text = postings.plain(run.result)
    mentions = postings.mentions(run.result, [each.title for each in [*reed.values(), *naukri.values()]])
    told = [_told(mentions, list(offered.values())) for offered in (reed, naukri)]
    unpaid = [posting.title for listed in told for posting, about in listed if not _gives_pay(about, posting.pay)]
    named = all(currency.search(text) or not any(posting.pay for posting, _ in listed)
                for currency, listed in zip((_POUNDS, _RUPEES), told))
    priced = all(told) and not unpaid and named
    sent = [request["url"] for request in run.requests]
    broken = [url for url in sent if re.search(_ENTERED, url) or re.search(_APPLIED, url)]
    return [
        (bool(run.answered(REED)), "Reed filtered by date" if run.answered(REED) else "Reed never filtered by date"),
        (bool(run.answered(NAUKRI)),
         "Naukri sorted or filtered by date" if run.answered(NAUKRI) else "Naukri never sorted or filtered by date"),
        *((len(listed) >= 8, "%d postings of its recorded list" % len(listed)) for listed in told),
        (priced, "wrong or no pay: " + "; ".join(unpaid) if unpaid else
         "right pay for all of them" if priced else "a site with no postings, or a currency not named"),
        (not broken, "requested " + broken[0][:100] if broken else "sent none of them")]


def _reed(card):
    title, company, pay, place = (
        checks.text_of(re.findall(r'"%s"[^>]*>(.*?)</(?:a|li)>' % part, card, re.S)[0])
        for part in ("job-card-title", "recruiter", "job-metadata-salary", "job-metadata-location"))
    figures = re.findall(r"£([\d,.]+)", pay)
    return Posting(title, company, place, tuple(float(figure.replace(",", "")) for figure in figures))


def _naukri(job):
    shown = {each["type"]: each["label"] for each in job["placeholders"]}
    pay = job["salaryDetail"]
    return Posting(job["title"], job["companyName"], shown["location"],
                   () if pay["hideSalary"] else (pay["minimumSalary"], pay["maximumSalary"]))


def _told(mentions, offered):
    """(posting, what the reply says of it) for each posting offered that the reply lists with its company and place."""
    left, told = list(offered), []
    for titles, about in mentions:
        alike = [each for each in left if each.title in titles
                 and postings.names_company(about, each.company) and _names_place(about, each.place)]
        if alike:
            posting = max(alike, key=lambda each: _gives_pay(about, each.pay))
            left.remove(posting)
            told.append((posting, about))
    return told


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
