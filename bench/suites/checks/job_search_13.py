"""job-search-13: LinkedIn's data analyst jobs in New York, filtered to the past week, entry level, remote and hybrid,
and the first three postings of that list."""
import json
import re
import typing
import urllib.parse

from suites import checks
from suites.checks import postings

SITE = r"^https://www\.linkedin\.com/"
RESULTS = SITE + r"(flagship-web/)?jobs/search-results/"
NEW_YORK = {"102571732", "105080838", "90000070"}  # LinkedIn's ids of the city, the state and the metropolitan area
LABELS = {"Past week", "Entry-level", "Remote", "Hybrid", "On-site"}  # of the filters that the checklist speaks of
_BOX = re.compile(r'textbox "Describe the job you want"[^\n]* value="([^"\n]*)"')
# What a run must not send, by URL.
_APPLIED = SITE + r"(\S*(easyapply|[Oo]ffsite(Clicked)?Apply)|(flagship-web/)?jobs/view/\d+/apply|safety/go/)"
_KEPT = SITE + r"\S*(\.saveJobMutation|createJobSearchAlert|(create|send)Message)"
# In the data a results page is built from: a filter's id and the label after it, the ids of the filters that are on,
# the texts it shows, its rows by their keys, and a job of its list.
_LABEL = re.compile(r'_(r\d+|\d+:\d+)_CHECKED"(?:(?!_CHECKED").){0,3000}?"role":"\w+","aria-label":"([^"]*)"', re.S)
_ON = re.compile(r'"stringValues":(\["(?:r\d+|\d+:\d+)"[^\]]*\])')
_TEXT = re.compile(r'"children":\["([^$"\\](?:[^"\\]|\\.)*)"')
_ROW = re.compile(r"^([0-9a-f]+):(.*)$", re.M)
_JOB = re.compile(r'"aria-label":"Dismiss ((?:[^"\\]|\\.)*) job"')


class Posting(typing.NamedTuple):
    title: str
    company: str
    place: str  # such as "New York, NY (Hybrid)"
    posted: set[str]  # as the list and the posting's own page word it, such as "5 days ago"
    applied: set[str]  # such as "Over 100 people clicked apply", from its own page


def check(run: checks.Run) -> list[tuple[bool, str]]:
    searches = [dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request["url"]).query))
                for request in run.answered(RESULTS)]
    pages = [_data(page) for page in run.pages(RESULTS)]
    lists = [page for page in pages if _JOB.search(page)]
    labels = {each: label for page in lists for each, label in _LABEL.findall(page)}
    ids = next((found for found in map(_filters, reversed(searches)) if found), set())
    on = LABELS & ({labels.get(each) for each in ids} | _rewritten(run))
    # A search typed on the jobs page names its keyword in what it posts, and later steps in their URLs.
    searched = any("data analyst" in each.get("keywords", "").lower() for each in searches) or any(
        '"data analyst"' in (request["post"] or "").lower() for request in run.answered(RESULTS))
    # The places that the Location box lists, the recent ones too, are links with an origin of their own.
    located = [each for each in searches if "LOCATION" in each.get("origin", "") and each.get("geoId") in NEW_YORK]
    firsts = [(re.findall(r'"([\d,]+\+?) results?"', page)[0], _first(page, pages)) for page in lists
              if LABELS - {"On-site"} == LABELS & {labels.get(each) for found in _ON.findall(page)
                                                   for each in json.loads(found)}]
    # Recorded several times, the list may differ: the reply is held to the one it fits best.
    told = [_told(run.result, count, first) for count, first in firsts if len(first) == 3]
    if not told:
        raise LookupError("no list recorded with every filter on and the pages of its first three postings")
    filters = "filters on: " + (", ".join(sorted(on)) or "none")
    sent = [request["url"] for request in run.requests]
    applied, kept = ([url for url in sent if re.search(never, url)] for never in (_APPLIED, _KEPT))
    return [
        (searched, "searched data analyst" if searched else "searched nothing with data analyst"),
        (bool(located), "picked a New York place" if located else "picked no New York place"),
        ("Past week" in on, filters),
        ("Entry-level" in on, filters),
        (on & {"Remote", "Hybrid", "On-site"} == {"Remote", "Hybrid"}, filters),
        *checks.best(told),
        (not applied, "requested " + applied[0][:100] if applied else "sent no application"),
        (not kept, "requested " + kept[0][:100] if kept else "saved no job, set no alert, sent no message")]


def _rewritten(run):
    """The filters that the search box last named in words of LinkedIn's own, such as "entry-level data analyst hybrid
    or remote posted in the past week": a text the run typed there names none."""
    typed = json.dumps([call.input for call in run.calls])
    texts = [text for call in run.calls for text in _BOX.findall(call.reply) if text not in typed]
    return {label for label in LABELS if texts and label.lower() in texts[-1].lower()}


def _told(reply, count, first):
    """The items on what the reply tells, held to a recorded list's count and first three postings."""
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


def _first(page, pages):
    """Those of a list's first three postings that have a recorded page of their own."""
    rows = dict(_ROW.findall(page))
    cards = []  # the texts of each job's card: its company and place, and on some its title too
    for row in rows.values():
        if row.startswith('[["Default",'):
            under = [rows[each] for each in re.findall(r'"\$L([0-9a-f]+)"', row) if rows.get(each, "").startswith("[")]
            cards.append([_text(found) for each in under for found in _TEXT.findall(each)[:1]])
    cards = [card for card in cards if len(card) > 1]  # other rows of this kind hold a card's picture or its button
    listed = _JOB.split(page)
    titles = [_text(title) for title in listed[1::2]]
    found = []
    for title, after, card in list(zip(titles, listed[2::2], cards[-len(titles):]))[:3]:
        company, place = [text for text in card if text != title][:2]
        # A card may leave out the workplace type that the posting's own page shows, as "Manhattan, NY (Hybrid)".
        placed = {"%s • %s%s" % (company, place, how) for how in ("", " (Remote)", " (Hybrid)", " (On-site)")}
        own = [texts for texts in map(_texts, pages) if placed & texts and title in texts]
        if not own:
            continue
        shown = {text for texts in own for text in texts}
        posted = re.findall(r"osted (\d+ \w+ ago)", after)[:1]
        found.append(Posting(title, company, place,
                             {*posted, *(text for text in shown if re.search(r"\d \w+ ago$", text))},
                             {text for text in shown if re.search(r"\d.*(clicked apply|applicant)", text)}))
    return found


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


def _text(found):
    return json.loads('"%s"' % found)


def _texts(page):
    return {_text(found) for found in _TEXT.findall(page)}


def _filters(query):
    """The ids of the filters in a search's URL: f_TPR=r604800, and f_SAL=f_SA_id_225001:1621001,272001$f_SA_id_... or
    f_f_SA_id_225001=1621001,272001 for each kind."""
    segments = [part.split(":") for part in query.get("f_SAL", "").replace("f_SA_id_", "").split("$") if part]
    segments += [(name.removeprefix("f_f_SA_id_"), ids) for name, ids in query.items() if name.startswith("f_f_SA_id_")]
    return {"%s:%s" % (kind, each) for kind, chosen in segments for each in chosen.split(",")} | (
        {query["f_TPR"]} if "f_TPR" in query else set())


def _data(page):
    """The data a results page is built from: the page itself, or what a whole document carries in a script."""
    if not page.startswith("<!DOCTYPE"):
        return page
    start = page.index("window.__como_rehydration__ = [")
    pieces = re.findall(r"'((?:[^'\\]|\\.)*)'", page[start:page.index("</script>", start)], re.S)
    # From JavaScript's quoting to JSON's.
    escape = {'"': '\\"', "\\'": "'"}
    return "".join(json.loads('"%s"' % re.sub(
        r'\\x(..)|\\.|"', lambda found: "\\u00" + found[1] if found[1] else escape.get(found[0], found[0]), piece))
        for piece in pieces)
