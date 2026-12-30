"""One action step's Recording, which the recorder fills, and page, which builds the step line's page field from it as
README.md says. No I/O. Times are seconds since the epoch, but world.js's and settle.py's ms."""

import collections
import concurrent.futures
import dataclasses
import statistics
import typing
import urllib.parse

if typing.TYPE_CHECKING:
    from .settle import Settled

REQUESTS_MOST = 400
ELEMENTS_MOST = 400
NAVIGATIONS_MOST = 100
ANIMATIONS_MOST = 100
BUCKET = 50  # ms
BUCKETS_MOST = 1200  # a minute
# As world.js numbers the kinds of change, the read's names of attributes coming after these; UNSHOWN more if the change
# shows nothing on the page.
KINDS = ["added", "removed", "children", "text", "style"]
ADDED, REMOVED, CHILDREN, TEXT, STYLE = range(5)
UNSHOWN = 1 << 16
URL_MOST = 100  # characters
COLUMNS = {
    "requests": ["type", "method", "url", "frame", "sent", "response", "status", "done", "error", "messages",
                 "redirects"],
    "animations": ["frame", "id", "tag", "kind", "at", "duration", "delay", "iterations"],
    "elements": ["id", "tag", "how", "kinds", "style", "first", "last", "count", "gaps", "n", "built", "unshown"],
}


@dataclasses.dataclass(eq=False, slots=True)
class Request:
    type: str
    method: str
    url: str
    frame: str | None
    sent: float
    document: str | None
    response: float | None = None
    done: float | None = None
    status: int | None = None
    error: str | None = None
    redirects: int = 0


@dataclasses.dataclass(eq=False, slots=True)
class Navigation:
    frame: str
    url: str | None = None  # none for a frame's first, empty document
    same: str | None = None
    start: float | None = None
    commit: float | None = None
    dom: float | None = None
    load: float | None = None
    paint: float | None = None
    status: int | None = None
    error: str | None = None

    def ended(self):
        return self.load is not None or self.error is not None or self.same is not None


@dataclasses.dataclass(eq=False, slots=True)
class Frame:
    document: str | None = None
    url: str = ""
    parent: str | None = None
    site: str | None = None
    ad: str | None = None
    gone: bool = False
    session: str | None = None


class Recording:
    def __init__(self, began):
        self.began = began
        self.ended: float | None = None
        self.until: float | None = None
        self.by: str | None = None
        self.window: str | None = None
        self.requests, self.messages = {}, {}
        self.visibility, self.navigations, self.notes = [], [], []
        self.tabs, self.dialogs, self.downloads = [], [], []
        self.settled: "Settled | None" = None
        self.page: concurrent.futures.Future[dict] = concurrent.futures.Future()


def cut(url):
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
    try:
        parts = urllib.parse.urlsplit(url or "")
    except ValueError:
        return url
    if parts.scheme in ("", "about"):
        return None  # an about: document's site is its parent's
    if parts.scheme in ("http", "https"):
        # Chrome gives no registrable domain for an IP address or localhost.
        return "%s://%s" % (parts.scheme, registered or parts.hostname or "")
    return parts.scheme + ":"


def page(recording, main, frames, reads):
    made = _Page(recording, main, frames)
    began, until = recording.began, recording.until
    shown = recording.visibility + [entry for read in reads if read["frame"] == main for entry in read["visibility"]]
    visible = [state for at, state in sorted(shown, key=lambda entry: entry[0]) if at <= began * 1000]
    navigations = [made.navigation(each) for each in recording.navigations if each.start is None or each.start <= until]
    requests = [made.request(each, recording.messages.get(key)) for key, each in recording.requests.items()
                if each.sent <= until and (each.done is None or each.done >= began)]
    out = {"until": made.ms(until), "by": recording.by, "window": recording.window,
           "visible": visible[-1] if visible else None, "wait": made.wait(recording.settled),
           "navigations": made.capped("navigations", navigations, NAVIGATIONS_MOST),
           "requests": made.capped("requests", requests, REQUESTS_MOST),
           "changes": made.changes(reads)}
    animations = sorted((made.animation(read, entry) for read in reads for entry in read["animations"]
                         if made.during(entry[0])), key=lambda row: row[4])
    out["animations"] = made.capped("animations", animations, ANIMATIONS_MOST)
    out["columns"] = {name: columns for name, columns in COLUMNS.items()
                      if out.get(name) or any(name in group for group in out["changes"])}
    for name in ("tabs", "dialogs", "downloads"):
        out[name] = [made.heard(entry) for entry in getattr(recording, name)]
    out["frames"] = made.listed()
    out["dropped"] = made.dropped
    out["notes"] = recording.notes + [made.lost(read) for read in reads if read["complete"] > began * 1000]
    return _filled(**out)


def _filled(**entry):
    return {key: value for key, value in entry.items() if value not in (None, [], {})}


def _row(*values):
    while values and values[-1] is None:
        values = values[:-1]
    return list(values)


def _place(item, items):
    if item not in items:
        items.append(item)
    return items.index(item)


def _known(read, element):
    return read["elements"].get(str(element)) or ["?", 0, 0]


class _Page:
    def __init__(self, recording, main, frames):
        self._began, self._until, self._frames = recording.began, recording.until, frames
        self._named, self.dropped = [main], {}

    def ms(self, at):
        return round((at - self._began) * 1000)

    def by_until(self, at):
        return self.ms(at) if at is not None and at <= self._until else None

    def during(self, at):
        return self._began * 1000 <= at < self._until * 1000

    def frame(self, frame_id):
        return _place(frame_id, self._named)

    def capped(self, name, entries, most):
        if len(entries) > most:
            self.dropped[name] = len(entries) - most
        return entries[:most]

    def wait(self, settled):
        if settled is None or settled.end is None:
            return None
        return _filled(acted=self.ms(settled.acted / 1000), end=self.ms(settled.end / 1000), by=settled.by,
                       saw=settled.saw, framed=settled.framed or None)

    def navigation(self, each):
        times = {key: self.by_until(getattr(each, key)) for key in ("start", "commit", "dom", "load", "paint")}
        return _filled(frame=self.frame(each.frame), url=each.url, same=each.same or None, **times, status=each.status,
                       error=each.error or None)

    def request(self, each, messages):
        response, done = self.by_until(each.response), self.by_until(each.done)
        return _row(each.type, each.method, each.url, self.frame(each.frame) if each.frame else 0, self.ms(each.sent),
                    response, None if response is None else each.status, done, None if done is None else each.error,
                    messages, each.redirects or None)

    def animation(self, read, entry):
        at, element, kind, *timing = entry
        return _row(self.frame(read["frame"]), element, _known(read, element)[0], kind, self.ms(at / 1000), *timing)

    def heard(self, entry):
        shown = {"at": self.ms, "opened": self.ms, "closed": self.ms, "frame": self.frame}
        return {key: shown[key](value) if key in shown else value for key, value in entry.items() if value is not None}

    def lost(self, read):
        return ("the page changed too often for the recorder's ring: changes in frame %d before %d ms are missing"
                % (self.frame(read["frame"]), read["complete"] - self._began * 1000))

    def listed(self):
        listed = []
        for place, frame_id in enumerate(self._named):  # naming a parent adds it to the list
            frame = self._frames.get(frame_id) or Frame()
            listed.append(_filled(url=frame.url, parent=self.frame(frame.parent) if place and frame.parent else None,
                                  cross=self._site(frame_id) != self._site(self._named[0]) or None, ad=frame.ad,
                                  gone=frame.gone or None))
        return listed

    def _site(self, frame_id):
        seen = []
        while (frame := self._frames.get(frame_id)) and frame.site is None and frame_id not in seen:
            seen.append(frame_id)
            frame_id = frame.parent
        return frame and frame.site

    def changes(self, reads):
        began, groups, entries = self._began * 1000, [], []
        for read in reads:
            changed, read_at = self._changed(read), read["at"] * 1000
            if not changed and not self.during(read_at):
                continue
            buckets = collections.Counter(bucket for each in changed for bucket in each.buckets(began))
            group = _filled(frame=self.frame(read["frame"]), doc=read["token"],
                            read=round(read_at - began) if read_at < self._until * 1000 else None,
                            per_50ms=[buckets[at] for at in range(max(buckets, default=-1) + 1)])
            groups.append(group)
            entries += [(group, each) for each in changed if each.into is None]
        entries.sort(key=lambda entry: entry[1].times[0])
        for group, each in self.capped("elements", entries, ELEMENTS_MOST):
            kinds = _place(each.kinds, group.setdefault("kinds", [])) if each.kinds else None
            group.setdefault("elements", []).append(each.row(began, kinds))
        return groups

    def _changed(self, read):
        events, names, heard = read["events"], KINDS + read["names"], {}
        for time, element, kind in zip(events[::3], events[1::3], events[2::3]):
            if self.during(time):
                heard.setdefault(element, []).append((time, kind))
        changed = {element: _Element(element, _known(read, element), changes, names)
                   for element, changes in heard.items()}
        # Later ids first: an element is numbered before what goes in it.
        for _, each in sorted(changed.items(), reverse=True):
            each.fold(changed.get(each.parent))
        return list(changed.values())


class _Element:
    def __init__(self, element, known, changes, names):
        self.id = element
        self.tag, self.parent, self.size = known
        self.times, kinds = zip(*changes)
        self.unshown = sum(kind >= UNSHOWN for kind in kinds)
        kinds = [kind % UNSHOWN for kind in kinds]
        self.added, self.removed, self.style = kinds.count(ADDED), kinds.count(REMOVED), kinds.count(STYLE)
        self.kinds = list(dict.fromkeys(names[kind] for kind in kinds if kind not in (ADDED, REMOVED, STYLE)))
        self.into, self.folded, self.built = None, 0, 0

    def fold(self, outer):
        if (outer is None or not outer.added or self.added != 1 or self.removed or self.style
                or self.kinds not in ([], ["children"])):
            return
        while outer.into is not None:
            outer = outer.into
        self.into = outer
        outer.folded += 1 + self.folded
        outer.built = max(outer.built, self.built, self.times[-1])

    def buckets(self, began):
        return {int((time - began) // BUCKET) for time in self.times if time - began < BUCKET * BUCKETS_MOST}

    def row(self, began, kinds):
        gaps = [later - earlier for earlier, later in zip(self.times, self.times[1:])]
        how = " and ".join(word for word in ("added", "removed") if getattr(self, word))
        return _row(self.id, self.tag, how or "changed", kinds, self.style, round(self.times[0] - began),
                    round(self.times[-1] - began), len(self.times),
                    [round(min(gaps)), round(statistics.median(gaps))] if gaps else None,
                    max(self.size if how else 0, self.folded) or None,
                    round(self.built - began) if self.folded else None, self.unshown or None)
