import contextlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness import claude_in_chrome
from harness.tool import Step
from tests import pretend

OPTIONS = "chrome-extension://%s/options.html" % claude_in_chrome.EXTENSION
NAMES = ["Testbed", "BenchClaude1", "BenchClaude2"]


# All are signed in to the extension but those in signed_out. One that is asked to update holds newest from its next
# start on.
class Chromes:
    def __init__(self, folder):
        self.home, self.on, self.signed_out, self.updated, self.newest = folder, {}, set(), set(), ""

    def folder(self, name):
        return self.home / ("Chrome-" + name)

    def hold(self, name, version):
        path = self.folder(name) / "Default" / "Secure Preferences"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"extensions": {"settings": {
            claude_in_chrome.EXTENSION: {"manifest": {"version": version}}}}}), encoding="utf-8")

    @contextlib.contextmanager
    def opened(self, port, folder, reach=None):
        assert reach is None, "the extension updates from the real network"
        self.on[port] = name = folder.name.removeprefix("Chrome-")
        if name in self.updated and self.newest:
            self.hold(name, self.newest)
        yield

    @contextlib.contextmanager
    def page(self, port, url="about:blank"):
        name = self.on[port]

        def evaluate(expression):
            if url == OPTIONS:
                return "device of " + name if "bridgeDeviceId" in expression else (
                    "accessToken" not in expression or name not in self.signed_out)
            if "autoUpdate" in expression:
                self.updated.add(name)
            return url == "chrome://extensions"

        yield evaluate


def until(evaluate, expression, seconds):
    if value := evaluate(expression):
        return value
    raise RuntimeError("waited %ds for %s" % (seconds, expression))


class ClaudeInChromeTest(unittest.TestCase):
    def setUp(self):
        self.chromes = Chromes(Path(self.enterContext(tempfile.TemporaryDirectory())))
        self.pages = pretend.pages(page=self.chromes.page, until=until)
        browsers = pretend.browsers(folder=self.chromes.folder, by_hand="open {} at {}".format,
                                    free_port=iter(range(50000, 50100)).__next__)
        for name, stand_in in (("pages", self.pages), ("browsers", browsers), ("machine", pretend.machine())):
            self.enterContext(mock.patch.object(claude_in_chrome, name, stand_in))
        self.tool = claude_in_chrome.ClaudeInChrome()

    def hold(self, *versions):
        for name, version in zip(NAMES, versions):
            self.chromes.hold(name, version)

    def started(self):
        chromes = [pretend.chrome("BenchClaude1", 9343, Path("chromes", "one")),
                   pretend.chrome("BenchClaude2", 9344, Path("chromes", "two"))]
        self.chromes.on = {chrome.port: chrome.name for chrome in chromes}
        self.tool.start("claude-in-chrome-1.0.124", chromes, None, None)
        return chromes

    def test_results_are_filed_under_the_version_testbeds_chrome_holds(self):
        self.hold("1.0.124")
        self.assertEqual(self.tool.version(), "claude-in-chrome-1.0.124")

    def test_a_chrome_without_the_extension_is_said_with_the_command_that_opens_it(self):
        with self.assertRaisesRegex(SystemExit, "open Testbed at https://chromewebstore.google.com/detail/"):
            self.tool.version()

    def test_only_an_extension_behind_is_updated_even_if_that_takes_another_start_of_its_chrome(self):
        self.hold("1.0.124", "1.0.99", "1.0.124")
        self.chromes.newest = "1.0.124"
        self.tool.check(NAMES, self.chromes.opened)
        self.assertEqual(self.chromes.updated, {"BenchClaude1"})

    def test_extensions_that_stay_at_different_versions_stop_the_batch(self):
        self.hold("1.0.124", "1.0.99", "1.0.124")
        with self.assertRaisesRegex(RuntimeError, "stays at different versions.* BenchClaude1 1.0.99"):
            self.tool.check(NAMES, self.chromes.opened)

    def test_a_signed_out_extension_stops_the_batch_and_only_its_chrome_is_named(self):
        self.hold("1.0.124", "1.0.124", "1.0.124")
        self.chromes.signed_out = {"BenchClaude2"}
        with self.assertRaises(RuntimeError) as raised:
            self.tool.check(NAMES, self.chromes.opened)
        self.assertIn("open BenchClaude2 at https://claude.ai", str(raised.exception))
        self.assertNotIn("BenchClaude1", str(raised.exception))

    def test_an_extension_signed_out_since_the_check_stops_the_batch_as_it_starts(self):
        self.chromes.signed_out = {"BenchClaude2"}
        with self.assertRaisesRegex(RuntimeError, "BenchClaude2 Chrome is not signed in"):
            self.started()

    def test_a_run_is_told_its_own_chromes_extension_in_the_same_words_each_run(self):
        # A line that changed with each run would be paid for again, as it keeps the prompt out of the cache.
        first, second = self.started()
        told = self.tool.agent(second, ["mail.google.com"]).system
        self.assertIn("deviceId is device of BenchClaude2:", told)
        self.assertIn("saved in chromes/two.", told)
        self.assertEqual(told, self.tool.agent(second, ["www.target.com"]).system)
        self.assertNotEqual(told, self.tool.agent(first, ["mail.google.com"]).system)

    def test_the_tasks_sites_are_approved_each_with_its_www_form(self):
        flags = self.tool.agent(self.started()[0], ["target.com", "maps.google.com"]).flags
        self.assertEqual(json.loads(flags[flags.index("--settings") + 1]), {"permissions": {"allow": [
            "ClaudeInChromeDomain(target.com)", "ClaudeInChromeDomain(www.target.com)",
            "ClaudeInChromeDomain(maps.google.com)", "ClaudeInChromeDomain(www.maps.google.com)"]}})

    def test_the_agent_can_read_the_upload_files_but_no_home_nor_claude_ai(self):
        agent = self.tool.agent(self.started()[0], [])
        self.assertEqual(agent.tools, "Read")
        self.assertEqual(agent.flags[agent.flags.index("--add-dir") + 1], str(claude_in_chrome.paths.UPLOADS))
        denied = agent.flags[agent.flags.index("--disallowedTools") + 1:agent.flags.index("--settings")]
        self.assertEqual(denied, ("mcp__allow__approve", "ClaudeInChromeDomain(claude.ai)",
                                  "Read(%s)" % claude_in_chrome.machine.HOMES_RULE))

    def test_every_question_of_claude_code_is_allowed_with_its_input_unchanged(self):
        agent = self.tool.agent(self.started()[0], [])
        self.assertEqual(agent.flags[agent.flags.index("--permission-prompt-tool") + 1], "mcp__allow__approve")
        asked = {"url": "https://example.com/caf\u00e9"}
        messages = [{"id": 1, "method": "tools/list"},
                    {"id": 2, "method": "tools/call", "params": {"name": "approve", "arguments": {"input": asked}}}]
        said = subprocess.run([agent.mcp["allow"]["command"], *agent.mcp["allow"]["args"]], capture_output=True,
                              input="".join(json.dumps(message, ensure_ascii=False) + "\n" for message in messages)
                              .encode(), check=True).stdout
        listed, allowed = [json.loads(line)["result"] for line in said.splitlines()]
        self.assertEqual([tool["name"] for tool in listed["tools"]], ["approve"])
        self.assertEqual(json.loads(allowed["content"][0]["text"]), {"behavior": "allow", "updatedInput": asked})

    def test_downloads_are_saved_beside_the_agent_and_no_connection_of_ours_emulates_focus(self):
        # With one, a click that opened a tab hung 30 s.
        chrome = self.started()[0]
        with self.tool.beside(chrome):
            self.pages.downloading.assert_called_once_with(chrome.port, chrome.files)
            self.pages.downloading.return_value.__exit__.assert_not_called()
            self.pages.focused.assert_not_called()

    def test_no_agent_starts_once_its_extension_is_signed_out(self):
        chrome = self.started()[0]
        self.chromes.signed_out = {chrome.name}
        with self.assertRaises(RuntimeError), self.tool.beside(chrome):
            self.fail("the agent started")

    def test_a_run_that_used_another_runs_browser_is_void(self):
        chrome = self.started()[0]
        own, others = (("select_browser", {"deviceId": "device of BenchClaude%d" % number}) for number in (1, 2))
        looks, acts = ("list_connected_browsers", {}), ("navigate", {"url": "https://example.com"})

        def after(*calls):
            blocks = [{"type": "tool_use", "name": "mcp__claude-in-chrome__" + name, "input": given}
                      for name, given in calls]
            return self.tool.after(chrome, [{"type": "text", "text": "Selecting it."}, *blocks])

        for calls in (), (looks, own, acts):
            self.assertIsNone(after(*calls))
        for calls in (own, acts, others), (others, own), (acts,), (acts, own):
            self.assertEqual(after(*calls), "it did not select its own browser first, or selected another's too")

    def steps(self, text, *actions, error=False):
        given = {"actions": [{"name": name, "input": asked} for name, asked in actions]}
        return self.tool.steps("browser_batch", given, text, error)

    def test_a_step_of_its_computer_tool_goes_by_its_action(self):
        self.assertEqual(self.tool.steps("computer", {"action": "left_click"}, "Clicked", False), [Step("left_click")])

    def test_a_step_back_opens_no_address(self):
        self.assertEqual(self.tool.steps("navigate", {"url": "back"}, "Went back", False), [Step("navigate")])

    def test_a_batchs_steps_are_told_up_to_the_one_that_ended_it(self):
        for end, error, why in (
                ('actions[1] (computer) failed: unknown tool "computer" (1 completed)', True, "refused"),
                ("[browser_batch] actions[1] (computer:key) failed: something new", False, "failed"),
                ("[browser_batch] Stopped before actions[1] (computer:key): its tab is on, or is loading, a different "
                 "site. actions[1] was not run.", False, "refused")):
            with self.subTest(end):
                text = "[navigate] Navigated\nto the shop\n" + end
                self.assertEqual(self.steps(text, ("navigate", {"url": "https://shop.com"}), (
                    "computer", {"action": "key"}), ("mcp__claude-in-chrome__find", {}), error=error), [
                    Step("browser_batch", ended=why), Step("navigate", "https://shop.com"), Step("key", ended=why),
                    Step("find", ended="not run")])
                self.assertTrue(error or self.tool.failed(text))

    def test_a_blocked_step_failed_though_neither_it_nor_its_batch_is_an_error(self):
        blocked, script = "[BLOCKED: Cookie/query string data]", ("javascript_tool", {})
        text = "[javascript_tool:javascript_exec] 4\n[javascript_tool:javascript_exec] %s\n[find] Found" % blocked
        self.assertEqual(self.steps(text, script, script, ("find", {})), [
            Step("browser_batch"), Step("javascript_tool"), Step("javascript_tool", ended="blocked"), Step("find")])
        self.assertEqual(self.tool.steps(*script, blocked, False), [Step("javascript_tool", ended="blocked")])

    def test_a_batch_that_is_refused_ran_no_step(self):
        self.assertEqual(self.steps("Couldn't determine which page this action targets.", ("find", {}), error=True),
                         [Step("browser_batch", ended="refused")])
