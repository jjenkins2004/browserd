import http.client
import json
import subprocess
import tempfile
import types
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

import claude
from tests import pretend

PROMPT, SYSTEM = "Find the cheapest kettle.\n", "You are an agent for browser automation. Your browser is pretended."
ARGV = ["claude", "-p", "--append-system-prompt", SYSTEM]
RULE = "Never tell a person that a thing is done before it was looked at."


def request(system=SYSTEM):
    return {"system": [{"type": "text", "text": "You are Claude Code.\n" + system}],
            "messages": [{"role": "user", "content": [{"type": "text", "text": PROMPT}]}]}


# As abort.start gives it: once it has read its prompt, it sends the API it was told of these requests.
class Claude:
    pid = 4242

    def __init__(self, *requests, says=b"", erred=b"", returncode=0):
        self.returncode, self._requests, self._says = returncode, requests, says
        self.stdin, self.wait = mock.MagicMock(), mock.Mock()
        self.stdin.__exit__.side_effect = self._ask
        self.communicate = mock.Mock(return_value=(says, erred))

    def start(self, kind, argv, **popen):
        self.argv, self._popen = argv, popen
        return self

    def _ask(self, *exc):
        self._popen["stdout"].write(self._says)
        api = urllib.parse.urlsplit(self._popen["env"]["ANTHROPIC_BASE_URL"]).netloc
        for each in self._requests:
            connection = http.client.HTTPConnection(api, timeout=5)
            connection.request("POST", "/v1/messages", json.dumps(each))
            connection.getresponse().read()
            connection.close()

    def poll(self):
        return self.returncode


class Pretended(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.machine = pretend.machine()
        for each in (mock.patch.object(claude, "OWNER", self.home / "owner" / ".claude"),
                     mock.patch.object(claude.paths, "START", self.home / "tmp" / "start"),
                     mock.patch.object(claude, "machine", self.machine),
                     mock.patch.object(claude, "version", lambda: "9.9.9")):
            self.enterContext(each)

    def claude(self, *requests, **ends):
        started = Claude(*requests, **ends)
        self.enterContext(mock.patch.object(claude.abort, "start", started.start))
        return started


class FirstRequest(Pretended):
    def test_a_clean_prompt_passes_whatever_else_claude_asks_first(self):
        self.claude({"messages": [{"role": "user", "content": "quota"}]}, request())
        claude.check_prompt(ARGV, PROMPT)
        self.machine.kill_tree.assert_called_once_with(Claude.pid)

    def test_a_system_line_that_was_cut_on_its_way_is_refused(self):
        self.claude(request(system="You are an agent for browser automation."))
        with self.assertRaisesRegex(RuntimeError, "system line"):
            claude.check_prompt(ARGV, PROMPT)

    def test_a_claude_that_asks_nothing_is_refused_with_what_it_said(self):
        self.claude(says=b"error: unknown option", returncode=1)
        with self.assertRaisesRegex(RuntimeError, "unknown option"):
            claude.check_prompt(ARGV, PROMPT)


class OwnersInstructions(Pretended):
    def check(self, reminder):
        with mock.patch.object(claude, "_first_request", lambda argv, prompt: "\n".join([SYSTEM, reminder, prompt])):
            claude.check_prompt(ARGV, PROMPT)

    def write(self, file, text):
        path = self.home / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_the_owners_instructions_are_found_wherever_claude_loads_them_from(self):
        for file in ("owner/.claude/CLAUDE.md", "owner/.claude/rules/deep/style.md", "tmp/AGENTS.md"):
            path = self.write(file, "# Rules\n\n- %s\n" % RULE)
            with self.subTest(file), self.assertRaises(RuntimeError) as refusal:
                self.check("Contents:\n- %s" % RULE)
            self.assertIn(str(path), str(refusal.exception))
            path.unlink()

    def test_a_short_line_that_the_prompt_holds_too_is_no_sign_of_the_owners_instructions(self):
        self.write("tmp/CLAUDE.md", "# Rules\n")
        self.check("# Rules")

    def test_a_path_of_the_owners_is_found_however_a_system_spells_it(self):
        for owner, spelled in (("/Users/jo/.claude", "/Users/jo/.claude/projects"),
                               ("C:/Users/jo/.claude", r"C:\Users\jo\.claude\projects"),
                               ("C:/Users/jo/.claude", r'{"cwd": "c:\\users\\jo\\.claude"}'),
                               ("C:/Users/jo/.claude", "C:/Users/jo/.claude/projects"),
                               ("C:/Users/jo/.claude", "/c/Users/jo/.claude/projects")):
            with self.subTest(spelled), mock.patch.object(claude, "OWNER", Path(owner)):
                with self.assertRaisesRegex(RuntimeError, "a path in"):
                    self.check(spelled)
                self.check(r"/Users/jo/Projects C:\Users\jo\Projects")


class Ask(Pretended):
    def test_the_answer_comes_without_its_fence(self):
        started = self.claude(says=json.dumps({"result": '```json\n{"a": 1}\n```'}).encode())
        self.assertEqual(json.loads(claude.ask("Judge this.", "claude-opus-5-6")), {"a": 1})
        self.assertIn("claude-opus-5-6", started.argv)
        self.machine.kill_tree.assert_called_once_with(Claude.pid)

    def test_a_prompt_with_half_an_emoji_can_be_sent(self):
        started = self.claude(says=b'{"result": "ok"}')
        claude.ask("a post cut at \ud83d", "claude-opus-5-6")
        self.assertEqual(started.communicate.call_args.args, (b"a post cut at ?",))

    def test_a_failure_says_what_claude_said(self):
        for ends in (dict(says=b'{"is_error": true, "result": "Please run /login"}'),
                     dict(erred=b"Please run /login", returncode=1)):
            with self.subTest(ends):
                self.claude(**ends)
                with self.assertRaisesRegex(RuntimeError, "Please run /login"):
                    claude.ask("Judge this.", "claude-opus-5-6")

    def test_the_check_before_a_batch_says_what_to_do_about_a_sign_in(self):
        self.claude(says=b'{"is_error": true, "result": "Please run /login"}')
        with self.assertRaisesRegex(RuntimeError, "claude auth login"):
            claude.check("claude-opus-5-6")

    def test_a_claude_that_does_not_answer_in_time_is_ended(self):
        self.claude().communicate.side_effect = subprocess.TimeoutExpired("claude", claude.ANSWERS)
        with self.assertRaisesRegex(RuntimeError, "no answer on claude-opus-5-6 in 120 s"):
            claude.check("claude-opus-5-6")
        self.machine.kill_tree.assert_called_once_with(Claude.pid)


class Environment(unittest.TestCase):
    def test_a_child_has_nothing_of_the_session_that_started_it_nor_the_owners_and_waits_for_its_mcp_servers(self):
        outer = {"CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "x", "MCP_CONNECTION_NONBLOCKING": "true", "PATH": "/bin"}
        with mock.patch.object(claude, "os", types.SimpleNamespace(environ=outer)):
            self.assertEqual(claude.env(), {
                "PATH": "/bin", "MCP_CONNECTION_NONBLOCKING": "false", "DISABLE_AUTOUPDATER": "1",
                "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"})
