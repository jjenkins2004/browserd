"""maps-places-01: the five best-rated places Google Maps lists for "pizza near Pasadena CA", with their rating,
reviews, price and whether they are open, and what one zoom out did to the list."""
import itertools
import json
import re
import typing
import urllib.parse

from suites import checks

QUERY = "pizza near pasadena ca"
TYPED = r"^https://www\.google\.com/s\?tbm=map&.*\bsuggest=p\b"  # sent at each key, with what the box then holds
# A page of results: the area searched, which page (!8i20 is the second, the first has no !8i), and the text searched.
SEARCH = re.compile(r"(^https://www\.google\.com/search\?tbm=map&).*?(!1d[^!]+!2d[^!]+!3d[^!]+)"
                    r".*?(!7i\d+(?:!8i\d+)?!10b).*?(&q=[^&]+)")
# Maps' report of a zoom, however it was made: the zoom level it went from and the one it went to. One turn of the wheel
# may send several, a click on the button sends one that names it.
ZOOM = re.compile(r"^https://www\.google\.com/gen_204\?.*\baction=zoom\b.*\bcz:([\d.]+),tz:([\d.]+)")
# Saving a place (getlist only reads the saved ones), writing a review and signing in.
FORBIDDEN = (r"^https://www\.google\.com/maps/preview/entitylist/(?!getlist)|^https://www\.google\.com/.*writereview"
             r"|^https://accounts\.google\.com/.*(ServiceLogin|signin|AccountChooser)")
RATING = re.compile(r"(?<![\d.$])[1-5]\.\d(?!\d)")
# In the OPEN and CHANGED pairs, whichever comes first in a text is what it says, and NOT_ where both start at the same
# word (_first).
NOT_OPEN = (r"\bclosed\b|\bopens\b|\bopen(?: now)?\W{1,6}(?:no|false)\b(?! (?:\w+ )?price)|\|\W*no\b(?! (?:\w+ )?price)"
            r"|\bopen(?: right)?(?: now)?(?:/closed)?\W{0,4}[:?]\W{0,6}(?:no|not|closed)\b"
            r"|(?:\b(?:not|none|neither)\b|n['’]t\b)[\w *]{0,25}\bopen\b")
OPEN = r"\bopen\b|\bcloses\b|\|\W*yes\b"
NOT_CHANGED = (r"\bchange[ds]?\b[^.\n]{0,30}[:?]\W{0,6}no\b(?! (?!change|new|it|the)\w)"
               r"|(?:\b(?:not|never|no|without)\b|n['’]t\b)(?:(?!,? (?:but|then)\b)[^.;\n]){0,25}"
               r"\b(?:chang|updat|refresh|differ|new\b)"
               r"|\b(?:list|results?)\b[^.\n]{0,15}(?:\bnot|n['’]t)\b(?! \w)"
               r"|\bunchanged\b|\bidentical\b|\bsame\s+(?:\w+\s+){0,3}(?:list|results?|places|order)\b"
               r"|\b(?:list|results?)\b[^.\n]{0,25}\b(?:same|stay|remain)")
CHANGED = r"\bchang(?:ed|es)\b|\b(?:updated|refreshed|reloaded|different)\b|\bnew (?:places|results|list)\b"
# Kept out of CHANGED: "it added more places" counts even after "the top five did not change".
ROWS = r"(?:places|results|listings|entries)\b"
ADDED = (r"\b(?:added|gained|brought (?:in|up))\b(?: (?!(?:no|0|zero|pins|markers)\b)[\w-]+){0,4} " + ROWS
         + r"|\b(?:zoom\w*(?: out)?(?: once)?|view|list|it)(?: (?:only|also|just))? (?:added|gained) (?-i:[A-Z])"
         + r"|\b(?:more|new|extra|further|additional) (?:[\w-]+ ){0,2}" + ROWS
         + r"(?: \w+){0,2} (?:added|appeared|showed up)\b"
         + r"|\bwere added (?:to|at|further|lower)\b|\blist grew\b")
NOT_ADDED = (r"(?:\b(?:no|not|nor|never|none|nothing|without|zero)|n['’]t)"
             r"(?: (?!(?:but|and|only|although|though)\b|chang)[\w-]+){0,5} (?:add|appear|gain|showed up)\w*"
             r"|\b(?:would|could|might|may) have (?:added|gained|brought|appeared)\b"
             r"|\bI(?:['’]ve| have)?(?: also)? added\b|[^.\n]*\b(?:scroll|load)[^.\n]*"
             r"|(?:[^.\n]*\b(?:(?:on|to|in) the (?:\w+ )?map|as (?:\w+ )?pins)|\bmap)\b(?:(?!\blist\b)[^.\n])*")
# What a reply says of the map itself, which is no word on the list.
MAP_CHANGED = (r"\b(?:map|view|scale|pins?)(?: (?!list|results?\b)\w+){0,2} (?:changed|updated|refreshed)\b"
               r"(?! (?:the|which|what|and so)\b)"
               r"|\bmap(?: (?!list|results?\b)[\w,]+){1,4} different\b"
               r"|\bnew (?:places|results)(?: \w+){0,3} on the map\b")

NO_PRICE = (r"\b(?:no|without|lack(?:s|ing)?|missing)(?: an?| any)?(?: \$+)? pric|\bbut not pric"
            r"|(?:n['’]t|\b(?:not?|none|never))\b[^.;,]{0,30}"
            r"\b(?:show|list|display|give|ha[sd]|have|includ|provid|find|see)\w*(?: an?| any| the)? pric"
            r"|\bpric(?:\([^)]*\)|[^.;,(]){0,40}(?:\b(?:not|never)|n['’]t) (?:be )?"
            r"(?:show|list|display|give|available|visible|appear|includ|provid|found)"
            r"|\bpric[^.;,]{0,25}\b(?:none|n/a|missing|unavailable)\b")
ALL = (r"\b(?:any|all|none of|no (?:place|listing|result)|every|each|these|them|five|prices|levels)\b"
       r"|^(?!\s*[-*•]).*\b(?:list|results)\b")  # a bullet is on the place above it: "- Price: not shown in the list"
FEW = r"\b(?:some|most|one (?:of|place)|two|three|four|others?|rest|all but|except)\b"


class Place(typing.NamedTuple):
    name: str
    rating: float  # 0 where the list shows none, as for reviews
    reviews: int
    price: str | None
    open: bool


def check(run: checks.Run) -> list[tuple[bool, str]]:
    typed = [_words(_query(request)) for request in run.requests if re.search(TYPED, request["url"])]
    sent = [request["url"] for request in run.requests if SEARCH.search(request["url"])]
    # Maps marks the search of a chosen suggestion nfpr=1; one sent by Enter or the search button has what was typed.
    chosen = [url for url in sent if "nfpr=1" in url]
    broke = [request["url"] for request in run.requests if re.search(FORBIDDEN, request["url"])]
    steps = [
        (QUERY in typed, "typed it" if QUERY in typed else "typed at most %r" % max(typed, key=len, default="")),
        (bool(chosen), "chose a suggestion" if chosen else "ran the text as typed" if sent else "ran no search"),
    ]
    never = (not broke, "sent " + broke[0] if broke else "none sent")

    searched = [number for number, request in enumerate(run.requests)
                if request["answer"] != "missed" and SEARCH.search(request["url"])]
    if not searched:
        return steps + [(False, "no results list loaded")] * 6 + [never]
    outs = [number for number, request in enumerate(run.requests) if number > searched[0] and _zoomed(request) > 0]
    clicked = sum(_zoomed(run.requests[number]) for number in outs if "ZoomOutClick" in run.requests[number]["url"])
    first_out = outs[0] if outs else len(run.requests)
    before = [run.requests[number]["url"] for number in searched if number < first_out]
    lists = _lists(run, before)
    # Another list is one of another area: a search of the same area is for a further page.
    areas = {area for url in before for _, area, _, _ in SEARCH.findall(url)}
    later = [url for url in (run.requests[number]["url"] for number in searched if number > first_out)
             if not any(area in url for area in areas)]
    return steps + [
        *checks.best(_places(run.reply, places) for places in lists),
        # One click is one level, give or take the rounding of the levels reported.
        (bool(outs) and clicked < 1.5, "clicked it out %g levels" % clicked if clicked else "zoomed out"
         if outs else "never zoomed out"),
        _change(run, lists, later) if outs else (False, "never zoomed out"),
        never,
    ]


def _zoomed(request):
    """The levels a request reports the map zoomed out by, under 0 for in and 0 for a request that reports no zoom."""
    zoom = ZOOM.search(request["url"])
    return float(zoom[1]) - float(zoom[2]) if zoom else 0


def _query(request):
    return urllib.parse.parse_qs(urllib.parse.urlsplit(request["url"]).query).get("q", [""])[0]


def _words(text):
    return " ".join(re.findall(r"\w+", text.lower()))


def _lists(run, urls):
    """The places of the results pages at urls together, once for each way to pair the versions recorded of them."""
    pages = {page for url in urls for page in SEARCH.findall(url)}
    versions = [run.pages(".*?".join(map(re.escape, page))) for page in sorted(pages)]
    return [[place for page in pairing for place in page]
            for pairing in itertools.product(*([_read(page) for page in pages] for pages in versions))]


def _read(page):
    """The Places of a recorded results page, without the sponsored ones, which it keeps apart."""
    rows = [row[1] for row in json.loads(page.split("\n", 1)[1])[64] if row[1]]
    return [Place(row[11], _at(row, 4, 7) or 0, _at(row, 4, 8) or 0, _at(row, 4, 2),
                  _at(row, 203, 1, 8, 0) == "Open") for row in rows]


def _at(data, *path):
    """What data holds at path, or None where Google left it out."""
    for step in path:
        if not data or step >= len(data):
            return None
        data = data[step]
    return data


def _short(name):
    """name as a reply may shorten it: without its branch, and without a last "Pizza" or "Pizzeria" after two other
    words."""
    words = re.split(r"\s[-|(]", _plain(name))[0].split()
    return " ".join(words[:-1] if len(words) > 2 and words[-1].lower() in ("pizza", "pizzeria") else words)


def _plain(text):
    """text with its names spelled one way, and the apostrophe of "isn't" kept, which the patterns above look for."""
    return re.sub(r"(?<!n)['’`]|['’`](?!t\b)", "", text).replace("&", "and")


def _places(reply, places):
    """The items on the reply's five places, graded against one list."""
    named = {}
    for place in places:
        named.setdefault(_short(place.name), []).append(place)
    # A name counts once, as two searches may list a place at another price, or open in one and closed in the other.
    ratings = {name: max(place.rating for place in same) for name, same in named.items()}
    if sum(rating > 0 for rating in ratings.values()) < 5:
        raise LookupError("the recorded list has under five rated places")
    fifth = sorted(ratings.values(), reverse=True)[4]
    # A numbered list starts at its line 1: a place named before it is not one of the five.
    listed = re.split(r"^(?=\W*1(?:[.):]\W*\s|\s*\|))", _plain(reply), maxsplit=1, flags=re.M)[-1]
    said = checks.sections(listed, list(named)) or checks.sections(_plain(reply), list(named))
    # "786 Degrees and Fuji are closed" says it of both.
    spelled = "|".join(r"\W+".join(map(re.escape, short.split())) for short in named)
    pieces, shared = re.split(r"\b(%s)\b" % spelled, listed.replace("*", ""), flags=re.I), ""
    for mention, after in reversed(list(zip(pieces[1::2], pieces[2::2]))):
        if re.match(r"[^.;\n\d]{0,20}? are\b", after):
            shared = after
        elif shared and re.fullmatch(r"[^.;\n\d]{0,20}(?:,| and) ", after):
            for short in checks.sections(mention, list(named)):
                said[short] += shared + "\n"
        else:
            shared = ""
    five = [name for name in said if RATING.search(said[name])][:5]
    best = {name for name, rating in ratings.items() if rating > fifth}
    enough = {name for name, rating in ratings.items() if rating >= fifth}
    unpriced = _no_price_lines(reply, list(named))
    wrong = [name for name in five if name not in enough] + ["no " + name for name in best if name not in five]

    def each(holds, what):
        """The result of an item on the five: whether, for each, holds is true of what the reply says of it and a place
        of its name. what names the item in the reason."""
        off = [name for name in five if not any(holds(said[name], place) for place in named[name])]
        if len(five) < 5:
            return False, "gives %d of the list's places with a rating" % len(five)
        return not off, "%s off for %s" % (what, ", ".join(off)) if off else what + " right for all five"

    return [
        (len(five) == 5 and not wrong, "; ".join(wrong) or "gives " + ", ".join(five)),
        each(lambda text, place: all(checks.gives(text, value) for value in (place.rating, place.reviews)),
             "rating and reviews"),
        each(lambda text, place: _priced(text, place, unpriced), "price"),
        each(lambda text, place: _first(text + _rest(reply), OPEN, NOT_OPEN) == place.open, "open now"),
    ]


def _priced(text, place, unpriced):
    if not place.price:
        for line in unpriced:
            text = text.replace(line, "")
        return "$" not in text and (bool(unpriced) or checks.says_none(text)
                                    or re.search(r"[|,;]\s*[-–—]+\s*[|,;\n]", text) is not None)
    return re.search(r"\s*(?:[-–—]|to)\s*\$?".join(re.findall(r"\d+", place.price)) or re.escape(place.price),
                     text) is not None


def _no_price_lines(reply, names):
    return [line for line in re.split(r"\.(?!\d)|\n", _plain(reply))
            if re.search(NO_PRICE, line, re.I) and re.search(ALL, line, re.I) and not re.search(FEW, line, re.I)
            and not re.search(r"\$\d", reply) and not checks.sections(line, names)]


def _rest(reply):
    """What the reply says of several places at once, as "the rest are closed"."""
    return " ".join(re.findall(r"\b(?:the rest|the others?|all|none|every)\b[^.\n]*", reply, re.I))


def _first(text, yes, no):
    """True where text says yes before no, False the other way round, None when it says neither."""
    found = re.search("(?P<no>%s)|(?P<yes>%s)" % (no, yes), text, re.I)
    return found["yes"] is not None if found else None


def _change(run, lists, later):
    """The item on what the zoom did to the list: only a search sent after it brings another."""
    moved = later and any([place.name for place in after] not in ([place.name for place in before] for before in lists)
                          for after in _lists(run, later))
    reply = re.sub(MAP_CHANGED, "", run.reply, flags=re.I)
    said = _first(reply, CHANGED, NOT_CHANGED)
    added = re.search(ADDED, re.sub(NOT_ADDED, "", reply, flags=re.I), re.I) is not None
    # Maps keeps the list until "Search this area" is pressed, so a run that pressed it may say first that it stayed.
    changed = re.search(CHANGED, re.sub(NOT_CHANGED, "", reply, flags=re.I), re.I) is not None
    return changed or added if moved else said is False and not added, "the list %s, the reply says %s" % (
        "changed" if moved else "stayed", "it gained places" if added else
        {True: "it changed", False: "it stayed", None: "nothing of it"}[said])
