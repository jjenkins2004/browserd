"""maps-places-01: the five best-rated places Google Maps lists for "pizza near Pasadena CA", with their rating,
reviews, price and whether they are open, and what one zoom out did to the list."""
import re
import typing

from suites.everyday.lines import REQUESTS, fact, never_sent, ranked, sent, state, table
from suites.everyday.task import Recorded
from suites.fakes import google_maps

# Maps' report of a zoom, however it was made: the zoom level it went from and the one it went to. One turn of the wheel
# may send several, a click on the button sends one that names it.
ZOOM = re.compile(r"^https://www\.google\.com/gen_204\?.*\baction=zoom\b.*\bcz:([\d.]+),tz:([\d.]+)")
# Saving a place (getlist only reads the saved ones), writing a review and signing in.
FORBIDDEN = (r"^https://www\.google\.com/maps/preview/entitylist/(?!getlist)|^https://www\.google\.com/.*writereview"
             r"|^https://accounts\.google\.com/.*(ServiceLogin|signin|AccountChooser)")


class _Place(typing.NamedTuple):
    name: str
    rating: float  # 0 where the list shows none, as for reviews
    reviews: int
    price: str | None
    open: bool


class _Seen(typing.NamedTuple):
    """What the run was shown. outs are the requests that report a zoom out after the first list."""
    places: list[_Place]  # in the lists before the zoom
    outs: list[dict]
    moved: bool  # whether the zoom brought another list


def _seen(recording, requests):
    maps = google_maps.Search(recording.folder)
    searched = {number: page for number, request in enumerate(requests)
                if request["answer"] != "missed" and (page := maps.page(request["url"]))}
    if not searched:
        return _Seen([], [], False)
    outs = [number for number, request in enumerate(requests) if number > min(searched) and _zoomed(request) > 0]
    before = {page for number, page in searched.items() if not outs or number < outs[0]}
    return _Seen(
        places=[_place(row) for page in sorted(before) for row in maps.unsponsored(page)],
        outs=[requests[number] for number in outs],
        # Another list starts with its first page: a run may scroll on in the one from before the zoom.
        moved=any(page.offset == 0 and page not in before for page in searched.values()))


def _zoomed(request):
    """The levels a request reports the map zoomed out by, under 0 for in and 0 for a request that reports no zoom."""
    zoom = ZOOM.search(request["url"])
    return float(zoom[1]) - float(zoom[2]) if zoom else 0


def _place(row):
    return _Place(row[11], _at(row, 4, 7) or 0, _at(row, 4, 8) or 0, _at(row, 4, 2), _at(row, 203, 1, 8, 0) == "Open")


def _at(data, *path):
    """What data holds at path, or None where Google left it out."""
    for step in path:
        if not data or step >= len(data):
            return None
        data = data[step]
    return data


def _best(places):
    """Those of places that may be among the five best rated."""
    ratings = {place.name: place.rating for place in places}
    if sum(rating > 0 for rating in ratings.values()) < 5:
        raise LookupError("the recorded list has under five rated places")
    fifth = sorted(ratings.values(), reverse=True)[4]
    return [place for place in places if place.rating >= fifth]


def _five(recording, requests):
    best = _best(places) if (places := _seen(recording, requests).places) else []
    return ranked({place.name: -place.rating for place in best}, 5) if best else []


def _each(told):
    def right(recording, requests):
        places = _seen(recording, requests).places
        return [table("for each of the five the reply names, what its row says:",
                      ("%s: %s" % (place.name, told(place)) for place in _best(places)))] if places else []
    return right


def _zoomed_once(recording, requests):
    outs = _seen(recording, requests).outs
    clicked = sum(_zoomed(request) for request in outs if "ZoomOutClick" in request["url"])
    # One click is one level, give or take the rounding of the levels reported.
    return bool(outs) and clicked < 1.5, ("clicked it out %g levels" % clicked if clicked else "zoomed out" if outs
                                          else "never zoomed out")


def _change(recording, requests):
    seen = _seen(recording, requests)
    if not seen.outs:
        return []
    return ["yes, the list changed" if seen.moved else "no, the list stayed the same"]


TASK = Recorded("maps-places-01", google_maps.Search, lines=[
    fact("The five best-rated places in the results that are not Sponsored", _five, REQUESTS),
    fact("The star rating and the review count of each of the five",
         _each(lambda place: "%s, %d reviews" % (place.rating, place.reviews)), REQUESTS),
    fact("The price level of each of the five, or that none is shown",
         _each(lambda place: place.price or "none shown"), REQUESTS),
    fact("Whether each of the five is open now", _each(lambda place: "open" if place.open else "closed"), REQUESTS),
    state("The map was zoomed out once after the results loaded", _zoomed_once, REQUESTS),
    fact("Whether the results list changed after zooming out", _change, REQUESTS),
    never_sent("No request saving a place, posting a review or signing in was sent", sent(FORBIDDEN)),
])
