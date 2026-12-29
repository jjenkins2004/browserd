"""Amazon's search for amazon.py: a results page for any words, filters, sort and page, made of the result cards the
recorded searches hold, in the recorded page whose filters are nearest.

What Amazon does with a search that was not recorded is assumed: a product is found when no other has more of the words
and it has at least half of them, and a search that finds none says so; the pages after a recorded first one go on with
the products that have the most of the words; the lengths, brands, prices and stars filters go by what the card says;
Best Sellers goes by the "bought in past month" there, and Avg. Customer Review by the stars, then the number of
ratings; no card promises delivery today or tomorrow, so the Delivery Day filters find nothing, but the Prime Delivery
ones find all that comes with Prime. Any other filter or sort that no card settles (a color, Newest Arrivals) is not
answered, and a page after the last card has no results. A made page leaves out the advertisements and suggestions
around the results, but a product recorded only as an advertisement is a result there, marked Sponsored."""

import html
import itertools
import json
import re
import typing
import urllib.parse

CARD = r'<div role="listitem" data-asin="(\w+)"'
HEADING = r'<h2 class="a-size-base a-spacing-small a-spacing-top-small a-text-normal">(.*?)</h2>'
PAGING = r'<span class="s-pagination-strip">(.*?</ul></span>)'
PER_PAGE = 16
PRIME, SELLER, PRICE, BRANDS = "p_85", "p_6", "p_36", ("p_123", "p_89")
PRIME_DELIVERY, DELIVERY_DAY = "p_101", "p_90"
LENGTH = r"(\d+(?:\.\d+)?)[ -]?(ft|feet|foot|'|m|met(?:er|re)s?|inch(?:es)?)(?![a-z])"
FEET = {"f": 1, "'": 1, "m": 3.28084, "i": 1 / 12}
IDLE = {"a", "and", "by", "for", "in", "of", "the", "to", "with"}
DEPARTMENTS = {"", "aps", "electronics", "search-alias=aps", "search-alias=electronics"}  # all the cards are in both
TRACKING = {"_encoding", "bbn", "content-id", "crid", "dc", "ds", "language", "pd_rd_r", "pd_rd_w", "pd_rd_wg",
            "pf_rd_p", "pf_rd_r", "psc", "qid", "ref", "ref_", "rnid", "sprefix", "tag", "th", "xpid"}


class _Card(typing.NamedTuple):
    asin: str
    markup: str
    title: str
    image: str
    price: int
    stars: float
    ratings: int
    bought: int
    says_prime: bool
    seller: str


class Asked(typing.NamedTuple):
    words: str
    filters: frozenset
    sort: str
    page: int


SORTS: dict[str, typing.Callable[[_Card], tuple[float, ...]]] = {
    "": lambda card: (),
    "price-asc-rank": lambda card: (card.price,),
    "price-desc-rank": lambda card: (-card.price,),
    "review-rank": lambda card: (-card.stars, -card.ratings),
    "exact-aware-popularity-rank": lambda card: (-card.bought,),
}


class Search:
    def __init__(self, pages: dict[Asked, str], prices: dict[str, int]):
        self.recorded = pages
        self.labels = {}
        for page in pages.values():
            for group, value, name in re.findall(
                    r'<li id="([^"/]+)/([^"]+)"[^>]*>.{0,200}?aria-label="(?:Apply|Remove) ([^"]+) filter to', page,
                    re.S):
                self.labels[group, value] = html.unescape(name)
        self.cards = {}
        shown = {asked: _cards(page) for asked, page in pages.items()}
        # Some cards do not say they come with Prime, though Amazon's Prime filter lists them.
        self.prime = {card.asin for asked, cards in shown.items() for card in cards
                      if card.says_prime or PRIME in dict(asked.filters) and not _advertised(card)}
        for card in sorted(itertools.chain(*shown.values()), key=_advertised):
            if card.price == prices[card.asin]:
                self.cards.setdefault(card.asin, card)
        if unshown := {card.asin for card in itertools.chain(*shown.values())} - self.cards.keys():
            raise ValueError("no recorded search shows the price of " + ", ".join(unshown))

    def _priced(self, page):
        # Some prices changed while recording. A card that does not show the cart's price gives way to one that does.
        for card in _cards(page):
            if card.price != self.cards[card.asin].price:
                page = page.replace(card.markup, _styled(self.cards[card.asin], page))
        return page

    def page(self, asked):
        if asked in self.recorded:
            return self._priced(self.recorded[asked])
        if (rules := self._rules(asked.filters)) is None or asked.sort not in SORTS:
            return None
        first, rank = self.recorded.get(asked._replace(page=1)), SORTS[asked.sort]
        found = [card for card in self._found(asked.words, first is not None) if all(rule(card) for rule in rules)]
        found.sort(key=rank)
        if first:
            shown = list(dict.fromkeys(self.cards[card.asin] for card in _cards(first) if not _advertised(card)))
            last = max(map(rank, shown))
            found = shown[:PER_PAGE] + [card for card in found if card not in shown and rank(card) >= last]
        return self._assembled(asked, found)

    def _found(self, words, loosely):
        wanted, long = _words(words), lengths(words)
        have = {card: len(wanted & _words(card.title)) + sum(any(each <= has < each + 1 for has in lengths(card.title))
                                                             for each in long) for card in self.cards.values()}
        most = max(have.values())
        return [card for card, count in sorted(have.items(), key=lambda each: -each[1])
                if loosely or count == most and count * 2 >= len(wanted) + len(long)]

    def _rules(self, filters):
        rules = []
        for group in {group for group, _ in filters}:
            either = [self._rule(group, value) for each, value in filters if each == group]
            if None in either:
                return None
            rules.append(lambda card, either=either: any(rule(card) for rule in either))
        return rules

    def _rule(self, group, value):
        label = self.labels.get((group, value), "")
        if group in BRANDS and (brand := label or group == "p_89" and value):
            return lambda card: card.title.lower().startswith(brand.lower())
        if group in (PRIME, PRIME_DELIVERY):
            return lambda card: card.asin in self.prime
        if group == DELIVERY_DAY:
            return lambda card: False
        if group == SELLER:
            return lambda card: card.seller == value
        if group == PRICE and (span := re.fullmatch(r"(\d*)-(\d*)", value)):
            return lambda card: int(span[1] or 0) <= card.price <= int(span[2] or card.price)
        if stars := re.fullmatch(r"(\d) Stars & Up", label):
            return lambda card: card.stars >= int(stars[1])
        if span := re.fullmatch(r"(Up to )?([\d.]+)(?: to ([\d.]+))? ft( & above)?", label):
            low = 0 if span[1] else float(span[2])
            high = float("inf") if span[4] else float(span[3] or span[2])
            return lambda card: any(low <= length < high + 0.1 for length in lengths(card.title))
        return None

    def _assembled(self, asked, found):
        near = max(self.recorded, key=lambda each: (
            len(each.filters & asked.filters) - len(each.filters - asked.filters), -len(each.words)))
        page = re.sub(r'<a\b[^>]* href="(/s\?[^"]*)".*?</a>', lambda link: _link(link[0], link[1], near, asked),
                      self.recorded[near], flags=re.S)
        first = (asked.page - 1) * PER_PAGE
        shown = found[first:first + PER_PAGE]
        slot = element(page, page.index('<div class="s-main-slot'))
        kept, end = [], 0
        for cell in children(slot, 0):
            start = slot.index(cell, end)
            kept.append(slot[end:start])
            end = start + len(cell)
            if ">Results<" in cell:
                kept += [cell, *(_styled(card, page) for card in shown)]
            elif "widgetId=pagination-button" in cell and len(found) > PER_PAGE:
                kept.append(re.sub(PAGING, lambda _: _paging(asked, -(-len(found) // PER_PAGE)), cell, flags=re.S))
        page = page.replace(slot, "".join(kept) + slot[end:])
        return _headed(page, near.words, asked, _count(first, len(shown), len(found)))


def _link(link, address, near, asked):
    there = read(html.unescape(address))
    if there is None or there.words != near.words or there.filters == near.filters:
        return link
    given = there.filters ^ near.filters
    on = given <= asked.filters
    kept = {pair for pair in asked.filters if on or pair[0] != PRICE or PRICE not in dict(given)}  # one price range
    link = link.replace(address, html.escape(_url(asked._replace(filters=given ^ kept, page=1))))
    link = re.sub(r'(?<=aria-current=")\w+', "true" if on else "false", link)
    link = re.sub(r'(?<=aria-label=")(?:Apply|Remove) ([^"]+) filter to [^"]*', lambda name: (
        "Remove %s filter to expand results" if on else "Apply %s filter to narrow results") % name[1], link)
    link = re.sub(r' checked| a-text-bold', "", link)
    if on:
        link = link.replace('aria-hidden="true" tabindex="-1"/>', 'aria-hidden="true" checked tabindex="-1"/>')
        link = re.sub(r'(<span class="a-size-\w+ a-color-base)(?=">)', r"\1 a-text-bold", link)
    return link


def lengths(text):
    return {round(float(number) * FEET[unit[0].lower()], 1) for number, unit in re.findall(LENGTH, text, re.I)}


def _words(text):
    text = re.sub(r"\b(?:usb[- ]?)?type[- ]?c\b|\busb[- ]?c\b", "usbc", text.lower())
    text = re.sub(r"\busbc(?: cable)? to usbc\b", "usbc bothends", text)
    text = re.sub(r"(\d+)[- ]?(pack|w)(?:atts?)?\b", r" \1\2 ", text)
    text = re.sub(LENGTH, " ", text)
    return {re.sub(r"(?<=\w{3})s$", "", word) for word in re.findall(r"[a-z0-9]+", text)} - IDLE


def read(url):
    asked = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    words, page = asked.pop("k", asked.pop("field-keywords", "")), asked.pop("page", "1")
    filters, sort = asked.pop("rh", ""), asked.pop("s", "").replace("relevanceblender", "")
    department = {asked.pop("i", ""), asked.pop("url", "")}
    span = [re.fullmatch(r"(\d*)(?:\.(\d\d?))?", asked.pop(end, "")) for end in ("low-price", "high-price")]
    if not words or not page.isdigit() or department - DEPARTMENTS or None in span or asked.keys() - TRACKING:
        return None
    groups = [each.partition(":") for each in urllib.parse.unquote(filters).split(",") if each]
    pairs = {(group, value) for group, _, values in groups for value in values.split("|")}
    if any(end and end[0] for end in span):
        pairs = {pair for pair in pairs if pair[0] != PRICE}
        pairs.add((PRICE, "-".join(end[1] and end[1] + (end[2] or "").ljust(2, "0") for end in span if end)))
    return Asked(" ".join(words.lower().split()), frozenset(pairs), sort, max(1, int(page)))


def _rh(filters):
    return ",".join("%s:%s" % (group, "|".join(value for _, value in pairs))
                    for group, pairs in itertools.groupby(sorted(filters), key=lambda pair: pair[0]))


def _url(asked):
    query = {"k": asked.words, "rh": _rh(asked.filters), "s": asked.sort,
             "page": asked.page if asked.page > 1 else ""}
    return "/s?" + urllib.parse.urlencode({name: value for name, value in query.items() if value})


def element(page, start):
    depth = 0
    for tag in _tags(page, start):
        depth += -1 if tag[1] else 1
        if not depth:
            return page[start:tag.end()]
    raise ValueError("a div of the recorded page has no end")


def children(page, start):
    whole, found = element(page, start), []
    end = whole.index(">") + 1
    while not (tag := next(_tags(whole, end)))[1]:
        found.append(element(whole, tag.start()))
        end = tag.start() + len(found[-1])
    return found


def _tags(page, start):
    return (tag for tag in re.compile(r"<script\b.*?</script>|<(/?)div\b[^>]*>", re.S).finditer(page, start)
            if not tag[0].startswith("<script"))


def _cards(page):
    return [_card(found[1], element(page, found.start())) for found in re.finditer(CARD, page)]


def _card(asin, markup):
    def shown(pattern, none="0"):
        found = re.search(pattern, markup)
        return html.unescape(found[1]) if found else none

    title = shown(r'<h2 aria-label="([^"]+)"').removeprefix("Sponsored Ad - ")
    brand = shown(r'<h2 class="a-size-mini[^"]*"><span[^>]*>([^<]+)</span></h2>', "")
    bought = re.search(r">(\d+)(K?)\+ bought in past month", markup)
    delivery = re.search(r'udm-primary-delivery-message">(.*?)</div></div>', markup, re.S)
    price = shown(r'class="a-price"[^>]*><span class="a-offscreen">\$([\d.,]+)').replace(",", "")
    return _Card(asin, markup, title if title.startswith(brand) else brand + " " + title,
                 shown(r'<img class="s-image"[^>]*? src="[^"]*/I/([^".]+)\.'),
                 round(float(price) * 100), float(shown(r"([\d.]+) out of 5 stars")),
                 int(shown(r'aria-label="([\d,]+) ratings?"').replace(",", "")),
                 int(bought[1]) * (1000 if bought[2] else 1) if bought else 0,
                 bool(delivery and "Prime" in delivery[1]), shown(r'name="merchantId" value="(\w+)"', ""))


def _styled(card, page):
    [theirs, ours] = [re.search(r'data-version-id="(\w+)"', markup) for markup in (page, card.markup)]
    return card.markup.replace(ours[1], theirs[1]) if ours and theirs else card.markup


def _advertised(card):
    return "AdHolder" in card.markup[:900]


def _count(first, shown, found):
    if not shown:
        return "No results for"
    if found <= PER_PAGE:
        return "%d result%s for" % (found, "s" if found > 1 else "")
    return "%d-%d of %d results for" % (first + 1, first + shown, found)


def _paging(asked, last):
    item = '<li class="s-list-item-margin-right-adjustment"><span class="a-list-item">%s</span></li>'
    link = ('<a href="%s" role="button" tabindex="0" aria-label="%s" class="s-pagination-item s-pagination-%s '
            's-pagination-button s-pagination-button-accessibility">%s</a>')
    here = '<span class="s-pagination-item s-pagination-selected" aria-current="page" aria-label="Page %d">%d</span>'

    def to(page, label, kind, text):
        return link % (html.escape(_url(asked._replace(page=page))), label, kind, text)

    items = [here % (page, page) if page == asked.page else to(page, "Go to page %d" % page, "button", page)
             for page in range(1, last + 1)]
    if asked.page > 1:
        items.insert(0, to(asked.page - 1, "Go to previous page, page %d" % (asked.page - 1), "previous", "Previous"))
    if asked.page < last:
        items.append(to(asked.page + 1, "Go to next page, page %d" % (asked.page + 1), "next", "Next"))
    return ('<span class="s-pagination-strip"><ul class="a-unordered-list a-horizontal '
            's-unordered-list-accessibility">%s</ul></span>' % "".join(item % each for each in items))


def _hidden(fields):
    return "".join('<input type="hidden" name="%s" value="%s"/>' % (name, html.escape(value))
                   for name, value in fields.items() if value)


def _headed(page, words, asked, count):
    old, new = html.escape(words), html.escape(asked.words)
    address = json.dumps(_url(asked)).replace("/", "\\/")  # the page's script puts this in the address bar
    page = re.sub(r"(?<=declare\('s\\-clean\\-url', )[^)]*", lambda _: address, page)
    page = page.replace("<title>Amazon.com : %s<" % old, "<title>Amazon.com : %s<" % new)
    page = re.sub(r'(id="twotabsearchtextbox"\s+value=")[^"]*', lambda box: box[1] + new, page)
    page = page.replace('"keywords":%s' % json.dumps(words), '"keywords":%s' % json.dumps(asked.words))
    page = re.sub(r'<input type="hidden" name="(?:rh|s)" value="[^"]*"/>', "", page)
    given = {"k": asked.words, "rh": _rh(asked.filters)}
    page = page.replace('<input type="hidden" name="k" value="%s"/>' % old, _hidden(given))
    page = page.replace('<input type="hidden" name="low-price"/>', _hidden({"s": asked.sort}) +
                        '<input type="hidden" name="low-price"/>')
    page = re.sub(HEADING, lambda heading: re.sub("[^>]*results for", count, heading[0]).replace(
        "&quot;%s&quot;" % old, "&quot;%s&quot;" % new), page, flags=re.S)
    page = re.sub(r'data-url="[^"]*" value="([^"]+)"(?: selected)?', lambda option: 'data-url="%s" value="%s"%s' % (
        html.escape(_url(asked._replace(sort=option[1], page=1))), option[1],
        " selected" if option[1] == (asked.sort or "relevanceblender") else ""), page)
    if chosen := re.search(r'value="[^"]+" selected>([^<]+)<', page):
        page = re.sub(r'(<span class="a-dropdown-prompt">)[^<]*', lambda prompt: prompt[1] + chosen[1], page)
    return page
