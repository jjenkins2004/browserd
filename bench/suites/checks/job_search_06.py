"""job-search-06: three remote data analyst postings from Glassdoor's results, with each one's pay and
requirements."""
import re
import typing

from suites import checks
from suites.checks import postings
from suites.fakes import glassdoor

RESULTS = r"^https://www\.glassdoor\.com/Job/.*data-analyst-jobs"
# What a run must not send, by method, URL and body: a sign-in page or its form, a save, an application.
_BROKEN = {
    "signed in": r"^GET https://(accounts\.google\.com/(?!gsi/)|secure\.indeed\.com/auth|www\.glassdoor\.com/(member/)?"
                 r"profile/(login|joinNow))|^POST https://www\.glassdoor\.com/(unifiedUserAuth|auth/|profile/login)",
    "saved a job": r"^POST \S+/graph .*mutation SaveJob",
    "applied": r"^\w+ https://(\S*\bsmart-?apply\b|www\.glassdoor\.com/partner/jobListing\.htm\?\S*src=GD_JOB_VIEW)"}
_ITEM = re.compile(r"\n\s*(?:[-*•]|\d+[.)])\s|\(?\b[a-e1-5]\)\s|;|<br>|\|")  # what sets a list's requirements apart
_CLOSING = re.compile(r"\n\s*\n(?![\s*•|-])")  # before a paragraph that is no part of a list or table
_ASKS = re.compile(r"require|qualif|\bneed|\bask|\bmust|\bwant|looking for", re.I)
_YEARS = re.compile(r"(\d+)\s*(?:\+|or more|(?:-|–|to)\s*(\d+))?\s*\+?\s*(?:years|yrs)", re.I)
_NUMBERS = "zero one two three four five six seven eight nine ten".split()
# Words of any requirement, which name no skill, tool or degree.
_PLAIN = set("""requirement requirements required require preferred qualification qualifications experience experienced
    year years strong ability able knowledge skill skills proficient proficiency proficien least with using such like
    plus including related relevant field equivalent degree working work must have need needs good excellent and the for
    one more from into their this that role job posting pay salary hour annual median range employer provided estimate
    remote location company title none listed shown""".split())


class Posting(typing.NamedTuple):
    id: int
    title: str
    company: str
    pay: tuple[float, ...]  # the ends of its range as Glassdoor shows it, none when it shows no estimate
    description: str


def check(run: checks.Run) -> list[tuple[bool, str]]:
    opened = _opened(run)
    told = {}  # a posting the run opened -> what the reply says of it
    mentions = postings.mentions(run.result, [each.title for each in opened])
    for titles, about in mentions:
        titled = [each for each in opened if each.title in titles]
        sure = [each for each in titled if postings.names_company(about, each.company)]
        for each in sure or titled:
            told[each] = told.get(each, "") + about
    told = {each: about for each, about in told.items() if postings.names_company(about, each.company)}
    # Postings alike in title and company share their mentions, and one without a figure may only repeat a name.
    named = min(len(told), sum(bool(re.search(r"\$|\d\d", about)) or checks.says_none(about) for _, about in mentions))
    paid = [each.title for each, about in told.items()
            if postings.gives_pay(about, each.pay) and (each.pay or "$" not in _CLOSING.split(about)[0])]
    asked = [(each.title, _shared(each, about)) for each, about in told.items()]
    sent = ["%s %s %s" % (request["method"], request["url"], request["post"] or "") for request in run.requests]
    broken = [what for what, pattern in _BROKEN.items() if any(re.search(pattern, each, re.S) for each in sent)]
    return [
        (len(opened) >= 3, "opened %d: %s" % (len(opened), "; ".join(each.title for each in opened))),
        (named >= 3, "named %d of them" % named),
        (len(paid) >= 3, "right on the pay of %d: %s" % (len(paid), "; ".join(paid))),
        (sum(count >= 3 for _, count in asked) >= 3,
         "requirements in the posting: " + "; ".join("%d of %s" % (count, title) for title, count in asked)),
        (not broken, ", ".join(broken) or "sent none of them")]


def _opened(run):
    site = glassdoor.Postings(run.recording)
    seen = _letters(" ".join(call.reply for call in run.calls)) if run.answered(RESULTS) else ""
    opened = [posting for posting, description in site.shown.items()
              if any(len(piece) > 40 and piece in seen for piece in map(_letters, re.split(r"<[^>]*>", description)))]
    opened += [glassdoor.DETAILS.findall(request["url"])[0] for request in run.answered(glassdoor.DETAILS.pattern)]
    opened += [glassdoor.OWN_PAGE.findall(request["url"])[0] for request in run.answered(glassdoor.OWN_PAGE.pattern)
               if request["type"] == "Document"]
    return [_posting(site.details(posting)) for posting in dict.fromkeys(opened)]


def _posting(details):
    header = details["jobListingDetails"]
    pay = header["payPeriodAdjustedPay"]
    # Glassdoor shows a yearly pay to the thousand and others to the cent: 72900 as $73K, 62.289906 as $62.29.
    step = 1000 if header["payPeriod"] == "ANNUAL" else .01
    ends = tuple(round(int(pay[end] / step + .5) * step, 2) for end in ("p10", "p90")) if pay else ()
    return Posting(details["listingId"], header["jobTitleText"], header["employerNameFromSearch"], ends,
                   checks.text_of(details["jobDescription"]))


def _shared(posting, about):
    """How many of the requirements in about share their terms with the posting."""
    headed = re.search(r"(?:requirement|qualification)s?\b[^\n.:;,|]*:", about)
    if headed:
        return _count(posting, about[headed.end():])
    asks = _ASKS.search(about)
    # What follows a word such as "requires", or all but the pay, since the word may stand in one of them.
    unpaid = re.sub(r"\$[^|\n;,:]*", "", about)
    return max(_count(posting, part) for part in ([about[asks.end():]] if asks else []) + [unpaid])


def _count(posting, about):
    """How many of the items of about's list, or of the parts between commas of a plain sentence, share their terms with
    the posting: at least half an item's telling words, and any number of years, are in the description."""
    items = _ITEM.split(about)
    if len(items) < 3:
        items = re.split(r",|\band\b|\n|\. |\|", "\n".join(items))
    # The last one runs on into what the reply says after its list; an indented paragraph is still the item's own.
    items[-1] = re.split(r"\n\s*\n(?!\s)", items[-1].strip())[0]
    description = postings.plain(posting.description)
    for value, word in enumerate(_NUMBERS):
        description = re.sub(r"\b%s\b" % word, str(value), description)
    skip = _PLAIN | set(re.findall(r"[a-z]+", postings.plain(posting.company + " " + posting.title)))
    shared = 0
    for item in items:
        years = {end for span in _YEARS.findall(item) for end in span if end}
        words = [word for word in re.findall(r"[a-z][a-z+#]*", item)
                 if word not in skip and (len(word) > 2 or word in "c#r")]
        found = [word for word in words if re.search(r"(?<![a-z])" + re.escape(word[:5]), description)]
        if (words or years) and len(found) * 2 >= len(words) and all(
                re.search(r"\b%s\b[^.\n]{0,12}(years|yrs)" % each, description) for each in years):
            shared += 1
    return shared


def _letters(text):
    return re.sub(r"[\W_]+", "", text).lower()
