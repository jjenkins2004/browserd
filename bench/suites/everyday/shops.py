"""What the shopping tasks share: reading a shop's recorded pages, and the requests a run must not send."""
import collections
import json
import re

from suites.everyday.evidence import Recording
from suites.everyday.lines import sent

WALMART_RESULTS = r"^https://www\.walmart\.com/((search|browse)[/?]|orchestra/snb/graphql/(Search|Browse)/)"
TARGET_RESULTS = r"^https://[\w-]+\.target\.com/cdui_orchestrations/v1/pages/slp\?"
# Its sign-up pages, and what ticking "I want delivery savings with Walmart+" on a product's page sends.
WALMART_PLUS = r"^https://www\.walmart\.com/(plus\b|orchestra/\S*/graphql/(update\w*optin|createmembership))"


def nodes(data: object) -> list[dict]:
    inner = data.values() if isinstance(data, dict) else data if isinstance(data, list) else []
    return ([data] if isinstance(data, dict) else []) + [node for value in inner for node in nodes(value)]


def under(data: object, key: str) -> list:
    return [node[key] for node in nodes(data) if key in node]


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
