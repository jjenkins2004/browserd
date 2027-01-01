import contextlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness import playwright
from harness.tool import Step
from tests import pretend


class PlaywrightTest(unittest.TestCase):
    def setUp(self):
        self.cache = Path(self.enterContext(tempfile.TemporaryDirectory()))
        npm = subprocess.CompletedProcess([], 0, stdout="%s\n" % self.cache)
        for patch in (mock.patch.object(playwright.subprocess, "run", return_value=npm),
                      mock.patch.object(playwright.shutil, "which", lambda program: "found/" + program)):
            self.enterContext(patch)
        self.addCleanup(playwright._installed.cache_clear)
        self.tool = playwright.Playwright()

    def keep(self, folder, version):
        package = self.cache / "_npx" / folder / "node_modules/@playwright/mcp"
        package.mkdir(parents=True)
        package.joinpath("package.json").write_text(
            json.dumps({"version": version, "bin": {"playwright-mcp": "cli.js"}}), encoding="utf-8")
        return str(package / "cli.js")

    def test_node_starts_the_measured_version_from_the_copy_npx_keeps(self):
        self.keep("older", "0.0.81")
        program = self.keep("measured", "0.0.82")
        self.keep("newer", "0.0.83")
        server = self.tool.agent(pretend.chrome(), []).mcp["playwright"]
        self.assertEqual([server["command"], server["args"][0]], ["found/node", program])

    def test_a_version_npx_does_not_keep_is_said_before_the_batch(self):
        self.keep("newer", "0.0.83")
        with self.assertRaisesRegex(RuntimeError, "run `npx @playwright/mcp@0.0.82 --version` once"):
            self.tool.check(["BenchRun1"], None)

    def test_the_server_attaches_to_the_runs_chrome_and_may_upload_any_file(self):
        self.keep("measured", "0.0.82")
        chrome = pretend.chrome(port=9344, files=Path("chromes", "BenchRun2"))
        self.assertEqual(self.tool.agent(chrome, []).mcp["playwright"]["args"][1:], [
            "--cdp-endpoint", "http://127.0.0.1:9344", "--output-dir", str(chrome.files),
            "--allow-unrestricted-file-access"])

    def test_the_agent_is_told_where_downloads_go_in_the_same_words_each_run(self):
        # A line that changed with each run would be paid for again, as it keeps the prompt out of the cache.
        self.keep("measured", "0.0.82")
        chrome = pretend.chrome(files=Path("chromes", "BenchRun1"))
        first, second = (self.tool.agent(chrome, [host]) for host in ("mail.google.com", "www.target.com"))
        self.assertIn("saved in chromes/BenchRun1.", first.system)
        self.assertEqual(first, second)

    def test_downloads_are_saved_and_focus_is_emulated_as_long_as_the_agent_runs(self):
        on = set()

        @contextlib.contextmanager
        def holding(*what):
            on.add(what)
            yield
            on.remove(what)

        chrome = pretend.chrome()
        with mock.patch.object(playwright, "pages", pretend.pages(downloading=holding, focused=holding)):
            with self.tool.beside(chrome):
                self.assertEqual(on, {(chrome.port, chrome.files), (chrome.port,)})
        self.assertEqual(on, set())

    def test_a_call_is_told_with_its_address_and_how_it_ended(self):
        for text, error, ended in (
                ("### Page", False, ""), (None, False, "no answer"),
                ("Error: Ref e12 not found in the current page snapshot.", True, "gone"),
                ("Error: strict mode violation: getByText('Add') resolved to 2 elements", True, "several"),
                ('"#add" does not match any elements.', True, "no match"),
                ("TimeoutError: locator.click: Timeout 5000ms exceeded.", True, "timeout"),
                ("does not handle the modal state.", True, "refused"), ("Error: something new", True, "failed")):
            with self.subTest(ended):
                self.assertEqual(self.tool.steps("browser_navigate", {"url": "https://shop.com"}, text, error),
                                 [Step("browser_navigate", "https://shop.com", None, ended)])
