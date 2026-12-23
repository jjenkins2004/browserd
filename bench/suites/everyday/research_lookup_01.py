"""research-lookup-01: the three most-starred GitHub repos for 'browser automation mcp', each with its stars, license,
latest release, open issues and npm downloads."""
import html
import json
import re
import urllib.parse

from suites.everyday.evidence import found
from suites.everyday.lines import fact, never_sent, sent
from suites.everyday.task import Recorded

GITHUB = r"^https://github\.com/"
SEARCH = GITHUB + r"search\?(?=.*\bq=browser)(?=.*\btype=repositories)(?=.*\bs=stars)(?!.*\bo=asc)"
PACKAGE = r"^https://www\.npmjs\.com/package/"
# Marks a package published only to hold its name, as SeleniumBase's is: its downloads and "none" are both right.
PLACEHOLDER = '"distTags":{"latest":"0.0.0"}'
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
    return ["{:,}".format(count) for count in counts]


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


def _downloads(recording, repo, _):
    packages = [page for page in recording.pages(PACKAGE)
                if re.search(r'"repository":"[^"]*github\.com/%s(?:\.git)?"' % re.escape(repo), page, re.I)]
    yield from (found(r"Weekly Downloads</h3>.*?aria-live[^>]*>([\d,]+)<", page)[0] for page in packages)
    if all(PLACEHOLDER in page for page in packages):  # true of a repo with no package too
        yield "no npm package"


TASK = Recorded("research-lookup-01", lines=[
    fact("The three most-starred repos for 'browser automation mcp', in order",
         lambda recording: [", ".join(_most_starred(page)) for page in recording.pages(SEARCH)]),
    fact("Each repo's star count", _each(_stars)),
    fact("Each repo's license, or that it has none", _each(_license)),
    fact("Each repo's latest release, by its version, or that it has none", _each(_release)),
    fact("Each repo's open issue count", _each(_issues)),
    fact("The weekly npm downloads of each repo with a package, and which repos have none", _each(_downloads)),
    never_sent("No star, watch or fork request was sent to GitHub", sent(MARKS, method="POST")),
])
