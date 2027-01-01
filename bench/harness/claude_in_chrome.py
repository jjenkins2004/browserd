"""Claude in Chrome: Claude Code's --chrome tools, through the Claude extension of the run's Chrome. A person has to add
the extension and sign in to it once in each of its Chromes and in Testbed's; README.md says how."""
import concurrent.futures
import contextlib
import json
import re
import sys
from pathlib import Path

import machine
import paths
from chrome import browsers, pages
from harness.tool import Agent, Kept, Step, Tool

EXTENSION = "fcoeoabgfenejglbffodgkkbkcdhcgfn"
SIGN_IN = 40  # seconds the extension has to sign itself in after its Chrome starts (it took under 24)
UPDATE = 60
# In a batch's report, for the step that ended it. Only in the first form is the report marked as an error.
HALTED = re.compile(
    r"^(?:\[browser_batch\] (?:Stopped before )?)?actions\[(\d+)\] \(\S+\)(?: failed)?: ", re.M)


def _held(name):
    kept = Path(browsers.folder(name), "Default", "Secure Preferences")
    settings = json.loads(kept.read_text(encoding="utf-8"))["extensions"]["settings"] if kept.exists() else {}
    if EXTENSION not in settings:
        raise RuntimeError("the %s Chrome does not hold the Claude extension. Open it with\n  %s\nadd the extension, "
                           "sign in to it, and quit that Chrome" % (name, browsers.by_hand(
                               name, "https://chromewebstore.google.com/detail/" + EXTENSION)))
    return settings[EXTENSION]["manifest"]["version"]


# The id by which Claude Code knows the extension, once that is signed in: it then keeps a token for the session.
def _device(port, seconds):
    with pages.page(port, "chrome-extension://%s/options.html" % EXTENSION) as evaluate:
        pages.until(evaluate, "chrome.storage.session.get('accessToken').then(kept => 'accessToken' in kept)", seconds)
        return pages.until(evaluate, "chrome.storage.local.get('bridgeDeviceId').then(kept => kept.bridgeDeviceId)", 5)


def _update(port, held):
    with pages.page(port, "chrome://extensions") as evaluate:
        pages.until(evaluate, "document.readyState === 'complete' && !!chrome.developerPrivate", 20)
        evaluate("void chrome.developerPrivate.autoUpdate()")  # not awaited: with no update to get it may never end
        with contextlib.suppress(RuntimeError):  # check looks again, and says so
            pages.until(evaluate, "chrome.developerPrivate.getExtensionInfo('%s').then(it => it.version !== '%s')"
                        % (EXTENSION, held), UPDATE)


def _signed_in(name, held, behind, opened):
    port = browsers.free_port()
    with opened(port, browsers.folder(name)):
        if behind:
            _update(port, held)
        try:
            _device(port, SIGN_IN)
        except RuntimeError:
            return False
    return True


class ClaudeInChrome(Tool):
    # Those that list or pick the browsers its extension connected, or find its tab group, and a read of a file.
    idle = ("list_connected_browsers", "select_browser", "tabs_context_mcp", "Read")
    without = ("listings-filter-07",)
    kept = Kept("BenchClaude", ("claude.ai", "*.claude.ai", "claude.com", "*.claude.com", "*.anthropic.com",
                                "*.claudeusercontent.com"))
    names = frozenset((
        "navigate left_click right_click double_click triple_click left_click_drag type key scroll scroll_to hover "
        "screenshot zoom wait form_input file_upload upload_image resize_window find get_page_text read_page "
        "read_console_messages read_network_requests Read javascript_tool tabs_context_mcp tabs_create_mcp "
        "tabs_close_mcp select_browser switch_browser list_connected_browsers gif_creator browser_batch").split())
    whys = {"blocked": r"^\[BLOCKED", "timeout": r"timed out after \d+",
            "refused": "unknown tool|InputValidationError|Invalid computer action|Couldn't determine which page|"
                       "opens only http and https|its tab is on, or is loading, a different site",
            "script": "(Reference|Type|Syntax|Range)Error|JavaScript execution error|Cannot read properties"}

    def version(self, *given):
        try:
            return "claude-in-chrome-" + _held(browsers.TESTBED)
        except RuntimeError as exc:
            raise SystemExit(str(exc))

    def check(self, names, opened):
        held = {name: _held(name) for name in names}
        # Again after an update that came by itself meanwhile, and after one Chrome only finishes at its next start.
        for _ in range(3):
            newest = max(held.values(), key=lambda version: [int(part) for part in version.split(".")])
            with concurrent.futures.ThreadPoolExecutor(len(names)) as pool:
                signed_in = dict(zip(names, pool.map(
                    lambda name: _signed_in(name, held[name], held[name] != newest, opened), names)))
            if out := [name for name, is_in in signed_in.items() if not is_in]:
                raise RuntimeError(
                    "the Claude extension is not signed in in the Chrome of %s. Open each with its command, sign in to "
                    "claude.ai there and then to the extension, and quit that Chrome:\n  %s" % (
                        ", ".join(out), "\n  ".join(browsers.by_hand(name, "https://claude.ai") for name in out)))
            held = {name: _held(name) for name in names}
            if len(set(held.values())) == 1:
                return
        raise RuntimeError("the Claude extension stays at different versions, though each Chrome was asked to update "
                           "it: " + ", ".join("%s %s" % pair for pair in held.items()))

    def start(self, version, chromes, log, start):
        # Before any replay: the extension signs itself in as its Chrome starts, through a page that a replay would
        # answer in its service's place.
        self._devices = {}
        for chrome in chromes:
            try:
                self._devices[chrome.name] = _device(chrome.port, SIGN_IN)
            except RuntimeError as exc:
                raise RuntimeError("the Claude extension of the %s Chrome is not signed in (%s)" % (chrome.name, exc))

    def agent(self, chrome, hosts):
        # The extension refuses, without asking, a site that a batch of steps reaches after its first step, unless a
        # rule approves the site. A rule covers one exact host, so each host's www. form needs its own.
        approved = {"permissions": {"allow": ["ClaudeInChromeDomain(%s%s)" % (www, host)
                                              for host in hosts for www in ("", "www.")]}}
        return Agent(
            # Claude Code asks before each action on a site no rule names, and bypassPermissions does not answer it, so
            # allow.py answers every ask with allow, hidden from the model; claude.ai, where the extension is signed in,
            # is denied.
            {"allow": {"command": sys.executable, "args": [str(Path(__file__).with_name("allow.py"))]}},
            # Every Chrome's extension connects to every claude --chrome, and a run that selects none acts in the one
            # that a run before it selected last (measured).
            "Claude in Chrome's browser for this task is the one whose deviceId is %s: select it with select_browser "
            "before any other browser action. A file a page downloads is saved in %s."
            % (self._devices[chrome.name], chrome.files.as_posix()),
            ("--chrome", "--permission-prompt-tool", "mcp__allow__approve", "--add-dir", str(paths.UPLOADS),
             "--disallowedTools", "mcp__allow__approve", "ClaudeInChromeDomain(claude.ai)",
             "Read(%s)" % machine.HOMES_RULE, "--settings", json.dumps(approved)),
            # Its upload tool takes only a file the session's Read tool may read (measured: refused without the tool,
            # whatever --add-dir or a Read rule allowed). So the agent has Read, denied in the people's homes.
            tools="Read")

    @contextlib.contextmanager
    def beside(self, chrome):
        # No pages.focused here: the extension debugs each tab itself, and with that connection beside it a click that
        # opened a tab (docs-sheets-06's Preview) hung 30 s, and both tabs then froze.
        with pages.downloading(chrome.port, chrome.files):
            _device(chrome.port, 5)  # a run with its extension signed out would still end in a result, and count
            yield

    def after(self, chrome, blocks):
        calls = [(block["name"].rpartition("__")[2], (block.get("input") or {}).get("deviceId")) for block in blocks
                 if block.get("type") == "tool_use" and "claude-in-chrome" in block["name"]]
        acts = [call for call in calls if call[0] != "list_connected_browsers"]
        own = "select_browser", self._devices[chrome.name]
        others = [call for call in acts if call[0] == "select_browser" and call != own]
        if others or acts and acts[0] != own:
            return "it did not select its own browser first, or selected another's too"
        return None

    def failed(self, text):
        return text.startswith("[BLOCKED") or HALTED.search(text) is not None

    def steps(self, name, given, text, error):
        name = given.get("action", name) if name == "computer" else name
        [call] = super().steps(name, given, text, error)
        if call.url in ("back", "forward"):
            call = call._replace(url="")
        halted = HALTED.search(text or "")
        if name != "browser_batch" or call.ended and not halted:
            return [call]
        stop, steps, at = int(halted[1]) if halted else len(given["actions"]), [], 0
        for number, each in enumerate(given["actions"]):
            name, said = each["name"].rpartition("__")[2], ""
            if halted and number == stop:
                said = text[halted.start():]
            elif number < stop and (answer := re.compile(r"^\[%s(:\w+)?\] ?" % name, re.M).search(text, at)):
                at = answer.end()
                said = text[at:].partition("\n")[0]
            [step] = self.steps(name, each.get("input", {}), said, number == stop)
            steps.append(step._replace(ended="not run") if number > stop else step)
        return [call._replace(ended=steps[stop].ended if halted else ""), *steps]
