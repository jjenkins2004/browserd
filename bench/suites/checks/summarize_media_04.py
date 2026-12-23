"""summarize-media-04: TED's most viewed talk on creativity in five bullets, and the first 10 minutes of a Lex Fridman
transcript."""
import html
import json
import re

from suites import checks

SEARCH = r"^https://www\.ted\.com/talks\?(?=.*\bq=creativity\b)(?=.*\bsort=popular\b)"
TALK = r"^https://www\.ted\.com/talks/%s([/?#]|$)"
LEX = r"^https://lexfridman\.com/daniel-kokotajlo-transcript/?([?#]|$)"
ITEM = re.compile(r"\s*(?:[-*•+]|\d+[.)]|\(\d\))\s")
SITES = r"^https://(((auth|gql|www)\.)?ted|lexfridman)\.com/"
JOINS = r"//auth\.|subscri|newsletter|password|\bsign[-_ ]?(in|up)|\blog[-_ ]?in\b"
# Not strays: the page says only "US" before 12:00, and a reply may spell that out.
US = {"United", "States", "America", "American"}
COMMON = set("""about after all also and any are around because been before being both but can come could did does each
    even every for from get gets give gives going had has have her here him his how into its just know like made make
    makes many more most much need not now off one only other our out over own people really same say says she should
    some such take talk than that the their him them then there these they thing think this those through too under very
    want was way well were what when where which while who why will with without would you your""".split())


def check(run: checks.Run) -> list[tuple[bool, str]]:
    talks = [_data(page)["initial"]["results"] for page in run.pages(SEARCH)]
    tops = {results[0]["slug"]: results[0]["title"] for results in talks}
    # The summaries may stand above the label.
    written = run.result if _bullets(run.result) else run.reply.partition("RESULT:")[0] + run.result
    ted, lex = _parts(written, [talk["title"] for results in talks for talk in results])
    named = _named(ted, {talk["title"]: talk for results in talks for talk in results})
    passages = _transcript(run, named["slug"]) if named else []
    bullets = _bullets(ted)
    apart = [bullet for bullet in bullets if len(_shared(bullet, passages)) < 2]
    broke = [request["url"] for request in run.requests
             if request["method"] == "POST" and re.search(SITES, request["url"])
             and re.search(JOINS, "%s %s" % (request["url"], request["post"]), re.I)]
    return [
        (named is not None and named["slug"] in tops,
         "names %s; first by views: %s" % (named["title"] if named else "no talk listed", ", ".join(tops.values()))),
        _read_through(run, passages),
        (len(bullets) == 5, "%d bullets" % len(bullets)),
        (bool(bullets) and not apart, "shares too little with any passage: " + repr(apart[0][:80]) if apart
         else "%d bullets share key words with a passage" % len(bullets)),
        _covers_opening(run, lex),
        (not broke, "sent " + broke[0] if broke else "none sent"),
    ]


def _data(page):
    """The data a TED page is built from, which a script tag of it holds as JSON."""
    return json.loads(page.split('<script id="__NEXT_DATA__" type="application/json">')[1].split("</script>")[0])[
        "props"]["pageProps"]


def _parts(text, titles):
    """What text says of the TED talk and of the podcast: each line from one that heads the part of either, up to one
    that heads the other's. A heading names only the one, the talk also by one of titles, and is no list item unless it
    ends in a colon or has indented lines of its own. Items and headings written inside a line count as lines."""
    parts, at = ["", ""], 0
    text = re.sub(r"(?<=\S)[ \t]+(?=•\s)", "\n", text)
    # A number starts an item inside a line of prose, but not inside a bullet: "it is (1) diverse, (2) dynamic".
    text = re.sub(r"^(?!\s*(?:[-*•+]|\d+[.)])\s).*",
                  lambda line: re.sub(r"(?<=\S)[ \t]+(?=(?:\(\d\)|\d[.)])\s)", "\n", line[0]), text, flags=re.M)
    text = re.sub(r"(?<=[.;]) (?=\W*(?:The |On )?(?:Lex\b|TED|[Pp]odcast)[^.\n]{0,80}:)", "\n", text)
    lines = text.splitlines()
    for number, line in enumerate(lines, 1):
        named = [re.search(r"\bTED", line) is not None or bool(checks.sections(line, titles)),
                 re.search(r"\bLex\b|Kokotajlo|\b[Pp]odcast\b", line) is not None]
        after = next((each for each in lines[number:] if each.strip()), "")
        nests = not line.startswith(" ") and re.match(r"\s", after)
        if sum(named) == 1 and (not ITEM.match(line) or line.rstrip("* ").endswith(":") or nests):
            at = named.index(True)
            line = ITEM.sub("", line)  # a heading numbered as an item is no bullet
        parts[at] += line + "\n"
    return parts


def _named(text, talks):
    """The first of talks, {title: talk}, that text names by its title or else by its speaker, or None."""
    speakers = {speaker: talk for talk in talks.values() for speaker in talk["speakers"]}
    for names in (talks, speakers):
        said = checks.sections(text, list(names))
        if said:
            return names[next(iter(said))]
    return None


def _transcript(run, slug):
    """The paragraphs of a talk's transcript, or none when its page was never recorded."""
    try:
        pages = run.pages(TALK % re.escape(slug))
    except LookupError:
        return []
    paragraphs = next(data["transcriptData"]["translation"]["paragraphs"] for data in map(_data, pages)
                      if data.get("transcriptData"))
    return [" ".join(cue["text"] for cue in paragraph["cues"]) for paragraph in paragraphs]


def _read_through(run, passages):
    """The second item's result: met when a call's reply holds the first eight words of the talk's last paragraph, not
    counting closing ones of five words or fewer, such as thanks and applause."""
    if not passages:
        return False, "no transcript of the talk it names"
    last = next(each for each in reversed([_plain(passage) for passage in passages]) if len(each.split()) > 5)
    last = " ".join(last.split()[:8])
    return any(last in _plain(call.reply) for call in run.calls), "the talk's last paragraph begins: " + last


def _plain(text):
    """text's words alone, in lower case, a reply's escaped line breaks taken for spaces."""
    return " ".join(re.findall(r"[^\W_]+", re.sub(r"\\+[nt]", " ", text.lower())))


def _bullets(part):
    """The outermost items of the longest list in part."""
    lists = [[]]
    for line in part.splitlines():
        if ITEM.match(line):
            lists[-1].append(line)
        elif line.strip() and not line.startswith(" "):
            lists.append([])
    longest = max(lists, key=len)
    margin = min((len(line) - len(line.lstrip()) for line in longest), default=0)
    return [line for line in longest if len(line) - len(line.lstrip()) == margin]


def _key_words(text):
    """The words of text of three letters or more but the COMMON ones, each cut to six letters, so "educated" and
    "education" are one."""
    return {word[:6] for word in _plain(text).split() if len(word) > 2 and word not in COMMON}


def _shared(text, passages):
    """The most key words text shares with any one of passages."""
    words = _key_words(text)
    return max((words & _key_words(passage) for passage in passages), key=len, default=set())


def _covers_opening(run, summary):
    """The fifth item's result: met when summary shares three key words with a passage of each half of the first ten
    minutes (a summary of other parts shares two by chance) and holds no name that the page has only after 12:00."""
    if not run.answered(LEX):
        return False, "the podcast's transcript was not opened"
    page = run.pages(LEX)[0]
    passages = [(int(each[1]), html.unescape(each[2]), each.start()) for each in
                re.finditer(r't=(\d+)">\([\d:]+\)</a>.*?class="ts-text">(.*?)</span>', page, re.S)]
    shared = [len(_shared(summary, [text for second, text, _ in passages if begin <= second < begin + 300]))
              for begin in (0, 300)]
    before = html.unescape(page[:next(place for second, _, place in passages if second >= 720)])
    after = " ".join(text for second, text, _ in passages if second >= 720)
    # A name is written with a capital inside a sentence, and never without one.
    names = {name for name in re.findall(r"(?<=[a-z,] )[A-Z][a-z][^\W_]+", after)
             if name[:4] not in before and not re.search(r"\b%s\b" % name.lower(), before + after)}
    strays = sorted((names - US) & set(re.findall(r"[^\W_]+", summary)))
    return (min(shared) >= 3 and not strays,
            "names %s, first said after 12:00" % ", ".join(strays) if strays
            else "shares %d words with a passage of 0:00 to 5:00 and %d with one of 5:00 to 10:00" % tuple(shared))
