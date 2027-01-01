"""browserd: one commit of it, served from a checkout of its own and spoken to as its users' agents and browsers do,
over MCP and its page. None of its code is imported here: each version measured runs as a program of its own."""
import contextlib
import functools
import itertools
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import paths
from harness.tool import Agent, Step, Tool

TREE = paths.ROOT.parent / "browserd-measure"  # moved to each commit it serves, so never edit in it
RECORDS = TREE / ".run"
PORTS = {"mcp": 9250, "page": 9251}
MCP, PAGE = "http://127.0.0.1:%(mcp)d/mcp" % PORTS, "http://127.0.0.1:%(page)d" % PORTS
SESSION = re.compile(r"session (\w{6}), on the (\S+) profile")  # session_start's reply
STOPPED = re.compile(r"^--- stopped ", re.M)  # in a stopped queue's report, after tab_open's tab line if any
# In a queue's report, above what each step answered.
STEP = re.compile(r"^--- \d+ (\w+) (ok|FAILED|stopped by queue_cancel) (\d+\.\d)s$", re.M)


def _git(tree, *argv):
    return subprocess.run(["git", "-C", str(tree), *argv], capture_output=True, text=True, encoding="utf-8")


def _post(url, body, **headers):
    request = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
    return json.loads(urllib.request.urlopen(request, timeout=180).read())


def _call(tool, **arguments):
    answer = _post(MCP, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                         "params": {"name": tool, "arguments": arguments}})
    result = answer.get("result") or {"isError": True, "content": [{"text": str(answer.get("error"))}]}
    text = "\n".join(part.get("text", "") for part in result["content"])
    if result.get("isError") or STOPPED.search(text):
        raise RuntimeError("browserd's %s failed: %s" % (tool, text[:300]))
    return text


def _close(sessions):
    # As the page's Close session does: left open, a session's chrome-devtools-mcp processes live on for half an hour.
    if not sessions:
        return
    with urllib.request.urlopen(PAGE + "/", timeout=10) as page:
        token = re.search(r'const TOKEN = "([^"]+)"', page.read().decode())
    if token is None:
        raise RuntimeError("browserd's page at %s gave no token to close sessions with" % PAGE)
    for session in sessions:
        try:
            _post(PAGE + "/close-session", {"session": session}, **{"Origin": PAGE, "X-Browserd-Token": token[1]})
        except urllib.error.HTTPError as exc:
            with exc:
                if "no open session" not in exc.read().decode(errors="replace"):
                    raise


def _check_out(version):
    # Not through start(): an abort kills what that started, and a killed git leaves its lock file.
    if not TREE.exists():
        done = _git(paths.ROOT, "worktree", "add", "--quiet", "--detach", str(TREE), version)
    elif (TREE / ".git").is_file():
        done = _git(TREE, "switch", "--quiet", "--detach", "--discard-changes", version)
    else:
        # In a copy with no .git, browserd takes itself for the installed one: it used the owner's own records, and
        # stopping it quit their Chromes.
        raise RuntimeError("%s is no git worktree, so its server could use your own browserd's records: move it away"
                           % TREE)
    if done.returncode:
        raise RuntimeError("%s could not be moved to %s: %s" % (TREE, version, done.stderr.strip()))


def _begin_records():
    if RECORDS.exists():  # an earlier batch's, perhaps another version's; browserd's logs are never deleted
        aside = paths.DATA / "browserd-runs" / time.strftime("%Y-%m-%d_%H-%M-%S")
        aside.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(RECORDS, aside)
    RECORDS.mkdir()
    (RECORDS / "ports.json").write_text(json.dumps(PORTS), encoding="utf-8")


class Browserd(Tool):
    idle = ("session_start", "tab_list")
    names = frozenset((
        "session_start tab_open tab_list tab_close tab_needs_input queue queue_wait queue_cancel profile_new "
        "profile_delete navigate_page click click_at click_down click_up move_at drag hover fill fill_form type "
        "type_text paste pick press_key upload_file handle_dialog resize_page emulate expect wait wait_for "
        "evaluate_script take_snapshot take_screenshot list_console_messages get_console_message "
        "list_network_requests get_network_request performance_start_trace performance_stop_trace "
        "performance_analyze_insight").split())
    whys = {"refused": "takes pick, so nothing", "gone": "no longer exists on the page|no element has uid=",
            "several": r"^\d+ controls fit name", "no match": "^no control's name carries",
            "not clickable": "did not become interactive",
            "script": "(Reference|Type|Syntax|Range)Error|Cannot read properties"}

    def version(self, *given):
        [name] = given  # a commit, a branch, or a checkout's path, which stands for what is committed there
        commit = name
        if name == "." or {"/", os.sep} & {*name} and os.path.isdir(name):
            if changed := _git(name, "status", "--porcelain", "--untracked-files=no").stdout.strip():
                raise SystemExit("%s has changes that are not committed, and a result is filed under a commit. Commit "
                                 "them first:\n%s" % (name, changed))
            commit = _git(name, "rev-parse", "HEAD").stdout.strip()
        found = _git(paths.ROOT, "rev-parse", "--verify", "--quiet", "--short=7", commit + "^{commit}")
        if found.returncode:
            raise SystemExit("%s is no commit, branch or checkout of browserd" % name)
        return found.stdout.strip()

    def base(self, version):
        return self.version(_git(paths.ROOT, "merge-base", "main", version).stdout.strip())

    def check(self, names, opened):
        for port in PORTS.values():
            with contextlib.suppress(OSError), socket.create_connection(("127.0.0.1", port), timeout=1):
                raise RuntimeError("port %d is in use, and no batch started what holds it: quit that first" % port)

    def start(self, version, chromes, log, start):
        _check_out(version)
        with log.open("a", encoding="utf-8") as out:
            # The commit's own chrome-devtools-mcp: its package.json pins one, and its postinstall patches it.
            npm = [shutil.which("npm") or "npm", "ci", "--no-audit", "--no-fund"]
            if start("npm", npm, cwd=TREE, stdout=out, stderr=subprocess.STDOUT).wait():
                raise RuntimeError("npm ci failed for browserd at %s: %s says why" % (version, log))
            _begin_records()
            # browserd uploads files only from a few folders, the temporary one among them.
            paths.SCRATCH.mkdir(exist_ok=True)
            env = {**os.environ, **dict.fromkeys(("TMPDIR", "TEMP", "TMP"), str(paths.SCRATCH))}
            env.pop("BROWSERD_HOME", None)  # it would name another server's records over this checkout's
            server = start("browserd", [sys.executable, "-m", "browser.server"], cwd=TREE, env=env, stdout=out,
                           stderr=subprocess.STDOUT)
        deadline = time.monotonic() + 60
        # The server writes server.pid once it holds both ports: what answers on them may be another version's.
        while not (RECORDS / "server.pid").exists():
            if server.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError("browserd at %s did not start: %s says why" % (version, log))
            time.sleep(0.1)
        for chrome in chromes:
            _call("profile_new", name=chrome.name)  # takes over the folder, and the port of the Chrome open on it

    def agent(self, chrome, hosts):
        return Agent({"browserd": {"type": "http", "url": MCP}},
                     "Your browser is browserd; its profile is %s." % chrome.name)

    def beside(self, chrome):
        # browserd sets the folder itself, as only the connection that set it hears where a file went. Emptied, or the
        # agent could take an earlier run's file there for its own.
        for left in (RECORDS / "downloads" / chrome.name).glob("*"):
            left.unlink()
        return contextlib.nullcontext()

    def after(self, chrome, blocks):
        begun = dict(SESSION.findall(json.dumps(blocks)))
        _close(begun)
        return "it chose another run's browser" if {*begun.values()} - {chrome.name} else None

    def failed(self, text):
        return STOPPED.search(text) is not None

    def ended(self, text, error):
        if error and not text.startswith("could not open "):  # no step ran: one that fails only stops its queue
            return "refused"
        return super().ended(text, error)

    def steps(self, name, given, text, error):
        [call] = super().steps(name, given, text, error)
        if text is None or error:
            return [call]
        ran = [*itertools.batched(STEP.split(text)[1:], 4)]
        # A queue_wait tells the steps of a queue before it, and asks for none.
        asked, steps = given.get("steps", [{}] * len(ran)), []
        for (name, end, seconds, said), step in zip(ran, asked):
            ended = {"ok": "", "FAILED": "unmet" if name == "expect" else self.why(said[1:])}.get(end, "cancelled")
            steps.append(Step(name, step.get("url", ""), float(seconds), ended))
        steps += [Step(step["tool"], step.get("url", ""), ended="not run" if call.ended else "")
                  for step in asked[len(ran):]]
        return [call._replace(ended=next((step.ended for step in steps if step.ended), call.ended)), *steps]

    # For record.py, whose routes are browserd's steps.
    @contextlib.contextmanager
    def session(self, chrome):
        [(session, _)] = SESSION.findall(_call("session_start", profile=chrome.name, label="recording"))
        try:
            yield functools.partial(_call, session=session)
        finally:
            _close([session])
