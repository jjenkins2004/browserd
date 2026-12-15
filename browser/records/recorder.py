"""What a tab's page does after each action step, heard on a connection of the recorder's own, for the page field of
the step's line in the session's log (record.Call.step holds the line until the step's Recording closes).

A Recorder is one tab's thread. It follows the tab's frames (cross-site ones too, each on a session of its own),
requests, navigations, dialogs, downloads and the tabs the page opens, and runs world.js in an isolated world of its own
in every frame, whose ring of the page's changes it reads every READ_EVERY seconds while a recording is open, and as
each closes. README.md, "Agent Gotchas & Invariants", says what it never sends a page.
"""

import json
import os
import queue
import threading
import time
import typing

from ..chrome import cdp
from ..protocol.ws import WebSocketError
from . import recording as recordings
from .recording import Frame, Navigation, Recording, Request, cut, site

WORLD = "browserd-recorder"  # the isolated world's name, in every frame
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "world.js"), encoding="utf-8") as _handle:
    SOURCE = _handle.read()
AFTER = 10.0  # seconds a recording runs on after its step ends, unless the next action step starts first
POLL = 0.1  # seconds the thread waits for an event before it looks at what steps told it and what has run out
# Seconds between reads of the frames' worlds while a recording is open or not yet written. A read sent once a document
# has begun to go reaches the next one, so that document's last changes before it went are lost: up to this long.
READ_EVERY = 0.25
READ_WAIT = 3.0  # seconds a frame has to answer a read, a frame's session its setup, and Chrome the window's state
# Seconds a closed recording waits for a dialog open in the tab's own frames, which holds their reads, before it is
# written without their changes.
DIALOG_HOLD = 10.0
REQUESTS_HELD = 2000  # requests in flight followed at once; past it the oldest are let go
NAVIGATIONS_HELD = 300
STOP_WAIT = 3.0  # seconds stop waits for the thread to write its recordings' lines
# Page.lifecycleEvent's names, as a Navigation's times: init is when a new document commits; commit comes only for a
# frame's first, empty document.
LIFECYCLE = {"init": "commit", "commit": "commit", "DOMContentLoaded": "dom", "load": "load",
             "firstContentfulPaint": "paint"}
GONE = "Cannot find context"  # how Chrome refuses a world's context once its document is gone
STOPPED = ("the recorder stopped with the tab's process: the tab closed, its session paused, queue_cancel stopped it, "
           "or the server stopped")


class _Gone(Exception):
    """The tab itself is gone."""


class Recorder(threading.Thread):
    """One tab's recorder. open gives each action step a Recording as the step begins, closing the one before; ended
    says when the step ended. The thread closes a Recording AFTER seconds after that unless the next open does first,
    reads the page's changes, and builds its page, which writes its line. Only open, ended and stop are called from
    other threads."""

    def __init__(self, target, connect):
        """
        Args:
            target (str): the tab's target id, also its main frame's id.
            connect (callable): opens a proven connection to the tab's Chrome, a cdp.Browser.
        """
        super().__init__(daemon=True)
        self._target, self._connect = target, connect
        self._told = queue.SimpleQueue()  # ("open" or "ended", Recording, time) from the steps' thread
        self._stopping = threading.Event()
        self._lock = threading.Lock()  # between open and the thread's end
        self._why = None  # why the thread ended, once it has, so open closes a Recording at once
        self._browser = typing.cast(cdp.Browser, None)  # run's, before anything else uses it
        self._main = None  # the session on the tab
        self._attached = None  # when the recorder began hearing the tab
        self._known = set()  # targets there before the recorder, which no recording counts as opened by the page
        self._frames = {}  # frame id -> recording.Frame
        self._contexts = {}  # frame id -> the context id of its world
        self._requests = {}  # request id -> recording.Request, while in flight
        self._navigations = {}  # loader id -> recording.Navigation, the newest NAVIGATIONS_HELD
        self._latest = {}  # frame id -> its newest new-document Navigation
        self._dialogs = {}  # session -> the dialog open on it
        self._popups = {}  # target id -> the open recording's entry of a tab the page opened
        self._offset = None  # seconds since the epoch less Chrome's monotonic seconds
        self._exact = False  # _offset is a request's own, not a guess from when events were heard
        self._open = None  # the Recording open now
        self._closing = []  # closed Recordings not yet read and written
        self._reads = {}  # (frame id, document token) -> that document's reads, joined
        self._read_to = {}  # frame id -> (token, next) of its last read, which the next read of that document follows
        self._next_read = 0.0  # when the frames' worlds are read next

    def open(self, began):
        """A Recording of the action step that began at began, in seconds since the epoch."""
        recording = Recording(began)
        with self._lock:
            if self._why is None:
                self._told.put(("open", recording, began))
                return recording
        recording.until, recording.by = began, "end"
        recording.notes.append(self._why)
        recording.page.set_result(recordings.page(recording, self._target, {}, []))
        return recording

    def ended(self, recording, at):
        """Tell the thread recording's step ended at at, from which its AFTER seconds run."""
        self._told.put(("ended", recording, at))

    def stop(self, wait=True):
        """End the thread, closing its recordings, and given wait, wait up to STOP_WAIT for it to write their lines."""
        self._stopping.set()
        if wait and self.is_alive() and threading.current_thread() is not self:
            self.join(STOP_WAIT)

    def run(self):
        why = "the recorder stopped on a fault of its own"
        try:
            self._browser = self._connect()
            self._attach()
            while not self._stopping.is_set():
                self._heed()
                event = self._browser.next_event(POLL)
                self._heed()  # what a step told it before the event came goes first
                if event is not None:
                    self._hear(event)
                self._due(time.time())
            why = STOPPED
        except _Gone as exc:
            why = str(exc)
        except (cdp.CdpError, WebSocketError, OSError) as exc:
            why = "the recorder lost the tab: %s" % exc
        finally:
            self._end(why)

    def _attach(self):
        browser = self._browser
        self._known = {info["targetId"] for info in browser.call("Target.getTargets")["targetInfos"]}
        self._main = browser.call("Target.attachToTarget", targetId=self._target, flatten=True)["sessionId"]
        browser.call("Target.setDiscoverTargets", discover=True)  # the tabs the page opens
        self._setup(self._main)
        self._attached = time.time()

    def _setup(self, session, wait=None):
        """Hear a session's frames: their navigations, requests and dialogs, their world, and the cross-site frames
        inside them, each on a session of its own."""
        call = self._browser.call
        call("Page.enable", session, wait)
        call("Page.setLifecycleEventsEnabled", session, wait, enabled=True)
        # No request or response bodies kept for this connection, and no post data in its events.
        call("Network.enable", session, wait, maxTotalBufferSize=0, maxResourceBufferSize=0, maxPostDataSize=0)
        call("Page.addScriptToEvaluateOnNewDocument", session, wait, source=SOURCE, worldName=WORLD,
             runImmediately=True)
        # Not waitForDebuggerOnStart: a frame would then wait on this thread to load. So a new cross-site frame's first
        # requests can come before its session is heard.
        call("Target.setAutoAttach", session, wait, autoAttach=True, waitForDebuggerOnStart=False, flatten=True,
             filter=[{"type": "iframe"}])
        self._tree(call("Page.getFrameTree", session, wait)["frameTree"], session)

    def _tree(self, tree, session):
        self._learn(tree["frame"], session)
        for child in tree.get("childFrames", []):
            self._tree(child, session)

    def _learn(self, frame, session):
        """Take what a Page.Frame says of a frame, reached through session."""
        known = self._frame(frame["id"])
        known.parent = frame.get("parentId") or known.parent
        known.url = cut(frame.get("url"))
        known.site = site(frame.get("url"), frame.get("domainAndRegistry"))
        ad = frame.get("adFrameStatus", {}).get("adFrameType")
        known.ad = ad if ad and ad != "none" else None
        known.session, known.gone = session, False

    def _frame(self, frame_id):
        known = self._frames.get(frame_id)
        if known is None:
            known = self._frames[frame_id] = Frame()
        return known

    def _heed(self):
        """Act on what the steps' thread told it, in order."""
        while True:
            try:
                told, recording, at = self._told.get_nowait()
            except queue.Empty:
                return
            if told == "open":
                self._opened(recording)
            else:
                recording.ended = at

    def _opened(self, recording):
        if self._open is not None:
            self._close(self._open, recording.began, "step")
        recording.visibility = [entry for (frame, _), read in self._reads.items() if frame == self._target
                                for entry in read["visibility"]]
        if not self._closing:  # no recording still needs them: the next reads start again from this one's step
            self._reads.clear()
            self._read_to.clear()
            self._frames = {key: frame for key, frame in self._frames.items() if not frame.gone}
            self._contexts = {key: context for key, context in self._contexts.items() if key in self._frames}
        self._open, self._popups = recording, {}
        if self._attached is None:
            recording.notes.append("the recorder never heard the tab")
            return
        if self._attached > recording.began:
            recording.notes.append("the recorder heard the tab only from %d ms after the step began"
                                   % ((self._attached - recording.began) * 1000))
        try:
            bounds = self._browser.call("Browser.getWindowForTarget", wait=READ_WAIT, targetId=self._target)["bounds"]
            recording.window = bounds.get("windowState")
        except (cdp.CdpError, WebSocketError, OSError) as exc:
            recording.notes.append("could not read the window's state: %s" % exc)
        recording.requests.update(self._requests)
        recording.navigations.extend(each for each in self._latest.values() if not each.ended())

    def _due(self, now):
        """Close the open recording once AFTER seconds have passed since its step ended, write those whose reads can be
        taken, and read the frames' worlds every READ_EVERY seconds while any recording is open or unwritten."""
        recording = self._open
        if recording is not None and recording.ended is not None and now >= recording.ended + AFTER:
            self._close(recording, recording.ended + AFTER, "time")
        for recording in list(self._closing):
            self._finish(recording, now)
        if (self._open is not None or self._closing) and now >= self._next_read:
            self._read_all(self._since())  # a failure here shows when the recording closes and reads again
            self._next_read = now + READ_EVERY

    def _close(self, recording, until, by):
        recording.until, recording.by = until, by
        if self._open is recording:
            self._open = None
        self._closing.append(recording)
        self._finish(recording, time.time())

    def _finish(self, recording, now, force=False):
        """Read the page's changes and build a closed recording's page, unless a dialog holds the page and has held it
        less than DIALOG_HOLD since the recording closed; force builds it all the same."""
        held = self._main in self._dialogs
        if held and not force and now < recording.until + DIALOG_HOLD:
            return
        self._closing.remove(recording)
        if held:
            recording.notes.append("a dialog held the page, so its changes in the tab's own frames were not read")
        if self._browser is not None:
            failed = self._read_all(self._since(recording))
            if failed:
                recording.notes.append("frames whose changes could not be read as the recording closed: %d; the first "
                                       "because %s" % (len(failed), failed[0]))
        try:
            built = recordings.page(recording, self._target, self._frames, list(self._reads.values()))
        except Exception as exc:  # a fault here must not hold back the rest of the session's log
            built = {"until": round((recording.until - recording.began) * 1000), "by": recording.by,
                     "notes": recording.notes + ["the recorder could not build this record: %r" % exc]}
        recording.page.set_result(built)

    def _since(self, recording=None):
        """The earliest step start a read must cover: the open recording's and every closed one not yet written."""
        pending = self._closing + [each for each in (recording, self._open) if each is not None]
        return min(each.began for each in pending)

    def _read_all(self, since):
        """Read every frame's world that no dialog holds and no navigation is replacing, and return why those that
        failed did."""
        failed = []
        for frame_id, frame in list(self._frames.items()):
            if frame.gone or frame.session is None or frame.session in self._dialogs or self._navigating(frame_id):
                continue
            try:
                self._read(frame_id, frame.session, since)
            except (cdp.CdpError, WebSocketError, OSError) as exc:
                failed.append(str(exc))
        return failed

    def _navigating(self, frame_id):
        """Whether a navigation that began less than READ_WAIT ago is replacing the frame's document: Chrome holds a
        read sent now until the next document commits, so the thread would wait on it."""
        navigation = self._latest.get(frame_id)
        return navigation is not None and navigation.start is not None and navigation.commit is None \
            and navigation.error is None and time.time() < navigation.start + READ_WAIT

    def _world(self, frame_id, session):
        """The context id of the world in a frame's document, kept until the document goes."""
        context = self._contexts.get(frame_id)
        if context is None:
            context = self._contexts[frame_id] = self._browser.call(
                "Page.createIsolatedWorld", session, READ_WAIT, frameId=frame_id, worldName=WORLD)["executionContextId"]
        return context

    def _read(self, frame_id, session, since):
        """Read a frame's world: the changes after the last read of the same document, or from since (seconds since
        the epoch) on, joined to that document's reads, with at, when it was last read."""
        known, start = self._read_to.get(frame_id, ("", 0))
        expression = "globalThis.browserdRecorder.read(%d, %s, %d)" % (since * 1000, json.dumps(known), start)
        for attempt in range(2):
            context = self._world(frame_id, session)
            try:
                answer = self._browser.call("Runtime.evaluate", session, READ_WAIT, expression=expression,
                                            contextId=context, returnByValue=True)
                if "exceptionDetails" in answer:
                    # A document Chrome made without running new documents' scripts, as a frame's first, empty one is:
                    # its world gets the script now.
                    answer = self._browser.call("Runtime.evaluate", session, READ_WAIT,
                                                expression="%s\n;%s" % (SOURCE, expression), contextId=context,
                                                returnByValue=True)
            except cdp.CdpError as exc:
                self._contexts.pop(frame_id, None)
                if GONE in str(exc) and not attempt:
                    continue  # its document was replaced since: the new one's world
                raise
            if "exceptionDetails" in answer:
                raise cdp.CdpError("the recorder's script failed: %s" % answer["exceptionDetails"].get("text"))
            read = answer["result"]["value"]
            read["frame"], read["at"] = frame_id, time.time()
            self._read_to[frame_id] = (read["token"], read.pop("next"))
            kept = self._reads.get((frame_id, read["token"]))
            if kept is None or read["token"] != known:
                self._reads[(frame_id, read["token"])] = read
                return
            kept["events"] += read["events"]
            kept["elements"].update(read["elements"])
            kept["complete"] = max(kept["complete"], read["complete"])
            for key in ("names", "animations", "visibility", "at"):
                kept[key] = read[key]
            return

    def _end(self, why):
        """Close every recording, the open one at once, then close the connection."""
        with self._lock:
            self._why = why
        self._heed()
        now = time.time()
        if self._open is not None:
            self._open.notes.append(why)
            self._close(self._open, now, "end")
        for recording in list(self._closing):
            self._finish(recording, now, force=True)
        if self._browser is not None:
            self._browser.close()

    def _hear(self, event):
        heard = HEARD.get(event.get("method"))
        if heard is not None:
            heard(self, event.get("params", {}), event.get("sessionId"))

    def _wall(self, timestamp):
        """Seconds since the epoch of one of Chrome's monotonic timestamps: by a request's own wall time once one has
        come, else by when events were heard, which is never before they happened."""
        guess = time.time() - timestamp
        if self._offset is None or (not self._exact and guess < self._offset):
            self._offset = guess
        return timestamp + self._offset

    def _navigation(self, loader, frame_id):
        """The navigation a loader id names, made on its first event (and then its frame's newest), and added to the
        open recording."""
        navigation = self._navigations.get(loader)
        if navigation is None:
            navigation = self._navigations[loader] = self._latest[frame_id] = Navigation(frame_id)
            if len(self._navigations) > NAVIGATIONS_HELD:
                self._navigations.pop(next(iter(self._navigations)))
        if self._open is not None and not any(each is navigation for each in self._open.navigations):
            self._open.navigations.append(navigation)
        return navigation

    def _follow(self, request_id, request):
        self._requests[request_id] = request
        if len(self._requests) > REQUESTS_HELD:
            self._requests.pop(next(iter(self._requests)))
        if self._open is not None:
            self._open.requests[request_id] = request

    # Each event's handler, given its params and the session it came on.

    def _sent(self, params, session):  # Network.requestWillBeSent
        self._offset, self._exact = params["wallTime"] - params["timestamp"], True
        request_id, asked = params["requestId"], params["request"]
        known = self._requests.get(request_id)
        if known is not None and params.get("redirectResponse"):
            known.redirects += 1
            return
        self._follow(request_id, Request(params.get("type", "Other"), asked.get("method", "GET"), cut(asked["url"]),
                                         params.get("frameId"), params["wallTime"]))
        if params.get("type") == "Document" and request_id == params.get("loaderId"):
            navigation = self._navigation(request_id, params.get("frameId"))
            navigation.start = params["wallTime"]
            navigation.url = navigation.url or cut(asked["url"])

    def _responded(self, params, session):  # Network.responseReceived
        request = self._requests.get(params["requestId"])
        if request is None:
            return
        request.response, request.status = self._wall(params["timestamp"]), params["response"].get("status")
        navigation = self._navigations.get(params["requestId"]) if params.get("type") == "Document" else None
        if navigation is not None:
            navigation.status = request.status

    def _finished(self, params, session):  # Network.loadingFinished, Network.webSocketClosed
        request = self._requests.pop(params["requestId"], None)
        if request is not None:
            request.done = self._wall(params["timestamp"])

    def _failed(self, params, session):  # Network.loadingFailed
        request = self._requests.pop(params["requestId"], None)
        if request is None:
            return
        request.done = self._wall(params["timestamp"])
        request.error = params.get("errorText") or "failed"
        if params.get("blockedReason"):
            request.error += " (blocked: %s)" % params["blockedReason"]
        navigation = self._navigations.get(params["requestId"])
        if navigation is not None:
            navigation.error = request.error

    def _socket(self, params, session):  # Network.webSocketCreated
        self._follow(params["requestId"], Request("WebSocket", "GET", cut(params["url"]), None, time.time()))

    def _handshake(self, params, session):  # Network.webSocketWillSendHandshakeRequest
        request = self._requests.get(params["requestId"])
        if request is not None:
            request.sent = params["wallTime"]

    def _shook(self, params, session):  # Network.webSocketHandshakeResponseReceived
        request = self._requests.get(params["requestId"])
        if request is not None:
            request.response, request.status = self._wall(params["timestamp"]), params["response"].get("status")

    def _message(self, params, session):  # Network.webSocketFrameReceived, Network.eventSourceMessageReceived
        request_id = params["requestId"]
        if self._open is not None and request_id in self._open.requests:
            self._open.messages[request_id] = self._open.messages.get(request_id, 0) + 1

    def _frame_attached(self, params, session):  # Page.frameAttached
        frame = self._frame(params["frameId"])
        frame.parent, frame.session, frame.gone = params.get("parentFrameId"), session, False

    def _frame_detached(self, params, session):  # Page.frameDetached
        frame = self._frames.get(params["frameId"])
        self._contexts.pop(params["frameId"], None)
        if frame is None:
            return
        if params.get("reason") == "swap":  # it goes on in a process, and a session, of its own
            if frame.session == session:  # not yet heard on that session, whose events can come first
                frame.session = None
            return
        frame.gone = True
        self._latest.pop(params["frameId"], None)

    def _navigated(self, params, session):  # Page.frameNavigated
        frame = params["frame"]
        self._learn(frame, session)
        self._contexts.pop(frame["id"], None)
        self._orphan(frame["id"])
        navigation = self._navigation(frame.get("loaderId") or frame["id"], frame["id"])
        navigation.url = cut(frame.get("url"))
        if navigation.commit is None:
            navigation.commit = time.time()

    def _orphan(self, frame_id):
        """Mark gone the frames inside a frame whose document was replaced, which Chrome need not say detached."""
        for child_id, child in self._frames.items():
            if child.parent == frame_id and not child.gone:
                child.gone = True
                self._orphan(child_id)

    def _moved(self, params, session):  # Page.navigatedWithinDocument
        self._frame(params["frameId"]).url = cut(params["url"])
        if self._open is not None:
            navigation = Navigation(params["frameId"], cut(params["url"]), params.get("navigationType") or "other")
            navigation.start = time.time()
            self._open.navigations.append(navigation)

    def _starting(self, params, session):  # Page.frameStartedNavigating
        if params.get("navigationType") == "sameDocument":
            return
        navigation = self._navigation(params.get("loaderId") or params["frameId"], params["frameId"])
        if navigation.start is None:
            navigation.start = time.time()
        navigation.url = navigation.url or cut(params.get("url"))

    def _lifecycle(self, params, session):  # Page.lifecycleEvent
        key = LIFECYCLE.get(params["name"])
        if key is None:
            return
        navigation = self._navigation(params["loaderId"], params["frameId"])
        if getattr(navigation, key) is None:
            setattr(navigation, key, self._wall(params["timestamp"]))
        if key == "dom":
            # The document's request is done by now, though where it finished may be a session not heard yet, as a
            # cross-site frame's: so later recordings do not count it in flight.
            self._requests.pop(params["loaderId"], None)
        elif key == "load":
            self._next_read = 0.0  # read the new document now, before a next navigation can replace it unread

    def _dialog_opened(self, params, session):  # Page.javascriptDialogOpening
        dialog = self._dialogs[session] = {"type": params.get("type"), "opened": time.time(), "closed": None}
        if self._open is not None:
            self._open.dialogs.append(dialog)

    def _dialog_closed(self, params, session):  # Page.javascriptDialogClosed
        dialog = self._dialogs.pop(session, None)
        if dialog is not None:
            dialog["closed"] = time.time()

    def _download(self, params, session):  # Page.downloadWillBegin
        if self._open is not None:
            self._open.downloads.append({"at": time.time(), "frame": params.get("frameId"),
                                         "url": cut(params.get("url"))})

    def _target_attached(self, params, session):  # Target.attachedToTarget
        if session is None or params.get("targetInfo", {}).get("type") != "iframe":
            return  # the browser's own word on the recorder's attach to the tab
        try:
            self._setup(params["sessionId"], READ_WAIT)
        except cdp.CdpError:
            pass  # a frame gone before it could be heard

    def _target_detached(self, params, session):  # Target.detachedFromTarget
        if params.get("sessionId") == self._main:
            raise _Gone("the recorder lost the tab: it closed")
        for frame in self._frames.values():
            if frame.session == params.get("sessionId"):
                frame.session = None
        self._dialogs.pop(params.get("sessionId"), None)

    def _target_created(self, params, session):  # Target.targetCreated
        info = params["targetInfo"]
        if info["targetId"] in self._known or info.get("openerId") != self._target or info.get("type") != "page":
            return
        self._known.add(info["targetId"])
        if self._open is not None:
            entry = self._popups[info["targetId"]] = {"at": time.time(), "url": cut(info.get("url")),
                                                      "frame": info.get("openerFrameId")}
            self._open.tabs.append(entry)

    def _target_changed(self, params, session):  # Target.targetInfoChanged
        entry = self._popups.get(params["targetInfo"]["targetId"])
        if entry is not None:
            entry["url"] = cut(params["targetInfo"].get("url"))

    def _target_destroyed(self, params, session):  # Target.targetDestroyed
        if params.get("targetId") == self._target:
            raise _Gone("the recorder lost the tab: it closed")


HEARD = {
    "Network.requestWillBeSent": Recorder._sent, "Network.responseReceived": Recorder._responded,
    "Network.loadingFinished": Recorder._finished, "Network.loadingFailed": Recorder._failed,
    "Network.webSocketCreated": Recorder._socket, "Network.webSocketWillSendHandshakeRequest": Recorder._handshake,
    "Network.webSocketHandshakeResponseReceived": Recorder._shook, "Network.webSocketClosed": Recorder._finished,
    "Network.webSocketFrameReceived": Recorder._message, "Network.eventSourceMessageReceived": Recorder._message,
    "Page.frameAttached": Recorder._frame_attached, "Page.frameDetached": Recorder._frame_detached,
    "Page.frameNavigated": Recorder._navigated, "Page.navigatedWithinDocument": Recorder._moved,
    "Page.frameStartedNavigating": Recorder._starting, "Page.lifecycleEvent": Recorder._lifecycle,
    "Page.javascriptDialogOpening": Recorder._dialog_opened, "Page.javascriptDialogClosed": Recorder._dialog_closed,
    "Page.downloadWillBegin": Recorder._download,
    "Target.attachedToTarget": Recorder._target_attached, "Target.detachedFromTarget": Recorder._target_detached,
    "Target.targetCreated": Recorder._target_created, "Target.targetInfoChanged": Recorder._target_changed,
    "Target.targetDestroyed": Recorder._target_destroyed,
}
