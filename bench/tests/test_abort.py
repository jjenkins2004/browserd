import contextlib
import io
import os
import signal
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import abort
import paths
import state
from tests import pretend

ABOUT = {"arm": "pretend", "browser_version": "1", "model": "claude-opus-5-6", "benchmark_version": "V6",
         "quick": False}


class Ended(BaseException):
    pass


class Case(unittest.TestCase):
    def setUp(self):
        self.births, self.open, self.told = {1: "today"}, {}, []
        data = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.folders = {port: data / str(port) for port in (9343, 9344, 9345)}
        self.machine = pretend.machine(
            start=self._start, births=lambda pids: {pid: self.births[pid] for pid in pids if pid in self.births},
            kill_tree=self._kill, chrome_pid=self.open.get, replace=os.replace,
            start_over=lambda argv: self._end("started over", argv), end_by=lambda number: self._end("signal", number))
        self.browsers = pretend.browsers(opened=self._opened, quit=self._quit)
        self.timer, self.screen = mock.Mock(), io.StringIO()
        for target, name, value in (
                (abort, "machine", self.machine), (state, "machine", self.machine), (abort, "browsers", self.browsers),
                (abort, "LEDGER", data / "started.txt"), (paths, "DATA", data), (paths, "RESULTS", data / "results"),
                (paths, "INVALID", data / "_invalid"), (abort, "_held", None), (abort, "_batch", None),
                (abort, "_signalled", None), (abort, "_aborting", threading.Lock()), (state, "lock", threading.RLock()),
                (threading, "Timer", mock.Mock(return_value=self.timer)),
                (threading, "excepthook", threading.excepthook), (sys, "__stdout__", self.screen),
                (os, "_exit", lambda code: self._end("exit", code))):
            self.enterContext(mock.patch.object(target, name, value))
        self.addCleanup(lambda: abort._held and abort._held.close())

    def _end(self, *how):
        self.told.append(how)
        raise Ended

    def _start(self, argv, **popen):
        pid = 100 + len(self.births)
        self.births[pid] = "today"
        return mock.Mock(pid=pid)

    def _kill(self, pid):
        self.told.append(("killed", pid))
        self.births.pop(pid, None)

    def appears(self, port):
        self.open[self.folders[port]] = port
        self.births[port] = "today"

    @contextlib.contextmanager
    def _opened(self, port, folder, reach=None, *, kept=True, headless=False, before, after):
        before()
        self.appears(port)
        after(port)
        yield

    def _quit(self, port, folder, pid=None):
        self.told.append(("quit", port, pid))
        self.births.pop(self.open.pop(folder, None), None)

    def begin(self, *ports):
        for port in ports:
            self.enterContext(abort.opened(port, self.folders[port]))

    def batch(self):
        abort.alone()
        folder = state.create(ABOUT, {}, {"email-03": 2})
        abort.armed(folder, ["measure.py", "again"])
        return folder


class Closing(Case):
    def test_the_programs_are_killed_and_then_the_chromes_asked_to_quit(self):
        abort.alone()
        self.begin(9343)
        agent = abort.start("claude", ["claude", "-p"])
        abort.close()
        self.assertEqual(self.told, [("killed", agent.pid), ("quit", 9343, 9343)])
        self.assertFalse(abort.LEDGER.exists())

    def test_a_chrome_that_has_not_answered_yet_is_quit_too(self):
        abort.alone()

        def dies_before_it_answers(port, folder, reach=None, *, kept, before, after):
            before()
            self.appears(port)
            raise Ended

        self.browsers.opened.side_effect = dies_before_it_answers
        with self.assertRaises(Ended):
            abort.opened(9343, self.folders[9343])
        with mock.patch.object(self.browsers, "quit"):
            self.assertEqual(abort.close_left(), ["chrome (pid 9343)"])
        self.assertEqual(abort.close_left(), [])
        self.assertEqual(self.told, [("quit", 9343, None)])

    def test_the_next_start_closes_what_a_killed_batch_left_though_its_last_row_was_cut_short(self):
        abort.alone()
        self.begin(9343)
        with abort.LEDGER.open("a") as ledger:
            ledger.write("claude\t10")
        abort._held.close()
        self.machine.lock.side_effect = lambda held: self.told.append("waited until no other batch runs")
        abort.alone()
        self.assertEqual(self.told, ["waited until no other batch runs", ("quit", 9343, 9343)])

    def test_a_persons_chrome_on_the_folder_and_another_program_with_the_pid_are_left_alone(self):
        abort.alone()
        self.begin(9343)
        agent = abort.start("claude", ["claude", "-p"])
        self.births = {4242: "today", agent.pid: "tomorrow"}
        self.open[self.folders[9343]] = 4242
        self.assertEqual(abort.close_left(), [])
        self.assertEqual(self.told, [])

    def test_the_chromes_quit_side_by_side_and_one_that_hangs_is_named_and_stops_the_next_start(self):
        abort.alone()
        self.begin(9343, 9344, 9345)
        over, both = threading.Event(), threading.Barrier(2)
        self.addCleanup(over.set)

        def quit(port, folder, pid):
            over.wait() if port == 9343 else both.wait(1)
            self._quit(port, folder, pid)

        self.browsers.quit.side_effect = quit
        with mock.patch.object(abort, "QUIT", 0.05):
            self.assertEqual(abort.close_left(), ["chrome (pid 9343)"])
            abort._held.close()
            with self.assertRaisesRegex(SystemExit, "would not close: chrome .pid 9343"):
                abort.alone()

    def test_a_program_that_cannot_be_noted_does_not_go_on_unseen(self):
        abort.alone()
        with mock.patch.object(abort, "LEDGER", Path("no", "such", "folder")), self.assertRaises(OSError):
            abort.start("claude", ["claude", "-p"])
        self.assertEqual([what for what, _ in self.told], ["killed"])

    def test_only_a_batch_keeps_a_ledger(self):
        abort.start("claude", ["claude", "--version"])
        self.begin(9343)
        self.assertFalse(abort.LEDGER.exists())


class Aborting(Case):
    def test_it_closes_all_sets_the_cut_off_runs_aside_and_says_how_to_carry_on(self):
        folder = self.batch()
        abort.start("claude", ["claude", "-p"])
        (folder / "email-03-r1.part").write_text("")
        with self.assertRaises(Ended):
            abort.abort("the lid is closed")
        self.assertEqual([what for what, _ in self.told], ["killed", "exit"])
        self.assertEqual(state.runs(folder)["email-03-r1"], {"state": state.CUT, "why": "cut off: the lid is closed"})
        self.assertEqual((folder / "log.txt").read_text().splitlines(), [
            "ABORT: the lid is closed", "cut off: email-03-r1", state.summary(folder),
            "all the batch started is closed", "carry on with: measure.py again"])

    def test_neither_half_a_character_nor_a_closed_window_keeps_it_from_closing(self):
        self.batch()
        abort.start("claude", ["claude", "-p"])
        with (mock.patch.object(sys, "__stdout__", mock.Mock(write=mock.Mock(side_effect=OSError))),
              self.assertRaises(Ended)):
            abort.abort("a page said \ud83d")
        self.assertEqual(self.told[-1], ("exit", 1))
        self.assertFalse(abort.LEDGER.exists())

    def test_after_a_lost_connection_it_starts_over_with_the_lock_free_and_no_limit(self):
        self.batch()
        with self.assertRaises(Ended):
            abort.abort("no internet", again=["measure.py", "again"])
        self.assertEqual(self.told, [("started over", ["measure.py", "again"])])
        self.assertTrue(abort._held.closed)
        self.timer.cancel.assert_called_once()

    def test_it_ends_and_never_starts_over_when_nothing_can_be_looked_at_set_aside_or_logged(self):
        folder = self.batch()
        (folder / "log.txt").mkdir()
        (folder / "email-03-r1.part").write_text("")
        self.machine.births.side_effect = RuntimeError("ps failed")
        self.machine.replace.side_effect = OSError("the disk is full")
        with self.assertRaises(Ended):
            abort.abort("no internet", again=["measure.py", "again"])
        self.assertEqual(self.told, [("exit", 1)])
        self.timer.start.assert_called_once()
        self.assertIn("STILL OPEN, for the next start to close: perhaps all of it, as looking failed: ps failed",
                      self.screen.getvalue())

    def test_no_run_lands_once_it_has_begun(self):
        folder = self.batch()
        with self.assertRaises(Ended):
            abort.abort("the lid is closed")
        (folder / "email-03-r1.part").write_text("")
        landing = threading.Thread(target=state.land, args=(folder, "email-03-r1"))
        landing.start()
        self.addCleanup(landing.join)
        self.addCleanup(state.lock.release)
        landing.join(0.05)
        self.assertFalse((folder / "email-03-r1.jsonl").exists())

    def test_a_second_abort_leaves_it_to_the_first(self):
        self.batch()
        abort._aborting.acquire()
        with (mock.patch.object(threading, "Event", return_value=mock.Mock(wait=mock.Mock(side_effect=Ended))),
              self.assertRaises(Ended)):
            abort.abort("the lid is closed")
        self.assertEqual(self.told, [])

    def test_a_signal_aborts_and_ends_this_process_as_it_would_have(self):
        with mock.patch.object(signal, "signal") as signals:
            self.batch()
        with mock.patch.object(threading, "Thread") as thread:
            dict(call.args for call in signals.call_args_list)[signal.SIGINT](signal.SIGINT, None)
        (_, asked) = thread.call_args
        self.assertEqual(asked["args"], ("Ctrl-C",))
        with self.assertRaises(Ended):
            asked["target"]("Ctrl-C", again=["measure.py", "again"])
        self.assertEqual(self.told, [("signal", signal.SIGINT)])
