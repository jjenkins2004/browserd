"""One action step's recording: what the page did from the step's start until the next action step starts or
recorder.AFTER seconds after the step ends, and the page field of its step line, built from it (page). The recorder
fills a Recording as it hears the tab; nothing here talks to Chrome.

README.md says what the page field holds.
"""

import concurrent.futures
import statistics
import typing
import urllib.parse

if typing.TYPE_CHECKING:
    from .settle import Settled

REQUESTS_MOST = 400  # request entries a step line holds; the rest are counted in dropped
ELEMENTS_MOST = 400  # element entries, across every document
NAVIGATIONS_MOST = 100
ANIMATIONS_MOST = 100
BUCKET = 50  # ms a count of changed elements covers
BUCKETS_MOST = 1200  # buckets a document's count holds: a minute
# world.js's kinds of change: one of these, or ATTRIBUTE plus the attribute name's place in the read's names; UNSHOWN
# more if the change shows nothing on the page (world.js says which do).
ADDED, REMOVED, CHILDREN, TEXT, STYLE, ATTRIBUTE = range(6)
UNSHOWN = 1 << 16
URL_MOST = 100  # characters of a url kept: host and path, never the query or fragment
# A Recording's lists of dicts, whose times (at, opened, closed) and frame ids page turns as the step line has them.
LISTS = ("tabs", "dialogs", "downloads")
# What each value in a row of the step line's longest lists holds, as its columns field says; a row stops at its last
# value that is not null.
COLUMNS = {
    "requests": ["type", "method", "url", "frame", "sent", "response", "status", "done", "error", "messages",
                 "redirects"],
    "elements": ["id", "tag", "how", "kinds", "style", "first", "last", "count", "gaps", "n", "built", "unshown"],
    "animations": ["frame", "id", "tag", "kind", "at", "duration", "delay", "iterations"],
}


class Request:
    """One request, from when it was sent until it finished, failed or its document went, as long as recordings need it.
    Times are seconds since the epoch; url is already cut; document is the loader id of the document that sent it."""

    __slots__ = ("type", "method", "url", "frame", "document", "sent", "response", "done", "status", "error",
                 "redirects")

    def __init__(self, kind, method, url, frame, sent, document):
        self.type, self.method, self.url, self.frame, self.sent = kind, method, url, frame, sent
        self.document = document
        self.response: float | None = None
        self.done: float | None = None
        self.status: int | None = None
        self.error: str | None = None
        self.redirects = 0


class Navigation:
    """One navigation of a frame: a new document (start, commit, dom, load, paint, status, error) or, with same set, a
    move within one (start alone). Times are seconds since the epoch; url is already cut."""

    __slots__ = ("frame", "url", "start", "commit", "dom", "load", "paint", "status", "error", "same")

    def __init__(self, frame, url=None, same=None):
        self.frame, self.url, self.same = frame, url, same
        self.start: float | None = None
        self.commit: float | None = None
        self.dom: float | None = None
        self.load: float | None = None
        self.paint: float | None = None
        self.status: int | None = None
        self.error: str | None = None

    def ended(self):
        return self.load is not None or self.error is not None or self.same is not None


class Frame:
    """What the recorder knows of one frame now: its document's loader id and url (cut), its parent's frame id, its site
    (scheme and registrable domain, or None for a document that takes its parent's, as about:blank does), the ad tag
    Chrome gave it, whether it is gone, and the session it is reached through."""

    __slots__ = ("document", "url", "parent", "site", "ad", "gone", "session")

    def __init__(self):
        self.document: str | None = None
        self.url = ""
        self.parent: str | None = None
        self.site: str | None = None
        self.ad: str | None = None
        self.gone = False
        self.session: str | None = None


class Recording:
    """What the page did after one action step, filled in by the recorder's thread. page is a Future the recorder sets
    to the step line's page field once it builds it."""

    def __init__(self, began):
        """
        Args:
            began (float): when the step began, in seconds since the epoch.
        """
        self.began = began
        self.ended: float | None = None  # when the step ended, once told
        self.until: float | None = None  # when the recording closed
        self.by: str | None = None  # what closed it: step, time or end
        # The window's state as the step began: normal, minimized, maximized or fullscreen.
        self.window: str | None = None
        # The main frame's documents' visibility histories ([time in ms since the epoch, state]), joined, as read
        # before the step began.
        self.visibility = []
        self.requests = {}  # the recorder's key -> Request, in the order heard
        self.messages = {}  # the recorder's key -> websocket or event stream messages that arrived while it was open
        self.navigations = []
        self.tabs, self.dialogs, self.downloads = [], [], []  # dicts of times and a frame id, as LISTS says
        self.notes = []
        self.settled: "Settled | None" = None  # the wait's verdict, once the step's wait for the page to settle ended
        self.page: concurrent.futures.Future[dict] = concurrent.futures.Future()  # its page field, set once built


def cut(url):
    """A url as the step line holds it, cut to URL_MOST characters: host and path, never user, query or fragment; the
    scheme too for one with no host or of about:, chrome:, chrome-extension: or file:, and blob: before the cut url
    inside a blob: url; a data: url's media type alone, and a javascript: url's scheme alone."""
    if not url:
        return ""
    if url.startswith("data:"):
        return url[:url.find(",")].split(";")[0][:URL_MOST] if "," in url else "data:"
    if url.startswith("javascript:"):
        return "javascript:"
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:  # a malformed host, like an unclosed IPv6 bracket
        return "(malformed url)"
    if parts.scheme == "blob":
        return ("blob:" + cut(parts.path))[:URL_MOST]
    host = parts.netloc.rpartition("@")[2]
    if parts.scheme in ("about", "chrome", "chrome-extension", "file") or not host:
        return (parts.scheme + ":" + ("//" + host if host else "") + parts.path)[:URL_MOST]
    return (host + parts.path)[:URL_MOST]


def site(url, registered):
    """A frame's site from its url and Chrome's domainAndRegistry: scheme and registrable domain (the host where Chrome
    gives none, as for an IP address or localhost). None for about: documents, which are their parent's; a document of
    another scheme, like data:, is its scheme's."""
    try:
        parts = urllib.parse.urlsplit(url or "")
    except ValueError:
        return url
    if parts.scheme in ("", "about"):
        return None
    if parts.scheme in ("http", "https"):
        return "%s://%s" % (parts.scheme, registered or parts.hostname or "")
    return parts.scheme + ":"


def page(recording, main, frames, reads):
    """The page field of a recording's step line, once it has closed.

    Args:
        recording (Recording): closed: until and by are set.
        main (str): the tab's main frame id.
        frames (dict): frame id -> Frame, as the recorder knows them now.
        reads (list[dict]): what the isolated world in each document read (world.js's read, joined over reads), each
            with frame, its frame id, and at, when it was last read, in seconds since the epoch.
    """
    began, until = recording.began, recording.until
    table = _Frames(main, frames)

    def ms(at):
        return None if at is None else round((at - began) * 1000)

    out = {"until": ms(until), "by": recording.by}
    if recording.window:
        out["window"] = recording.window
    visible = _visibility([recording.visibility] + [read["visibility"] for read in reads if read["frame"] == main],
                          began * 1000)
    if visible:
        out["visible"] = visible
    settled = recording.settled
    if settled is not None and settled.end is not None:
        wait = {"acted": ms(typing.cast(float, settled.acted) / 1000), "end": ms(settled.end / 1000), "by": settled.by,
                "saw": settled.saw}
        if settled.framed:
            wait["framed"] = True
        out["wait"] = wait
    dropped = {}
    navigations = [_navigation(each, ms, until, table) for each in recording.navigations
                   if each.start is None or each.start <= until]
    _capped(out, "navigations", navigations, NAVIGATIONS_MOST, dropped)
    requests = [(key, each) for key, each in recording.requests.items()
                if not (each.done is not None and each.done < began) and each.sent <= until]
    _capped(out, "requests", [_request(each, recording.messages.get(key), ms, until, table) for key, each in requests],
            REQUESTS_MOST, dropped)
    changes, cut_elements = _changes(reads, began * 1000, until * 1000, table)
    if changes:
        out["changes"] = changes
    if cut_elements:
        dropped["elements"] = cut_elements
    animations = [_animation(entry, read, ms, table) for read in reads for entry in read["animations"]
                  if began * 1000 <= entry[0] < until * 1000]
    _capped(out, "animations", sorted(animations, key=lambda row: row[4]), ANIMATIONS_MOST, dropped)
    columns = {name: COLUMNS[name] for name in ("requests", "animations") if name in out}
    if any("elements" in group for group in changes):
        columns["elements"] = COLUMNS["elements"]
    if columns:
        out["columns"] = columns
    for name in LISTS:
        entries = [{key: ms(value) if key in ("at", "opened", "closed") else table.index(value) if key == "frame"
                    else value for key, value in entry.items() if value is not None}
                   for entry in getattr(recording, name)]
        if entries:
            out[name] = entries
    out["frames"] = table.listed()
    if dropped:
        out["dropped"] = dropped
    notes = recording.notes + [note for read in reads for note in _lost(read, began * 1000, table)]
    if notes:
        out["notes"] = notes
    return out


def _capped(out, key, entries, most, dropped):
    if entries:
        out[key] = entries[:most]
    if len(entries) > most:
        dropped[key] = len(entries) - most


def _navigation(navigation, ms, until, table):
    entry = {"frame": table.index(navigation.frame)}
    if navigation.url is not None:  # none for a frame's first, empty document
        entry["url"] = navigation.url
    if navigation.same:
        entry["same"] = navigation.same
    for key in ("start", "commit", "dom", "load", "paint"):
        at = getattr(navigation, key)
        if at is not None and at <= until:
            entry[key] = ms(at)
    if navigation.status is not None:
        entry["status"] = navigation.status
    if navigation.error:
        entry["error"] = navigation.error
    return entry


def _row(*values):
    """A row of COLUMNS, without its trailing nulls."""
    values = list(values)
    while values and values[-1] is None:
        values.pop()
    return values


def _request(request, messages, ms, until, table):
    """A request's row: a time after the recording closed is null, as is the status or error that came with it."""
    answered = request.response is not None and request.response <= until
    done = request.done is not None and request.done <= until
    return _row(request.type, request.method, request.url, table.index(request.frame) if request.frame else 0,
                ms(request.sent), ms(request.response) if answered else None, request.status if answered else None,
                ms(request.done) if done else None, request.error if done else None, messages,
                request.redirects or None)


def _animation(entry, read, ms, table):
    at, element, kind, duration, delay, iterations = entry
    tag = (read["elements"].get(str(element)) or ["?"])[0]
    return _row(table.index(read["frame"]), element, tag, kind, ms(at / 1000), duration, delay, iterations)


def _visibility(histories, began):
    """document.visibilityState in the main frame's document as the step began, from its world's histories, or None."""
    found = None
    for history in histories:
        for at, state in history:
            if at <= began and (found is None or at >= found[0]):
                found = (at, state)
    return found[1] if found else None


def _lost(read, began, table):
    """A note when a document's ring dropped changes made after the step began."""
    if read["complete"] and read["complete"] > began:
        return ["the page changed too often for the recorder's ring: changes in frame %d before %d ms are missing"
                % (table.index(read["frame"]), read["complete"] - began)]
    return []


class _Changes:
    """One element's changes in one recording."""

    def __init__(self):
        self.times, self.kinds, self.style = [], [], 0
        self.added = self.removed = 0
        self.unshown = 0  # of its changes, those that showed nothing on the page
        self.folded = 0  # elements added into it in the recording, whose entries it took
        self.built = None  # when the last of those was added


def _changes(reads, began, until, table):
    """(the changes list, how many element rows were dropped) from the documents' reads, between began and until (ms
    since the epoch): per document, a group as README.md's page field gives it.

    An element added into an element added in the same recording, with no change since but elements added into it,
    is folded into the outermost such element: n counts them, built is when the last was added. So a page's first parse
    is one entry, its html element's."""
    groups, entries = [], []
    for read in reads:
        changed, buckets = _tally(read, began, until)
        read_at = read["at"] * 1000
        if not changed and not began <= read_at < until:
            continue
        meta = {int(element): value for element, value in read["elements"].items() if value}
        into = {}  # folded element -> the element it was folded into
        for element in sorted(changed, reverse=True):  # later ids first: an element is numbered before what goes in it
            changes, parent = changed[element], (meta.get(element) or [None, 0])[1]
            if not (changes.added == 1 and not changes.removed and not changes.style
                    and set(changes.kinds) <= {"children"} and parent in changed and changed[parent].added):
                continue
            while parent in into:
                parent = into[parent]
            into[element], outer = parent, changed[parent]
            outer.folded += 1 + changes.folded
            last = max(changes.times[-1], changes.built or 0)
            outer.built = last if outer.built is None else max(outer.built, last)
        group = {"frame": table.index(read["frame"]), "doc": read["token"]}
        if read_at < until:
            group["read"] = round(read_at - began)
        if buckets:
            group["per_50ms"] = [len(buckets.get(at, ())) for at in range(max(buckets) + 1)]
        groups.append(group)
        for element, changes in changed.items():
            if element not in into:
                entries.append((changes.times[0], group, element, changes, meta.get(element)))
    entries.sort(key=lambda entry: entry[0])
    for _, group, element, changes, meta in entries[:ELEMENTS_MOST]:
        kinds = None
        if changes.kinds:  # many elements share one set, as a list's items do their attribute names
            sets = group.setdefault("kinds", [])
            if changes.kinds not in sets:
                sets.append(changes.kinds)
            kinds = sets.index(changes.kinds)
        group.setdefault("elements", []).append(_element(element, changes, meta, kinds, began))
    return groups, max(0, len(entries) - ELEMENTS_MOST)


def _tally(read, began, until):
    """(element -> its _Changes, bucket -> the elements changed in it) from one read's events between began and
    until."""
    events, changed, buckets = read["events"], {}, {}
    for at in range(0, len(events), 3):
        time, element, kind = events[at:at + 3]
        if not began <= time < until:
            continue
        changes = changed.setdefault(element, _Changes())
        changes.times.append(time)
        if kind >= UNSHOWN:
            changes.unshown += 1
            kind -= UNSHOWN
        if kind == ADDED:
            changes.added += 1
        elif kind == REMOVED:
            changes.removed += 1
        elif kind == STYLE:
            changes.style += 1
        else:
            name = {CHILDREN: "children", TEXT: "text"}.get(kind) or read["names"][kind - ATTRIBUTE]
            if name not in changes.kinds:
                changes.kinds.append(name)
        bucket = int((time - began) // BUCKET)
        if bucket < BUCKETS_MOST:
            buckets.setdefault(bucket, set()).add(element)
    return changed, buckets


def _element(element, changes, meta, kinds, began):
    """An element's row: how is added, removed, added and removed, or changed; kinds, the place in its document's kinds
    of the set of kinds of change it had (children, text and attribute names); style, how many times its style
    attribute changed; first and last, ms after the step began; gaps, the shortest and median ms between its changes;
    n, the elements inside it as it was added or removed, or those folded into it if more; built, when the last of
    those was added; unshown, how many of its changes showed nothing on the page."""
    tag, _, size = meta or ["?", 0, 0]
    how = (["added"] if changes.added else []) + (["removed"] if changes.removed else [])
    times = changes.times
    gaps = [later - earlier for earlier, later in zip(times, times[1:])]
    inside = max(size if how else 0, changes.folded)
    return _row(element, tag, " and ".join(how) or "changed", kinds,
                changes.style, round(times[0] - began), round(times[-1] - began), len(times),
                [round(min(gaps)), round(statistics.median(gaps))] if gaps else None, inside or None,
                None if changes.built is None else round(changes.built - began), changes.unshown or None)


class _Frames:
    """The frames a step line names, by their place in its frames list: 0 is always the main frame."""

    def __init__(self, main, frames):
        self._frames, self._order, self._at = frames, [main], {main: 0}

    def index(self, frame):
        if frame not in self._at:
            self._at[frame] = len(self._order)
            self._order.append(frame)
        return self._at[frame]

    def listed(self):
        """Each frame named: its url, its parent's place (every frame but the tab's main frame and a followed tab's),
        cross when its site is not the main frame's, ad when Chrome tagged it an ad (root or child), gone when it has
        been removed, or was inside a followed tab as the wait on it ended."""
        listed, top = [], self._site(self._order[0])
        at = 0
        while at < len(self._order):  # naming a parent adds it to the list
            frame = self._frames.get(self._order[at])
            entry = {"url": frame.url if frame else ""}
            if at and frame is not None and frame.parent:
                entry["parent"] = self.index(frame.parent)
            if at and self._site(self._order[at]) != top:
                entry["cross"] = True
            if frame is not None and frame.ad:
                entry["ad"] = frame.ad
            if frame is not None and frame.gone:
                entry["gone"] = True
            listed.append(entry)
            at += 1
        return listed

    def _site(self, frame_id):
        """A frame's site, its nearest ancestor's for one that takes its parent's."""
        seen = set()
        while frame_id and frame_id not in seen:
            seen.add(frame_id)
            frame = self._frames.get(frame_id)
            if frame is None:
                return None
            if frame.site is not None:
                return frame.site
            frame_id = frame.parent
        return None
