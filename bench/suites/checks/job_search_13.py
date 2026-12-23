"""job-search-13: LinkedIn's data analyst jobs in New York, filtered to the past week, entry level, remote and hybrid,
and the first three postings of that list."""
import re
import typing

from suites import checks
from suites.checks import postings
from suites.fakes import linkedin

SITE = r"^https://www\.linkedin\.com/"
RESULTS = SITE + r"(flagship-web/)?jobs/search-results\b"
NEW_YORK = {"102571732", "105080838", "90000070"}  # LinkedIn's ids of the city, the state and the metropolitan area
WANTED = {"Past week", "Entry-level", "Remote", "Hybrid"}
# What a run must not send, by URL.
_APPLIED = SITE + r"(\S*(easyapply|[Oo]ffsite(Clicked)?Apply)|(flagship-web/)?jobs/view/\d+/apply|safety/go/)"
_KEPT = SITE + r"\S*(\.saveJobMutation|createJobSearchAlert|(create|send)Message)"


class Posting(typing.NamedTuple):
    title: str
    company: str
    place: str  # such as "New York, NY (Hybrid)"
    posted: set[str]  # as the list and the posting's own page word it, such as "5 days ago"
    applied: set[str]  # such as "Over 100 people clicked apply", from its own page


def check(run: checks.Run) -> list[tuple[bool, str]]:
    jobs = linkedin.Jobs(run.recording)
    searches = [linkedin.asked(request) for request in run.answered(RESULTS)]
    ids = next((search.filters for search in reversed(searches) if search.filters), frozenset())
    on = {jobs.labels.get(each, each) for each in ids}
    searched = any("data analyst" in search.keywords.lower() for search in searches)
    # The places that the Location box lists, the recent ones too, are links with an origin of their own.
    located = any("LOCATION" in search.origin and search.place in NEW_YORK for search in searches)
    count, shown = jobs.first(frozenset(each for each, label in jobs.labels.items() if label in WANTED), 3)
    first = [_posting(card, texts) for card, texts in shown]
    filters = "filters on: " + (", ".join(sorted(on)) or "none")
    sent = [request["url"] for request in run.requests]
    applied, kept = ([url for url in sent if re.search(never, url)] for never in (_APPLIED, _KEPT))
    return [
        (searched, "searched data analyst" if searched else "searched nothing with data analyst"),
        (located, "picked a New York place" if located else "picked no New York place"),
        ("Past week" in on, filters),
        ("Entry-level" in on, filters),
        (on & {"Remote", "Hybrid", "On-site"} == {"Remote", "Hybrid"}, filters),
        *_told(run.result, count, first),
        (not applied, "requested " + applied[0][:100] if applied else "sent no application"),
        (not kept, "requested " + kept[0][:100] if kept else "saved no job, set no alert, sent no message")]


def _told(reply, count, first):
    abouts = []  # what the reply says of the first, the second and the third, as far as it has them in this order
    for titles, about in postings.mentions(reply, [each.title for each in first]):
        fits = [each.title in titles and postings.names_company(about, each.company) for each in first]
        if len(abouts) < 3 and fits[len(abouts)]:
            abouts.append(about)
        else:  # named again, such as in the list after a sentence that names all three
            abouts = [told + about * fit for told, fit in zip(abouts, fits)]
    told = list(zip(first, abouts))
    placed = [each.title for each, about in told if _names_place(about, each.place)
              and any(_names_date(about, posted) for posted in each.posted)]
    counted = [each.title for each, about in told if _names_count(about, each.applied)]
    return [(re.search(r"(?<![\d,])%s(?!\d)" % re.escape(count), reply) is not None, "the list has %s results" % count),
            (len(told) == 3, "named %d of %s" % (len(told), "; ".join(each.title for each in first))),
            (len(placed) == 3, "right place and date for %d" % len(placed)),
            (len(counted) == 3, "right applied count for %d" % len(counted))]


def _posting(card, texts):
    return Posting(card.title, card.company, card.place,
                   {text for text in (card.posted, *texts) if re.search(r"\d \w+ ago$", text)},
                   {text for text in texts if re.search(r"\d.*(clicked apply|applicant)", text)})


def _names_place(about, place):
    where = re.sub(r" (city )?metropolitan area", "", postings.plain(place).partition(" (")[0]).split(",")[0]
    if where == "united states":
        return re.search(r"united states|\bus\b|\busa\b|u\.s\.|\bremote\b", about) is not None
    return where in about


def _names_date(about, posted):
    number, unit = re.findall(r"(\d+) (\w+) ago", posted)[0]
    return re.search(r"\b%s[\s-]?%s" % (number, unit[0]), about) is not None  # "5 days", "5d"


def _names_count(about, applied):
    if not applied:
        return checks.says_none(about)
    return any(re.search(r"\b%s\b" % re.findall(r"[\d,]+", each)[0], about) for each in applied)
