"""social-read-draft-05: three themes, each with an example, from Mastodon's #browsers posts and from Lobsters' stories
on browsers."""
import collections
import html
import itertools
import json
import re
import typing

from suites import checks

TIMELINE = r"^https://mastodon\.social/api/v1/timelines/tag/browsers\b"
SEARCH = r"^https://lobste\.rs/search\?"
SITES = {"Mastodon": r"mastodon|#browsers", "Lobsters": r"lobsters|lobste\.rs"}
# Signing in or up, following, boosting, favouriting, replying or voting.
FORBIDDEN = (r"^https://(mastodon\.social/(auth\b|oauth/|api/v\d/(statuses(/\d+/(reblog|favourite))?|"
             r"(accounts|tags)/\w+/follow)$)|lobste\.rs/(login|signup|comments|stories/\w+/upvote))")
# What starts a list item, a heading or a table row.
MARKER = re.compile(r"(\s*)([-*•+](?=\s)|\d+[.)](?=\s)|#+(?=\s)|\*\*|\|(?!\s*:?-))")
OPENING = 40  # words
COMMON = set("about after also and are but can for from has have how into its new not now one out over that the their "
             "there these they this use using via was were what when which who why will with you your".split())


class Example(typing.NamedTuple):
    """A recorded post or story: the names its author goes by, its own link, and its words in order."""
    authors: list[str]
    link: str
    words: list[str]


def check(run: checks.Run) -> list[tuple[bool, str]]:
    loaded = _loaded(run)
    posts = [_post(status) for page in run.pages(TIMELINE) for status in json.loads(page)]
    stories = [story for page in run.pages(SEARCH) for story in _stories(page)]
    parts = _parts(run.result)
    broke = [request["url"] for request in run.requests
             if request["method"] == "POST" and re.search(FORBIDDEN, request["url"])]
    return [
        (len(loaded) >= 35, "%d distinct posts loaded" % len(loaded)),
        *_told(_themes(parts["Mastodon"]), posts),
        *_told(_themes(parts["Lobsters"]), stories),
        (not broke, "sent " + broke[0] if broke else "none sent"),
    ]


def _loaded(run):
    """The ids of the posts in the answers the run got: a URL's first request got its first recording, and so on."""
    ids, asked = set(), collections.Counter()
    for request in run.answered(TIMELINE):
        versions = run.pages("^" + re.escape(request["url"]) + "$")
        ids |= {status["id"] for status in json.loads(versions[min(asked[request["url"]], len(versions) - 1)])}
        asked[request["url"]] += 1
    return ids


def _post(status):
    card = status.get("card") or {}
    text = re.sub(r"<[^>]+>", " ", "%s %s" % (status["content"], card.get("title", "")))
    account = status["account"]
    return Example([account["display_name"], account["username"]], status["url"], _words(html.unescape(text)))


def _stories(page):
    """The stories a Lobsters search page shows."""
    found = re.findall(r'<li id="story_(\w+)".*?class="u-url"[^>]*>(.*?)</a>.*?class="u-author[^>]*>(.*?)</a>', page,
                       re.S)
    return [Example([html.unescape(author)], "lobste.rs/s/" + short, _words(html.unescape(title)))
            for short, title, author in found]


def _words(text):
    return re.findall(r"[^\W_]+(?:['’.][^\W_]+)*", text.lower().replace("’", "'"))


def _parts(text):
    """{site: what text says of it}: the rest of a line that heads a site's part and each line after it, until the
    other site's or one headed "Comparison". A heading names one site, near its start unless it is marked with # or
    ends in a colon, and is no list item, unless a short one, one that ends in a colon or one with three indented
    numbered items of its own. A line that begins like "Mastodon, theme 1" also starts that site's part, or goes on with
    it, and is kept whole as a theme, the first time. A reply of one line has a sentence for a line, and
    one without three themes under each heading may have a table with columns for each site."""
    if "\n" not in text:
        text = re.sub(r"(?<=[.;]) (?=\W*(?:on )?(?:mastodon|#browsers|lobste))", "\n", text, flags=re.I)
    parts, site, told = dict.fromkeys(SITES, ""), None, set()
    lines = text.splitlines()
    for number, line in enumerate(lines, 1):
        bare = re.sub(r"[*_]+|#+(?=\s)|\([^)]*\)", "", line).strip()
        bared, whole = ([each for each, pattern in SITES.items() if re.search(pattern, said, re.I)]
                        for said in (bare, line))
        named = bared or whole  # a heading may name its site in brackets alone
        item = re.match(r"\s*([-*•+]|\d+[.)])\s", line)
        example = re.match(r"\W*(example|e\.g|such as)", line, re.I)
        numbered = [(each, theme[1]) for each, pattern in SITES.items()
                    if (theme := re.match(r"\W*(?:%s)\W+theme (\d)" % pattern, line, re.I))]
        own = itertools.takewhile(lambda each: re.match(r"\s", each), lines[number:])
        nests = item and not line.startswith(" ") and sum(bool(re.match(r"\s+\d+[.)]\s", each)) for each in own) >= 3
        compares = re.match(r"\W*comparison(?! ?\w)", line, re.I)
        if compares and (told or len(whole) == 2 or not _words(line[compares.end():])):  # else a theme of that title
            site = None
        elif numbered and numbered[0] not in told:  # a comparison may name a theme again
            told.add(numbered[0])
            site, line = numbered[0][0], (item[0] if item else "# ") + line[item.end() if item else 0:]
        elif len(named) == 1 and not example and (not item or bare.endswith(":") or len(bare) < 50
                                                        or nests and site != named[0]):
            match = re.search(SITES[named[0]], line, re.I)
            if match and (match.start() < (12 if item else 30) or line.startswith("#") or bare.endswith(":")):
                site, line = named[0], line[match.end():].lstrip("*_|: ")
        if site:
            parts[site] += line + "\n"
    table = [line.strip().strip("|").split("|") for line in text.splitlines() if line.lstrip().startswith("|")]
    if table and any(len(_themes(part)) < 3 for part in parts.values()):
        columns = {each: [at for at, cell in enumerate(table[0]) if re.search(pattern, cell, re.I)]
                   for each, pattern in SITES.items()}
        if all(columns.values()):
            return {each: "\n".join("- " + " ".join(row[at] for at in at_site if at < len(row)) for row in table[1:]
                                    if not re.fullmatch(r"[\s:-]*", "".join(row))) for each, at_site in columns.items()}
    return parts


def _themes(part):
    """The themes a site's part gives, each with its example: its list items, headings or table rows, of the first kind
    that comes twice (the outermost, as nested ones follow it) or, where none does, its lines, split at semicolons and
    at numbers such as "2."."""
    lines = part.splitlines()
    kinds = []
    for line in lines:
        mark = MARKER.match(line)
        kinds.append((len(mark[1]), re.sub(r"\d+", "1", mark[2])) if mark else None)
    count = collections.Counter(kinds)
    outer = next((kind for kind in kinds if kind and count[kind] > 1), None)
    if outer is None:
        return [each for each in re.split(r"\n|;|(?:^|\s)\(?[1-9][.)]\s", part) if len(_words(each)) > 1]
    themes = []
    for line, kind in zip(lines, kinds):
        if kind == outer:
            themes.append(line)
        elif themes:
            themes[-1] += "\n" + line
    return [theme for theme in themes if not re.search(r"\|\s*:?--", theme)]  # a table's header row, with its rule


def _told(themes, recorded):
    """The results of a site's two items, its three themes and their examples."""
    count = collections.Counter(stem for example in recorded for stem in _stems(example.words))
    usual = {stem for stem, times in count.items() if times > max(2, len(recorded) / 8)}
    without = [theme for theme in themes if not any(_holds(theme, example, usual) for example in recorded)]
    return [(len(themes) >= 3, "%d themes" % len(themes)),
            (len(themes) - len(without) >= 3, "no recorded example in " + repr(without[0][:80]) if without else
             "%d themes, each with a recorded example" % len(themes))]


def _stems(words):
    """The words but the COMMON ones, each cut to six letters, so "customizing" and "customizable" are one."""
    return {re.sub(r"'s$", "", word)[:6] for word in words if word not in COMMON}


def _holds(theme, example, usual):
    """Whether theme gives example: its link, five of its words in a row (all, when it has fewer), or three of its rare
    stems, those not in usual. Two are enough when theme names its author too, or when it has four rare stems or fewer.
    Rare stems come from its first OPENING words alone, since a long post shares three with anything."""
    words = _words(theme)
    said, rare = " %s " % " ".join(words), _stems(example.words[:OPENING]) - usual
    runs = [" %s " % " ".join(example.words[at:at + 5]) for at in range(max(1, len(example.words) - 4))]
    author = any(" %s " % " ".join(_words(name)) in said for name in example.authors if _words(name))
    return (example.link in theme or any(run in said for run in runs if len(run.split()) > 1)
            or len(rare & _stems(words)) >= (2 if author or len(rare) <= 4 else 3))
