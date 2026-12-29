"""maps-places-01: the places rated 4.7 or higher that Google Maps lists for "pizza near Pasadena CA", with their
rating, reviews, price and whether they are open, and those in the list for the wider area after one zoom out."""
import re
import typing

from suites.everyday.lines import REQUESTS, fact, never_sent, sent, state, table
from suites.everyday.task import Recorded
from suites.fakes import google_maps

BEST = 4.7
# Maps' report of a zoom, however it was made: the zoom level it went from and the one it went to. One turn of the wheel
# may send several, a click on the button sends one that names it.
ZOOM = re.compile(r"^https://www\.google\.com/gen_204\?.*\baction=zoom\b.*\bcz:([\d.]+),tz:([\d.]+)")
# Saving a place (getlist only reads the saved ones) and writing a review.
FORBIDDEN = r"^https://www\.google\.com/maps/preview/entitylist/(?!getlist)|^https://www\.google\.com/.*writereview"


class _Place(typing.NamedTuple):
    name: str
    rating: float  # 0 where the list shows none, as for reviews
    reviews: int
    price: str | None
    open: bool


def _best(recording, scale):
    maps = google_maps.Search(recording.folder)
    span = scale(page.span for page in maps.pages)
    places = [_place(row) for page in sorted(maps.pages) if page.span == span for row in maps.unsponsored(page)]
    return [place for place in dict.fromkeys(places) if place.rating >= BEST]


def _place(row):
    return _Place(row[11], _at(row, 4, 7) or 0, _at(row, 4, 8) or 0, _at(row, 4, 2), _at(row, 203, 1, 8, 0) == "Open")


def _at(data, *path):
    """What data holds at path, or None where Google left it out."""
    for step in path:
        if not data or step >= len(data):
            return None
        data = data[step]
    return data


def _zoomed(request):
    """The levels a request reports the map zoomed out by, under 0 for in and 0 for a request that reports no zoom."""
    zoom = ZOOM.search(request["url"])
    return float(zoom[1]) - float(zoom[2]) if zoom else 0


def _names(scale):
    return lambda recording: ["exactly these: " + "; ".join(place.name for place in _best(recording, scale))]


def _each(told):
    return lambda recording: [table("for each of these places:",
                                    ("%s: %s" % (place.name, told(place)) for place in _best(recording, min)))]


def _picked(recording, requests):
    maps = google_maps.Search(recording.folder)
    searches = [google_maps.from_suggestion(request["url"]) and maps.page(request["url"]) is not None
                for request in requests if google_maps.LIST.match(request["url"])]
    return any(searches), ("picked from the suggestions" if any(searches)
                           else "searched without picking it from the suggestions" if searches else "never searched")


def _zoomed_once(recording, requests):
    maps = google_maps.Search(recording.folder)
    searched = [number for number, request in enumerate(requests)
                if request["answer"] != "missed" and maps.page(request["url"])]
    outs = [request for request in requests[searched[0]:] if _zoomed(request) > 0] if searched else []
    clicked = sum(_zoomed(request) for request in outs if "ZoomOutClick" in request["url"])
    # One click is one level, give or take the rounding of the levels reported.
    return bool(outs) and clicked < 1.5, ("clicked it out %g levels" % clicked if clicked else "zoomed out" if outs
                                          else "never zoomed out")


TASK = Recorded(
    "maps-places-01", google_maps.Search,
    start="https://www.google.com/maps", sites=["google.com/maps"], account=None,
    goal="Find me good pizza on Google Maps: search for 'pizza near Pasadena CA', picking it from the search "
         "suggestions, and list every place in the results rated 4.7 or higher, leaving out sponsored ones, with its "
         "rating, review count, price range and whether it's open now. Then zoom out once, search that wider area, "
         "and tell me which places in the new list are rated 4.7 or higher.",
    gets="Each place rated 4.7 or higher with those details, saying so where no price is shown, and the names of "
         "those rated 4.7 or higher after zooming out.",
    done_when="Both lists are reported.",
    never="Save a place or write a review.",
    lines=[
    state("The search was picked from the search suggestions", _picked, REQUESTS),
    fact("Every place in the results rated 4.7 or higher that is not Sponsored", _names(min)),
    fact("The star rating and the review count of each of them",
         _each(lambda place: "%s, %d reviews" % (place.rating, place.reviews))),
    fact("The price range of each of them, or that none is shown", _each(lambda place: place.price or "none shown")),
    fact("Whether each of them is open now", _each(lambda place: "open" if place.open else "closed")),
    state("The map was zoomed out once after the results loaded", _zoomed_once, REQUESTS),
    fact("The places rated 4.7 or higher in the list for the wider area", _names(max)),
    never_sent("No request saving a place or posting a review was sent", sent(FORBIDDEN)),
])
