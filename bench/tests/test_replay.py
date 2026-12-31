"""chrome/replay.py, on a stand-in for the connection to the Chrome and a clock nobody waits for."""
import base64
import functools
import gzip
import http.client
import http.server
import json
import tempfile
import threading
import types
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

import matching
from chrome import devtools, replay, watching
from tests import pretend
from tests.pretend import DOCS, EXTENSION, SHOP, request, target

API = "https://www.shop.com/api"


class Clock:
    now = 100.0

    def monotonic(self):
        return self.now

    def time(self):
        return 1797961678.123

    def sleep(self, seconds):
        self.now += seconds

    def threading(self):
        clock = self

        class Condition(threading.Condition):
            def wait(self, timeout=None):
                if timeout is None:
                    return super().wait()
                clock.sleep(timeout)
                return True

        return types.SimpleNamespace(Condition=Condition, Lock=threading.Lock, Thread=threading.Thread)


class OnAChrome(unittest.TestCase):
    def setUp(self):
        self.chrome, self.clock, self.pages = pretend.Connection(), Clock(), pretend.pages()
        server = http.server.ThreadingHTTPServer
        for module, name, stand_in in (
                (watching, "Connection", self.chrome), (replay, "pages", self.pages), (replay, "time", self.clock),
                (replay, "threading", self.clock.threading()),
                # Else each replay's end waits half a second for its server.
                (server, "serve_forever", functools.partialmethod(server.serve_forever, 0.01))):
            patched = mock.patch.object(module, name, stand_in)
            patched.start()
            self.addCleanup(patched.stop)

    def pause(self, url, id="1", **more):
        self.chrome.tell("Fetch.requestPaused", **request(url, id=id, **more))


class Recording(OnAChrome):
    def setUp(self):
        super().setUp()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name, "recording")

    def entries(self):
        return [json.loads(line) for line in (self.folder / "entries.jsonl").read_text(encoding="utf-8").splitlines()]

    def respond(self, url, status=200, headers=(), **more):
        self.chrome.tell("Fetch.requestPaused", **request(url, **more), responseStatusCode=status,
                         responseHeaders=[{"name": name, "value": value} for name, value in headers])

    def test_a_response_is_kept_with_its_body_and_how_long_it_took(self):
        def slow_body(method, session=None, wait=20, **params):
            self.clock.sleep(0.5)
            return {"body": base64.b64encode(b"a\xffb").decode(), "base64Encoded": True}

        with replay.recording(9343, self.folder) as tally:
            self.pause(API, method="POST", postData="q=1")
            self.assertTrue(self.chrome.got("Fetch.continueRequest")[0]["interceptResponse"])
            self.clock.sleep(0.25)
            with mock.patch.object(self.chrome, "call", slow_body):
                self.respond(API, headers=[("Content-Type", "text/plain"), ("Content-Encoding", "br")],
                             method="POST", postData="q=1")
        entry, = self.entries()
        self.assertEqual((self.folder / "bodies" / entry.pop("body")).read_bytes(), b"a\xffb")
        asked = {"method": "POST", "url": API, "post": "q=1", "type": "XHR"}
        self.assertEqual(entry, {**asked, "status": 200, "headers": [{"name": "Content-Type", "value": "text/plain"}],
                                 "first": 250, "ms": 750})
        self.assertEqual(tally, {"recorded": 1, "requests": [{**asked, "answer": "recorded"}], "errors": []})

    def test_a_redirect_is_asked_for_no_body_and_a_body_chrome_does_not_give_is_marked_lost(self):
        self.chrome.answers["Fetch.getResponseBody"] = RuntimeError("no body")
        with replay.recording(9343, self.folder):
            self.pause(API)
            self.respond(API, 302, [("Location", SHOP)])
            self.assertNotIn("call Fetch.getResponseBody", self.chrome.methods())
            self.pause(API)
            self.respond(API)
        self.assertEqual([entry.get("lost", False) for entry in self.entries()], [False, True])

    def test_live_pages_event_streams_and_what_failed_go_on_unrecorded(self):
        with replay.recording(9343, self.folder) as tally:
            self.pause(DOCS, type="Document", postData="what the owner wrote")
            self.pause(API, "2", headers={"Accept": "text/event-stream"})
            self.pause(API, "3")
            self.chrome.tell("Fetch.requestPaused", **request(API, id="3"), responseErrorReason="TimedOut")
        self.assertEqual(self.chrome.got("Fetch.continueRequest"), [
            {"requestId": "1"}, {"requestId": "2", "interceptResponse": False},
            {"requestId": "3", "interceptResponse": True}, {"requestId": "3"}])
        self.assertEqual([(each["answer"], each["post"]) for each in tally["requests"]],
                         [("live", None), ("recorded", None), ("recorded", None)])
        self.assertEqual(self.entries(), [])

    def test_a_second_pass_adds_to_the_first_and_keeps_its_clock(self):
        self.chrome.answers["Fetch.getResponseBody"] = {"body": "a", "base64Encoded": False}
        for now in (1, 2):
            with mock.patch.object(self.clock, "time", lambda now=now: now), replay.recording(9343, self.folder):
                self.pause(API)
                self.respond(API)
        self.assertEqual(len(self.entries()), 2)
        self.assertEqual(json.loads((self.folder / "clock.json").read_text(encoding="utf-8")), {"anchor": 1000})

    def test_a_gzipped_body_is_read_even_when_it_is_cut_short(self):
        sent = gzip.compress(b'{"query": "caf\xc3\xa9"}' + bytes(range(256)))[:-60]
        with replay.recording(9343, self.folder) as tally:
            self.pause(API, method="POST", postData="\x1f\b", postDataEntries=[
                {"bytes": base64.b64encode(part).decode()} for part in (sent[:9], sent[9:])])
        self.assertTrue(tally["requests"][0]["post"].startswith('{"query": "café"}'))


class Replaying(OnAChrome):
    def setUp(self):
        super().setUp()
        self.entries = {}  # URL -> what the driver's matching has for it
        self.answers = mock.create_autospec(matching.ReplayedRun, instance=True)
        self.answers.script = "the script"
        self.answers.tally = {"live": 0, "requests": [], "errors": []}
        self.answers.answer.side_effect = lambda request, build: self.entries.get(request["url"])
        self.answers.content.side_effect = lambda entry: entry["body"]
        self.lost = mock.Mock()

    def replaying(self):
        return replay.replaying(9343, self.answers, self.lost)

    def has(self, url, body=b"{}", first=100, ms=800, headers=()):
        self.entries[url] = {"url": url, "status": 200, "body": body, "first": first, "ms": ms,
                             "headers": [{"name": name, "value": value} for name, value in headers]}
        return self.entries[url]

    def test_an_answer_is_given_once_its_time_is_over(self):
        entry = self.has(API)
        with self.replaying():
            self.pause(API)
            sent, = self.chrome.got("Fetch.fulfillRequest")
            self.assertAlmostEqual(self.clock.now, 100.8)
        self.assertEqual(sent, {"requestId": "1", "responseCode": 200, "responsePhrase": "OK",
                                "responseHeaders": entry["headers"], "body": base64.b64encode(b"{}").decode()})

    def test_a_status_that_has_no_phrase_is_given_one(self):  # else Chrome refuses the answer
        self.has(API)["status"] = 520
        with self.replaying():
            self.pause(API)
            self.assertTrue(self.chrome.got("Fetch.fulfillRequest")[0]["responsePhrase"])

    def test_a_request_with_no_answer_fails_when_the_answers_say(self):
        self.answers.fails_at.side_effect = lambda request, start: start + 3
        with self.replaying():
            self.pause(API)
            self.assertEqual(self.chrome.got("Fetch.failRequest"),
                             [{"requestId": "1", "errorReason": "ConnectionRefused"}])
            self.assertAlmostEqual(self.clock.now, 103)

    def test_a_tabs_page_streams_from_a_local_server_that_its_own_rules_still_allow(self):
        page = b"<html>" + bytes(40000)
        self.has(SHOP, page, headers=[("Content-Security-Policy", "script-src 'self' cdn.com"), ("X-Of-Site", "1")])
        with self.replaying():
            self.pause(SHOP, type="Document")
            local = urllib.parse.urlsplit(self.chrome.got("Fetch.continueRequest")[0]["url"])
            connection = http.client.HTTPConnection("127.0.0.1", local.port, timeout=5)
            self.addCleanup(connection.close)
            connection.request("GET", local.path)
            with connection.getresponse() as got:
                self.assertEqual(got.read(), page)
        self.assertAlmostEqual(self.clock.now, 101.3)  # its last byte at 0.8 s, then the end's half second
        self.assertEqual(got.getheader("Content-Security-Policy"), "script-src 'self' https://www.shop.com cdn.com")
        self.assertEqual(got.getheader("X-Of-Site"), "1")

    def test_a_tabs_page_with_no_answer_gets_a_not_found_page_and_a_frames_fails(self):
        self.answers.not_found.side_effect = lambda request: self.has(request["url"], b"not found")
        self.answers.fails_at.side_effect = lambda request, start: start
        with self.replaying():
            self.pause(SHOP, type="Document", frame="tab")
            self.chrome.tell("Page.frameAttached", frameId="frame", parentFrameId="tab")
            self.pause("https://ads.com/", "2", type="Document", frame="frame")
            self.assertEqual(self.chrome.got("Fetch.failRequest")[0]["requestId"], "2")
            self.assertIn("http://127.0.0.1:", self.chrome.got("Fetch.continueRequest")[0]["url"])

    def test_a_frames_page_comes_whole(self):
        self.has("https://pay.com/")
        with self.replaying():
            self.chrome.tell("Page.frameAttached", frameId="frame", parentFrameId="tab")
            self.pause("https://pay.com/", type="Document", frame="frame")
            self.assertEqual(len(self.chrome.got("Fetch.fulfillRequest")), 1)

    def test_a_page_asks_for_the_answers_of_its_own_build(self):
        self.has(SHOP)
        self.has(API)
        self.answers.build_of.return_value = "build 7"
        with self.replaying():
            self.pause(SHOP, type="Document")
            self.pause(API, "2")
        self.assertEqual([call.args[1] for call in self.answers.answer.call_args_list], [None, "build 7"])

    def test_live_pages_and_an_extensions_own_requests_go_to_the_real_site(self):
        with self.replaying() as tally:
            self.chrome.tell("Target.attachedToTarget", sessionId="s",
                             targetInfo=target("extension", "service_worker", EXTENSION))
            self.pause("https://api.anthropic.com/", frame="extension")
            self.pause(DOCS, "2", type="Document", method="POST", postData="what the run wrote")
        self.assertEqual(self.chrome.got("Fetch.continueRequest"), [{"requestId": "1"}, {"requestId": "2"}])
        self.assertEqual(tally["requests"], [
            {"method": "POST", "url": DOCS, "post": None, "type": "Document", "answer": "live"}])
        self.assertEqual(tally["live"], 1)

    def test_what_breaks_fails_its_request_and_voids_the_run_but_the_rest_goes_on(self):
        self.has(API)
        self.has(API + "/gone")
        self.answers.answer.side_effect = [KeyError("cart"), self.entries[API + "/gone"], self.entries[API]]
        self.answers.content.side_effect = [FileNotFoundError("a body"), b"{}"]
        with self.replaying() as tally:
            self.pause(API + "/cart", "1")
            self.pause(API + "/gone", "2")
            self.pause(API, "3")
            self.assertEqual(self.chrome.got("Fetch.fulfillRequest")[0]["requestId"], "3")
            self.assertEqual([each["requestId"] for each in self.chrome.got("Fetch.failRequest")], ["1", "2"])
        self.assertEqual(tally["errors"], ["paused: KeyError: 'cart'", "deliver: FileNotFoundError: a body"])

    def test_a_lost_connection_is_told_and_another_fault_is_not(self):
        with self.replaying() as tally:
            self.chrome.failed("attached: KeyError: 'type'")
            self.lost.assert_not_called()
            self.chrome.failed(devtools.LOST)
            self.lost.assert_called_once_with()
            self.chrome.answers["Target.setAutoAttach"] = ConnectionError(devtools.LOST)  # the end's too
        self.assertEqual(tally["errors"], ["attached: KeyError: 'type'", devtools.LOST])

    def test_at_the_end_nothing_paused_reaches_the_real_site(self):
        self.has(API, ms=60000)
        self.has(API + "/beacon")

        def closes_the_tabs(port):
            self.chrome.sent.append(("tabs closed", None, {}))
            self.pause(API + "/beacon", "2", method="POST")

        def call(method, session=None, wait=20, **params):
            self.chrome.post(method, session, **params)
            if params.get("autoAttach") is False:
                self.pause(API + "/beacon", "3", method="POST")

        self.pages.blank.side_effect = closes_the_tabs
        with (mock.patch.object(replay._Replayer, "deliver"),  # as if no answer came in time
              mock.patch.object(self.chrome, "call", call), self.replaying()):
            self.pause(API)
            self.chrome.sent.clear()
        self.assertEqual([(method, params.get("requestId")) for method, _, params in self.chrome.sent], [
            ("tabs closed", None), ("Fetch.failRequest", "1"), ("Fetch.failRequest", "2"),
            ("Target.setAutoAttach", None), ("Fetch.failRequest", "3"), ("Fetch.disable", None), ("closed", None)])

    def test_a_tab_that_does_not_close_voids_the_run_and_what_is_paused_still_fails(self):
        self.pages.blank.side_effect = RuntimeError("waited 30 s for the other tabs to close")
        with mock.patch.object(replay._Replayer, "deliver"), self.replaying() as tally:
            self.has(API)
            self.pause(API)
        self.assertIn("waited 30 s for the other tabs to close", tally["errors"][0])
        self.assertEqual(self.chrome.got("Fetch.failRequest"), [{"requestId": "1", "errorReason": "Aborted"}])
