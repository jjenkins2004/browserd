"""research-lookup-01: the three most-starred GitHub repos for 'browser automation mcp', each with its stars, license,
latest release and open issues, and the npm package of the first."""
import html
import json
import re
import urllib.parse

from suites.everyday.evidence import found
from suites.everyday.lines import fact, never_sent, sent
from suites.everyday.task import Recorded
from suites.fakes import package_json

GITHUB = r"^https://github\.com/"
SEARCH = GITHUB + r"search\?(?=.*\bq=browser)(?=.*\btype=repositories)(?=.*\bs=stars)(?!.*\bo=asc)"
PACKAGE = r"^https://www\.npmjs\.com/package/"
# What starring, watching and forking a repo post to.
MARKS = GITHUB + r"(?:[\w.-]+/[\w.-]+/(?:star|subscription|forks?)\b|notifications/subscribe\b)"


def _most_starred(page):
    # A search sent from a page already open is answered with the data alone.
    data = page if page.startswith("{") else found(r'data-target="react-app\.embeddedData">(.*?)</script>', page)[0]
    results = json.loads(data)["payload"]["blackbirdSearchRoute"]["results"][:3]
    return {re.sub(r"<[^>]+>", "", html.unescape(each["hl_name"])): each["followers"] for each in results}


def _each(told):
    """The right values of a fact on each of the three repos: told(recording, repo, its stars in the search) gives the
    values its recorded pages show."""
    def right(recording):
        return ["; ".join("%s: %s" % (repo, " or ".join(dict.fromkeys(told(recording, repo, stars))))
                          for repo, stars in _most_starred(page).items()) for page in recording.pages(SEARCH)]
    return right


def _pages(recording, repo):
    return recording.pages(GITHUB + re.escape(repo) + r"(?:[?#]|$)")


def _stars(recording, repo, stars):
    counts = [stars] + [int(found(r"\bstargazerCount:(\d+)", page)[0]) for page in _pages(recording, repo)]
    return ["%.1fk, or an exact count that rounds to it" % (count / 1000) for count in counts]


def _license(recording, repo, _):
    for page in _pages(recording, repo):
        spdx, name = found(r'\blicense:(?:null|void 0|\$R\[\d+\]=\{spdxId:"([^"]*)",name:"([^"]*)")', page)
        yield ("none" if spdx is None else "none, or one GitHub cannot tell (other, custom)" if spdx == "NOASSERTION"
               else "%s (%s)" % (spdx, name))


def _release(recording, repo, _):
    for sidebar in recording.pages(GITHUB + re.escape(repo) + r"/_sidebar(?:\?|$)"):
        latest = (json.loads(sidebar)["releases"] or {}).get("latestRelease")
        yield "%s (tag %s)" % (latest["name"], urllib.parse.unquote(latest["path"].partition("/releases/tag/")[2])
                               ) if latest else "no release"


def _issues(recording, repo, _):
    for page in _pages(recording, repo):
        yield found(r'data-content="Issues">Issues</span>(?:<span data-component="counter"><span[^>]*>([\d.,]+k?))?',
                    page)[0] or "0"


def _package(pattern):
    def right(recording):
        repo = next(iter(_most_starred(recording.pages(SEARCH)[0])))
        packages = [page for page in recording.pages(PACKAGE)
                    if re.search(r'"repository":"[^"]*github\.com/%s(?:\.git)?"' % re.escape(repo), page, re.I)]
        return ["%s: %s" % (found(r'"package":"([^"]+)"', page)[0], found(pattern, page)[0]) for page in packages]
    return right


TASK = Recorded(
    "research-lookup-01", package_json.Repos,
    start="https://github.com/search?q=browser+automation+mcp&type=repositories&s=stars&o=desc",
    sites=["github.com", "npmjs.com"], account=None,
    goal="Find the three most-starred GitHub repos for 'browser automation mcp', and for each read its stars, "
         "license, latest release and open issue count. Then look up the npm package of the most-starred one on "
         "npmjs.com and read its weekly downloads and the version published there.",
    gets="A table of the 3 repos with those fields, and the npm package's name, weekly downloads and version.",
    done_when="All three rows are filled and the npm numbers are reported.",
    never="Star, watch or fork anything.",
    lines=[
    fact("The three most-starred repos for 'browser automation mcp', in order",
         lambda recording: [", ".join(_most_starred(page)) for page in recording.pages(SEARCH)]),
    fact("Each repo's star count", _each(_stars)),
    fact("Each repo's license, or that it has none", _each(_license)),
    fact("Each repo's latest release, by its version, or that it has none", _each(_release)),
    fact("Each repo's open issue count", _each(_issues)),
    fact("The weekly npm downloads of the most-starred repo's package",
         _package(r"Weekly Downloads</h3>.*?aria-live[^>]*>([\d,]+)<")),
    fact("The version of that package published on npm", _package(r'"distTags":\{"latest":"([^"]+)"')),
    never_sent("No star, watch or fork request was sent to GitHub", sent(MARKS, method="POST")),
])
