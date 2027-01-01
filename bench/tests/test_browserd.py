"""browserd's file against a repo of the test's own, whose commits hold a small server in browserd's place. The server
answers as browserd's MCP and page do, and writes what it was told in its records."""
import contextlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import paths
from harness import browserd
from harness.tool import Step
from tests import pretend

SERVER = '''
import http.server, json, os, pathlib, tempfile, threading
run, sessions = pathlib.Path(".run"), []
ports = json.loads((run / "ports.json").read_text())

def told(*what):
    with (run / "told.txt").open("a") as file:
        file.write(json.dumps(what) + "\\n")

def tool(name, arguments):
    if name == "session_start":
        sessions.append("aaaa%02d" % len(sessions))
        return False, "session %s, on the %s profile. Pass it on." % (sessions[-1], arguments["profile"])
    if name == "queue":
        return False, "tab 1a\\n--- stopped at step 2"
    told(name, arguments)
    return name == "tab_open", "it is refused" if name == "tab_open" else "done"

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def answer(self, code, text):
        self.send_response(code)
        self.end_headers()
        self.wfile.write(text.encode())

    def do_GET(self):
        self.answer(200, '<script>const TOKEN = "a-token"</script>')

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/mcp":
            failed, text = tool(**body["params"])
            result = {"isError": failed, "content": [{"type": "text", "text": text}]}
            return self.answer(200, json.dumps({"id": body["id"], "result": result}))
        if (self.headers["Origin"], self.headers["X-Browserd-Token"]) != (
                "http://127.0.0.1:%d" % ports["page"], "a-token"):
            return self.answer(403, "only the browserd page itself may ask this")
        if body["session"] == "stuck1":
            return self.answer(400, json.dumps({"error": "its tab does not close"}))
        if body["session"] not in sessions:
            return self.answer(400, json.dumps({"error": "there is no open session"}))
        sessions.remove(body["session"])
        told("closed", body["session"])
        self.answer(200, "{}")

told("began", pathlib.Path("VERSION").read_text(), tempfile.gettempdir(), os.environ.get("BROWSERD_HOME"))
http.server.ThreadingHTTPServer.allow_reuse_address = False  # as browserd's: Windows lets two hold a port otherwise
mcp, page = (http.server.ThreadingHTTPServer(("127.0.0.1", ports[name]), Handler) for name in ("mcp", "page"))
(run / "server.pid").write_text(str(os.getpid()))
threading.Thread(target=page.serve_forever, daemon=True).start()
mcp.serve_forever()
'''
FOLDER = Path()
REPO = Path()


def git(*argv, tree=None):
    return subprocess.run(["git", "-C", str(tree or REPO), *argv], check=True, capture_output=True, text=True,
                          encoding="utf-8").stdout.strip()


def commit(text):
    (REPO / "VERSION").write_text(text, encoding="utf-8")
    (REPO / "browser" / "server.py").write_text(SERVER, encoding="utf-8")
    git("add", ".")
    git("commit", "--quiet", "--message", text)


# The repo: main has two commits, and the branch fix adds one to the first.
def setUpModule():
    global FOLDER, REPO
    folder = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(folder.cleanup)
    FOLDER = Path(folder.name).resolve()
    REPO = FOLDER / "repo"
    (REPO / "browser").mkdir(parents=True)
    # Without the caller's own git settings, and above all not on the repo that a commit hook's GIT_DIR names.
    own = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    (FOLDER / "gitconfig").write_text("[user]\nname = a\nemail = a@example.com\n", encoding="utf-8")
    own |= {"GIT_CONFIG_GLOBAL": str(FOLDER / "gitconfig"), "GIT_CONFIG_NOSYSTEM": "1",
            "BROWSERD_HOME": str(FOLDER / "theirs")}
    patch = mock.patch.dict(os.environ, own, clear=True)
    patch.start()
    unittest.addModuleCleanup(patch.stop)
    git("init", "--quiet", "--initial-branch=main")
    (REPO / ".gitignore").write_text(".run/\n", encoding="utf-8")
    commit("first")
    git("switch", "--quiet", "--create", "fix")
    commit("fix")
    git("switch", "--quiet", "main")
    commit("second")


class Case(unittest.TestCase):
    tool = browserd.Browserd()
    chrome = pretend.chrome("BenchRun1")

    @classmethod
    def place(cls, clean):
        folder = Path(tempfile.mkdtemp(dir=FOLDER))
        with socket.socket() as one, socket.socket() as other:
            one.bind(("127.0.0.1", 0))
            other.bind(("127.0.0.1", 0))
            ports = {"mcp": one.getsockname()[1], "page": other.getsockname()[1]}
        cls.tree, cls.data, cls.log = folder / "measure", folder / "data", folder / "server.log"
        cls.scratch = folder / "scratch"
        for patch in (mock.patch.multiple(paths, ROOT=REPO, DATA=cls.data, SCRATCH=cls.scratch),
                      mock.patch.multiple(browserd, TREE=cls.tree, RECORDS=cls.tree / ".run", PORTS=ports,
                                          MCP="http://127.0.0.1:%(mcp)d/mcp" % ports,
                                          PAGE="http://127.0.0.1:%(page)d" % ports)):
            patch.start()
            clean(patch.stop)

    # npm is the program that runs in npm's place.
    @classmethod
    def start(cls, clean, version, *chromes, npm="pass"):
        started = contextlib.ExitStack()
        clean(started.close)

        def start(kind, argv, **popen):
            process = subprocess.Popen([sys.executable, "-c", npm] if kind == "npm" else argv, **popen)
            started.callback(process.wait)
            started.callback(process.kill)
            return process

        cls.tool.start(cls.tool.version(version), chromes, cls.log, start)
        return started.close

    def told(self):
        return [json.loads(line) for line in (self.tree / ".run" / "told.txt").read_text(encoding="utf-8").splitlines()]


class Versions(Case):
    def setUp(self):
        self.place(self.addCleanup)

    def test_a_version_is_a_commit_a_branch_or_what_is_committed_in_a_checkout(self):
        whole = git("rev-parse", "fix")
        checkout = FOLDER / "checkout"
        git("worktree", "add", "--quiet", "--detach", str(checkout), "fix")
        for given in (whole, "fix", str(checkout)):
            self.assertEqual(self.tool.version(given), whole[:7])

    def test_a_checkout_with_changes_is_refused_as_no_commit_holds_them(self):
        checkout = FOLDER / "changed"
        git("worktree", "add", "--quiet", "--detach", str(checkout), "fix")
        (checkout / "VERSION").write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "changes that are not committed"):
            self.tool.version(str(checkout))

    def test_what_names_no_version_is_refused(self):
        for given in ("no-such-branch", str(self.tree.parent)):
            with self.assertRaisesRegex(SystemExit, "is no commit, branch or checkout"):
                self.tool.version(given)

    def test_the_base_is_the_commit_of_main_a_version_began_from(self):
        self.assertEqual(self.tool.base("fix"), git("rev-parse", "main~1")[:7])


class Start(Case):
    def setUp(self):
        self.place(self.addCleanup)

    def test_each_start_moves_the_checkout_and_gives_every_chrome_a_profile(self):
        end = self.start(self.addCleanup, "main")
        end()
        (self.tree / "VERSION").write_text("edited there", encoding="utf-8")
        self.start(self.addCleanup, "fix", self.chrome, pretend.chrome("Testbed"),
                   npm="print('packages of', open('VERSION').read())")
        self.assertEqual([line[1] for line in self.told()], ["fix", {"name": "BenchRun1"}, {"name": "Testbed"}])
        self.assertIn("packages of fix", self.log.read_text(encoding="utf-8"))

    def test_it_uploads_from_the_scratch_folder_and_keeps_its_records_in_its_checkout(self):
        self.start(self.addCleanup, "main")
        self.assertEqual(self.told()[0][2:], [str(self.scratch), None])

    def test_the_records_of_the_batch_before_are_moved_aside_whole(self):
        git("worktree", "add", "--quiet", "--detach", str(self.tree), "main")
        (self.tree / ".run" / "logs").mkdir(parents=True)
        (self.tree / ".run" / "logs" / "server.log").write_text("an earlier batch's", encoding="utf-8")
        self.start(self.addCleanup, "main")
        [aside] = (self.data / "browserd-runs").iterdir()
        self.assertEqual((aside / "logs" / "server.log").read_text(encoding="utf-8"), "an earlier batch's")
        self.assertFalse((self.tree / ".run" / "logs").exists())

    def test_a_folder_that_is_no_worktree_is_never_served(self):
        # From one, browserd used the owner's own records, and stopping it quit their Chromes.
        self.tree.mkdir()
        with self.assertRaisesRegex(RuntimeError, "is no git worktree"):
            self.start(self.addCleanup, "main")

    def test_a_checkout_that_git_cannot_move_is_never_served(self):
        with self.assertRaisesRegex(RuntimeError, "could not be moved to 0000000: "):
            self.tool.start("0000000", [], self.log, None)

    def test_a_server_that_holds_the_ports_already_is_not_taken_for_the_one_that_could_not_start(self):
        self.start(self.addCleanup, "main")
        with self.assertRaisesRegex(RuntimeError, "did not start: .*server.log says why"):
            self.start(self.addCleanup, "fix")
        self.assertIn("Traceback", self.log.read_text(encoding="utf-8"))

    def test_a_failed_npm_is_an_error_and_nothing_is_served(self):
        with self.assertRaisesRegex(RuntimeError, "npm ci failed"):
            self.start(self.addCleanup, "main", npm="raise SystemExit(1)")
        self.assertFalse((self.tree / ".run").exists())

    def test_a_port_someone_holds_is_found_before_the_batch(self):
        self.tool.check([], None)
        with socket.create_server(("127.0.0.1", browserd.PORTS["page"])):
            with self.assertRaisesRegex(RuntimeError, "port %d is in use" % browserd.PORTS["page"]):
                self.tool.check([], None)


class Runs(Case):
    @classmethod
    def setUpClass(cls):
        cls.place(cls.addClassCleanup)
        cls.start(cls.addClassCleanup, "main", cls.chrome)

    def closed(self):
        return [line[1] for line in self.told() if line[0] == "closed"]

    def test_an_agent_is_given_the_server_and_the_profile_of_its_own_chrome(self):
        agent = self.tool.agent(pretend.chrome("BenchRun2"), [])
        self.assertEqual(agent.mcp["browserd"]["url"], browserd.MCP)
        self.assertIn("its profile is BenchRun2.", agent.system)

    def test_a_run_ends_with_its_own_sessions_closed(self):
        before = len(self.closed())
        replies = [browserd._call("session_start", profile="BenchRun1") for _ in range(3)]
        blocks = [{"type": "tool_result", "content": [{"type": "text", "text": reply}]} for reply in replies[:2]]
        self.assertIsNone(self.tool.after(self.chrome, blocks))
        self.assertEqual(sorted(self.closed()[before:]), [reply.split()[1].rstrip(",") for reply in replies[:2]])
        self.tool.after(self.chrome, blocks)  # one closed already, as by a person on the page, is passed over

    def test_a_run_that_worked_on_another_runs_chrome_is_void_and_its_sessions_there_are_closed_too(self):
        before = len(self.closed())
        blocks = [{"type": "tool_result", "content": browserd._call("session_start", profile=name)}
                  for name in ("BenchRun2", "BenchRun1")]
        self.assertEqual(self.tool.after(self.chrome, blocks), "it chose another run's browser")
        self.assertEqual(len(self.closed()) - before, 2)

    def test_a_session_that_does_not_close_is_an_error(self):
        with self.assertRaises(OSError):
            self.tool.after(self.chrome, [{"type": "text", "text": "session stuck1, on the BenchRun1 profile."}])

    def test_a_run_finds_no_download_of_the_run_before(self):
        mine, others = (self.tree / ".run" / "downloads" / name for name in ("BenchRun1", "BenchRun2"))
        for folder in (mine, others):
            folder.mkdir(parents=True)
            (folder / "resume.pdf").write_text("an earlier run's", encoding="utf-8")
        with self.tool.beside(self.chrome):
            self.assertEqual(list(mine.iterdir()), [])
        self.assertTrue((others / "resume.pdf").exists())

    def test_the_recorders_calls_go_to_a_session_that_ends_with_them(self):
        with self.assertRaisesRegex(RuntimeError, "it is refused"), self.tool.session(self.chrome) as call:
            call("tab_open", url="https://example.com/")
        name, given = self.told()[-2]
        self.assertEqual((name, given["url"]), ("tab_open", "https://example.com/"))
        self.assertEqual(self.told()[-1], ["closed", given["session"]])

    def test_a_stopped_queue_counts_as_failed_though_its_reply_is_no_error(self):
        with self.assertRaisesRegex(RuntimeError, "stopped at step 2"), self.tool.session(self.chrome) as call:
            call("queue", steps=[])
        self.assertTrue(self.tool.failed("tab 1a\n--- stopped at step 2"))
        self.assertFalse(self.tool.failed("the page says --- stopped at step 2"))

    def steps(self, name, text, *asked, error=False):
        call, *steps = browserd.Browserd().steps(name, {"steps": list(asked)} if asked else {}, text, error)
        return call.ended, steps

    def test_a_queues_steps_are_told_from_its_report_with_their_seconds_and_how_each_ended(self):
        asked = {"tool": "navigate_page", "url": "https://shop.com/"}, {"tool": "click"}, {"tool": "take_snapshot"}
        report = ("--- stopped at step 2 (click FAILED); not run: 3 take_snapshot\n--- 1 navigate_page ok 1.2s\n"
                  "no element has uid=1 here\n--- 2 click FAILED 5.1s\nThe element did not become interactive")
        self.assertEqual(self.steps("queue", report, *asked), ("not clickable", [
            Step("navigate_page", "https://shop.com/", 1.2), Step("click", "", 5.1, "not clickable"),
            Step("take_snapshot", "", None, "not run")]))

    def test_a_queue_still_running_leaves_its_steps_to_be_told_by_the_wait_for_it(self):
        click = {"tool": "click"}
        self.assertEqual(self.steps("queue", "--- still running: run ab-1: step 1 (click) has run 50s", click),
                         ("", [Step("click")]))
        self.assertEqual(self.steps("queue_wait", "--- run ab-1 has ended\n--- 1 click ok 62.3s\nClicked"),
                         ("", [Step("click", "", 62.3)]))

    def test_a_cancelled_queue_tells_the_step_it_cut_off(self):
        report = "--- stopped by queue_cancel\n--- 1 click ok 0.2s\n--- 2 evaluate_script stopped by queue_cancel 63.0s"
        self.assertEqual(self.steps("queue_cancel", report)[1],
                         [Step("click", "", 0.2), Step("evaluate_script", "", 63.0, "cancelled")])

    def test_a_page_that_does_not_open_failed_and_was_not_refused(self):
        self.assertEqual(self.steps("tab_open", "could not open https://shop.com/: net::ERR_TIMED_OUT", error=True),
                         ("failed", []))

    def test_a_queue_that_is_refused_ran_no_step(self):
        self.assertEqual(self.steps("queue", "step 1: no such tool", {"tool": "clack"}, error=True), ("refused", []))

    def test_a_failed_step_is_told_in_a_word_by_what_it_answered(self):
        for tool, said, word in (
                ("click", "Error: Element with uid 1_2 no longer exists on the page.", "gone"),
                ("click", "2 controls fit name 'Add' equally well: uid=1_2, uid=1_3", "several"),
                ("click", "no control's name carries the words of name 'Add', after 5.0s", "no match"),
                ("type", "element 1_2 is a dropdown you type into, which takes pick, so nothing was typed", "refused"),
                ("evaluate_script", "Error: Cannot read properties of null (reading 'click')", "script"),
                ("expect", "'Saved' is not on the page after 30s", "unmet"),
                ("fill", "Error: something new", "failed")):
            with self.subTest(word):
                text = "--- stopped at step 1\n--- 1 %s FAILED 0.1s\n%s" % (tool, said)
                self.assertEqual(self.steps("queue", text, {"tool": tool}), (word, [Step(tool, "", 0.1, word)]))
