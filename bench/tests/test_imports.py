import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path, PurePosixPath

import imports

OTHERS = {"bench", "browser", "experiments", "tests"}
LAYERED = {
    "paths.py": "import os\n",
    "run.py": "import checks, paths\nfrom harness import TOOLS\nfrom suites import everyday\n",
    "checks.py": "import machine\nfrom chrome import pages\n",
    "state.py": "import machine\n",
    "suites/everyday/__init__.py": "import checks\nfrom . import lines\nimport_module('suites.everyday.' + 'x')\n",
    "suites/everyday/lines.py": "",
    "harness/__init__.py": "from .browserd import Browserd\n",
    "harness/browserd.py": "import machine\nimport paths\nfrom chrome import pages\nfrom harness.tool import Tool\n",
    "harness/tool.py": "import typing\n",
    "chrome/pages.py": "import machine\nimport paths\nfrom chrome.devtools import Connection\n",
    "chrome/devtools.py": "import socket\nfrom .state import kept\n",  # its own state, not the driver's
    "machine/__init__.py": "import sys\nif sys.platform == 'darwin':\n    from .macos import *\n",
    "machine/macos.py": "import os\n",
    "tests/pretend.py": "import machine\nfrom chrome import pages\nfrom harness import tool\n",
    "tests/test_run.py": "import run\nfrom tests import pretend\n",
}


def refused(file=None, line=""):
    texts = LAYERED | ({file: LAYERED.get(file, "") + line + "\n"} if file else {})
    return [(rule, where, name) for rule, where, _, name in
            imports.wrong({PurePosixPath(name): text for name, text in texts.items()}, OTHERS)]


class Layers(unittest.TestCase):
    def test_a_bench_that_keeps_its_layers_passes(self):
        self.assertEqual(refused(), [])

    def test_nothing_imports_browserd_or_the_repos_tests_or_experiments(self):
        for file, line, name in (("harness/browserd.py", "import browser.server", "browser.server"),
                                 ("machine/macos.py", "from browser import system", "browser.system"),
                                 ("tests/test_run.py", "from experiments import x", "experiments.x"),
                                 ("suites/fakes/shop.py", "from tests import throwaway", "tests.throwaway")):
            with self.subTest(file):
                self.assertEqual(refused(file, line), [(imports.OUTSIDE, file, name)])

    def test_no_layer_imports_one_above_it(self):
        for file, line, name in (("machine/macos.py", "import paths", "paths"),
                                 ("chrome/pages.py", "from harness import tool", "harness.tool"),
                                 ("chrome/devtools.py", "import checks", "checks"),
                                 ("harness/tool.py", "from suites.everyday import lines", "suites.everyday.lines"),
                                 ("harness/tool.py", "from ..run import batch", "run.batch"),
                                 ("harness/tool.py", "import_module('suites.' + 'x')", "suites."),
                                 ("paths.py", "import state", "state")):
            with self.subTest(line):
                self.assertEqual(refused(file, line), [(imports.ABOVE, file, name)])

    def test_only_machine_asks_which_system_it_is_on(self):
        for line, name in (("import sys\nMAC = sys.platform == 'darwin'", "sys.platform"),
                           ("from os import name", "os.name"),
                           ("def system():\n    import platform\n    return platform.system()", "platform")):
            with self.subTest(name):
                self.assertEqual(refused("checks.py", line), [(imports.ASKS, "checks.py", name)])


class Hooks(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name)
        root = Path(imports.__file__).resolve().parent.parent
        shutil.copytree(root / ".githooks", self.repo / ".githooks")
        self.write("bench/imports.py", (root / "bench/imports.py").read_text(encoding="utf-8"))
        self.write("browser/server.py", "")
        self.write("bench/run.py", "import paths\n")
        self.git("init", "-q", "-b", "main")
        self.git("add", ".")
        self.git("commit", "-q", "--no-verify", "-m", "one")

    def write(self, name, text):
        (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / name).write_text(text, encoding="utf-8")

    def git(self, *argv, fails=False, folder="."):
        settings = "user.name=x", "user.email=x", "core.hooksPath=.githooks"
        ended = subprocess.run(["git", *(word for setting in settings for word in ("-c", setting)), *argv],
                               cwd=self.repo / folder, capture_output=True, encoding="utf-8")
        self.assertEqual(ended.returncode != 0, fails, ended.stderr)
        return ended.stdout + ended.stderr

    def test_a_commit_is_judged_by_what_is_staged_and_told_how_to_go_on(self):
        self.write("bench/run.py", "import paths\nimport browser.server\n")
        self.git("add", ".")
        self.write("bench/run.py", "import paths\n")
        said = self.git("commit", "-m", "two", fails=True)
        self.assertIn("bench/run.py:2: browser.server", said)
        self.assertIn("git add", said)
        self.git("add", ".")
        self.git("commit", "--allow-empty", "-m", "two")

    def test_a_merge_without_conflicts_is_checked_too(self):
        self.git("checkout", "-q", "-b", "other")
        self.write("bench/state.py", "import browser.server\n")
        self.git("add", ".")
        self.git("commit", "-q", "--no-verify", "-m", "past the hook")
        self.git("checkout", "-q", "main")
        self.write("bench/paths.py", "")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "two")
        self.assertIn("bench/state.py:1: browser.server", self.git("merge", "--no-edit", "other", fails=True))

    def test_another_worktree_is_judged_by_its_own_files(self):
        self.git("worktree", "add", "-q", "-b", "other", "tree")
        self.write("tree/bench/run.py", "import browser.server\n")
        self.assertIn("bench/run.py:1: browser.server", self.git("commit", "-a", "-m", "two", fails=True, folder="tree"))

    def test_a_branch_without_the_benchmark_has_nothing_to_check(self):
        self.git("rm", "-q", "-r", "bench")
        self.git("commit", "-q", "-m", "two")
