import io
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import paths
import replaychrome
from chrome import replay
from chrome.devtools import Connection
from tests import pretend


class AReplay(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.folder / "clock.json").write_text('{"anchor": 1767225600000}', encoding="utf-8")
        (self.folder / "entries.jsonl").touch()
        self.browsers = pretend.browsers()
        chrome = mock.create_autospec(Connection)
        chrome.return_value.__enter__.return_value.call.side_effect = lambda method, *args, **params: {
            "Target.createTarget": {"targetId": "t1"}, "Target.attachToTarget": {"sessionId": "s1"},
            "Runtime.evaluate": {"result": {"value": True}}}.get(method, {})
        self.replaying = mock.create_autospec(replay.replaying)
        self.beside = mock.MagicMock()
        for name, value in (("browsers", self.browsers), ("Connection", chrome), ("_closed_if_killed", self.beside)):
            self.enterContext(mock.patch.object(replaychrome, name, value))
        self.enterContext(mock.patch.object(replay, "replaying", self.replaying))

    def test_its_chrome_is_new_headless_and_reaches_no_network(self):
        with replaychrome.replayed(self.folder, "https://shop.com/", 9400):
            [port, own], _ = self.browsers.opened.call_args
            self.assertEqual((port, self.browsers.opened.call_args.kwargs),
                             (9400, {"reach": (), "kept": False, "headless": True}))
            self.beside.assert_called_once_with(9400, str(own.parent))
        self.assertFalse(own.parent.exists())

    def test_days_put_the_clock_back_in_a_copy(self):
        with replaychrome.replayed(self.folder, "https://shop.com/", days=30):
            [_, answers], _ = self.replaying.call_args
        self.assertIn("1764633600000", answers.script)
        self.assertEqual(json.loads((self.folder / "clock.json").read_text(encoding="utf-8")),
                         {"anchor": 1767225600000})


class ACallerThatIsKilled(unittest.TestCase):
    def test_leaves_a_process_that_learns_of_it(self):
        here = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
        (here / "replaychrome.py").write_text(
            "import sys\ndef _wait_for_caller(port, own):\n    open('waits', 'w').close()\n    sys.stdin.read()\n"
            "    open('told', 'w').close()\n", encoding="utf-8")

        def appears(name):
            end = time.monotonic() + 10
            while not (here / name).exists() and time.monotonic() < end:
                time.sleep(0.02)
            return (here / name).exists()

        with subprocess.Popen([sys.executable, "-c", (
                "import pathlib, sys, time, paths, replaychrome\n"
                "paths.BENCH = pathlib.Path(sys.argv[1])\n"
                "with replaychrome._closed_if_killed(1, 'own'):\n"
                "    time.sleep(60)\n"), str(here)], cwd=paths.BENCH) as caller:
            self.assertTrue(appears("waits"))
            time.sleep(0.1)
            self.assertFalse((here / "told").exists())
            caller.kill()
        self.assertTrue(appears("told"))

    def test_which_quits_its_chrome_whatever_it_is_asked_itself(self):
        own = Path(tempfile.mkdtemp())
        with (mock.patch.object(replaychrome, "browsers", pretend.browsers()) as browsers,
              mock.patch.object(replaychrome, "machine", pretend.machine()) as machine,
              mock.patch.object(replaychrome.signal, "signal") as handled,
              mock.patch.object(sys, "stdin", io.StringIO())):
            replaychrome._wait_for_caller("9342", str(own))
            self.assertEqual([call.args for call in handled.call_args_list],
                             [(number, replaychrome.signal.SIG_IGN) for number in machine.STOPS])
            browsers.quit.assert_called_once_with(9342, own / "chrome")
        self.assertFalse(own.exists())
