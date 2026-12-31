"""What only Windows' file does: a desktop of our own, what ends with the program that started it and what outlives it,
who holds a Chrome's lockfile, and how a program hears Ctrl-C there."""
import signal
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import machine

if machine.NAME != "PC":
    raise unittest.SkipTest("of Windows' file")
from machine import windows  # noqa: E402

BENCH = Path(machine.__file__).parent.parent
SLEEP = "import time; time.sleep(60)"
NO_WINDOW = 0x08000000
DESKTOP = """
import ctypes
user32, name = ctypes.WinDLL("user32"), ctypes.create_unicode_buffer(99)
user32.GetThreadDesktop.restype = ctypes.c_void_p
desktop = ctypes.c_void_p(user32.GetThreadDesktop(ctypes.windll.kernel32.GetCurrentThreadId()))
user32.GetUserObjectInformationW(desktop, 2, name, ctypes.sizeof(name), None)
print(name.value)
"""
WAITS = """
import ctypes, signal, subprocess, sys, time
import machine
ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)  # what SSH starts ignores Ctrl-C

def heard(number, frame):
    time.sleep(0.3)
    print("heard", number, "agent", agent.poll(), flush=True)
    machine.end_by(number)

signal.signal(signal.SIGINT, heard)
agent = machine.start([sys.executable, "-c", "import time; time.sleep(10)"], stdout=subprocess.DEVNULL)
print(flush=True)
agent.wait()
"""
PRESS = """
import ctypes, sys
kernel32 = ctypes.windll.kernel32
kernel32.FreeConsole()
kernel32.AttachConsole(int(sys.argv[1]))
kernel32.SetConsoleCtrlHandler(None, True)
sys.exit(not kernel32.GenerateConsoleCtrlEvent(0, 0))
"""


class Windows(unittest.TestCase):
    def python(self, code, *argv, **popen):
        process = subprocess.Popen([sys.executable, "-c", code, *map(str, argv)], cwd=BENCH, stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, text=True, **popen)
        self.addCleanup(process.communicate)
        self.addCleanup(process.kill)
        assert process.stdout
        return process, process.stdout

    def test_what_it_starts_opens_its_windows_on_a_desktop_nobody_sees(self):
        nested = "import subprocess, sys; subprocess.run([sys.executable, '-c', sys.argv[1]])"
        self.assertEqual(self.python(nested, DESKTOP)[1].read().strip(), windows.DESKTOP)

    def test_programs_that_did_not_start_each_other_share_that_desktop(self):  # as a status asked for during a batch
        given = windows._given
        self.addCleanup(setattr, given, "text", given.text)
        self.addCleanup(setattr, given, "length", given.length)
        given.text, given.length = "Default", 2 * len("Default")
        _, said = self.python("import machine, sys; machine.start([sys.executable, '-c', sys.argv[1]]).wait()", DESKTOP)
        self.assertEqual(said.read().strip(), windows.DESKTOP)

    def test_a_program_ends_with_the_one_that_started_it(self):
        starter, said = self.python(
            "import machine, subprocess, sys; print(machine.start([sys.executable, '-c', sys.argv[1]], "
            "stdout=subprocess.DEVNULL).pid, flush=True); sys.stdin.read()", SLEEP)
        agent = int(said.readline())
        self.assertEqual([*machine.births([agent])], [agent])
        starter.kill()
        end = time.monotonic() + 5
        while machine.births([agent]):
            self.assertLess(time.monotonic(), end)
            time.sleep(0.02)

    def test_a_chrome_outlives_the_program_that_started_it_until_it_is_killed(self):
        starter, said = self.python(
            "import machine, sys; from machine import windows; windows.CHROME = sys.executable; "
            "machine.start_chrome(['-c', sys.argv[1]]); print(*windows._jobs, flush=True); sys.stdin.read()", SLEEP)
        chrome = int(said.readline())
        self.addCleanup(machine.kill_tree, chrome)
        starter.kill()
        starter.wait()
        time.sleep(0.2)
        self.assertEqual([*machine.births([chrome])], [chrome])
        machine.kill_tree(chrome)
        self.assertEqual(machine.births([chrome]), {})

    def test_a_line_pasted_into_powershell_gives_the_program_the_words_it_was_made_of(self):
        words = [r"C:\a folder\b", "https://shop.com/?q=1&n=2", "read-01,read-02", "1e88394"]
        line = machine.typed([sys.executable, "-c", "import sys; print(sys.argv[1:])", *words])
        done = subprocess.run(["powershell", "-NoProfile", "-Command", line], capture_output=True, text=True)
        self.assertEqual(done.stdout.strip(), str(words), done.stderr)

    def test_a_folder_is_held_by_the_program_that_has_its_lockfile_open(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        holder, said = self.python("import sys; held = open(sys.argv[1], 'w'); print(flush=True); sys.stdin.read()",
                                   folder / "lockfile")
        said.readline()
        self.assertEqual(machine.chrome_pid(folder), holder.pid)
        holder.kill()
        holder.wait()
        self.assertIsNone(machine.chrome_pid(folder))  # as after a power cut, which leaves the file behind

    def test_ctrl_c_is_heard_at_once_while_the_program_waits_for_another_which_hears_nothing(self):
        batch, said = self.python(WAITS, creationflags=NO_WINDOW)
        said.readline()
        subprocess.run([sys.executable, "-c", PRESS, str(batch.pid)], check=True, creationflags=NO_WINDOW)
        self.assertEqual(said.read().strip(), "heard %d agent None" % signal.SIGINT)
        self.assertEqual(batch.wait(), 0xC000013A)

    def test_a_timed_wait_ends_on_time(self):  # as those that hand out the replay's answers
        late, asleep = [], threading.Condition()
        with asleep:
            for _ in range(20):
                begun = time.perf_counter()
                asleep.wait(0.005)
                late.append(time.perf_counter() - begun - 0.005)
        self.assertLess(statistics.median(late), 0.004)

    def test_a_file_that_stays_open_is_not_replaced_in_silence(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (folder / "new").touch()
        with (folder / "read").open("w"), mock.patch.object(windows.time, "monotonic", side_effect=[0, 1, 2, 9]):
            with self.assertRaises(PermissionError):
                machine.replace(folder / "new", folder / "read")
