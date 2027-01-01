"""measure.py's command for test_whole.py, with stand-ins for what lies outside the benchmark: the tools, the tasks and
their recordings, how fit the machine is, and the internet. BROWSERD_BENCH_DATA names the folder all of it stays in."""
import functools
import json
import os
import random
import time
from pathlib import Path
from unittest import mock

import checks
import machine
import manifest
import measure
import paths
from chrome import browsers
from harness import TOOLS
from harness.tool import Agent, Tool
from suites import everyday, testbed
from suites.everyday.lines import PAGE, fact, never_sent, sent, state
from suites.everyday.task import Recorded

OWN = Path(os.environ["BROWSERD_BENCH_DATA"])  # no default: without it the recordings made here would be the owner's
COUNTS = {"count-boxes-01": "4817", "count-jars-01": "2093"}
PAGE_OF_BOTH = """<!doctype html><title>Stock</title><p>In stock: <output></output></p>
<script>
fetch('/count').then(answer => answer.text()).then(text => document.querySelector('output').value = text)
</script>
"""


class Pretended(Tool):
    def version(self, *given):
        return "pretended-1"

    def agent(self, chrome, hosts):
        return Agent({"pretended": {"command": "none", "args": [str(chrome.port)]}}, "Your browser is pretended.")


def task(name):
    host = name + ".test"
    return Recorded(
        name, start="https://%s/" % host, sites=[host], account=None, goal="Look up how many are in stock.",
        gets="The number in stock.", done_when="You have the number.", page="^https://" + host, lines=[
            fact("How many are in stock", lambda recording: recording.pages("/count$")),
            state("The stock page is open", lambda _, tabs: (COUNTS[name] in tabs[0]["text"], tabs[0]["text"]), PAGE),
            never_sent("Nothing is ordered", sent("/order"))])


def record(name, count):
    folder = manifest.RECORDINGS / name
    (folder / "bodies").mkdir(parents=True, exist_ok=True)
    (folder / "clock.json").write_text('{"anchor": 1798000000000}', encoding="utf-8")
    entries = []
    for path, kind, type, body in ("", "Document", "text/html", PAGE_OF_BOTH), ("count", "XHR", "text/plain", count):
        (folder / "bodies" / kind).write_text(body, encoding="utf-8")
        entries.append(json.dumps({
            "method": "GET", "url": "https://%s.test/%s" % (name, path), "post": None, "type": kind, "status": 200,
            "headers": [{"name": "Content-Type", "value": type}], "first": 20, "ms": 40, "body": kind}) + "\n")
    (folder / "entries.jsonl").write_text("".join(entries), encoding="utf-8")


def main():
    # Ports of its own, as a batch or this test may be under way beside it; below those a system hands out by itself.
    slots, away = measure.slots, random.randrange(10000, 39000)
    fit = {"lid_closed": lambda: False, "on_battery": lambda: False, "memory_critical": lambda: False,
           "desktop_shown": lambda: True, "cpu_times": lambda: (time.monotonic(),) * 2}
    # report.py asks for browserd by name, for the folders from before V6.
    tools = dict.fromkeys(("pretended", "browserd"), Pretended())
    with (mock.patch.object(measure, "WIDTH", 3), mock.patch.object(testbed, "CHROME", testbed.CHROME._replace(port=testbed.CHROME.port + away)),
          mock.patch.object(measure, "slots", lambda tool: [
              chrome._replace(port=chrome.port + away) for chrome in slots(tool)]),
          mock.patch.multiple(machine, CHROME_DATA=OWN / "chromes", **fit),
          mock.patch.multiple(paths, START=OWN / "start", UPLOADS=OWN / "uploads", FILES=OWN / "files"),
          mock.patch.object(browsers, "opened", functools.partial(browsers.opened, headless=True)),
          mock.patch.object(checks, "_answers", lambda host: True), mock.patch.dict(TOOLS, tools, clear=True),
          mock.patch.object(manifest, "LIST", OWN / "recordings.json"),
          mock.patch.multiple(everyday, TASKS=list(COUNTS), load=lambda: {name: task(name) for name in COUNTS})):
        manifest.LIST.write_text("{}", encoding="utf-8")
        for name, count in COUNTS.items():
            record(name, count)
        manifest.write(COUNTS)
        measure.main()


if __name__ == "__main__":
    main()
