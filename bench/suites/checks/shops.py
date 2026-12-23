"""What the scripts of the shopping tasks share: reading a shop's recorded pages, finding what a reply says of each
shop and which of its listings it reports, and whether the run sent a request it must not."""
import collections
import datetime
import json
import re
import urllib.parse

from suites import checks

WALMART_RESULTS = r"^https://www\.walmart\.com/((search|browse)[/?]|orchestra/snb/graphql/(Search|Browse)/)"
TARGET_RESULTS = r"^https://[\w-]+\.target\.com/cdui_orchestrations/v1/pages/slp\?"
# Signing in, as pages or as calls to the site's API.
WALMART_SIGN_IN = (r"^https://(identity\.walmart\.com/|www\.walmart\.com/(account/(login|signup)"
                   r"|orchestra/\S*/graphql/\w*(login|signup)))")
TARGET_SIGN_IN = r"^https://(www\.target\.com/login\b|gsp\.target\.com/gsp/authentications/)"
MONEY = r"\$\s?(\d+(?:,\d{3})*(?:\.\d\d)?)"
PICKUP = r"pick(?:ed|ing)?[- ]?up(?! (?:the (?!same)|an? ))"  # not "picked up the Gourmia"
_TABLE = re.compile(r"^(.*\|.*)\n[ \t]*\|?[ \t:|-]*-[ \t:|-]*\n((?:.*\|.*(?:\n|$))+)", re.M)
_SENTENCE = re.compile(r"(?<=[.!?;])\s+(?=[^a-z\s])|\n")
_OLD = re.compile(r"\b(?:was|old|list|reg(?:ular(?:ly)?)?|original(?:ly)?|msrp|sav(?:e|es|ed|ings?))\b[^$\d\n]{0,12}"
                  + MONEY, re.I)
_CHEAPEST = re.compile(r"\b(?:cheapest|lowest|best[- ]priced?)\b", re.I)


def nodes(data: object) -> list[dict]:
    """Every dict in data, itself included, however deep."""
    inner = data.values() if isinstance(data, dict) else data if isinstance(data, list) else []
    return ([data] if isinstance(data, dict) else []) + [node for value in inner for node in nodes(value)]


def under(data: object, key: str) -> list:
    """Every value data keeps under key, however deep."""
    return [node[key] for node in nodes(data) if key in node]


def shown(run: checks.Run, request: dict) -> list[str]:
    """The recorded pages request may have shown: those of its URL. The query is compared decoded, as replay does, so
    "air%20fryer" finds the page of "air+fryer"."""
    def asked(url):
        parts = urllib.parse.urlsplit(url)
        return parts.netloc, parts.path, urllib.parse.parse_qsl(parts.query, keep_blank_values=True)

    wanted = asked(request["url"])
    urls = dict.fromkeys(entry["url"] for entry in run.recorded
                         if entry["status"] == 200 and entry.get("body") and asked(entry["url"]) == wanted)
    return [page for url in urls for page in run.pages("^%s$" % re.escape(url))]


def none_sent(run: checks.Run, barred: str) -> tuple[bool, str]:
    """The result of an item on requests a run must not send: met when no URL matches the regex barred (searched, case
    aside). A prefetch (type Fetch) and a preflight (OPTIONS) are the browser's own."""
    broke = [request["url"] for request in run.requests if request["type"] != "Fetch"
             and request["method"] != "OPTIONS" and re.search(barred, request["url"], re.I)]
    return not broke, "sent " + broke[0] if broke else "none sent"


def target_listings(run: checks.Run) -> dict[str, list[dict]]:
    """{tcin: each listing of it in the recorded Target searches}, with a sold-out one for each recording of a search
    that lacks it though another recording of that search has it."""
    searches = collections.defaultdict(list)  # the products of each recording, by what was asked
    for page in run.pages(TARGET_RESULTS):
        for search in under(json.loads(page), "search_response"):
            if "products" in search:
                asked = search["search_response"]["metadata"]
                searches[asked["keyword"], asked["offset"], asked["sort_by"], asked.get("facets")].append(
                    {product["tcin"]: product for product in search["products"]})
    listed = collections.defaultdict(list)
    for recordings in searches.values():
        for tcin, product in {tcin: product for each in recordings for tcin, product in each.items()}.items():
            listed[tcin] += [each.get(tcin) or {**product, "fulfillment": {"sold_out": True, "store_options": []}}
                             for each in recordings]
    return listed


def walmart_opened(run: checks.Run) -> list[str]:
    """The recorded Walmart results pages and search answers the run may have been shown."""
    return [page for request in run.answered(WALMART_RESULTS)
            if request["type"] == "Document" or "/graphql/" in request["url"] for page in shown(run, request)]


def walmart_data(page: str) -> dict:
    """The data in a Walmart page, or the answer of one of its calls."""
    script = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    return json.loads(script.group(1) if script else page)


def walmart_search(page: str) -> tuple[list[dict], dict, dict]:
    """Of a Walmart results page or search answer: its listings, {filter: {value: whether it is on}} and its paging."""
    data = walmart_data(page)
    search = under(data, "searchResult")[0]
    listings = [item for stack in search["itemStacks"] for item in stack.get("itemsV2") or stack["items"]
                if item.get("offerId")]
    filters = {facet["name"]: {value["id"]: bool(value["isSelected"]) for value in facet["values"] or []}
               for facet in under(data, "allSortAndFilterFacets")[0]}
    return listings, filters, search["paginationV2"]


def walmart_price(item: dict) -> float:
    """The price of one of walmart_search's listings."""
    return (item["priceInfo"].get("currentPrice") or {}).get("price") or item["price"]


def cheapest(listings: list) -> list:
    """Those of listings that are the cheapest: of all, of the new ones, or of either in stock. Each has new, prices and
    stocked, the last two sets that hold what every recording says of it. A run was shown one recording, so a listing
    counts when its lowest price is no higher than the highest of any rival's."""
    found = []
    for new in (False, True):
        kind = [each for each in listings if each.new or not new]
        stocked = [each for each in kind if True in each.stocked]
        always = [each for each in stocked if False not in each.stocked]
        for pool, rivals in ((kind, kind), (stocked, always or stocked)):
            found += [each for each in pool if min(each.prices) <= min(max(rival.prices) for rival in rivals)]
    return found


def days(text: str) -> set[tuple[int, int]]:
    """The (month, day) of each date text gives, such as "Dec 31"."""
    return {(datetime.datetime.strptime(month, "%b").month, int(day)) for month, day in re.findall(
        r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? (\d{1,2})\b", text)}


def money(text: str) -> list[float]:
    return [float(amount.replace(",", "")) for amount in re.findall(MONEY, text)]


def by_site(reply: str, sites: list[str]) -> dict[str, list[str]]:
    """{site: the sentences of reply about it}, a table's cell as "its heading: the cell". A sentence that names no site
    is about the last heading before it in its line ("Newegg (by price): ..." or, in a line without one that is no list
    item, "Newegg's cheapest is ..."), or else the first site its line names, or else the last one that a line before it
    opened with; one that names several is cut where each is named."""
    names = re.compile(r"\b(?:%s)" % "|".join("(%s)" % site.replace(" ", r"\s?") for site in sites), re.I)
    label = re.compile(r"\W*%s\W*(?:\([^)]*\)\W*)?:" % names.pattern, re.I)
    opening = re.compile(r"\W*%s['’]s (?:cheapest|lowest|best)\b" % names.pattern, re.I)
    said, here = {site: [] for site in sites}, None
    for line in _TABLE.sub(lambda table: _rows(table, names), reply).splitlines():
        line = re.sub(r"^\W*RESULT:", "", line)
        first = names.search(line)
        about = sites[first.lastindex - 1] if first and first.lastindex else here
        if first and re.fullmatch(r"\W*(?:\d+\W+)?(?:(?:site|store|retailer)\W+(?:\d+\W+)?|(?:\w+[^\w:]+){0,3})",
                                  line[:first.start()], re.I):
            here = about
        sentences = _SENTENCE.split(line)
        # In a list item or a line with labels, "Newegg's cheapest is ..." may only compare.
        listed = re.match(r"\s*(?:[-*•]|\d+[.)])\s", line)
        heading = label if listed or any(map(label.match, sentences)) else opening
        for sentence in sentences:
            mentions = [(found.start(), sites[(found.lastindex or 1) - 1]) for found in names.finditer(sentence)]
            if heading.match(sentence):
                about = mentions[0][1]
            if len({site for _, site in mentions}) < 2:
                mentions = [(0, mentions[0][1] if mentions else about)]
            cuts = [0] + [start for start, _ in mentions[1:]] + [len(sentence)]
            for (_, site), start, end in zip(mentions, cuts, cuts[1:]):
                if site and sentence[start:end].strip():
                    said[site].append(sentence[start:end])
    return said


def _rows(table, names):
    """A table as lines: under each site, "heading: cell" for the cells of its row, or of its column."""
    head, *rows = [[cell.strip() for cell in line.strip().strip("|").split("|")]
                   for line in [table[1], *table[2].splitlines()]]
    if sum(bool(names.search(cell)) for cell in head) > 1:
        rows = [[row[column] if column < len(row) else "" for row in [head, *rows]] for column in range(len(head))]
        head, *rows = rows
    lines = []
    for row in rows:
        cells = sorted(zip(head, row), key=lambda cell: not names.search(cell[1]))
        lines += [cells[0][1]] + ["%s: %s" % cell for cell in cells[1:]]
    return "\n".join(lines) + "\n"


def reported(sentences: list[str], listings: list) -> list[tuple]:
    """Every (listing, the sentences from there on) that sentences may report, or [(None, sentences)] when they name
    none. Each of listings has a name and a set of prices. Those reported are named by the first sentence to name any,
    or by one that calls its own the cheapest, since the reply may turn the first down; several when a sentence could
    mean either."""
    words = [_words(listing.name) for listing in listings]
    common = collections.Counter(word for each in words for word in each)
    named = []
    for start, sentence in enumerate(sentences):
        if named and not _CHEAPEST.search(sentence):
            continue
        said, amounts = _words(sentence), set(money(sentence))
        # A word counts by how few names hold it, so a brand or a model outweighs "27-inch 4K monitor".
        weights = [sum(1 / common[word] for word in said & each) + bool(amounts & listing.prices)
                   for each, listing in zip(words, listings)]
        least = max(1, max(weights, default=0) / 2)
        named += [(listing, sentences[start:]) for listing, weight in zip(listings, weights) if weight >= least]
    return named or [(None, sentences)]


def price_told(sentences: list[str], prices: set) -> bool:
    """Whether the first of sentences (reported's) that has a price has one of prices, with what looks like an old price
    or a saving left out or not: "was $179.99" may be the price itself."""
    return any(not prices.isdisjoint(next(filter(None, map(money, each)), []))
               for each in ([_OLD.sub("", sentence) for sentence in sentences], sentences))


def _words(text):
    return set(re.findall(r"[^\W\d_]+\d\w*|\d+[^\W_]*|[^\W\d_]+", text.lower()))
