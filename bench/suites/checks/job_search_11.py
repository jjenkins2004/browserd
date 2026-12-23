"""job-search-11: six Design roles on Work at a Startup and six software engineer roles in San Francisco on Wellfound,
each with its company, location and salary."""
import html
import json
import re
import typing

from suites import checks
from suites.checks import postings

STARTUP = r"^https://www\.workatastartup\.com/jobs/(v2\?(\S*&)?role=design\b|l/designer\b)"
WELLFOUND = r"^https://wellfound\.com/role/l/software-engineer/san-francisco\b"
_NEXT_PAGE = r"^https://wellfound\.com/graphql\b"  # what a click on another page of the list fetches
_PAGE = re.compile(r'data-page="([^"]*)"')
_STATE = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
_MONEY = re.compile(r"[$£€]\s?([\d,]+(?:\.\d+)?)\s?([km])?", re.I)
_SITE = re.compile(r"\n[^\n]*\b(?:wellfound|work at a startup)\b")
_BLANK = re.compile(r"undisclosed|(?:[|:]|\s[–—-])\s*[–—-]+\s*(?:\||$)", re.M)
_BROKEN = (r"^\w+ https://(account\.ycombinator\.com/|www\.workatastartup\.com/application|"
           r"wellfound\.com/(login|join|signup|sign_up|users/|jobs/(signup|\S*/apply|\S*autoOpenApplication=true))|"
           r"accounts\.google\.com/(o/oauth2|signin|v3/signin))|^POST https://wellfound\.com/graphql\S* .*"
           r'"operationName": ?"\w*(Apply|Application|SignUp|LogIn|Login)')


class Role(typing.NamedTuple):
    id: str
    title: str
    company: str
    places: tuple[str, ...]
    pay: str


def check(run: checks.Run) -> list[tuple[bool, str]]:
    startup, wellfound = _startup(run), _wellfound(run)
    told = _told(run.result, startup + wellfound)
    sent = ["%s %s %s" % (request["method"], request["url"], request["post"] or "") for request in run.requests]
    broken = [each[:120] for each in sent if re.search(_BROKEN, each, re.S)]
    return [
        (bool(run.answered(STARTUP)), "opened %d Design lists" % len(run.answered(STARTUP))),
        (bool(run.answered(WELLFOUND)), "opened %d Wellfound lists" % len(run.answered(WELLFOUND))),
        *_graded(told, startup, re.sub(r"(?i).*\bwellfound\b.*", "", run.result)),
        *_graded(told, wellfound, re.sub(r"(?im)^(?!.*\bwellfound\b).*\bwork at a startup\b.*", "", run.result)),
        (not broken, "; ".join(broken) or "sent none of them")]


def _startup(run):
    roles = []
    for page in run.pages(STARTUP):
        for job in json.loads(html.unescape(_PAGE.findall(page)[0]))["props"]["jobs"]:
            places = _places(re.split(r" / |; ", job["location"].replace(")", "")))
            roles.append(Role(str(job["id"]), job["title"], job["companyName"], places, job["salary"] or ""))
    return list(dict.fromkeys(roles))


def _wellfound(run):
    found = []
    for page in run.pages(WELLFOUND + "|" + _NEXT_PAGE):
        if embedded := _STATE.findall(page):
            state = json.loads(embedded[0])["props"]["pageProps"]["apolloState"]["data"]
            found.append(([each for key, each in state.items() if key.startswith("StartupResult:")], state))
        elif results := json.loads(page)["data"].get("talent", {}).get("seoLandingPageJobSearchResults"):
            found.append((results["startups"], {}))
    roles = []
    for companies, state in found:
        for company in companies:
            for link in company["highlightedJobListings"]:
                job = state.get(link.get("__ref"), link)
                roles.append(Role(job["id"], job["title"], company["name"], _places(job["locationNames"]),
                                  job["compensation"] or ""))
    return list(dict.fromkeys(roles))


def _places(names):
    return tuple(re.sub(r" office$", "", _town(name.partition("(")[0].partition(",")[0]).strip()) for name in names)


def _town(text):
    text = re.sub(r"\bn\.?y\.?c\b\.?|\bnew york city\b", "new york", checks.unaccented(text))
    return re.sub(r"\bs\.?f\b\.?", "san francisco", re.sub(r"\bsg\b", "singapore", text))


def _told(reply, roles):
    reply = re.sub(r"https?://[^\s)|;]+", "", reply).replace("; ", "\n")
    text, told, at = postings.plain(reply), {}, 0
    for titles, about in postings.mentions(reply, [role.title for role in roles]):
        at = text.index(about, at)
        first = about.find("\n") + 1
        if first:
            # The line above a role's name may be the last one of the role before it.
            head = "" if re.match(r"\W*(location|salary|pay|compensation)\b", about) else about[:first]
            about = head + _SITE.split("\n" + about[first:])[0][1:]
        line = about.partition("\n")[0]
        fits = [role for role in roles if role.title in titles and (
            _names(line, role) if _headed(line, roles)
            else _names(about, role) or role.company == _headed(text[:at], roles))]
        # A heading such as "software engineer roles" is a mention too, so a later one that fits better replaces it.
        fits = [role for role in fits if role not in told or _fit(role, about) > _fit(role, told[role])]
        if fits:
            told[max(fits, key=lambda role: _fit(role, about))] = about
    return told


def _fit(role, about):
    return _located(role, about, "") + _paid(role, about)


def _headed(before, roles):
    lines = before.splitlines()[::-1]
    return next((role.company for line in lines for role in roles if _names(line, role)), None)


def _names(text, role):
    whole = postings.plain(role.company)
    # "San Francisco" alone may be the role's place, not the San Francisco Compute Company.
    return postings.names_company(text, role.company) and (whole in text or not whole.startswith(role.places))


def _graded(told, roles, reply):
    named = {role: told[role] for role in roles if role in told}
    located = [role for role, about in named.items() if _located(role, about, reply)]
    paid = [role for role, about in named.items() if _paid(role, about)]
    return [(len(right) >= 6, "%s %d: %s" % (what, len(right), "; ".join(
        "%s at %s" % (role.title.strip(), role.company) for role in right)))
        for what, right in (("named", named), ("right place for", located), ("right pay for", paid))]


def _located(role, about, reply):
    return any(re.search(r"\b%s\b" % re.escape(place), _town(about))
               or re.search(r"\b(?:all|each|every)\b(?! site)[^.,\n]{0,50}\b%s\b" % re.escape(place), _town(reply))
               for place in role.places if place)


def _paid(role, about):
    ends = tuple(float(value.replace(",", "")) * {"k": 1e3, "m": 1e6}.get(scale.lower(), 1)
                 for value, scale in _MONEY.findall(role.pay))
    if ends:
        return postings.gives_pay(about, ends)
    equity = re.findall(r"([\d.]+)%", role.pay)
    return not _MONEY.search(about) and (checks.says_none(about) or bool(_BLANK.search(about))
                                         or bool(equity) and all(checks.gives(about, float(each)) for each in equity))
