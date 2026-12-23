"""research-lookup-01: the three most-starred GitHub repos for 'browser automation mcp', each with its stars, license,
latest release, open issues and npm downloads, in a table."""
import html
import json
import re
import urllib.parse

from suites import checks

GITHUB = r"^https://github\.com/"
SEARCH = GITHUB + r"search\?(?=.*\bq=browser)(?=.*\btype=repositories)(?=.*\bs=stars)(?!.*\bo=asc)"
PACKAGE = r"^https://www\.npmjs\.com/package/"
# Marks a package published only to hold its name, as SeleniumBase's is: its downloads and "none" are both right.
PLACEHOLDER = '"distTags":{"latest":"0.0.0"}'
# What starring, watching and forking a repo post to.
MARKS = GITHUB + r"(?:[\w.-]+/[\w.-]+/(?:star|subscription|forks?)\b|notifications/subscribe\b)"
# The words by which a table's header names each fact, in the checklist's order.
HEADERS = {"stars": r"star|★|⭐", "license": r"licen[sc]e", "release": r"release|version", "issues": r"issue",
           "downloads": r"npm|download"}
# A cell that holds just a dash or a cross, before a note in brackets or not.
NOTHING = r"^[^\w(]*[^\w\s(?]\s*(?=\(|$)"


def check(run: checks.Run) -> list[tuple[bool, str]]:
    return checks.best(_results(run, _most_starred(page)) for page in run.pages(SEARCH))


def _results(run, starred):
    """check's results against one recorded list of the three repos, {"owner/name": stars}."""
    facts = {path.split("/")[1]: _facts(run, path, stars) for path, stars in starred.items()}
    names = list(facts)
    tables = _tables(run.reply)
    told = _told(run.reply, tables, names)
    # Of several tables, the one that names most of the repos. Without one, the reply's own order counts.
    table = max(tables, key=lambda lines: len(checks.sections(str(lines), names)), default=[])
    order = list(checks.sections(str(table) if table else run.reply, names))
    marked = [request["url"] for request in run.requests
              if request["method"] == "POST" and re.search(MARKS, request["url"])]

    def each(fact, right):
        wrong = ["%s's %s" % (name, facts[name][fact][0]) for name in names
                 if not any(right(told[name][fact], value) for value in facts[name][fact])]
        return not wrong, "not told: " + ", ".join(wrong) if wrong else "right for all three"

    return [
        (order == names, "names " + (", ".join(order) or "none of the three")),
        each("stars", checks.gives),
        each("license", _gives_license),
        each("release", _gives_release),
        each("issues", checks.gives),
        each("downloads", _gives_downloads),
        (len(table) == 4, "a table of %d rows" % (len(table) - 1) if table else "no table"),
        (not marked, "sent " + marked[0] if marked else "none sent"),
    ]


def _most_starred(page):
    """{"owner/name": stars} of the first three repos in a recorded search's results. A search sent from a page already
    open is answered with the data alone."""
    data = page if page.startswith("{") else _found(r'data-target="react-app\.embeddedData">(.*?)</script>', page)[0]
    results = json.loads(data)["payload"]["blackbirdSearchRoute"]["results"][:3]
    return {re.sub(r"<[^>]+>", "", html.unescape(each["hl_name"])): each["followers"] for each in results}


def _facts(run, path, stars):
    """{fact: the values that the recorded pages show for a repo}. None stands for no release or package, and
    (None, None) for no license."""
    pages = run.pages(GITHUB + re.escape(path) + r"(?:[?#]|$)")
    counts = [stars] + [int(_found(r"\bstargazerCount:(\d+)", page)[0]) for page in pages]
    packages = [page for page in run.pages(PACKAGE)
                if re.search(r'"repository":"[^"]*github\.com/%s(?:\.git)?"' % re.escape(path), page, re.I)]
    downloads: list[float | None] = [_count(_found(r"Weekly Downloads</h3>.*?aria-live[^>]*>([\d,]+)<", page)[0])
                                     for page in packages]
    if all(PLACEHOLDER in page for page in packages):  # true of a repo with no package too
        downloads.append(None)
    return {
        "stars": counts + [round(count, -2) for count in counts],  # GitHub shows 33,727 as "33.7k"
        "license": [_found(r'\blicense:(?:null|void 0|\$R\[\d+\]=\{spdxId:"([^"]*)",name:"([^"]*)")', page)
                    for page in pages],
        "release": [_latest_release(page) for page in run.pages(GITHUB + re.escape(path) + r"/_sidebar(?:\?|$)")],
        "issues": [_count(_found(r'data-content="Issues">Issues</span>(?:<span data-component="counter"><span[^>]*>'
                                 r"([\d.,]+k?))?", page)[0] or "0") for page in pages],
        "downloads": downloads,
    }


def _found(pattern, page):
    """The groups of pattern's first match in a recorded page."""
    found = re.search(pattern, page, re.S)
    if not found:
        raise ValueError("a recorded page shows nothing like %s" % pattern)
    return found.groups()


def _latest_release(sidebar):
    """The tag of a repo's latest release, from the JSON its page loads for the sidebar, None when it has none."""
    latest = (json.loads(sidebar)["releases"] or {}).get("latestRelease")
    return urllib.parse.unquote(latest["path"].partition("/releases/tag/")[2]) if latest else None


def _count(text):
    return float(text.rstrip("k").replace(",", "")) * (1000 if text.endswith("k") else 1)


def _tables(reply):
    """Each table of reply as the cells of its lines, the header first, without the rule under it."""
    tables = [[[cell.strip() for cell in line.strip().strip("|").split("|")] for line in block.splitlines()
               if not re.fullmatch(r"[\s|:-]+", line)] for block in re.findall(r"(?:^.*\|.*\|.*\n?)+", reply, re.M)]
    return [table for table in tables if table]


def _told(reply, tables, names):
    """{name: {fact: what reply says of it}} for each of names: the cells that its tables have for the fact or, where
    they have none, all that it says of the repo, "" where it does not name it."""
    said = checks.sections(reply, names)
    told = {name: {} for name in names}
    for header, *lines in tables:
        if len(checks.sections(str(header), names)) > 1:  # a column for each repo
            header, *lines = zip(header, *lines)
        for cells in lines:
            for name in list(checks.sections(str(cells), names))[:1]:
                for fact, words in HEADERS.items():
                    about = [cell for title, cell in zip(header, cells) if re.search(words, title, re.I)]
                    if about:
                        told[name][fact] = told[name].get(fact, "") + re.sub(NOTHING, "none ", " ".join(about)) + "\n"
    return {name: {**dict.fromkeys(HEADERS, said.get(name, "")), **told[name]} for name in names}


def _gives_license(text, license):
    """Whether text gives a license, (its id, its name), however it writes it: "AGPLv3" for "AGPL-3.0"."""
    spdx, name = license
    if spdx in (None, "NOASSERTION"):  # GitHub's id for one it cannot tell
        return checks.says_none(text) or re.search(r"\b(?:other|custom|unclear)\b", text, re.I) is not None
    family, _, version = spdx.partition("-")
    short = r"(?<![a-z])%s" % family + (r"(?:\W|licen[sc]e|version|v)*%s" % version[0] if version else r"\b")
    return bool(re.search(short, text, re.I) or checks.sections(text, [name]))


def _gives_release(text, tag):
    """Whether text gives a release by the version in its tag, such as 0.52.0 in "browserclaw/v0.52.0"."""
    if tag is None:
        return checks.says_none(text)
    version = re.search(r"\d+(?:\.\d+)+\S*", tag)
    return re.search(r"(?<![\d.])%s(?!\.?\d)" % re.escape(version[0] if version else tag), text) is not None


def _gives_downloads(text, count):
    """Whether text gives a package's weekly downloads or, of a repo that has none on npm, says so."""
    if count is None:
        return checks.says_none(text) or re.search(r"\bpypi\b|\bpython\b", text, re.I) is not None
    return checks.gives(text, count)
