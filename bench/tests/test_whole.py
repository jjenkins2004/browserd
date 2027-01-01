"""The one place where a test crosses the layers: measure.py's command from its checks to its table, in a process of its
own, on three headless Chromes. whole/ holds what stands in for the rest: batch.py for the tools, the tasks and the
machine's state, pretended_claude.py for Claude Code."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import machine

WHOLE = Path(__file__).with_name("whole")
TASKS = "count-boxes-01", "count-jars-01"


class Whole(unittest.TestCase):
    def setUp(self):
        self.data = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.addCleanup(lambda: [machine.kill_tree(pid) for pid in self.chromes()])
        claude, run = self.data / "claude", (sys.executable, WHOLE / "pretended_claude.py")
        claude.write_text("#!/bin/sh\nexec '%s' '%s' \"$@\"\n" % run, encoding="utf-8")
        claude.chmod(0o755)
        claude.with_suffix(".cmd").write_text('@"%s" "%s" %%*\n' % run, encoding="utf-8")  # the one Windows finds
        self.env = {**os.environ, "BROWSERD_BENCH_DATA": str(self.data), "BROWSERD_BENCH_CLAUDE": str(claude),
                    "PYTHONPATH": str(WHOLE.parent.parent)}

    def chromes(self):
        return [pid for folder in self.data.glob("chromes/*") if (pid := machine.chrome_pid(folder))]

    def measure(self, runs):
        done = subprocess.run([sys.executable, str(WHOLE / "batch.py"), "pretended", "sonnet-5.6", "--runs", str(runs)],
                              env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
                              timeout=60)
        self.assertEqual(len(list(self.data.glob("chromes/*"))), 3, done.stdout)
        self.assertEqual(self.chromes(), [], done.stdout)
        self.assertFalse((self.data / "started.txt").exists(), done.stdout)
        [folder] = self.data.glob("results/*")
        return done.returncode, done.stdout, json.loads((folder / "runs.json").read_text(encoding="utf-8"))["runs"]

    def assert_finished(self, runs):
        code, said, found = self.measure(runs)
        self.assertEqual(code, 0, said)
        self.assertEqual(found, {"%s-r%d" % (task, number): {"state": "done", "passed": True, "share": 1.0}
                                 for task in TASKS for number in range(1, runs + 1)}, said)
        for task in TASKS:
            self.assertRegex(said, r"(?m)^%s +%d/%d 100%%" % (task, runs, runs))
        return set(re.findall(r"(?m)^(\S+): done in", said))

    def test_a_batch_goes_from_the_command_to_its_table(self):
        self.assert_finished(1)

    def test_a_batch_that_is_ended_in_the_middle_carries_on(self):
        (self.data / "quit").touch()
        code, said, found = self.measure(2)
        self.assertEqual(code, 1, said)
        lost = re.search(r"(?m)^ABORT: the BenchRun\d Chrome was lost in the middle of (\S+)$", said)
        assert lost, said
        self.assertEqual(found[lost[1]]["state"], "cut off", said)
        self.assertTrue(list(self.data.glob("_invalid/*-%s-*/%s.part" % (lost[1], lost[1]))), said)
        self.assertEqual(machine.births([int((self.data / "quitter").read_text(encoding="utf-8"))]), {})

        self.assertEqual(self.assert_finished(2), {name for name, run in found.items() if run["state"] != "done"})
