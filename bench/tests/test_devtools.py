"""chrome/devtools.py, against a websocket server that stands in for Chrome's."""
import json
import queue
import socket
import socketserver
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from chrome import devtools


def _echo(server, message):
    server.say({"id": message["id"], "result": message["params"]})


# hear(server, message) is called with each command; server.say(message) sends, in frames of at most frame bytes.
class _Chrome(socketserver.StreamRequestHandler):
    hear, frame = staticmethod(_echo), 1 << 30

    def handle(self):
        asked = self.rfile.readline()
        while self.rfile.readline().strip():
            pass
        if b" /json/version " in asked:
            url = "ws://127.0.0.1:%d/devtools/browser/it" % self.connection.getsockname()[1]
            self.wfile.write(b"HTTP/1.1 200 OK\r\n\r\n" + json.dumps({"webSocketDebuggerUrl": url}).encode())
        elif b" /devtools/browser/it " in asked:
            self.wfile.write(b"HTTP/1.1 101 WebSocket Protocol Handshake\r\nUpgrade: WebSocket\r\n\r\n")
            while head := self.rfile.read(2):
                self.hear(self, json.loads(self._payload(*head)))

    def _payload(self, first, size):
        if first != 0x81 or not size & 0x80:
            raise ValueError("Chrome takes only whole text frames that are masked")
        size &= 0x7F
        if size > 125:
            size = int.from_bytes(self.rfile.read(2 if size == 126 else 8), "big")
        mask, payload = self.rfile.read(4), self.rfile.read(size)
        return bytes(byte ^ mask[at % 4] for at, byte in enumerate(payload)) if any(mask) else payload

    def say(self, message):
        payload = json.dumps(message, ensure_ascii=False).encode()
        pieces = [payload[at:at + self.frame] for at in range(0, len(payload), self.frame)]
        for at, piece in enumerate(pieces):
            size = len(piece)
            self.wfile.write(bytes([(at == 0) | (at == len(pieces) - 1) << 7]) + (
                bytes([size]) if size < 126 else
                b"\x7e" + size.to_bytes(2, "big") if size < 1 << 16 else b"\x7f" + size.to_bytes(8, "big")) + piece)

    def drop(self):
        self.connection.shutdown(socket.SHUT_RDWR)


class ConnectionTest(unittest.TestCase):
    def connect(self, hear=_echo, handlers={}, frame=1 << 30):
        server = socketserver.ThreadingTCPServer(
            ("127.0.0.1", 0), type("Chrome", (_Chrome,), {"hear": staticmethod(hear), "frame": frame}))
        server.daemon_threads = True
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, args=(0.01,)).start()
        self.failed = []
        return devtools.Connection(server.socket.getsockname()[1], handlers, self.failed.append)

    def test_messages_of_every_length_arrive_whole(self):
        with self.connect() as chrome:
            # Over both lengths at which a frame's head changes its form, for the command and for its answer.
            for length in (*range(130), *range(65_400, 65_540), 3_000_000):
                text = "é" + "x" * length
                self.assertTrue(chrome.call("Echo", text=text)["text"] == text, length)

    def test_a_message_in_several_frames_arrives_whole(self):
        with self.connect(frame=10) as chrome:
            self.assertEqual(chrome.call("Echo", text="x" * 100), {"text": "x" * 100})

    def test_a_command_names_the_session_it_is_for(self):
        def hear(server, message):
            server.say({"id": message["id"], "result": {"to": message.get("sessionId", "the browser")}})

        with self.connect(hear) as chrome:
            self.assertEqual(chrome.call("Page.enable", "S1"), {"to": "S1"})
            self.assertEqual(chrome.call("Target.getTargets"), {"to": "the browser"})

    def test_each_of_many_threads_gets_its_own_answer(self):
        heard = []

        def hear(server, message):
            heard.append(message)
            if len(heard) == 16:
                for each in reversed(heard):
                    _echo(server, each)

        with self.connect(hear) as chrome, ThreadPoolExecutor(16) as pool:
            self.assertEqual(list(pool.map(lambda n: chrome.call("Echo", n=n)["n"], range(16))), list(range(16)))

    def test_a_connection_on_which_nothing_happens_for_long_is_not_lost(self):
        create = socket.create_connection
        with (mock.patch.object(devtools.socket, "create_connection", lambda address, *_: create(address, 0.1)),
              self.connect() as chrome):
            time.sleep(0.2)
            self.assertEqual(chrome.call("Echo", text="still there"), {"text": "still there"})

    def test_an_answer_that_is_an_error_raises(self):
        def hear(server, message):
            server.say({"id": message["id"], "error": {"message": "No tab"}})

        with self.connect(hear) as chrome:
            with self.assertRaisesRegex(RuntimeError, "Target.closeTarget: No tab"):
                chrome.call("Target.closeTarget", targetId="T1")

    def test_a_tab_that_answers_nothing_holds_up_no_other(self):
        unanswered = []

        def hear(server, message):
            if message.get("sessionId") == "alert open":
                unanswered.append(message)
                return
            for late in unanswered:
                _echo(server, late)
            _echo(server, message)

        with self.connect(hear) as chrome:
            began = time.monotonic()
            with self.assertRaisesRegex(RuntimeError, "Runtime.evaluate got no answer in 0.01 s"):
                chrome.call("Runtime.evaluate", "alert open", wait=0.01)
            self.assertLess(time.monotonic() - began, 2)
            self.assertEqual(chrome.call("Runtime.evaluate", "S2", expression="1"), {"expression": "1"})

    def test_a_post_does_not_wait(self):
        heard = queue.Queue()
        with self.connect(lambda server, message: heard.put(message["method"])) as chrome:
            chrome.post("Page.enable")
            self.assertEqual(heard.get(timeout=5), "Page.enable")

    def test_events_reach_their_handler_in_order(self):
        got = []

        def hear(server, message):
            for n in range(3):
                server.say({"method": "Page.frameNavigated", "params": {"n": n}, "sessionId": "S1"})
                server.say({"method": "Page.loadEventFired", "params": {}, "sessionId": "S1"})
            _echo(server, message)

        with self.connect(hear, {"Page.frameNavigated": lambda *event: got.append(event)}) as chrome:
            chrome.call("Page.enable")
            self.assertEqual(got, [({"n": n}, "S1") for n in range(3)])

    def test_a_handler_that_raises_is_told_and_the_next_event_still_handled(self):
        def hear(server, message):
            for n in (0, 1):
                server.say({"method": "Fetch.requestPaused", "params": {"n": n}})
            _echo(server, message)

        def paused(params, session):
            raise ValueError("odd request %d" % params["n"])

        with self.connect(hear, {"Fetch.requestPaused": paused}) as chrome:
            chrome.call("Fetch.enable")
            self.assertEqual(self.failed, ["paused: ValueError: odd request 0", "paused: ValueError: odd request 1"])

    def test_a_handler_may_call_through_submit(self):
        got = queue.Queue()

        def hear(server, message):
            if message["method"] == "Fetch.enable":
                server.say({"method": "Fetch.requestPaused", "params": {"requestId": "R1"}})
            _echo(server, message)

        def body(params):
            got.put(chrome.call("Fetch.getResponseBody", requestId=params["requestId"]))

        with self.connect(hear, {"Fetch.requestPaused": lambda params, session: chrome.submit(body, params)}) as chrome:
            chrome.call("Fetch.enable")
            self.assertEqual(got.get(timeout=5), {"requestId": "R1"})

    def test_a_lost_connection_is_told_once_and_ends_every_call(self):
        with self.connect(lambda server, message: server.drop()) as chrome:
            with self.assertRaises(OSError):
                chrome.call("Target.getTargets")
            with self.assertRaises(OSError):
                chrome.post("Page.enable")
        self.assertEqual(self.failed, [devtools.LOST])

    def test_a_refused_connection_leaves_no_socket_open(self):
        opened, create = [], socket.create_connection

        def refused(*args):
            opened.append(create(*args))
            return opened[-1]

        def refuse(server):
            server.rfile.readline()
            server.wfile.write(b"HTTP/1.1 403 Forbidden\r\n\r\n")

        refusing = type("Refusing", (socketserver.StreamRequestHandler,), {"handle": refuse})
        with (mock.patch.object(devtools.socket, "create_connection", refused),
              socketserver.ThreadingTCPServer(("127.0.0.1", 0), refusing) as server):
            threading.Thread(target=server.handle_request).start()
            with self.assertRaisesRegex(ConnectionError, "403 Forbidden"):
                devtools._Socket(server.server_address[1], "/devtools/browser/it")
        self.assertEqual([each.fileno() for each in opened], [-1])

    def test_the_blocks_end_cuts_off_what_still_waits_and_reports_none_of_it(self):
        heard, threads = threading.Event(), []

        def work():
            threads.append(threading.current_thread())
            chrome.call("Fetch.getResponseBody")

        with self.connect(lambda server, message: heard.set()) as chrome:
            chrome.submit(work)
            self.assertTrue(heard.wait(5))
        threads[0].join(5)
        self.assertFalse(threads[0].is_alive())
        self.assertEqual(self.failed, [])
