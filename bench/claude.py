"""Claude Code as the bench calls it, for a run and for a grade, and what it must pass before a batch: it answers on the
model (check), and a run's prompt holds its own system line and none of the owner's instruction files (check_prompt)."""
import contextlib
import http.server
import json
import os
import queue
import re
import shutil
import subprocess
import tempfile
import threading
import time
import typing
from pathlib import Path

import abort
import machine
import paths

NAMED = os.environ.get("BROWSERD_BENCH_CLAUDE", "claude")  # the Claude Code to run: a pinned binary, or PATH's
CLAUDE = shutil.which(NAMED) or NAMED  # one that is not there is named by the error of starting it
OWNER = Path.home() / ".claude"
ANSWERS = 120
ASKS = 60
DISTINCT = 40


def env():
    # The parent Claude Code session's own variables would tie each child to it, and a child that does not wait
    # for its MCP server (Playwright's npx start takes seconds) begins its first turn with no browser tools.
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "MCP_CONNECTION"))}
    env["MCP_CONNECTION_NONBLOCKING"] = "false"
    env["DISABLE_AUTOUPDATER"] = "1"  # one Claude Code version for a whole batch
    env["CLAUDE_CODE_DISABLE_CLAUDE_MDS"] = "1"
    env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"
    return env


def folder():
    paths.START.mkdir(parents=True, exist_ok=True)
    return paths.START


def version():
    return subprocess.run([CLAUDE, "--version"], capture_output=True, encoding="utf-8", env=env(),
                          check=True).stdout.split()[0]


def ask(prompt, model, timeout=None):
    process = abort.start("claude", [
        CLAUDE, "-p", "--model", model, "--output-format", "json", "--tools", "", "--strict-mcp-config",
        "--mcp-config", '{"mcpServers": {}}', "--setting-sources", "project", "--no-session-persistence"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=folder(), env=env())
    try:
        # A binary post can hold lone surrogates.
        said, erred = typing.cast(tuple[bytes, bytes],
                                  process.communicate(prompt.encode("utf-8", "replace"), timeout=timeout))
    finally:
        machine.kill_tree(process.pid)
        process.wait()
    try:
        answer = json.loads(said)
    except ValueError:
        answer = {}
    if process.returncode or answer.get("is_error") or "result" not in answer:
        why = answer.get("result") or (said + erred).decode(errors="replace").strip()
        raise RuntimeError("claude -p failed on %s (exit %d): %s" % (model, process.returncode, why[-600:]))
    return answer["result"].strip().removeprefix("```json").removeprefix("```").removesuffix("```")


def check(model):
    # Asked outright, as `claude auth status` can say signed in when a run then fails.
    try:
        ask("Reply with the word ok.", model, ANSWERS)
    except subprocess.TimeoutExpired:
        raise RuntimeError("claude -p gave no answer on %s in %d s" % (model, ANSWERS)) from None
    except RuntimeError as exc:
        raise RuntimeError("%s\nIf that is a sign-in, run `claude auth login` and click Authorize in the page it opens"
                           % exc) from None


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (dict, list)):
        for part in value.values() if isinstance(value, dict) else value:
            yield from _strings(part)


def _first_request(argv, prompt):
    asked = queue.SimpleQueue()

    class Api(http.server.BaseHTTPRequestHandler):
        def _refuse(self, status):
            body = b'{"type": "error", "error": {"type": "invalid_request_error", "message": "only a look"}}'
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def do_GET(self):
            self._refuse(404)

        do_HEAD = do_GET

        def do_POST(self):
            asked.put(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            self._refuse(400)

        def log_message(self, format, *args):
            pass

    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Api) as server, tempfile.TemporaryFile() as said:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        process = abort.start("claude", argv, stdin=subprocess.PIPE, stdout=said, stderr=subprocess.STDOUT,
                              cwd=folder(), env=dict(env(), CLAUDE_CODE_OAUTH_TOKEN="none",
                                                     ANTHROPIC_BASE_URL="http://127.0.0.1:%d" % server.server_port))
        try:
            # One that ended at once has closed it.
            with contextlib.suppress(OSError), typing.cast(typing.IO[bytes], process.stdin) as stdin:
                stdin.write(prompt.encode("utf-8"))
            deadline = time.monotonic() + ASKS
            while time.monotonic() < deadline and (process.poll() is None or not asked.empty()):
                with contextlib.suppress(queue.Empty, ValueError):
                    texts = list(_strings(json.loads(asked.get(timeout=0.5))))
                    if any(prompt.strip() in text for text in texts):
                        return "\n".join(texts)
            said.seek(0)
            raise RuntimeError("what a run's prompt holds could not be looked at, as claude -p sent no request with it "
                               "to the server put in the API's place: %s" % said.read().decode(errors="replace")[-600:])
        finally:
            machine.kill_tree(process.pid)
            process.wait()
            server.shutdown()


def _instructions():
    start = folder().resolve()
    above = [parent / name for parent in (start, *start.parents)
             for name in ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", ".claude/CLAUDE.md")]
    return [path for path in (OWNER / "CLAUDE.md", *sorted((OWNER / "rules").rglob("*.md")), *above) if path.is_file()]


def check_prompt(argv, prompt):
    sent = _first_request(argv, prompt)
    system = argv[argv.index("--append-system-prompt") + 1]
    if system not in sent:
        raise RuntimeError("a run's prompt does not hold its system line as it was given, which is: %s" % system)
    found = [str(path) for path in _instructions()
             if any(line.strip() in sent for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
                    if len(line.strip()) >= DISTINCT)]
    # As /Users/x, C:\Users\x, C:\\Users\\x, C:/Users/x or /c/Users/x: so without the drive, and any slash is one.
    if "/".join(OWNER.parts[1:]).lower() in re.sub(r"[\\/]+", "/", sent).lower():
        found.append("a path in %s" % OWNER)
    if found:
        raise RuntimeError("a run's prompt holds the machine owner's own instructions (%s), which claude.env and the "
                           "run's flags are to keep out: see what changed in Claude Code %s"
                           % (", ".join(found), version()))
