"""One chrome-devtools-mcp process, spoken to as an MCP client over its stdin and stdout. README.md, "Agent Gotchas &
Invariants", says why each tab has its own."""

import contextlib
import functools
import json
import os
import queue
import shutil
import subprocess
import tempfile
import threading
from typing import Any

from .. import system
from ..chrome import cdp
from ..config import paths

PACKAGE = os.path.join(paths.ROOT, "node_modules", "chrome-devtools-mcp", "build", "src", "bin",
                       "chrome-devtools-mcp.js")
# paths.RUN is inside ROOT in a checkout, but the user's own folder in an installed copy.
_INSIDE = os.path.normcase(paths.RUN).startswith(os.path.normcase(paths.ROOT) + os.sep)
_OWN = [paths.ROOT] if _INSIDE else [paths.ROOT, paths.RUN]
FILE_ROOTS = [system.DESKTOP, *_OWN, *system.EXTRA_ROOTS]
# Named without the user's paths, however long: the queue's description holds ROOTS_TEXT, and Claude Code cuts a
# description at about 2,000 characters.
_FOLDERS = "browserd's folder" if len(_OWN) == 1 else "browserd's folders"
ROOTS_TEXT = ("~/Desktop, /tmp, $TMPDIR or %s" % _FOLDERS if system.NAME == "macOS" else
              "your Desktop, the temporary folder (%%TEMP%%) or %s" % _FOLDERS)
ROOTS_SPELLED = ("%s (%s)" % (ROOTS_TEXT, " and ".join(_OWN)) if system.NAME == "macOS" else
                 "your Desktop (%s), the temporary folder (%s) or %s (%s)"
                 % (system.DESKTOP, tempfile.gettempdir(), _FOLDERS, " and ".join(_OWN)))
FLAGS = ["--no-usage-statistics", "--no-performance-crux", "--no-category-performance", "--no-category-network",
         "--no-category-emulation", *("--workspace=%s" % root for root in FILE_ROOTS)]
QUIET = {"CHROME_DEVTOOLS_MCP_NO_USAGE_STATISTICS": "1", "CHROME_DEVTOOLS_MCP_NO_UPDATE_CHECKS": "1"}
CALL_WAIT = 120.0
START_WAIT = 30.0
NODE_LEAST = (20, 19)  # chrome-devtools-mcp's own "engines"


def may_touch(path):
    if system.remote_path(path):
        return False  # decided before any look at the path, which would reach the other machine
    # Resolved as chrome-devtools-mcp does: from this process's working folder, links followed.
    real = os.path.normcase(os.path.realpath(os.path.abspath(path)))
    roots = [*FILE_ROOTS, tempfile.gettempdir()]  # chrome-devtools-mcp always adds the temporary folder itself
    inside = [os.path.join(os.path.normcase(os.path.realpath(root)), "") for root in roots]
    return os.path.join(real, "").startswith(tuple(inside))


@functools.cache
def _node_problem(node):
    try:
        said = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=10,
                              **system.hidden()).stdout.strip()
        if tuple(int(part) for part in said.lstrip("v").split(".")[:2]) >= NODE_LEAST:
            return None
    except (OSError, subprocess.TimeoutExpired, ValueError):
        said = "no version"
    return "node at %s is %s, and chrome-devtools-mcp needs %d.%d or later" % (node, said, *NODE_LEAST)


class Devtools:
    def __init__(self, log_path, endpoint=None, no_runtime_enable=False, no_wait=False):
        node = shutil.which("node")
        if node is None:
            raise cdp.CdpError("node is not installed, and chrome-devtools-mcp needs it")
        if _node_problem(node):
            raise cdp.CdpError(_node_problem(node))
        if not os.path.exists(PACKAGE):
            raise cdp.CdpError("chrome-devtools-mcp is not installed; run `npm ci` in %s" % paths.ROOT)
        self.log_path = log_path
        with open(log_path, "a", encoding="utf-8") as log:
            # NODE_DEBUG is left out: any namespace would copy what is typed into this log, mcp:log each tool call's
            # arguments, puppeteer:protocol each CDP message.
            env = {key: value for key, value in os.environ.items() if key != "NODE_DEBUG"}
            env |= dict(QUIET, BROWSERD_NO_RUNTIME_ENABLE="%d" % no_runtime_enable, BROWSERD_NO_WAIT="%d" % no_wait)
            # endpoint is None only to list the tools, which needs no browser.
            chrome = ["--browser-url=%s" % endpoint] if endpoint else []
            self._process: Any = subprocess.Popen(
                [node, PACKAGE, *FLAGS, *chrome], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log,
                # Node speaks UTF-8 whatever the OS's code page.
                text=True, encoding="utf-8", errors="replace", env=env, **system.hidden())
        self._messages = queue.Queue()
        self._last = 0
        threading.Thread(target=self._read, daemon=True).start()
        try:
            self.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                        "clientInfo": {"name": "browserd", "version": "1"}}, START_WAIT)
            self._send(method="notifications/initialized")
        except cdp.CdpError:
            self.close()
            raise

    def _read(self):
        for line in self._process.stdout:
            with contextlib.suppress(ValueError):  # not a protocol line
                self._messages.put(json.loads(line))
        self._messages.put(None)

    def _send(self, **message):
        try:
            self._process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
            self._process.stdin.flush()
        except (OSError, ValueError):
            raise cdp.CdpError("chrome-devtools-mcp has exited; see %s" % self.log_path)

    def request(self, method, params, wait=CALL_WAIT):
        self._last += 1
        sent = self._last
        self._send(id=sent, method=method, params=params)
        try:
            while True:
                message = self._messages.get(timeout=wait)
                if message is None:
                    raise cdp.CdpError("chrome-devtools-mcp exited during %s; see %s" % (method, self.log_path))
                if "method" in message and "id" in message:
                    # It asks nothing of a client that offers no capabilities, but an unanswered request would hang it.
                    self._send(id=message["id"], error={"code": -32601, "message": "not supported"})
                elif message.get("id") == sent:  # any other is a notification, or answers a request that timed out
                    if "error" in message:
                        raise cdp.CdpError("chrome-devtools-mcp refused %s: %s"
                                           % (method, message["error"].get("message")))
                    return message.get("result", {})
        except queue.Empty:
            self.close()
            raise cdp.CdpError("chrome-devtools-mcp did not answer %s within %gs, so it was stopped" % (method, wait))

    def call(self, tool, arguments, wait=CALL_WAIT):
        result = self.request("tools/call", {"name": tool, "arguments": arguments}, wait)
        return result.get("content", []), bool(result.get("isError"))

    def text(self, tool, arguments, wait=CALL_WAIT):
        content, is_error = self.call(tool, arguments, wait)
        text = "\n".join(item.get("text", "") for item in content if item.get("type") == "text")
        if is_error:
            raise cdp.CdpError(text or "%s failed" % tool)
        return text

    def alive(self):
        return self._process.poll() is None

    def close(self):
        if self.alive():
            try:
                self._process.stdin.close()
                self._process.wait(5)
            except (OSError, subprocess.TimeoutExpired):
                self._process.kill()
                self._process.wait()
