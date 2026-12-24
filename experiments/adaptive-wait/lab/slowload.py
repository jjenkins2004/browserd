"""Loads a recorded page in a headless Chrome of its own, its answers as late as MODEL says, and saves what the page
did. Usage: BROWSERD_EVERYDAY=<checkout of everyday-bench> python3 slowload.py PAGE MODEL [--port 9430]"""
import argparse
import collections
import contextlib
import hashlib
import json
import math
import os
import pickle
import re
import sys
import threading
import time
import typing
from dataclasses import dataclass
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
EVERYDAY = Path(os.environ["BROWSERD_EVERYDAY"]).resolve()
sys.path[:0] = [str(HERE.parents[2]), str(HERE.parent), str(EVERYDAY / "bench"), str(EVERYDAY / "bench" / "tools")]
from browser.chrome import cdp, profiles
from browser.records import recorder, settle
import replay
import replaychrome
from cases import DATA
from suites import everyday

PAGES = json.loads((HERE / "pages.json").read_text())
SEED = 1
PATCHY = 1.5
HELD_SHARE = 0.1
HELD_BACK = 3_000
LOADING_MOST = 25
MARKS = """(() => {
    if (window !== window.top) return;
    const unseen = new Set(['script', 'style', 'link', 'meta', 'noscript', 'template', 'base', 'head', 'title']);
    const cut = (text) => (text || '').replace(/\\s+/g, ' ').trim().slice(0, 60);
    const mark = (node) => node.nodeType === 3 ? '"' + cut(node.data) : node.localName + '.'
        + [node.getAttribute('class'), node.textContent, node.getAttribute('src')].map(cut).join('|');
    const marks = [];
    Object.defineProperty(window, '__lab', {value: marks});
    new MutationObserver((changes) => {
        const at = performance.now();
        for (const {type, target, addedNodes} of changes) {
            if (type === 'characterData') {
                if (target.data.trim() && target.parentElement && !unseen.has(target.parentElement.localName))
                    marks.push([at, '"' + cut(target.data)]);
                continue;
            }
            for (const node of addedNodes)
                if ((node.nodeType === 1 && !unseen.has(node.localName))
                    || (node.nodeType === 3 && node.data.trim() && !unseen.has(target.localName)))
                    marks.push([at, mark(node)]);
        }
    }).observe(document, {subtree: true, childList: true, characterData: true});
})()"""
READ = """[document.body ? document.body.innerText : '', (window.__lab || []).splice(0), performance.timeOrigin,
          performance.now()]"""

replaychrome.OFFLINE += (cdp.INPUT_FLAG,)


@dataclass
class Asked:
    url: str
    kind: str
    method: str
    first: float
    ms: float


def stable(url):
    # Ids, times and random numbers, which a page makes anew on each load.
    url = re.sub(r"[\da-f]{8}-[\da-f]{4}-[\da-f]{4}-[\da-f]{4}-[\da-f]{12}", "U", url.split("#")[0], flags=re.I)
    path, _, query = re.sub(r"\d{10,}(\.\d+)?", "N", url).partition("?")
    query = re.sub(r"=0?\.\d{6,}", "=R", re.sub(r"=[\w%.-]{40,}", "=L", query))
    return path + ("?" + query if query else "")


def roll(url, what):
    return int.from_bytes(hashlib.sha1(repr((SEED, url, what)).encode()).digest()[:6], "big") / 2 ** 48


def recorded(asked):
    return asked.first, asked.ms


def patchy(asked):
    held = 1_000 + 3_000 * roll(asked.url, "long") if roll(asked.url, "held") < HELD_SHARE else 0
    return PATCHY * asked.first + held, PATCHY * asked.ms + held


def hold(part, ms):
    held = []

    def model(asked):
        if held or part not in asked.url or asked.kind not in ("XHR", "Fetch") or asked.method == "OPTIONS":
            return recorded(asked)
        held.append(asked)
        return asked.first + ms, asked.ms + ms
    return model


class Answers:
    def __init__(self, model):
        self.model, self.given = model, []
        lock, thread = threading.Lock(), threading.local()
        paused, answer, fails_at = replay._Replayer._answer, replay._Run.answer, replay._Run.fails_at

        def named(replayer, chrome, params, run):
            thread.request = params.get("networkId")
            paused(replayer, chrome, params, run)

        def timed(run, request, build):
            with lock:
                entry = answer(run, request, build)
                first, ms = (entry["first"], entry["ms"]) if entry else (0, 0)
                new_first, new_ms = self.model(
                    Asked(stable(request["url"]), request["type"], request["method"], first, ms))
                self.given.append({"id": thread.request, "at": time.time() * 1000, "ms": ms, "new_ms": new_ms,
                                   "answer": run.tally["requests"][-1]["answer"]})
            thread.later = new_ms - ms
            return entry and {**entry, "first": new_first, "ms": new_ms}

        def failing(run, request, start):
            return fails_at(run, request, start) + thread.later / 1000

        # replay.py has no setting for its answers' times, so its methods are replaced, in this process only.
        replay._Replayer._answer, replay._Run.answer, replay._Run.fails_at = named, timed, failing


class Recorder(recorder.Recorder):
    def __init__(self, target, connect, cpu):
        super().__init__(target, connect)
        self.cpu, self.details = cpu, {}

    def _setup(self, session, wait=None):
        self._browser.call("Emulation.setCPUThrottlingRate", session, wait, rate=self.cpu)
        super()._setup(session, wait)

    def _hear(self, event):
        hops = self._settling._hops if self._settling else []
        before = len(hops)
        super()._hear(event)
        if len(hops) > before:
            asked = event["params"]
            self.details[hops[-1]] = {"id": asked["requestId"], "method": asked["request"]["method"],
                                      "stable": stable(asked["request"]["url"]), "by": asked["initiator"]["type"]}


class Tab:
    def __init__(self, profile, answers, cpu):
        self.answers, self.cpu = answers, cpu
        self.text, self.marks, self.zero = [], [], {}
        self.browser = cdp.Browser(profile)
        target = self.browser.call("Target.createTarget", url="about:blank")["targetId"]
        self.session = self.browser.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        self.call("Page.enable")
        self.call("Page.addScriptToEvaluateOnNewDocument", source=MARKS)
        self.recorder = Recorder(target, lambda: cdp.Browser(profile), cpu)
        self.recorder.start()
        while self.recorder._attached is None and self.recorder.is_alive():
            time.sleep(0.02)

    def call(self, method, wait=None, **params):
        return self.browser.call(method, self.session, wait, **params)

    def evaluate(self, expression):
        return self.call("Runtime.evaluate", expression=expression, returnByValue=True)["result"].get("value")

    def read(self):
        with contextlib.suppress(cdp.CdpError):
            text, marks, document, clock = self.evaluate(READ)
            now = time.time() * 1000
            if not self.text or text != self.text[-1][1]:
                self.text.append((now, text))
            self.marks += [(document, at, mark) for at, mark in marks]
            # replay.py hides the real time from the page, so each document's own clock is set against ours.
            self.zero[document] = min(self.zero.get(document, math.inf), now - clock)

    def open(self, address):
        until = time.time() + LOADING_MOST
        self.call("Page.navigate", 60, url=address)
        while self.evaluate("document.readyState") != "complete" and time.time() < until:
            self.read()
            time.sleep(0.05 * self.cpu)

    def record(self, act, quiet, most):
        self.read()
        self.text, self.marks = [], []
        self.answers.given.clear()
        settle.QUIET, settle.CAP = quiet, most
        busy, began = os.getloadavg()[0], time.time()
        step = self.recorder.open(began)
        act()
        acted = time.time()
        waiting = threading.Thread(target=self.recorder.settle, args=(step, acted))
        waiting.start()
        while waiting.is_alive():
            self.read()
            time.sleep(0.1 * self.cpu)
        heard, given = typing.cast(settle.Settling, self.recorder._settling), collections.defaultdict(list)
        for each in self.answers.given:
            given[each["id"]].append(each)
        hops = []
        for hop, about in list(self.recorder.details.items()):
            if hop.start >= began * 1000:
                if given[about["id"]]:
                    about["given"] = given[about["id"]].pop(0)
                hops.append((hop.start, hop.kind, hop.main, hop.nav, hop.key, hop.response, hop.done, about))
        return {"began": began * 1000, "acted": acted * 1000, "text": self.text, "hops": hops,
                "nav": list(heard._navigations), "changes": list(heard._changes), "anim": list(heard._animations),
                "marks": [(self.zero[document] + at, mark) for document, at, mark in self.marks],
                "busy": (busy, os.getloadavg()[0])}


@contextlib.contextmanager
def opened(page, model, port, cpu=1):
    task, answers = everyday.load()[page["task"]], Answers(model)
    with replaychrome.chrome(port) as folder, \
            replay.replaying(port, task.recording, task._fake(task.recording)) as tally:
        tab = Tab(profiles.Profile("lab", str(folder / "profile"), port), answers, cpu)
        yield tab
        tab.recorder.stop()
        tab.browser.close()
    for error in tally["errors"]:
        print("the replay went wrong:", error)


def save(saved, folder, name):
    file = DATA / "lab" / folder / ("%s-%d.pkl" % (name, saved["began"] / 1000))
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(pickle.dumps(saved))
    print("%s: %d requests, %d changes, load average %.0f to %.0f" % (
        file, len(saved["hops"]), len(saved["changes"]), *saved["busy"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("page", choices=PAGES)
    parser.add_argument("model", choices=("recorded", "patchy", "hold1", "hold2", "cpu4", "cpu12"),
                        help="recorded: the recorded times; patchy: 1.5 times those, and one address in ten 1 to 4 s "
                             "more; hold1, hold2: the page's first or second request under held in pages.json 3 s "
                             "later; cpu4, cpu12: the recorded times on a processor that many times slower")
    parser.add_argument("--port", type=int, default=9430)
    args = parser.parse_args()
    page, model, cpu = PAGES[args.page], recorded, 1
    if args.model == "patchy":
        model = patchy
    elif args.model.startswith("hold"):
        model = hold(page["held"][int(args.model[4:]) - 1], HELD_BACK)
    elif args.model.startswith("cpu"):
        cpu = int(args.model[3:])
    with opened(page, model, args.port, cpu) as tab:
        saved = tab.record(lambda: tab.open(page["address"]), 5_000, 25_000)
    save(saved, "calm", "%s-%s" % (args.page, args.model))


if __name__ == "__main__":
    main()
