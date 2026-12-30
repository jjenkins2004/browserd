"""A DevTools connection to a whole Chrome, for many threads. watching.py opens it for a recording or a replay
(replay.py)."""

import concurrent.futures
import itertools
import json
import threading
import urllib.request

from browser.protocol.ws import WebSocket, WebSocketError


class Chrome:
    """One browser-wide DevTools connection that many threads use: call() waits for its answer, post() does not.
    Handlers run on the reading thread, in the order events came, so a handler that uses call() hands its work to
    submit(): on the reading thread it would block until call() gives up, as no answer could be read meanwhile.
    failed(text) is told of each handler that raised, and of a connection lost before close()."""

    def __init__(self, port, handlers, failed=lambda text: None):
        version = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/json/version" % port, timeout=10).read())
        self._ws = WebSocket(version["webSocketDebuggerUrl"], timeout=10)
        # Blocking from here: a timeout bounds each send too, and would cut a large answer off mid-frame.
        self._ws.settimeout(None)
        self._handlers = handlers
        self._send = threading.Lock()
        self._ids = itertools.count(1)
        self._waiting = {}  # id -> [Event, answer]
        self._closing = False
        self.lost = False
        self._failed = failed
        self._pool = concurrent.futures.ThreadPoolExecutor(32)
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()

    def _read(self):
        while True:
            try:
                message = json.loads(self._ws.recv())
            except (OSError, WebSocketError):
                break  # closed
            if "id" in message:
                slot = self._waiting.pop(message["id"], None)
                if slot:
                    slot[1] = message
                    slot[0].set()
            elif message.get("method") in self._handlers:
                self._run(self._handlers[message["method"]], message.get("params", {}), message.get("sessionId"))
        self._ws.close()  # else the first send to a Chrome that died succeeds, and its call waits in vain
        if not self._closing:
            self.lost = True
            self._failed("the connection to the Chrome was lost: what its tabs ask for since reaches the real sites")
        for slot in list(self._waiting.values()):
            slot[0].set()  # its answer won't come, and a pool thread that waits for one keeps the process alive

    def _run(self, work, *args):
        # A page's request may hold what no handler foresaw; failed puts work that fails in a tally, so the run reads
        # as broken, and the rest goes on.
        try:
            work(*args)
        except Exception as exc:
            if not self._closing:  # what close() cut off did not fail
                self._failed("%s: %s: %s" % (getattr(work, "__name__", work), type(exc).__name__, exc))

    def submit(self, work, *args):
        self._pool.submit(self._run, work, *args)

    def _message(self, method, session, params):
        message = {"id": next(self._ids), "method": method, "params": params}
        if session:
            message["sessionId"] = session
        return message

    def post(self, method, session=None, **params):
        with self._send:
            self._ws.send(json.dumps(self._message(method, session, params)))

    def call(self, method, session=None, wait=20, **params):
        message, slot = self._message(method, session, params), [threading.Event(), None]
        self._waiting[message["id"]] = slot
        with self._send:
            self._ws.send(json.dumps(message))
        slot[0].wait(wait)
        self._waiting.pop(message["id"], None)
        if slot[1] is None:
            raise RuntimeError("%s got no answer" % method)
        if "error" in slot[1]:
            raise RuntimeError("%s: %s" % (method, slot[1]["error"].get("message")))
        return slot[1].get("result", {})

    def close(self):
        self._closing = True
        self._ws.close()  # the reader's blocked recv then fails, which ends it
        self._reader.join(timeout=5)
        self._pool.shutdown(wait=False, cancel_futures=True)
        self._ws.close()
