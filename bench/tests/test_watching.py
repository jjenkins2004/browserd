"""chrome/watching.py, on a stand-in for the connection to the Chrome."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from chrome import watching
from tests import pretend
from tests.pretend import DOCS, EXTENSION, SHOP, request, target


class WhosePage(unittest.TestCase):
    def setUp(self):
        self.tabs = watching.Tabs()

    def shows(self, url, tab="tab"):
        self.tabs.attached("session of " + tab, target(tab), None)
        self.tabs.shown({"id": tab, "url": url})

    def test_a_tabs_page_goes_by_its_own_address(self):
        self.shows(SHOP)
        self.assertTrue(self.tabs.live(request(DOCS, type="Document")))
        self.assertTrue(self.tabs.live(request("https://sheets.new/", type="Document")))  # Google's way to a new sheet
        self.shows(DOCS)
        self.assertFalse(self.tabs.live(request(SHOP, type="Document")))
        self.assertFalse(self.tabs.live(request(SHOP, type="Document", frame="a new tab, not attached yet")))

    def test_all_else_goes_by_the_page_that_asks_in_its_frames_and_workers_too(self):
        for page, asked in ((SHOP, "https://accounts.google.com/ServiceLogin"), (DOCS, "https://fonts.gstatic.com/a")):
            with self.subTest(page):
                self.setUp()
                self.shows(page)
                self.tabs.framed("frame", "tab")
                self.tabs.framed("frame in it", "frame")
                self.tabs.attached("session of worker", target("worker", "worker", asked), "session of tab")
                for frame in ("tab", "frame", "frame in it", "worker"):
                    self.assertEqual(self.tabs.live(request(asked, frame)), page == DOCS, frame)
                self.assertEqual(self.tabs.live(request(asked, "frame", "Document")), page == DOCS)

    def test_what_a_page_sends_as_it_is_left_stays_its_own(self):
        self.shows(SHOP)
        self.tabs.framed("frame", "tab")
        self.shows(DOCS)
        self.assertFalse(self.tabs.live(request("https://stats.com/", method="POST",
                                                headers={"Origin": "https://www.shop.com"})))
        self.assertFalse(self.tabs.live(request("https://stats.com/", "frame")))

    def test_a_blank_popup_belongs_to_the_page_that_opened_it(self):
        self.shows(DOCS)
        self.tabs.attached("session of popup", target("popup", openerId="tab"), None)
        self.tabs.shown({"id": "popup", "url": "about:blank"})
        self.assertTrue(self.tabs.live(request("https://fonts.gstatic.com/a", "popup")))

    def test_an_extensions_own_pages_and_workers_are_known(self):
        self.shows(SHOP)
        self.tabs.attached("session of extension", target("extension", "service_worker", EXTENSION), None)
        self.assertTrue(self.tabs.extension("extension"))
        self.assertFalse(self.tabs.extension("tab"))


class Watching(unittest.TestCase):
    def setUp(self):
        self.chrome, self.paused = pretend.Connection(), []
        patched = mock.patch.object(watching, "Connection", self.chrome)
        patched.start()
        self.addCleanup(patched.stop)

    def watching(self):
        return watching.watching(9343, watching.Tabs(), "the script", lambda chrome, p: self.paused.append(p), print)

    def attached(self, info, session="new", parent=None):
        before = len(self.chrome.sent)
        self.chrome.tell("Target.attachedToTarget", parent, sessionId=session, targetInfo=info)
        return self.chrome.sent[before:]

    def test_a_new_page_has_the_script_before_it_is_let_go_and_no_answer_is_waited_for(self):
        with self.watching():
            sent = [(method, session) for method, session, _ in self.attached(target("tab"))]
        for method in ("Page.addScriptToEvaluateOnNewDocument", "Network.enable", "Network.setBypassServiceWorker",
                       "Target.setAutoAttach"):  # the last, for its frames and workers
            self.assertIn((method, "new"), sent)
        self.assertEqual(sent[-1], ("Runtime.runIfWaitingForDebugger", "new"))
        self.assertFalse([method for method, _ in sent if method.startswith("call ")])

    def test_a_worker_gets_the_script_unless_it_is_a_live_pages_or_an_extensions(self):
        with self.watching():
            for page, worker, gets in ((SHOP, target("1", "worker", "blob:https://www.shop.com/1"), True),
                                       (DOCS, target("2", "worker", "https://docs.google.com/w.js"), False),
                                       (None, target("3", "shared_worker", "https://www.shop.com/w.js"), True),
                                       (None, target("4", "service_worker", EXTENSION), False)):
                with self.subTest(worker["url"]):
                    if page:
                        self.attached(target(page), "session of " + page)
                        self.chrome.tell("Page.frameNavigated", frame={"id": page, "url": page})
                    sent = self.attached(worker, "worker", page and "session of " + page)
                    self.assertEqual(("Runtime.evaluate", "worker", {"expression": "the script"}) in sent, gets)
                    self.assertEqual(sent[-1][0], "Runtime.runIfWaitingForDebugger")

    def test_it_catches_requests_until_the_block_ends_and_first_lets_no_new_page_start_uncaught(self):
        with self.assertRaises(ZeroDivisionError), self.watching():
            self.assertEqual(self.chrome.methods(), ["call Fetch.enable", "call Target.setAutoAttach"])
            self.chrome.tell("Fetch.requestPaused", **request(SHOP))
            self.chrome.sent.clear()
            raise ZeroDivisionError
        self.assertEqual([p["request"]["url"] for p in self.paused], [SHOP])
        self.assertEqual(self.chrome.methods(), ["call Target.setAutoAttach", "call Fetch.disable", "closed"])
        self.assertFalse(self.chrome.sent[0][2]["autoAttach"])

    def test_the_script_has_the_recordings_time_and_the_hosts_that_stay_live(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "clock.json").write_text(json.dumps({"anchor": 1797961678123}), encoding="utf-8")
            script = watching.script(Path(folder))
        self.assertIn("shift = 1797961678123 -", script)
        self.assertIn(r"/^(docs|mail|calendar|drive|accounts)\.google\.com$|", script)
