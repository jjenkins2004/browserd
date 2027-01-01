"""One DevTools connection to a whole Chrome, which many threads may share, over a websocket client of its own that is
cut down to what Chrome's needs: one local connection, text only."""
import contextlib
import itertools
import json
import socket
import threading
import urllib.parse
import urllib.request
from concurrent.futures import Future, ThreadPoolExecutor

LOST = "the connection to the Chrome was lost"


class _Socket:
    def __init__(self, port, path):
        self._socket = socket.create_connection(("127.0.0.1", port), 10)
        self._file = self._socket.makefile("rb")
        try:
            # The key only guards against a proxy that answers from its cache, and none is between: any key does.
            self._socket.sendall(("GET %s HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUpgrade: websocket\r\n"
                                  "Connection: Upgrade\r\nSec-WebSocket-Key: AAAAAAAAAAAAAAAAAAAAAA==\r\n"
                                  "Sec-WebSocket-Version: 13\r\n\r\n" % (path, port)).encode())
            status = self._file.readline()
            while self._file.readline().strip():
                pass
            if b" 101 " not in status:
                raise ConnectionError("Chrome refused the connection: %r" % status)
        except OSError:
            self.close()
            raise
        # Blocking from here: a timeout bounds each send too, and would cut a large answer off mid-frame.
        self._socket.settimeout(None)

    def send(self, payload):
        size = len(payload)
        length = (bytes([0x80 | size]) if size < 126 else
                  b"\xfe" + size.to_bytes(2, "big") if size < 1 << 16 else b"\xff" + size.to_bytes(8, "big"))
        # A client has to mask what it sends, and a mask of zeros leaves it as it is.
        self._socket.sendall(b"\x81" + length + bytes(4) + payload)

    def _read(self, count):
        got = self._file.read(count)
        if len(got) < count:
            raise ConnectionError(LOST)
        return got

    def recv(self):
        parts, last = [], False
        while not last:
            first, size = self._read(2)
            if first & 0x0F > 1:  # neither text nor the rest of one: Chrome is closing it
                raise ConnectionError(LOST)
            if size > 125:
                size = int.from_bytes(self._read(2 if size == 126 else 8), "big")
            parts.append(self._read(size))
            last = first & 0x80
        return b"".join(parts)

    def stop(self):
        # Wakes the thread that reads, as its recv() fails.
        with contextlib.suppress(OSError):  # lost already
            self._socket.shutdown(socket.SHUT_RDWR)

    def close(self):
        self._file.close()
        self._socket.close()


# call() waits for its answer; post() does not, and an error it is answered with goes unread. Both raise an OSError once
# the connection is lost, and call() a RuntimeError for an answer that is an error or does not come in time: a tab with
# an alert open answers nothing.
#
# handlers are {event's method: handler(params, session)}. They run on the reading thread, in the order events came, so
# a handler that uses call() hands its work to submit(): on the reading thread it would block until call() gives up, as
# no answer could be read meanwhile. failed(text) is told of each handler or submitted work that raised, and, once, with
# LOST, of a connection lost before the block ended.
class Connection:
    def __init__(self, port, handlers={}, failed=lambda text: None):
        with urllib.request.urlopen("http://127.0.0.1:%d/json/version" % port, timeout=10) as version:
            url = json.load(version)["webSocketDebuggerUrl"]
        self._socket = _Socket(port, urllib.parse.urlsplit(url).path)
        self._handlers = handlers
        self._failed = failed
        self._sending = threading.Lock()
        self._ids = itertools.count(1)
        self._waiting = {}  # id -> the Future of its answer
        self._closing = False
        self._pool = ThreadPoolExecutor(32)
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()

    def _read(self):
        while True:
            try:
                message = json.loads(self._socket.recv())
            except OSError:
                break
            if "id" in message:
                self._waiting.pop(message["id"]).set_result(message)
            elif message.get("method") in self._handlers:
                self._run(self._handlers[message["method"]], message.get("params", {}), message.get("sessionId"))
        self._socket.close()  # else the first send to a Chrome that died succeeds, and its call waits in vain
        if not self._closing:
            self._failed(LOST)
        for answer in list(self._waiting.values()):
            answer.set_exception(ConnectionError(LOST))  # a pool thread that waits for one keeps the process alive

    def _run(self, work, *args):
        # A page's request may hold what no handler foresaw: failed puts it in a tally, so the run reads as broken, and
        # the rest goes on.
        try:
            work(*args)
        except Exception as exc:
            if not self._closing:  # what the block's end cut off did not fail
                self._failed("%s: %s: %s" % (getattr(work, "__name__", work), type(exc).__name__, exc))

    def _send(self, method, session, params):
        message, answer = {"id": next(self._ids), "method": method, "params": params}, Future()
        if session:
            message["sessionId"] = session
        self._waiting[message["id"]] = answer
        with self._sending:
            self._socket.send(json.dumps(message).encode())
        return answer

    def call(self, method, session=None, wait: float = 20, **params) -> dict:
        try:
            answer = self._send(method, session, params).result(wait)
        except TimeoutError:
            raise RuntimeError("%s got no answer in %g s" % (method, wait)) from None
        if "error" in answer:
            raise RuntimeError("%s: %s" % (method, answer["error"]["message"]))
        return answer["result"]

    def post(self, method, session=None, **params):
        self._send(method, session, params)

    def submit(self, work, *args):
        self._pool.submit(self._run, work, *args)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._closing = True
        self._socket.stop()
        self._reader.join(timeout=5)
        self._pool.shutdown(wait=False, cancel_futures=True)
