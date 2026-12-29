"""What a tab's page does after each action step, heard on a connection of the recorder's own, for the page field of
the step's line in the session's log (record.Call.step holds the line until the step's Recording closes).

A Recorder is one tab's thread. It follows the tab's frames (cross-site ones too, each on a session of its own),
requests, navigations, dialogs, downloads and the tabs the page opens, attaching to one opened before the step's wait
ends until it ends, and runs world.js in an isolated world of its own in every frame, whose ring of the page's changes
it reads every READ_EVERY seconds while a recording is open, and as each closes. It also feeds each action step's
settle.Settling, and while the step waits (settle), reads every SETTLE_READ_EVERY seconds and has it judge. README.md,
"Agent Gotchas & Invariants", says what it never sends a page.
"""

import concurrent.futures
import json
import os
import queue
import threading
import time
import typing

from ..chrome import cdp
from ..protocol.ws import WebSocketError
from . import recording as recordings
from . import settle
from .recording import Frame, Navigation, Recording, Request, cut, site

WORLD = "browserd-recorder"  # the isolated world's name, in every frame
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "world.js"), encoding="utf-8") as _handle:
    SOURCE = _handle.read()
AFTER = 10.0  # seconds a recording runs on after its step ends, unless the next action step starts first
# Seconds the thread waits for an event while no recording is open, before it looks at what steps told it and what has
# run out.
POLL = 0.1
# Seconds between reads of the frames' worlds while a recording is open or not yet written. A read sent once a document
# has begun to go reaches the next one, so that document's last changes before it went are lost: up to this long.
READ_EVERY = 0.25
# Seconds between reads while a step waits for the page to settle, and the most the thread waits for an event while a
# recording is open, so a wait starts soon after its step acts: the wait's settle.QUIET needs a fresher view.
SETTLE_READ_EVERY = 0.02
READ_WAIT = 3.0  # seconds a frame has to answer a read, a frame's session its setup, and Chrome the window's state
# Seconds an opened tab's document has to say whether it has loaded, and the least its setup is given. Chrome holds the
# question while the document is being replaced (README.md, "A document cannot be read once its navigation has begun"),
# and the next one's events then say when it loads.
FOLLOW_WAIT = 0.25
# Whether the focus is in a frame, which the wait takes as the step having acted in one: the main frame's focused
# element, followed into open shadow roots, is a frame. Read in the recorder's world, which shares the page's DOM.
FRAMED = ("(() => { let el = document.activeElement; "
          "while (el && el.shadowRoot && el.shadowRoot.activeElement) el = el.shadowRoot.activeElement; "
          "return !!el && (el.localName === 'iframe' || el.localName === 'frame'); })()")
# Seconds a closed recording waits for a dialog open in the tab's own frames, which holds their reads, before it is
# written without their changes.
DIALOG_HOLD = 10.0
REQUESTS_HELD = 2000  # requests in flight followed at once; past it the oldest are let go
NAVIGATIONS_HELD = 300
UNFOLLOWED = "not followed to its end"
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
    """One tab's recorder. open gives each action step a Recording as the step begins, closing the one before; settle
    waits, once the step has acted, for the page to settle from it; ended says when the step ended. The thread closes a
    Recording AFTER seconds after that unless the next open does first, reads the page's changes, and builds its page,
    which writes its line. Only open, settle, ended and stop are called from other threads."""

    def __init__(self, target, connect):
        """
        Args:
            target (str): the tab's target id, also its main frame's id.
            connect (callable): opens a proven connection to the tab's Chrome, a cdp.Browser.
        """
        super().__init__(daemon=True)
        self._target, self._connect = target, connect
        # ("open", "ended" or "settle", Recording, its time, or for settle what settle passes on) from the steps' thread
        self._told = queue.SimpleQueue()
        self._stopping = threading.Event()
        self._lock = threading.Lock()  # between open and the thread's end
        self._why = None  # why the thread ended, once it has, so open closes a Recording at once
        self._browser = typing.cast(cdp.Browser, None)  # run's, before anything else uses it
        self._main = None  # the session on the tab
        self._attached = None  # when the recorder began hearing the tab
        self._known = set()  # targets there before the recorder, which no recording counts as opened by the page
        self._web_workers = set()
        self._frames = {}  # frame id -> recording.Frame
        self._contexts = {}  # frame id -> the context id of its world
        self._requests = {}  # request id -> recording.Request, while in flight and Chrome will say how it ends
        self._navigations = {}  # loader id -> recording.Navigation, the newest NAVIGATIONS_HELD
        self._latest = {}  # frame id -> its newest new-document Navigation
        self._dialogs = {}  # session -> the dialog open on it
        self._popups = {}  # target id -> the open recording's entry of a tab the page opened
        self._followed = {}  # target id -> the session of a tab the page opened that the open step's wait follows
        self._offset = None  # seconds since the epoch less Chrome's monotonic seconds
        self._exact = False  # _offset is a request's own, not a guess from when events were heard
        self._open = None  # the Recording open now
        self._closing = []  # closed Recordings not yet read and written
        self._reads = {}  # (frame id, document token) -> that document's reads, joined
        self._read_to = {}  # frame id -> (token, next) of its last read, which the next read of that document follows
        self._next_read = 0.0  # when the frames' worlds are read next
        self._settling = None  # the open recording's settle.Settling
        self._waiting = None  # (Recording, cancelled, Future) while its step waits for the page to settle
        # hash() of the main frame's url, query and fragment included, so no url is kept (README.md, "No page data"): as
        # last heard, and as the open recording's step began
        self._url_heard = self._url_before = None
        # When the last read while a step waits, that no frame was too late for, began: what came before it has all been
        # heard.
        self._covered = 0.0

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

    def settle(self, recording, acted, cancelled=None):
        """Wait until the page has settled from an action step, as settle.Settling judges, and return (its
        settle.Settled, url): url is the main frame's url once the wait ends, when it has changed since the step began,
        for the step's reply, and kept nowhere. A recorder that has stopped answers at once, with by "end".

        Args:
            recording (Recording): the step's, from open.
            acted (float): when the step's action ended, in seconds since the epoch.
            cancelled (threading.Event | None): set by queue_cancel; the wait then ends with by "cancel".
        """
        waited = concurrent.futures.Future()
        with self._lock:
            told = self._why is None
            if told:
                self._told.put(("settle", recording, (acted, cancelled, waited)))
        # The thread answers every wait it is told of: at its end, if not before.
        return waited.result() if told else (settle.Settled("end", None, self._why), None)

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
                event = self._browser.next_event(self._idle(time.time()))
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
        browser.call("Target.setDiscoverTargets", discover=True)  # the tabs the page opens, and web workers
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
        if known.document != frame["loaderId"]:
            self._drop_document(frame["id"])
            known.document = frame["loaderId"]
        known.parent = frame.get("parentId") or known.parent
        known.url = cut(frame.get("url"))
        known.site = site(frame.get("url"), frame.get("domainAndRegistry"))
        ad = frame.get("adFrameStatus", {}).get("adFrameType")
        known.ad = ad if ad and ad != "none" else None
        known.session, known.gone = session, False
        if frame["id"] == self._target:
            self._url_heard = hash(frame.get("url", "") + frame.get("urlFragment", ""))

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
            elif told == "settle":
                self._start_settling(recording, *at)
            else:
                recording.ended = at

    def _opened(self, recording):
        if self._open is not None:
            self._close(self._open, recording.began, "step")
        self._unfollow()
        recording.visibility = [entry for (frame, _), read in self._reads.items() if frame == self._target
                                for entry in read["visibility"]]
        if not self._closing:  # no recording still needs them: the next reads start again from this one's step
            self._reads.clear()
            self._read_to.clear()
            self._frames = {key: frame for key, frame in self._frames.items() if not frame.gone}
            self._contexts = {key: context for key, context in self._contexts.items() if key in self._frames}
        self._open, self._popups, self._url_before = recording, {}, self._url_heard
        self._settling = settle.Settling(recording.began * 1000)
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

    def _idle(self, now):
        """Seconds the thread waits for an event: SETTLE_READ_EVERY while a recording is open, and while a step waits,
        no later than its next read."""
        if self._waiting is not None:
            return max(0.0, min(SETTLE_READ_EVERY, self._next_read - now))
        return SETTLE_READ_EVERY if self._open is not None else POLL

    def _due(self, now):
        """Close the open recording once AFTER seconds have passed since its step ended, write those whose reads can be
        taken, and read the frames' worlds every READ_EVERY seconds while any recording is open or unwritten, every
        SETTLE_READ_EVERY while a step waits, which is then judged."""
        recording = self._open
        if recording is not None and recording.ended is not None and now >= recording.ended + AFTER:
            self._close(recording, recording.ended + AFTER, "time")
        for recording in list(self._closing):
            self._finish(recording, now)
        if (self._open is not None or self._closing) and now >= self._next_read:
            if self._waiting is not None:
                self._settle_read(now)
            else:
                self._read_all(self._since())  # a failure here shows when the recording closes and reads again
                self._next_read = now + READ_EVERY

    def _settle_read(self, now):
        """Read every frame for the step that waits, no read past its wait's cap, hear what Chrome sent before the
        reads, and judge. What has been read and heard covers the time up to now only once no frame was too late to
        answer and no new one was put off: a frame whose read fails at once, as one Chrome has dropped, holds nothing
        back."""
        cap = (typing.cast(float, typing.cast(settle.Settling, self._settling).acted) + settle.CAP) / 1000
        failed = self._read_all(self._since(), cap)  # a frame that fails to answer is read again next time
        left = cap - time.time()
        answered = not any(isinstance(each, cdp.Late) for each in failed) and left > 0
        if answered:
            try:
                # Chrome answers a call after the events it sent before: the reads' answers do that too, but no frame
                # may have been read.
                self._browser.call("Target.getTargetInfo", wait=min(READ_WAIT, left), targetId=self._target)
            except cdp.Late:
                answered = False  # judged again after the next read; the cap still ends the wait
        if self._drain(cap) and answered:
            self._covered = now
        self._next_read = now + SETTLE_READ_EVERY
        self._judge(time.time())

    def _drain(self, until):
        """Hear the events kept while calls waited for their answers, but after until (seconds since the epoch) put off
        new cross-site frames, each of which takes READ_WAIT if it does not answer; whether none was put off."""
        put_off = []
        while (event := self._browser.next_event(0)) is not None:
            if event.get("method") == "Target.attachedToTarget" and time.time() >= until:
                put_off.append(event)
            else:
                self._hear(event)
        self._browser.put_back(put_off)
        return not put_off

    def _start_settling(self, recording, acted, cancelled, waited):
        """A step has acted and waits for the page to settle: start its Settling, which judges after each read from
        now on."""
        if self._why is not None:  # the thread is ending
            waited.set_result((settle.Settled("end", None, self._why), None))
            return
        # Waiting first, so _end answers the step should the connection go meanwhile.
        self._waiting, self._covered, self._next_read = (recording, cancelled, waited), 0.0, 0.0
        typing.cast(settle.Settling, self._settling).start(acted * 1000, self._framed())

    def _framed(self):
        """Whether the focus is in a frame (FRAMED), read in the main frame's world; not when the frame cannot be
        read now."""
        frame = self._frames.get(self._target)
        if frame is None or frame.session is None or frame.session in self._dialogs or self._navigating(self._target):
            return False
        try:
            answer = self._browser.call("Runtime.evaluate", frame.session, READ_WAIT, expression=FRAMED,
                                        contextId=self._world(self._target, frame.session), returnByValue=True)
        except cdp.CdpError:
            return False  # its document went as the step navigated it
        return answer.get("result", {}).get("value") is True

    def _judge(self, now):
        """Have the waiting step's Settling judge what has been read and heard, and answer the step once it has a
        verdict, or as soon as queue_cancel has stopped its run."""
        _, cancelled, _ = typing.cast(tuple, self._waiting)
        settling = typing.cast(settle.Settling, self._settling)
        if cancelled is not None and cancelled.is_set():
            self._settled(settling.cancel(now * 1000))
            return
        verdict = settling.judge(self._covered * 1000, now * 1000)
        if verdict is not None:
            self._settled(verdict)

    def _settled(self, verdict):
        """Give the waiting step its verdict, and its recording too, with the main frame's url if it changed since the
        step began."""
        recording, _, waited = typing.cast(tuple, self._waiting)
        url = None
        if self._url_heard != self._url_before:
            try:
                url = self._browser.call("Target.getTargetInfo", wait=READ_WAIT, targetId=self._target)[
                    "targetInfo"].get("url")
            except (cdp.CdpError, WebSocketError, OSError):
                pass  # the tab closed, or the connection did: the reply names no url
        self._waiting = None
        recording.settled = verdict
        self._unfollow()
        waited.set_result((verdict, url))

    def _close(self, recording, until, by):
        recording.until, recording.by = until, by
        if self._open is recording:
            self._open, self._settling = None, None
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

    def _read_all(self, since, until=None):
        """Read every frame's world that no dialog holds and no navigation is replacing, each given READ_WAIT to answer,
        none past until (seconds since the epoch), and return the errors of those that failed."""
        failed = []
        for frame_id, frame in list(self._frames.items()):
            if frame.gone or frame.session is None or frame.session in self._dialogs or self._navigating(frame_id):
                continue
            wait = READ_WAIT if until is None else min(READ_WAIT, until - time.time())
            if wait <= 0:
                break
            try:
                self._read(frame_id, frame.session, since, wait)
            except (cdp.CdpError, WebSocketError, OSError) as exc:
                failed.append(exc)
        return failed

    def _navigating(self, frame_id):
        """Whether a navigation that began less than READ_WAIT ago is replacing the frame's document: Chrome holds a
        read sent now until the next document commits, so the thread would wait on it."""
        navigation = self._latest.get(frame_id)
        return navigation is not None and navigation.start is not None and navigation.commit is None \
            and navigation.error is None and time.time() < navigation.start + READ_WAIT

    def _world(self, frame_id, session, wait=READ_WAIT):
        """The context id of the world in a frame's document, kept until the document goes."""
        context = self._contexts.get(frame_id)
        if context is None:
            context = self._contexts[frame_id] = self._browser.call(
                "Page.createIsolatedWorld", session, wait, frameId=frame_id, worldName=WORLD)["executionContextId"]
        return context

    def _read(self, frame_id, session, since, wait=READ_WAIT):
        """Read a frame's world: the changes after the last read of the same document, or from since (seconds since
        the epoch) on, joined to that document's reads, with at, when it was last read; and hand the open recording's
        Settling what is new. Each call may take wait seconds."""
        known, start = self._read_to.get(frame_id, ("", 0))
        expression = "globalThis.browserdRecorder.read(%d, %s, %d)" % (since * 1000, json.dumps(known), start)
        for attempt in range(2):
            context = self._world(frame_id, session, wait)
            try:
                answer = self._browser.call("Runtime.evaluate", session, wait, expression=expression,
                                            contextId=context, returnByValue=True)
                if "exceptionDetails" in answer:
                    # A document Chrome made without running new documents' scripts, as a frame's first, empty one is:
                    # its world gets the script now.
                    answer = self._browser.call("Runtime.evaluate", session, wait,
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
            if self._settling is not None:
                document = (frame_id, read["token"])
                own = session == self._main or session in self._followed.values()
                self._settling.changed(document, not own, read["events"])
                self._settling.animated(document, read["animations"])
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
        if self._waiting is not None:
            self._settled(settle.Settled("end", None, why))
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
            self._over(next(iter(self._requests)), time.time(), UNFOLLOWED)
        if self._open is not None:
            self._open.requests[request_id] = request

    def _over(self, request_id, at, error=None):
        if self._settling is not None:
            self._settling.finished(request_id, at * 1000)
        request = self._requests.pop(request_id, None)
        if request is not None:
            request.done, request.error = at, error
        return request

    def _drop(self, chosen):
        for request_id in [key for key, request in self._requests.items() if chosen(request)]:
            self._over(request_id, time.time(), UNFOLLOWED)

    def _drop_document(self, frame_id):
        frame = self._frames[frame_id]
        document, frame.document = frame.document, None
        if document is not None:
            self._drop(lambda request: request.document == document)
        for child_id, child in self._frames.items():  # Chrome need not say they are detached
            if child.parent == frame_id and not child.gone:
                child.gone = True
                self._drop_frame(child_id)

    def _drop_frame(self, frame_id):
        self._latest.pop(frame_id, None)
        self._drop(lambda request: request.frame == frame_id)
        if frame_id in self._frames:  # a followed tab's is not until its first document commits
            self._drop_document(frame_id)

    # Each event's handler, given its params and the session it came on.

    def _sent(self, params, session):  # Network.requestWillBeSent
        self._offset, self._exact = params["wallTime"] - params["timestamp"], True
        request_id, asked = params["requestId"], params["request"]
        kind = params.get("type", "Other")
        nav = kind == "Document" and request_id == params.get("loaderId")  # a navigation's document request
        frame_id = params.get("frameId")
        if self._settling is not None:
            # hash() tells the url, query included, from others without keeping it: README.md, "No page data".
            main = frame_id if self._main_frame(frame_id) else None
            self._settling.sent(request_id, kind, main, nav, hash(asked["url"]), params["wallTime"] * 1000,
                                bool(params.get("redirectResponse")))
        known = self._requests.get(request_id)
        if known is not None and params.get("redirectResponse"):
            known.redirects += 1
            return
        # A worker's or a worklet's script names no document.
        document = params.get("loaderId") or (self._frames[frame_id].document if frame_id in self._frames else None)
        self._follow(request_id, Request(kind, asked.get("method", "GET"), cut(asked["url"]), frame_id,
                                         params["wallTime"], document))
        # Chrome asks for a web worker's own script under the worker's target id, which it announces first, and never
        # says on the tab that it was answered.
        if request_id in self._web_workers:
            self._over(request_id, params["wallTime"], UNFOLLOWED)
        if nav:
            navigation = self._navigation(request_id, frame_id)
            navigation.start = params["wallTime"]
            navigation.url = navigation.url or cut(asked["url"])

    def _responded(self, params, session):  # Network.responseReceived
        if self._settling is not None:
            self._settling.responded(params["requestId"], self._wall(params["timestamp"]) * 1000)
        request = self._requests.get(params["requestId"])
        if request is None:
            return
        request.response, request.status = self._wall(params["timestamp"]), params["response"].get("status")
        navigation = self._navigations.get(params["requestId"]) if params.get("type") == "Document" else None
        if navigation is not None:
            navigation.status = request.status

    def _finished(self, params, session):  # Network.loadingFinished, Network.webSocketClosed
        self._over(params["requestId"], self._wall(params["timestamp"]))

    def _failed(self, params, session):  # Network.loadingFailed
        error = params.get("errorText") or "failed"
        if params.get("blockedReason"):
            error += " (blocked: %s)" % params["blockedReason"]
        request = self._over(params["requestId"], self._wall(params["timestamp"]), error)
        navigation = self._navigations.get(params["requestId"])
        if request is not None and navigation is not None:
            navigation.error = error

    def _socket(self, params, session):  # Network.webSocketCreated
        # Chrome does not say which frame opened it, so it is taken to last as long as the tab's document.
        self._follow(params["requestId"], Request("WebSocket", "GET", cut(params["url"]), None, time.time(),
                                                  self._frame(self._target).document))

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
                self._drop_document(params["frameId"])
            return
        frame.gone = True
        self._drop_frame(params["frameId"])

    def _main_frame(self, frame_id):
        """Whether the wait watches frame_id as a main frame: the tab's, or a followed tab's (_follow_tab)."""
        return frame_id == self._target or frame_id in self._followed

    def _stepped(self, frame_id, phase, disposition=None):
        """Tell the open recording's Settling of a step of a navigation of the tab's main frame, or of a followed tab's,
        heard now."""
        if self._settling is not None and self._main_frame(frame_id):
            self._settling.navigated(frame_id, phase, time.time() * 1000, disposition)

    def _requested(self, params, session):  # Page.frameRequestedNavigation
        self._stepped(params["frameId"], "requested", params.get("disposition"))

    def _stopped(self, params, session):  # Page.frameStoppedLoading
        self._stepped(params["frameId"], "stopped")

    def _navigated(self, params, session):  # Page.frameNavigated
        frame = params["frame"]
        self._stepped(frame["id"], "committed")
        self._learn(frame, session)
        self._contexts.pop(frame["id"], None)
        navigation = self._navigation(frame.get("loaderId") or frame["id"], frame["id"])
        navigation.url = cut(frame.get("url"))
        if navigation.commit is None:
            navigation.commit = time.time()

    def _moved(self, params, session):  # Page.navigatedWithinDocument
        self._stepped(params["frameId"], "samedoc")
        if params["frameId"] == self._target:
            self._url_heard = hash(params["url"])
        self._frame(params["frameId"]).url = cut(params["url"])
        if self._open is not None:
            navigation = Navigation(params["frameId"], cut(params["url"]), params.get("navigationType") or "other")
            navigation.start = time.time()
            self._open.navigations.append(navigation)

    def _starting(self, params, session):  # Page.frameStartedNavigating
        self._stepped(params["frameId"], "started")  # a move within the document too, as design1.ts has it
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
            self._stepped(params["frameId"], "dcl")
            # The document's request is done by now, though where it finished may be a session not heard yet, as a
            # cross-site frame's: so later recordings do not count it in flight, nor the wait.
            self._over(params["loaderId"], self._wall(params["timestamp"]), UNFOLLOWED)
        elif key == "load":
            self._next_read = 0.0  # read the new document now, before a next navigation can replace it unread

    def _dialog_opened(self, params, session):  # Page.javascriptDialogOpening
        dialog = self._dialogs[session] = {"type": params.get("type"), "opened": time.time(), "closed": None}
        if self._open is not None:
            self._open.dialogs.append(dialog)
        opened = [target for target, each in self._followed.items() if each == session]
        if opened:
            # It blocks that tab's page, which may then never load, and is not the step's tab's to answer.
            self._stepped(opened[0], "closed")
        elif self._settling is not None:
            self._settling.dialog(dialog["opened"] * 1000)

    def _dialog_closed(self, params, session):  # Page.javascriptDialogClosed
        dialog = self._dialogs.pop(session, None)
        if dialog is not None:
            dialog["closed"] = time.time()

    def _download(self, params, session):  # Page.downloadWillBegin
        if self._open is not None:
            self._open.downloads.append({"at": time.time(), "frame": params.get("frameId"),
                                         "url": cut(params.get("url"))})
        if self._settling is not None and params.get("frameId") == self._target:  # as design1.ts's recorder hears one
            self._settling.download(time.time() * 1000)

    def _target_attached(self, params, session):  # Target.attachedToTarget
        if session is None or params.get("targetInfo", {}).get("type") != "iframe":
            return  # the browser's own word on the recorder's attach to the tab or a tab it follows
        try:
            self._setup(params["sessionId"], READ_WAIT)
        except cdp.CdpError:
            pass  # a frame gone before it could be heard

    def _target_detached(self, params, session):  # Target.detachedFromTarget
        if params.get("sessionId") == self._main:
            raise _Gone("the recorder lost the tab: it closed")
        for frame_id, frame in self._frames.items():
            if frame.session == params.get("sessionId"):
                frame.session = None
                self._drop_document(frame_id)
        self._dialogs.pop(params.get("sessionId"), None)

    def _target_created(self, params, session):  # Target.targetCreated
        info = params["targetInfo"]
        if info.get("type") in ("worker", "shared_worker"):
            self._web_workers.add(info["targetId"])
            return
        if info["targetId"] in self._known or info.get("openerId") != self._target or info.get("type") != "page":
            return
        self._known.add(info["targetId"])
        if self._open is not None:
            entry = self._popups[info["targetId"]] = {"at": time.time(), "url": cut(info.get("url")),
                                                      "frame": info.get("openerFrameId")}
            self._open.tabs.append(entry)
        if self._settling is not None:
            self._settling.tab(time.time() * 1000)
            if self._open is not None and self._open.settled is None:
                self._follow_tab(info["targetId"])

    def _follow_tab(self, target):
        """Follow a tab the page opened before the step's wait ended, as one more main frame, until the wait ends: hear
        its frames as the tab's (_setup), and tell the Settling it opened, and whether its document has already got past
        DOMContentLoaded, as it may have before the recorder heard it."""
        settling = typing.cast(settle.Settling, self._settling)
        opened = time.time() * 1000
        try:
            session = self._browser.call("Target.attachToTarget", wait=READ_WAIT, targetId=target,
                                         flatten=True)["sessionId"]
        except cdp.CdpError:
            return  # it closed before it could be heard, so nothing holds the wait
        self._followed[target] = session
        settling.navigated(target, "opened", opened)
        # Chrome holds the setup until the tab's document commits (README.md, "Chrome holds a followed tab's setup until
        # its first real document commits"), which the wait waits for anyway: so up to CAP after the step began, the
        # earliest the wait's cap can come.
        held = max(FOLLOW_WAIT, (settling.began + settle.CAP) / 1000 - time.time())
        try:
            self._setup(session, held)
        except cdp.CdpError:
            return  # the tab did not commit in time, and the cap ends the wait
        try:
            answer = self._browser.call("Runtime.evaluate", session, FOLLOW_WAIT, returnByValue=True,
                                        expression="[location.href, document.readyState]",
                                        contextId=self._world(target, session, FOLLOW_WAIT))
        except cdp.CdpError:
            self._contexts.pop(target, None)
            return  # its first, empty document is being replaced
        href, state = answer["result"]["value"]
        if href != "about:blank" and state != "loading":
            self._stepped(target, "committed")
            self._stepped(target, "dcl")

    def _unfollow(self):
        """Stop following the tabs the page opened: the wait they held has ended."""
        for target, session in self._followed.items():
            # No event will end its navigations and requests now, so they go, lest later recordings take them as open.
            self._drop_frame(target)
            for frame in self._frames.values():
                if frame.session == session:
                    frame.session = None
            try:
                self._browser.call("Target.detachFromTarget", wait=READ_WAIT, sessionId=session)
            except (cdp.CdpError, WebSocketError, OSError):
                pass  # it closed, or the recorder's connection did as the recorder ends
        self._followed = {}

    def _target_changed(self, params, session):  # Target.targetInfoChanged
        entry = self._popups.get(params["targetInfo"]["targetId"])
        if entry is not None:
            entry["url"] = cut(params["targetInfo"].get("url"))

    def _target_destroyed(self, params, session):  # Target.targetDestroyed
        if params.get("targetId") == self._target:
            raise _Gone("the recorder lost the tab: it closed")
        self._web_workers.discard(params.get("targetId"))
        if params.get("targetId") in self._followed:
            self._stepped(params["targetId"], "closed")
            self._drop_frame(params["targetId"])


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
    "Page.downloadWillBegin": Recorder._download, "Page.frameRequestedNavigation": Recorder._requested,
    "Page.frameStoppedLoading": Recorder._stopped,
    "Target.attachedToTarget": Recorder._target_attached, "Target.detachedFromTarget": Recorder._target_detached,
    "Target.targetCreated": Recorder._target_created, "Target.targetInfoChanged": Recorder._target_changed,
    "Target.targetDestroyed": Recorder._target_destroyed,
}
