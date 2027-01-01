"""Playwright MCP: a server for each run, attached to the run's Chrome, in every tab of which it works."""
import contextlib
import functools
import json
import shutil
import subprocess
from pathlib import Path

from chrome import pages
from harness.tool import Agent, Tool

PACKAGE, VERSION = "@playwright/mcp", "0.0.82"


# From the copy npx keeps: started through npx, a server asks the registry for the package at every start, which a run's
# time would count and a registry that is down would fail.
@functools.cache
def _installed():
    cache = subprocess.run([shutil.which("npm") or "npm", "config", "get", "cache"], capture_output=True,
                           encoding="utf-8", check=True).stdout.strip()
    for about in Path(cache, "_npx").glob("*/node_modules/%s/package.json" % PACKAGE):
        manifest = json.loads(about.read_text(encoding="utf-8"))
        if manifest["version"] == VERSION:
            return [shutil.which("node") or "node", str(about.with_name(next(iter(manifest["bin"].values()))))]
    raise RuntimeError("npx keeps no %s at %s: run `npx %s@%s --version` once" % (PACKAGE, VERSION, PACKAGE, VERSION))


class Playwright(Tool):
    idle = ("browser_close",)
    names = frozenset((
        "browser_navigate browser_navigate_back browser_click browser_drag browser_drop browser_file_upload "
        "browser_fill_form browser_handle_dialog browser_hover browser_press_key browser_select_option browser_type "
        "browser_resize browser_emulate_media browser_snapshot browser_take_screenshot browser_find "
        "browser_console_messages browser_network_request browser_network_requests browser_wait_for browser_evaluate "
        "browser_run_code_unsafe browser_tabs browser_close").split())
    whys = {"refused": "while parsing css selector|does not handle the modal state",
            "gone": "not found in the current page snapshot", "several": "strict mode violation",
            "no match": "does not match any elements", "no effect": "did not change its state",
            "timeout": r"Timeout \d+ms exceeded",
            "script": "(Reference|Type|Syntax|Range)Error|Cannot read properties"}

    def version(self, *given):
        return "playwright-mcp-" + VERSION

    def check(self, names, opened):
        _installed()

    def agent(self, chrome, hosts):
        command, *args = _installed()
        # --allow-unrestricted-file-access: the task's files (paths.UPLOADS) are outside the folder the server starts
        # in, and without it it refuses to upload them or open one in a tab.
        return Agent({"playwright": {"command": command, "args": [
            *args, "--cdp-endpoint", "http://127.0.0.1:%d" % chrome.port, "--output-dir", str(chrome.files),
            "--allow-unrestricted-file-access"]}}, "A file a page downloads is saved in %s." % chrome.files.as_posix())

    @contextlib.contextmanager
    def beside(self, chrome):
        # Attached to a Chrome it did not start, the server neither says where a download went nor sets where it goes:
        # this does, and the system line says it. Nor does it emulate focus there, and its clicks then wait for a frame
        # that a covered window never draws (measured on a locked screen: 5 s and a timeout, against 0.5 s).
        with pages.downloading(chrome.port, chrome.files), pages.focused(chrome.port):
            yield
