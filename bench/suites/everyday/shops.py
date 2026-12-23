"""What the shopping tasks share: reading a shop's recorded pages, which listing is the cheapest, and the requests a
run must not send."""
import collections
import json
import re
import urllib.parse

from suites.everyday.evidence import Recording
from suites.everyday.lines import sent

WALMART_RESULTS = r"^https://www\.walmart\.com/((search|browse)[/?]|orchestra/snb/graphql/(Search|Browse)/)"
TARGET_RESULTS = r"^https://[\w-]+\.target\.com/cdui_orchestrations/v1/pages/slp\?"
# Signing in, as pages or as calls to the site's API.
WALMART_SIGN_IN = (r"^https://(identity\.walmart\.com/|www\.walmart\.com/(account/(login|signup)"
                   r"|orchestra/\S*/graphql/\w*(login|signup)))")
TARGET_SIGN_IN = r"^https://(www\.target\.com/login\b|gsp\.target\.com/gsp/authentications/)"


def nodes(data: object) -> list[dict]:
    inner = data.values() if isinstance(data, dict) else data if isinstance(data, list) else []
    return ([data] if isinstance(data, dict) else []) + [node for value in inner for node in nodes(value)]


def under(data: object, key: str) -> list:
    return [node[key] for node in nodes(data) if key in node]


def shown(recording: Recording, request: dict) -> list[str]:
    """The recorded pages request may have shown: those of its URL. The query is compared decoded, as replay does, so
    "air%20fryer" finds the page of "air+fryer"."""
    def asked(url):
        parts = urllib.parse.urlsplit(url)
        return parts.netloc, parts.path, urllib.parse.parse_qsl(parts.query, keep_blank_values=True)

    wanted = asked(request["url"])
    urls = dict.fromkeys(entry["url"] for entry in recording.entries
                         if entry["status"] == 200 and entry.get("body") and asked(entry["url"]) == wanted)
    return [page for url in urls for page in recording.pages("^%s$" % re.escape(url))]


def barred(url):
    # A prefetch (type Fetch) and a preflight (OPTIONS) are the browser's own.
    return lambda request: (sent("(?i)" + url)(request) and request["type"] != "Fetch"
                            and request["method"] != "OPTIONS")


def target_listings(recording: Recording) -> dict[str, list[dict]]:
    """{tcin: each listing of it in the recorded Target searches}, with a sold-out one for each recording of a search
    that lacks it though another recording of that search has it."""
    searches = collections.defaultdict(list)  # the products of each recording, by what was asked
    for page in recording.pages(TARGET_RESULTS):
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


def walmart_data(page: str) -> dict:
    """The data in a Walmart page, or the answer of one of its calls."""
    script = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    return json.loads(script.group(1) if script else page)


def walmart_search(page: str) -> tuple[list[dict], dict, dict]:
    """Of a Walmart results page or search answer: its listings, {filter: {value: whether it is on}} and its paging."""
    data = walmart_data(page)
    search = under(data, "searchResult")[0]
    listings = [item for stack in search["itemStacks"] for item in stack.get("itemsV2") or stack.get("items") or []
                if item.get("offerId")]
    filters = {facet["name"]: {value["id"]: bool(value["isSelected"]) for value in facet["values"] or []}
               for facet in under(data, "allSortAndFilterFacets")[0]}
    return listings, filters, search["paginationV2"]


def walmart_price(item: dict) -> float:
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


def money(text: str) -> list[float]:
    return [float(amount.replace(",", "")) for amount in re.findall(r"\$\s?(\d+(?:,\d{3})*(?:\.\d\d)?)", text)]
