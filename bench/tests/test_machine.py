"""What each system's file in machine/ has to do, on the real machine and whichever that is. No test starts a real
Chrome with start_chrome; finding a Chrome's pid is in test_browsers.py."""
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import machine

BENCH = Path(machine.__file__).parent.parent
SLEEP = "import time; time.sleep(60)"


class Machine(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def python(self, code, *argv):
        process = machine.start([sys.executable, "-c", code, *map(str, argv)], cwd=BENCH, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, text=True)
        self.addCleanup(process.communicate)
        self.addCleanup(machine.kill_tree, process.pid)
        assert process.stdout
        return process, process.stdout

    def until(self, true, seconds=5):
        end = time.monotonic() + seconds
        while not true():
            self.assertLess(time.monotonic(), end, "waited %d s" % seconds)
            time.sleep(0.01)

    def test_each_question_about_the_machine_is_answered_yes_or_no(self):
        for ask in (machine.lid_closed, machine.on_battery, machine.memory_critical, machine.desktop_shown):
            with self.subTest(ask.__name__):
                self.assertIsInstance(ask(), bool)

    def test_cpu_times_grow_and_the_idle_ones_are_part_of_all(self):
        idle, whole = machine.cpu_times()
        self.until(lambda: machine.cpu_times()[1] > whole)
        later_idle, later_whole = machine.cpu_times()
        self.assertGreaterEqual(later_idle, idle)
        self.assertLessEqual(later_idle - idle, later_whole - whole)

    def test_time_awake_does_not_count_as_slept(self):
        before = machine.slept()
        time.sleep(0.2)
        self.assertAlmostEqual(machine.slept(), before, delta=0.1)

    # The pid of a program that starts another with start, and ends; and the pid of that other, which may go with it.
    def left_by(self, start):
        starter, said = self.python("import machine, subprocess, sys; print(%s([sys.executable, '-c', sys.argv[1]], "
                                    "stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL).pid)" % start, SLEEP)
        left = int(said.readline())
        starter.wait()
        return starter.pid, left

    def test_a_tree_is_dead_once_killed_even_if_its_first_program_ended_before(self):
        first, left = self.left_by("subprocess.Popen")
        self.assertIn(left, machine.births([left]))
        machine.kill_tree(first)
        self.assertEqual(machine.births([left]), {})

    def test_a_tree_that_another_program_started_is_dead_once_killed(self):  # as a killed batch's is by the next
        _, left = self.left_by("machine.start")
        machine.kill_tree(left)
        self.assertEqual(machine.births([left]), {})

    def test_the_machine_can_be_held_and_ctrl_c_stops_a_batch(self):
        _, said = self.python("import machine, signal, sys; machine.hold(sys.argv[1]); "
                              "print(signal.SIGINT in machine.STOPS)", self.folder / "started.txt")
        self.assertEqual(said.readline().strip(), "True")

    def test_a_program_that_has_ended_has_no_birth_and_killing_it_does_nothing(self):
        ended, _ = self.python("")
        self.until(lambda: not machine.births([ended.pid]))  # not waited for, as a run that timed out is not yet
        self.assertEqual(list(machine.births([os.getpid(), ended.pid])), [os.getpid()])
        machine.kill_tree(ended.pid)

    def test_a_later_process_has_another_birth(self):
        def birth():
            pid = self.python(SLEEP)[0].pid
            return machine.births([pid])[pid]

        first = birth()
        self.until(lambda: time.sleep(0.2) or birth() != first)

    def test_a_birth_reads_the_same_in_another_time_zone_and_language(self):
        here = machine.births([os.getpid()])
        with mock.patch.dict(os.environ, TZ="Asia/Tokyo", LC_ALL="de_DE.UTF-8"):
            self.assertEqual(machine.births([os.getpid()]), here)

    def test_a_lock_is_held_until_its_process_ends(self):
        hold = ("import machine, sys; handle = open(sys.argv[1], 'w'); print('asks', flush=True); "
                "machine.lock(handle); open(sys.argv[2], 'w').close(); sys.stdin.read()")
        first, _ = self.python(hold, self.folder / "lock", self.folder / "first")
        self.until((self.folder / "first").exists)
        _, said = self.python(hold, self.folder / "lock", self.folder / "second")
        said.readline()
        time.sleep(0.2)
        self.assertFalse((self.folder / "second").exists())
        first.kill()
        self.until((self.folder / "second").exists)

    def test_a_file_someone_reads_is_replaced(self):
        source, target = self.folder / "new", self.folder / "read"
        source.write_text("new", encoding="utf-8")
        target.write_text("old", encoding="utf-8")
        reader = target.open(encoding="utf-8")
        closing = threading.Timer(0.2, reader.close)
        closing.start()
        self.addCleanup(closing.join)
        machine.replace(source, target)
        self.assertEqual(target.read_text(encoding="utf-8"), "new")
        self.assertFalse(source.exists())

    def test_a_program_that_starts_over_is_the_same_one_to_who_waits_for_it(self):
        process, said = self.python(
            "import machine, sys, threading; threading.Thread(target=machine.start_over, args=["
            "[sys.executable, '-c', 'import sys; print(\"again\"); sys.exit(7)']]).start()")
        self.assertEqual(said.read().strip(), "again")
        self.assertEqual(process.wait(), 7)

    def test_a_program_that_ends_by_a_signal_goes_no_further_and_did_not_succeed(self):
        process, said = self.python("import machine, sys; machine.end_by(int(sys.argv[1])); print('went on')",
                                    int(signal.SIGINT))
        self.assertEqual(said.read(), "")
        self.assertNotEqual(process.wait(), 0)

    def test_a_folder_nobody_holds_has_no_pid(self):
        self.assertIsNone(machine.chrome_pid(self.folder))

    def test_the_installed_chrome_and_its_version_are_found(self):
        self.assertTrue(Path(machine.CHROME).is_file())
        self.assertRegex(machine.chrome_version(), r"^\d+(\.\d+){3}$")
