"""What only a Mac's file has: the words of its programs, its signals, and which app front.js takes for the person's."""
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import machine

if machine.NAME != "Mac":
    raise unittest.SkipTest("of a Mac's file")
from machine import macos  # noqa: E402

BENCH = Path(machine.__file__).parent.parent
FRONT = Path(macos.__file__).with_name("front.js")
# A program in a session of its own, where Ctrl-C is pressed without end while it asks whether it runs itself.
PRESSED = """
import machine, os, signal, threading, time
os.setsid()
signal.signal(signal.SIGINT, lambda *_: None)

def press():
    while True:
        os.killpg(0, signal.SIGINT)
        time.sleep(0.002)

threading.Thread(target=press, daemon=True).start()
print(all(machine.births([os.getpid()]) for _ in range(20)))
"""


def says(text, stderr=""):
    return mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, text, stderr))


class Words(unittest.TestCase):
    def test_what_the_mac_says_of_itself_is_understood(self):
        for ask, said, answer in (
                (macos.lid_closed, '      "AppleClamshellCausesSleep" = Yes\n     "AppleClamshellState" = No\n', False),
                (macos.lid_closed, '      "AppleClamshellCausesSleep" = No\n     "AppleClamshellState" = Yes\n', True),
                (macos.on_battery, "Now drawing from 'AC Power'\n -InternalBattery-0 (id=1)\t70%; charged\n", False),
                (macos.on_battery, "Now drawing from 'Battery Power'\n -InternalBattery-0 (id=1)\t70%\n", True),
                (macos.memory_critical, "2\n", False),
                (macos.memory_critical, "4\n", True)):
            with self.subTest(said), says(said):
                self.assertIs(ask(), answer)

    def test_an_answer_it_cannot_read_is_an_error(self):
        with says(""), self.assertRaises(ValueError):
            macos.lid_closed()

    def test_a_ps_that_fails_does_not_pass_for_nothing_running(self):
        with says("", "ps: operation not permitted"), self.assertRaises(RuntimeError):
            macos.births([1])


class Pasted(unittest.TestCase):
    def test_a_line_pasted_into_a_shell_gives_the_program_the_words_it_was_made_of(self):
        words = ["/a folder/b", "https://shop.com/?q=1&n=2", "read-01,read-02"]
        line = machine.typed([sys.executable, "-c", "import sys; print(sys.argv[1:])", *words])
        done = subprocess.run(["zsh", "-c", line], capture_output=True, text=True)
        self.assertEqual(done.stdout.strip(), str(words), done.stderr)


class Processes(unittest.TestCase):
    def python(self, code):
        process = subprocess.Popen([sys.executable, "-c", code], cwd=BENCH, stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, text=True)
        self.addCleanup(process.communicate)
        self.addCleanup(process.kill)
        assert process.stdin and process.stdout
        return process, process.stdin, process.stdout

    def test_killing_a_tree_waits_until_only_zombies_are_left(self):
        with mock.patch.object(os, "killpg", side_effect=[None, None, PermissionError]) as killed:
            macos.kill_tree(7)
        self.assertEqual(killed.call_count, 3)

    def test_a_second_ctrl_c_makes_nothing_that_runs_look_gone(self):
        self.assertEqual(self.python(PRESSED)[2].read().strip(), "True")

    def test_a_program_that_ends_by_a_signal_died_of_it(self):
        for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            with self.subTest(number):
                process, _, _ = self.python(
                    "import machine, signal, threading; signal.signal(%d, print); "
                    "threading.Thread(target=machine.end_by, args=[%d]).start()" % (number, number))
                self.assertEqual(process.wait(5), -number)

    def test_a_window_that_closes_stops_a_batch_but_not_under_nohup(self):
        for held, stops in ("SIG_DFL", "True"), ("SIG_IGN", "False"):
            with self.subTest(held):
                _, _, said = self.python("import signal; signal.signal(signal.SIGHUP, signal.%s); import machine; "
                                         "print(signal.SIGHUP in machine.STOPS)" % held)
                self.assertEqual(said.read().strip(), stops)

    def test_the_mac_stays_awake_and_the_front_guarded_until_the_program_ends_or_starts_over(self):
        for ends in "", "machine.start_over([sys.executable, '-c', 'import sys; sys.stdin.read()'])":
            with self.subTest(ends):
                _, ask, said = self.python(
                    "import machine, sys; from machine import macos; machine.hold('no-ledger'); "
                    "print(*[held.pid for held in macos._holding], flush=True); sys.stdin.readline(); " + ends)
                awake, front = map(int, said.readline().split())
                self.addCleanup(lambda left: [macos.kill_tree(pid) for pid in macos.births(left)], [awake, front])
                self.wait(lambda: "pid %d(caffeinate)" % awake in subprocess.run(
                    ["pmset", "-g", "assertions"], capture_output=True, text=True).stdout)
                self.assertEqual(len(machine.births([awake, front])), 2)
                ask.write("\n")
                ask.flush()
                self.wait(lambda: not machine.births([awake, front]))

    def wait(self, true):
        end = time.monotonic() + 5
        while not true():
            self.assertLess(time.monotonic(), end)
            time.sleep(0.02)


class Chrome(unittest.TestCase):
    def test_a_folder_is_held_by_the_chrome_its_lock_names_unless_its_pid_has_gone_to_another(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()), "Chrome-Bench")
        folder.mkdir()
        os.symlink("some-mac.local-71", folder / "SingletonLock")
        started = "%s --mute-audio --user-data-dir=" % macos.CHROME
        for command, pid in ((started + str(folder), 71), ("%s%s --no-first-run" % (started, folder), 71),
                             ("%s%s2 --no-first-run" % (started, folder), None), (macos.CHROME, None),
                             ("vim --user-data-dir=%s" % folder, None), ("", None)):
            with self.subTest(command), says(command and command + "\n"):
                self.assertEqual(macos.chrome_pid(folder), pid)

    def test_a_chrome_starts_behind_the_app_in_use_and_shows_no_window(self):
        with says("") as run:
            macos.start_chrome(["--mute-audio"])
        self.assertEqual(run.call_args.args[0],
                         ["open", "-gna", macos.APP, "--args", "--silent-launch", "--mute-audio"])

    def test_a_chrome_that_cannot_start_is_an_error(self):
        with mock.patch.object(macos, "APP", "/nowhere/Chrome.app"), self.assertRaisesRegex(RuntimeError, "nowhere"):
            macos.start_chrome([])


class Front(unittest.TestCase):
    def test_an_app_in_front_is_the_persons_unless_a_batch_started_it_or_it_is_too_new_to_tell(self):
        chrome, rows = "com.google.Chrome", "opening\t8\t/a/folder\nchrome\t7\tborn\t9343\t/a/folder\n"
        apps = [(("com.apple.Notes", 1, 1, rows), True), ((chrome, 7, 600, rows), False),
                ((chrome, 70, 600, rows), True), ((chrome, 8, 600, rows), True), ((chrome, 8, 1, rows), None)]
        asks = "\nrun = ([apps]) => JSON.stringify(JSON.parse(apps).map(app => persons(...app)))"
        done = subprocess.run(["osascript", "-l", "JavaScript", "-e", FRONT.read_text(encoding="utf-8") + asks,
                               json.dumps([app for app, _ in apps])], capture_output=True, text=True)
        self.assertEqual((done.stderr, json.loads(done.stdout)), ("", [persons for _, persons in apps]))
