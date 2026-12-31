import contextlib
import http.server
import json
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import machine
from chrome import browsers, pages
from tests import pretend


class Clock:
    now = 0.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


# On a Chrome that is no process: told says what happened to it, in order.
class Pretended(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()), "Chrome-Try")
        self.told, self.args, self.pid, self.clock = [], [], None, Clock()
        self.up, self.hung = True, False  # whether its DevTools answer, and whether they never will again
        self.port = browsers.free_port()
        for name, stand_in in {
                "machine": pretend.machine(chrome_pid=lambda folder: self.pid, start_chrome=self.start,
                                           births=lambda pids: {pid: "born" for pid in pids if pid == self.pid},
                                           kill_tree=lambda pid: self.ends("killed")),
                "Connection": self.connection, "answers": lambda port: self.up, "pages": pretend.pages(),
                "time": self.clock}.items():
            self.enterContext(mock.patch.object(browsers, name, stand_in))

    def start(self, args):
        self.told.append("started")
        self.args, self.pid = args, 7

    def ends(self, how):
        self.told.append(how)
        self.pid = None

    @contextlib.contextmanager
    def connection(self, port):
        if self.hung or not self.up:
            raise ConnectionRefusedError
        chrome = mock.Mock()
        chrome.call.side_effect = lambda method, **params: self.ends(method)
        yield chrome

    def opened(self, *reach, **kind):
        with browsers.opened(self.port, self.folder, *reach, **kind):
            pass
        return self.args

    def holds(self, name, text):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path


class Opened(Pretended):
    def test_a_folder_that_a_chrome_holds_is_refused_and_left_as_it_is(self):
        held, self.pid = self.holds("Default/Cookies", "sealed"), 12
        with self.assertRaisesRegex(RuntimeError, r"is open \(pid 12\)"):
            self.opened(kept=False)
        self.assertEqual((held.exists(), self.told), (True, []))

    def test_a_taken_port_is_found_before_the_folder_is_emptied(self):
        held = self.holds("Default/Cookies", "sealed")
        with socket.socket() as other:
            other.bind(("127.0.0.1", self.port))
            other.listen()
            with self.assertRaisesRegex(RuntimeError, "port %d is taken" % self.port):
                self.opened(kept=False)
        self.assertEqual((held.exists(), self.told), (True, []))

    def test_a_kept_folder_keeps_its_sign_ins_and_the_key_they_are_sealed_with(self):
        held = self.holds("Default/Cookies", "sealed")
        self.assertNotIn("--use-mock-keychain", self.opened())
        self.assertTrue(held.exists())

    def test_a_folder_that_is_not_kept_starts_empty_and_asks_for_no_keychain(self):
        held = self.holds("Default/Cookies", "sealed")
        self.assertIn("--use-mock-keychain", self.opened(kept=False))
        self.assertFalse(held.exists())

    def test_a_chrome_that_is_to_reach_no_host_does_not_get_the_real_network(self):
        rule = "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1"
        self.assertIn(rule, self.opened((), kept=False))
        self.assertNotIn(rule, self.opened())

    def test_browserd_can_join_one_on_a_new_folder(self):
        # It refuses a Chrome without either; harness/browserd.py's profiles are on these.
        self.assertIn("--allow-pre-commit-input", self.opened(kept=False))
        self.assertTrue((self.folder / "Local State").exists())

    def test_a_screen_of_another_ratio_does_not_change_which_images_pages_ask_for(self):
        self.assertIn("--force-device-scale-factor=1", self.opened())

    def test_a_chrome_with_a_window_says_itself_what_it_is(self):
        self.assertFalse([arg for arg in self.opened((), kept=False) if arg.startswith("--user-agent")])

    def test_preloading_and_a_pending_restart_are_taken_out_of_its_settings(self):
        settings = self.holds("Default/Preferences", '{"net": {"network_prediction_options": 1, "a": 2}, "b": 3}')
        state = self.holds("Local State", '{"restart": {"last": 1}, "c": 4}')
        self.opened()
        self.assertEqual(json.loads(settings.read_text(encoding="utf-8")),
                         {"net": {"network_prediction_options": 2, "a": 2}, "b": 3})
        self.assertEqual(json.loads(state.read_text(encoding="utf-8")), {"c": 4})

    def test_its_opener_is_told_before_it_starts_and_once_it_answers(self):
        self.opened(before=lambda: self.told.append("before"), after=lambda pid: self.told.append(pid))
        self.assertEqual(self.told, ["before", "started", 7, "Browser.close", "killed"])

    def test_one_that_never_answers_is_not_left_running(self):
        self.up = False
        with self.assertRaisesRegex(RuntimeError, "did not open port"):
            self.opened()
        self.assertEqual(self.told, ["started", "killed"])

    def test_the_command_by_hand_holds_folders_with_a_space_and_an_address_with_a_question_mark(self):
        with mock.patch.multiple(browsers.machine, CHROME="Google Chrome", CHROME_DATA=Path("Application Support")):
            self.assertEqual(browsers.by_hand(browsers.TESTBED, "https://shop.com/?q=1"),
                             '"Google Chrome" "--user-data-dir=%s" "https://shop.com/?q=1"'
                             % Path("Application Support", "Chrome-Testbed"))


class Quit(Pretended):
    def test_one_that_does_not_quit_when_asked_is_killed(self):
        self.pid, self.hung = 7, True
        browsers.quit(self.port, self.folder)
        self.assertEqual((self.told, round(self.clock.now)), (["killed"], 10))

    def test_one_still_starting_is_waited_for_and_asked(self):
        self.up = False

        def sleep(seconds):
            self.clock.now += seconds
            self.pid = 7 if self.clock.now > 2 and not self.told else self.pid
            self.up = self.clock.now > 3

        with mock.patch.object(self.clock, "sleep", sleep):
            browsers.quit(self.port, self.folder)
        self.assertEqual(self.told, ["Browser.close", "killed"])

    def test_one_that_answered_and_quit_by_itself_is_not_waited_for(self):
        browsers.quit(self.port, self.folder, 7)
        self.assertEqual((self.told, self.clock.now), ([], 0))

    def test_nothing_is_asked_or_killed_where_no_chrome_comes_up(self):
        browsers.quit(self.port, self.folder)
        self.assertEqual(self.told, [])


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"reached")

    def log_message(self, format, *args):
        pass


class Real(unittest.TestCase):
    def test_a_real_chrome(self):  # one for all it shows, as each takes a second
        pids, port = [], browsers.free_port()
        folder = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)), "Chrome-Try")
        with browsers.opened(port, folder, ("localhost",), kept=False, headless=True, after=pids.append):
            with self.subTest("begins on one blank tab"):
                self.assertEqual([tab["url"] for tab in pages.left(port)], ["about:blank"])
            with self.subTest("reaches the hosts given and no other"):
                self.assertEqual(self.reached(port), ["127.0.0.1", "localhost"])
            with (self.subTest("shows a long page as wide and as sharp as the recorded ones"),
                  pages.page(port, "data:text/html,<!doctype html><body style='height: 9999px'>") as evaluate):
                self.assertEqual(pages.until(evaluate, "document.body?.clientHeight === 9999 && [devicePixelRatio, "
                                                       "document.documentElement.clientWidth, innerHeight]", 5),
                                 [1, *browsers.PAGE])
                self.assertNotIn("Headless", evaluate("navigator.userAgent"))
        with self.subTest("is gone once the block ends"):
            self.assertEqual((browsers.answers(port), machine.births(pids)), (False, {}))

    def reached(self, port):
        site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
        self.addCleanup(site.server_close)
        self.addCleanup(site.shutdown)
        threading.Thread(target=site.serve_forever, args=(0.01,), daemon=True).start()
        shown = {}
        for host in ("127.0.0.1", "localhost", "other.localhost"):  # Chrome finds each of them without asking a network
            with pages.page(port, "http://%s:%d/" % (host, site.server_port)) as evaluate:
                shown[host] = pages.until(evaluate, "location.href !== 'about:blank' && document.body?.innerText", 5)
        return [host for host, text in shown.items() if text == "reached"]
