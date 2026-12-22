"""browserd serving a setup, the steps and the instructions an agent gets, on a headless Chrome of its own that reaches
nothing but this machine. It changes browserd's modules in the process it runs in, so a process serves one setup.

    with serve.browserd("fewer") as httpd:  # an mcp.Server on a free port; its one profile is "Check"
"""
import contextlib
import os
import re
import runpy
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from browser import server, tools  # noqa: E402
from browser.chrome import cdp  # noqa: E402
from browser.chrome.chromes import Chromes  # noqa: E402
from browser.records.state import State  # noqa: E402
from browser.steps import checked, pointer, steps  # noqa: E402
from browser.steps.runs import Runs  # noqa: E402
from browser.tabs.tabs import Tabs  # noqa: E402
from browser.tabs.worker import Workers  # noqa: E402
from tests import harness, throwaway  # noqa: E402

SETUPS = HERE / "setups"
TODAY = "today"  # the setup with no folder: the checkout's own steps and instructions
# No host resolves, not even localhost, but 127.0.0.1 and *.test, the pages' stand-ins for other sites; and a window of a
# usual size, since headless Chrome's own is 800 by 600. The last flag replaces launch.py's, so it repeats SmartRestart;
# MacAppCodeSignClone has each Chrome copy itself, and one starting beside others ran from such a copy and crashed.
FLAGS = ("--host-resolver-rules=MAP *.test 127.0.0.1 , MAP * ~NOTFOUND , EXCLUDE 127.0.0.1", "--window-size=1280,900",
         "--disable-features=SmartRestart,MacAppCodeSignClone")


def _apply(setup, allowed):
    """Have browserd's modules serve the setup, and return the chrome-devtools-mcp tools it keeps of allowed."""
    if setup == TODAY:
        return allowed
    folder = SETUPS / setup
    if (folder / "steps.py").exists():
        runpy.run_path(str(folder / "steps.py"))
    text = (folder / "steps.md").read_text()
    names = set(re.findall(r"^  (\w+)\(", text, re.M))  # the steps its list gives, one to a line
    unknown = names - {*checked.STEPS, *pointer.STEPS, *allowed}
    if unknown:
        raise SystemExit("%s names steps this checkout does not have: %s" % (setup, ", ".join(sorted(unknown))))
    checked.STEPS = {name: run for name, run in checked.STEPS.items() if name in names}
    pointer.STEPS = tuple(name for name in pointer.STEPS if name in names)
    if (folder / "queue.md").exists():
        tools.QUEUE_HELP = (folder / "queue.md").read_text()
    tools.STEPS_HELP = text
    steps.describe = lambda _: ""  # steps.md lists the steps itself
    return {name: tool for name, tool in allowed.items() if name in names}


@contextlib.contextmanager
def browserd(setup):
    with tempfile.TemporaryDirectory(prefix="range-") as home:
        allowed = _apply(setup, server._allowed_tools())
        with throwaway.chrome(flags=FLAGS) as profile:
            state, runs = State(os.path.join(home, "state.db")), Runs()
            state.add_profile(profile)
            chromes = Chromes(os.path.join(home, "downloads"))
            chromes.adopt([profile])  # or this Chrome would ask where to save each download, and wait
            tabs, workers = Tabs(state, cdp.Browser), Workers(home, downloads_of=chromes.downloads)
            httpd = harness.serving(tools.session_tools(state, tabs, workers, allowed, runs, home), server.NAME)
            try:
                yield httpd
            finally:
                workers.stop_all()
                httpd.shutdown()
                httpd.server_close()
                state.close()
