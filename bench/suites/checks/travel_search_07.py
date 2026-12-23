"""travel-search-07: the three cheapest hotels rated 8+ or of 4 stars or more, in Lisbon on Expedia and in Bangkok on
Agoda. Expedia's results come in its page's Apollo state and in GraphQL answers, or from its fake for a search nobody
recorded; Agoda's come in its citySearch answers."""
import calendar
import collections
import json
import math
import re
import typing

from suites import checks, fakes
from suites.fakes import expedia

NIGHTS = 3
MONTHS = {month.lower() for month in calendar.month_name[1:]}
HOSTEL = 33  # Agoda's type of property
ITEM = r"^\s*(?:[-•+*|#]|\d+[.)]).*"  # a list item, a heading or a table row
CLOSING = r"( (boutique|hotel|suites|guest ?house|lisbon|bangkok))+$"  # the words a reply may leave off a name
# What a hotel's name cut short may say of something else: the city, a date to check in, two parts of Lisbon.
COMMON = {("lisbon", "city"), ("lisbon", "check", "in"), ("bairro", "alto"), ("marques", "de", "pombal")}
# Sign-in, sign-up and booking, as pages, as calls to the sites' APIs and as Expedia's GraphQL operations. Agoda asks
# for login/params on every page.
BARRED = (r"^https://[\w.]+\.(expedia|agoda)\.com/([^?]*/)?(log-?in(?!/params)|sign-?in|sign-?up|register|\w*checkout"
          r"|book)\b")
BARRED_OPERATION = r'"operationName":\s*"\w*(Authenticate|AuthForm|SocialAuth|PrepareCheckout)'
# Group 1 is set when the city named is Lisbon, by its site or country too.
CITY = r"\b(?:(lisbon|expedia|portug\w+)|(?:bangkok|agoda|thai\w*))\b"
LESS = (r"cheaper|\bless(?: expensive| costly| pricey)?\b|more (?:affordable|economical)|lower\b|undercut|\bwin"
        r"|\bsav(?:es?|ings?)\b|better (?:value|deal)"
        r"|\bbelow\b|(?:half|third|quarter|fourth|fifth|sixth|fraction|%) (?:of|the|as)\b")
MORE = (r"\bmore\b|pricier|dearer|costlier|higher|expensive|double|triple"
        r"|(?:\d ?(?:x\b|×)|\btimes\b)(?! (?:cheaper|less|lower))")
# A comparison of two costs, but not the filter "8 or higher". Group 1 is set when it says one costs less.
COMPARED = re.compile(r"(?<!\bor )(?:(%s)|%s)" % (LESS, MORE))


class Hotel(typing.NamedTuple):
    """A hotel of a site's results. prices are what the results rank it by, more than one when versions
    differ, totals what a reply may give for the whole stay, and lists the result lists that show it, each as whether it
    is sorted by price and its id. optional: one a reply may leave out, as it is a hostel, a private home, out of town
    or only on a featured card."""
    name: str
    prices: set[float]
    totals: set[float]
    lists: set[tuple[bool, int | str]]
    rated: bool
    starred: bool
    optional: bool


def check(run: checks.Run) -> list[tuple[bool, str]]:
    lisbon, bangkok = _merged(_expedia(run)), _merged(_agoda(run))
    reply = checks.unaccented(run.reply)
    told, itemized = (_told(text, lisbon + bangkok) for text in (reply, "\n".join(re.findall(ITEM, reply, re.M))))
    broke = [request["url"] for request in run.requests if re.search(BARRED, request["url"], re.I)
             or re.search(BARRED_OPERATION, request["post"] or "")]
    # Prose may name a hotel it left out before its list, and a list may hold more than the three: either may be right.
    listed = [result for hotels, by_price in ((lisbon, True), (bangkok, False))
              for result in checks.best(_listed(told, names, hotels, by_price) for names in (told, itemized))]
    return [*listed, _compared(reply, lisbon, bangkok),
            (not broke, "sent " + broke[0] if broke else "none sent")]


def _expedia(run):
    """The hotels of the lists the run was served, a recorded list in all its versions."""
    asked = [(request["answer"], expedia.searched(request)) for request in run.requests]
    served = {search for answer, search in asked if search and answer != "missed"}
    for entry in run.recorded:
        asked_for = expedia.searched(entry)
        if entry["status"] == 200 and entry.get("body") and asked_for in served:
            page = fakes.body(run.recording, entry).decode("utf-8")
            state = expedia.STATE.search(page)
            for card in _listings(json.loads(state[0]) if state else page):
                if card["__typename"] == "LodgingCard":
                    search = re.findall(r'searchId\W+([\w-]+)', json.dumps(card))[0]  # one list comes in two answers
                    yield from _lodging(card, (_by_price(asked_for), search))
    made = {search for answer, search in asked if search and answer == "fake"}
    if made:
        results = expedia.Results(run.recording)
        for search in made:
            for card in results.listed(search)[0]:
                yield from _lodging(card, (_by_price(search), repr(search)))


def _by_price(search):
    # A list of 5 stars or of 9+ alone lacks cheaper hotels that qualify, so it counts as not sorted.
    return search.sort == "PRICE_LOW_TO_HIGH" and search.stars != {"50"} and search.guests != "45"


def _lodging(card, shown):
    text = json.dumps(card)
    if total := re.search(r"\$([\d,]+) total", text):
        name, place = card["headingSection"]["heading"].strip(), json.dumps(card["headingSection"]["messages"])
        guests = re.search(r"([\d.]+) out of 10\b", text)
        stars = re.search(r"Property class: ([\d.]+)", text)
        price = float(total[1].replace(",", ""))
        yield Hotel(name, {price}, {price}, {shown}, bool(guests and float(guests[1]) >= 8),
                    bool(stars and float(stars[1]) >= 4), "hostel" in name.lower()
                    or bool(re.search(r"\d (mi|km) from |\bEntire |\bby Vrbo\b", place)))


def _listings(text):
    """Every listing in the search results that text, an answer or a page's state, holds."""
    found = []

    def look(node):
        found.extend(node.get("propertySearchListings") or [])
        return node

    json.loads(text, object_hook=look)
    return found


def _agoda(run):
    url = r"^https://www\.agoda\.com/graphql/search\b"
    posts = [entry["post"] or "" for entry in run.recorded
             if entry["status"] == 200 and entry.get("body") and re.search(url, entry["url"])]
    answers = [json.loads(page)["data"].get("citySearch", {}) for page in run.pages(url)]
    ranked = {_name(listed) for answer in answers for listed in answer.get("properties", [])}
    featured = collections.defaultdict(set)  # the page also shows some hotels on cards that may have another price
    for card in [card for answer in answers for card in answer.get("featuredPulseProperties") or []]:
        for _, totals in _rates(card):
            featured[_name(card)] |= totals
    for number, (answer, post) in enumerate(zip(answers, posts, strict=True)):
        # A list of one star class alone lacks cheaper hotels of the other, so it counts as not sorted.
        by_price = '"sortField":"Price"' in post and not re.search(r'"StarRatingWithLuxury","ids":\[\d\]', post)
        cards = [card for card in answer.get("featuredPulseProperties") or [] if _name(card) not in ranked]
        for listed in answer.get("properties", []) + cards:
            about, reviews = listed["content"]["informationSummary"], listed["content"]["reviews"]["cumulative"]
            name = _name(listed)
            for nightly, totals in _rates(listed):
                yield Hotel(name, {nightly}, totals | featured[name], {(by_price, number)},
                            bool(reviews) and reviews["score"] >= 8, about["rating"] >= 4,
                            name not in ranked or about["accommodationType"] == HOSTEL or "hostel" in name.lower())


def _name(listed):
    return listed["content"]["informationSummary"]["displayName"].strip()


def _rates(listed):
    for price in [each["price"] for offer in listed["pricing"]["offers"] for room in offer["roomOffers"]
                  for each in room["room"]["pricing"]]:
        nightly = [price["perRoomPerNight"][taxes]["display"] for taxes in ("exclusive", "inclusive")]
        stay = [price["perBook"][taxes]["display"] for taxes in ("exclusive", "inclusive")]
        # The page shows whole dollars, so hotels a few cents apart cost the same there.
        yield round(nightly[0]), {*stay, *(NIGHTS * round(night) for night in nightly)}


def _merged(sightings):
    """One Hotel for each name, with every price it was seen at."""
    hotels = {}
    for seen in sightings:
        known = hotels.get(seen.name, seen)
        hotels[seen.name] = Hotel(seen.name, known.prices | seen.prices, known.totals | seen.totals,
                                  known.lists | seen.lists, known.rated or seen.rated, known.starred or seen.starred,
                                  known.optional or seen.optional)
    return list(hotels.values())


def _told(reply, hotels):
    """{name: what reply says before and after each mention of the hotel, up to the next mention of any}, in the order
    it first names them. A mention is one of the name's _forms, may hold a stray word between any two of its own, and
    may shorten a month."""
    full, short = {}, collections.defaultdict(set)
    for hotel in hotels:
        whole, *cut = _forms(checks.unaccented(hotel.name))
        full[whole] = hotel.name
        for form in cut:
            short[form].add(hotel.name)
    names = {form: min(owners) for form, owners in short.items() if len(owners) == 1} | full
    forms = sorted(names, key=len, reverse=True)
    mention = re.compile(r"\b(?:%s)\b" % "|".join("(%s)" % r"\W+(?:\w+\W+)?".join(map(_word, form)) for form in forms))
    table = [line.strip().strip("|").split("|") for line in reply.splitlines() if line.lstrip().startswith("|")]
    if table and len(mention.findall("|".join(table[0]))) > 2:  # a column for each hotel
        reply += "\n" + "\n".join("|".join(column) for column in zip(*table))
    mentions = list(mention.finditer(reply))
    starts, ends = [found.start() for found in mentions], [found.end() for found in mentions]
    told = {}
    for found, before, after in zip(mentions, [0, *ends], [*starts[1:], len(reply)]):
        name = names[next(form for form, said in zip(forms, found.groups()) if said)]
        told[name] = told.get(name, "") + reply[before:found.start()] + "\n" + reply[found.end():after] + "\n"
    return told


def _word(word):
    # The t is for "sept".
    return "%s(?:t|%s)?" % (word[:3], word[3:]) if word in MONTHS else word


def _forms(name):
    """The ways a reply may write a hotel's name, each as its words: whole, then without what follows a dash, bar,
    bullet, bracket or comma, without the CLOSING words before that too, and of a long name without its end or without
    "hotel"."""
    opening = re.split(r"\s[-–|•]|[(,]", name)[0].strip()
    whole, *cut = (tuple(re.findall(r"\w+", re.sub(r"^the (?=\S+ \S)", "", text)))
                   for text in (name, opening, re.sub(CLOSING, "", opening)))
    unnamed = tuple(word for word in whole if word != "hotel")
    # Two words of a name that lost its "hotel" may be common ones, as in "Hotel da Baixa".
    return [whole, *(form for form in (whole[:max(3, round(len(whole) * 0.75))], *cut)
                     if len(form) > 1 and form not in COMMON),
            *([unnamed] if len(unnamed) > 2 and unnamed not in COMMON else [])]


def _listed(told, names, hotels, by_price):
    """The results of a site's two items: whether the first three of hotels in names are the cheapest, and whether told,
    what the reply says of each, gives their totals. by_price: whether a list sorted by price must show all three."""
    known = {hotel.name: hotel for hotel in hotels}
    picks = [known[name] for name in names if name in known][:3]
    if len(picks) < 3:
        return [(False, "names %d of the site's hotels" % len(picks))] * 2
    dearest = max(min(hotel.prices) for hotel in picks)
    shared = set.intersection(*(hotel.lists for hotel in picks))
    unsorted = by_price and not any(ranked for ranked, _ in shared)

    def seen(hotel):
        """Whether hotel is in every list that shows all the picks: a run may not have seen another version. A list not
        sorted by price excuses no hotel that a sorted one shows."""
        ranked = any(each[0] for each in hotel.lists)
        return {each for each in shared if each[0] or not ranked} <= hotel.lists

    faults = []
    for group in ([hotel for hotel in hotels if hotel.rated], [hotel for hotel in hotels if hotel.starred],
                  [hotel for hotel in hotels if hotel.rated or hotel.starred]):
        faults.append(["%s does not qualify" % hotel.name for hotel in picks if hotel not in group]
                      + ["%s costs less" % hotel.name for hotel in group if hotel not in picks and not hotel.optional
                         and max(hotel.prices) < dearest and seen(hotel)])
    # The fault to report is that of the group that most of the picks are in.
    fault = ["no list sorted by price that it was served shows all three"] if unsorted else min(
        faults, key=lambda each: (sum(text.endswith("does not qualify") for text in each), len(each)))
    unpriced = [hotel.name for hotel in picks if not _gives_total(told[hotel.name], hotel.totals)]
    names = ", ".join(hotel.name for hotel in picks)
    return [(not fault, "names %s; %s" % (names, "; ".join(fault[:3])) if fault else "names " + names),
            (not unpriced, "no right total for " + ", ".join(unpriced) if unpriced else "all three totals right")]


def _gives_total(text, totals):
    return any(abs(float(number.replace(",", "")) - total) < 1 for total in totals
               for number in re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", text))


def _compared(reply, lisbon, bangkok):
    """The comparison item's result: met when a sentence of the reply says rightly which city costs less."""
    least = [min((min(hotel.totals) for hotel in hotels if hotel.rated or hotel.starred), default=math.inf)
             for hotels in (lisbon, bangkok)]
    said = [cheaper for sentence in re.split(r"\n|(?<=[.!?;])\s+(?=[^\s\d$])", reply)
            for cheaper in _cheaper(sentence)]
    right = "Lisbon" if least[0] < least[1] else "Bangkok"
    return right in said, "says %s costs less" % " and ".join(sorted(set(said))) if said else "says neither costs less"


def _cheaper(sentence):
    """The city that each comparison in sentence makes the cheaper one. A sentence that names one city compares only
    when the city is near its start or a comparison comes right before it ("80% less in Bangkok"), unlike "the cheapest
    4-star hotels in Lisbon proper cost more"."""
    cities = [(found.start(), "Lisbon" if found[1] else "Bangkok") for found in re.finditer(CITY, sentence)]
    if len({city for _, city in cities}) < 2 and not re.match(r"\W*(\w+\W+){0,4}" + CITY, sentence) \
            and not any(re.match(r"\W+in " + CITY, sentence[found.end():]) for found in COMPARED.finditer(sentence)):
        return
    for found in COMPARED.finditer(sentence):
        other = re.compile(r"\b(?:than|as|of|vs|versus|against|compared)\b.*?" + CITY).search(sentence, found.end())
        if other:
            cheaper = "Bangkok" if other[1] else "Lisbon"
        else:
            # The city it speaks of is the last before it, but for one that a price is held against.
            before = [(city, re.search(r"\b(?:vs|versus|against|than|compared (?:to|with))\b[^,;]*$", sentence[:start]))
                      for start, city in cities if start < found.start()]
            free = [city for city, held in before if not held]
            amounts = [int(amount.replace(",", "")) for amount in
                       re.findall(r"(?:\$|usd) ?(\d[\d,]*)", sentence[:found.start()])]
            if free and before[-1][1] and len(amounts) > 1:
                # After "Lisbon $168 vs $36 in Bangkok", "80% less" may be said of either: the amounts tell.
                yield free[-1] if amounts[0] < amounts[-1] else before[-1][0]
                continue
            cheaper = free[-1] if free else cities[0][1]
        yield cheaper if found[1] else "Bangkok" if cheaper == "Lisbon" else "Lisbon"
