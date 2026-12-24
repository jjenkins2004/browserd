"""Record real public pages, loaded live in throwaway headless Chromes, unslowed and on two of ../connections.json.
`record.py` records what DATA lacks, two Chromes at a time; `record.py PAGE CONNECTION PORT` records one page."""
import base64
import contextlib
import heapq
import json
import os
import pickle
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE.parent)]
import cases
import network
from browser.chrome import cdp, profiles
from browser.records import recorder, settle

DATA = cases.DATA / "live"
PAGES = json.loads((HERE / "pages.json").read_text())
CONNECTIONS = {"home": None, "weak": "weak Wi-Fi signal", "moving": "moving: train Wi-Fi or hotspot"}
CHROMES = 2
FIRST_PORT = 9450
FREE_MEMORY = 18
MOST_LOAD = 40
ROOM_WAIT = 600
NO_ROOM = 75
WATCHED = 20
LOADED_WAIT = 10
TEXT_EVERY = 0.25
SCHEDULED = 150_000
KEPT = {"Script", "Stylesheet", "Image", "Font"}
SHOWN = "[Date.now(), document.body ? document.body.innerText : '']"

places = {}


def sent(rec, params, session):
    url = params["request"]["url"]
    address = urlsplit(url)
    places[hash(url)] = address.netloc + address.path if address.scheme in ("http", "https") else address.scheme + ":"
    hear_sent(rec, params, session)


# The recorder looks its handlers up in HEARD, so replacing its methods would change nothing.
hear_sent = recorder.HEARD["Network.requestWillBeSent"]
recorder.HEARD = {**recorder.HEARD, "Network.requestWillBeSent": sent}


class Slowing(threading.Thread):
    def __init__(self, profile, target, connection, needed, seed):
        super().__init__(daemon=True)
        self.profile, self.target, self.connection, self.needed = profile, target, connection, needed
        self.air, self.chance = network.Air(connection, seed), random.Random(seed)
        self.air.is_bad(SCHEDULED)
        while not self.air.frozen or self.air.frozen[-1][0] < SCHEDULED:
            self.air.thaw(self.air._frozen_until)
        self.sessions, self.held = [], []
        self.hosts, self.fetched, self.rate = set(), set(), None
        self.ready, self.over = threading.Event(), threading.Event()

    def run(self):
        self.browser = cdp.Browser(self.profile)
        self.join_frame(self.browser.call("Target.attachToTarget", targetId=self.target, flatten=True)["sessionId"])
        self.began = time.time()
        while not self.over.is_set():
            self.keep_schedule()
            self.ready.set()
            self.let_go()
            due = self.held[0][0] / 1000 - time.time() if self.held else 1
            event = self.browser.next_event(min(0.02, max(0.001, due)))
            if event is None:
                continue
            method = event.get("method")
            if method == "Fetch.requestPaused":
                self.hold(event["params"], event["sessionId"])
            elif method == "Target.attachedToTarget":
                self.join_frame(event["params"]["sessionId"])
            elif method == "Target.detachedFromTarget":
                self.sessions = [each for each in self.sessions if each != event["params"]["sessionId"]]
        self.browser.close()

    def now(self):
        return (time.time() - self.began) * 1000

    def keep_schedule(self):
        now = self.now()
        rate = 1 if self.air.thaw(now) > now else self.air.speed(now) * 1000
        if rate != self.rate:
            self.rate = rate
            for session in self.sessions:
                self.slow(session)

    def join_frame(self, session):
        self.sessions.append(session)
        # Without this Chrome accepts a speed for a cross-site frame and does not keep to it.
        self.send("Network.enable", session, maxTotalBufferSize=0, maxResourceBufferSize=0)
        if self.rate:
            self.slow(session)
        self.send("Fetch.enable", session, patterns=[{"urlPattern": "*"}])
        self.send("Target.setAutoAttach", session, autoAttach=True, waitForDebuggerOnStart=True, flatten=True)
        self.send("Runtime.runIfWaitingForDebugger", session)

    def slow(self, session):
        self.send("Network.emulateNetworkConditions", session, offline=False, latency=0, downloadThroughput=self.rate,
                  uploadThroughput=self.rate)

    def hold(self, params, session):
        now, url = self.now(), params["request"]["url"]
        host = urlsplit(url).netloc
        page_itself = params["resourceType"] == "Document" and params["frameId"] == self.target \
            or url.partition("?")[0] in self.needed
        local = not url.startswith("http") or url in self.fetched and params["resourceType"] in KEPT
        if not local and not page_itself and self.chance.random() < self.connection.lost:
            return
        trips = 0 if local else 1 if host in self.hosts else 1 + network.SETUP_TRIPS
        self.hosts.add(host)
        self.fetched.add(url)
        # Chrome's throttling only sets the least time an answer takes, so the round trips are waited out first.
        until = now
        for _ in range(trips):
            until += max(0, self.air.round_trip(until) - network.HOME_ROUND_TRIP)
        until = now if local else self.air.thaw(until)
        heapq.heappush(self.held, (self.began * 1000 + until, params["requestId"], session))

    def let_go(self):
        while self.held and self.held[0][0] <= time.time() * 1000:
            _, request_id, session = heapq.heappop(self.held)
            self.send("Fetch.continueRequest", session, requestId=request_id)

    def send(self, method, session, **params):
        # Chrome obeys in order, and waiting for a busy frame's answer would hold up every other request.
        self.browser._last += 1
        self.browser._ws.send(json.dumps({"id": self.browser._last, "method": method, "sessionId": session,
                                          "params": params}))


def needed(name):
    with open(DATA / ("%s-home-load.pkl" % name), "rb") as file:
        home = pickle.load(file)
    # What came before DOMContentLoaded there is what the page cannot be drawn without.
    ready = next(at for at, phase, *_ in home["navigations"] if phase == "dcl")
    return {"https://" + each["url"] for each in home["requests"]
            if each["type"] in ("Script", "Stylesheet") and each["counted"] and each["last"] and each["last"] <= ready}


@contextlib.contextmanager
def chrome(port):
    folder = Path(tempfile.mkdtemp(prefix="live-record-"))
    process = subprocess.Popen(
        [cdp.CHROME, "--headless=new", "--user-data-dir=%s" % folder, "--remote-debugging-port=%d" % port,
         cdp.INPUT_FLAG, "--no-first-run", "--no-default-browser-check", "--use-mock-keychain", "--mute-audio",
         "--disable-component-update", "--window-size=1200,920", "about:blank"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    profile = profiles.Profile("live", str(folder), port)
    try:
        for _ in range(100):
            with contextlib.suppress(cdp.CdpError, OSError):
                cdp.Browser(profile).close()
                break
            time.sleep(0.2)
        yield profile
    finally:
        process.terminate()
        with contextlib.suppress(subprocess.TimeoutExpired):
            process.wait(10)
        subprocess.run(["pkill", "-9", "-g", str(process.pid)])
        process.wait(10)
        shutil.rmtree(folder, ignore_errors=True)


class Tab:
    def __init__(self, profile):
        self.browser = cdp.Browser(profile)
        self.target = self.call("Target.createTarget", None, url="about:blank")["targetId"]
        self.session = self.call("Target.attachToTarget", None, targetId=self.target, flatten=True)["sessionId"]
        self.call("Emulation.setFocusEmulationEnabled", self.session, enabled=True)

    def call(self, method, session, wait=20, **params):
        return self.browser.call(method, session, wait, **params)

    def evaluate(self, expression):
        return self.call("Runtime.evaluate", self.session, 5, expression=expression,
                         returnByValue=True)["result"].get("value")

    def click(self, selector):
        x, y = self.evaluate("(() => { const r = document.querySelector(%s).getBoundingClientRect(); "
                             "return [r.x + r.width / 2, r.y + r.height / 2]; })()" % json.dumps(selector))
        self.call("Input.dispatchMouseEvent", self.session, type="mouseMoved", x=x, y=y)
        for kind in ("mousePressed", "mouseReleased"):
            self.call("Input.dispatchMouseEvent", self.session, type=kind, x=x, y=y, button="left", clickCount=1)

    def type(self, text):
        self.call("Input.dispatchKeyEvent", self.session, type="keyDown", key="a", commands=["selectAll"])
        self.call("Input.dispatchKeyEvent", self.session, type="keyUp", key="a")
        for letter in text:
            self.call("Input.dispatchKeyEvent", self.session, type="keyDown", text=letter, key=letter)
            self.call("Input.dispatchKeyEvent", self.session, type="keyUp", key=letter)
        enter = {"key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13}
        self.call("Input.dispatchKeyEvent", self.session, type="keyDown", text="\r", **enter)
        self.call("Input.dispatchKeyEvent", self.session, type="keyUp", **enter)

    def bring_up(self, selector):
        found = self.evaluate("(e => e && (e.scrollIntoView({block: 'center', behavior: 'instant'}), true))"
                              "(document.querySelector(%s))" % json.dumps(selector))
        if not found:
            raise LookupError("nothing matches " + selector)
        time.sleep(0.5)


def listen(rec, tab, seconds, acted=None):
    texts, began = [], time.time()
    while acted is None or time.time() < acted + seconds:
        with contextlib.suppress(cdp.CdpError):
            texts.append(tab.evaluate(SHOWN))
        if acted is None:
            ready = [at for at, phase, *_ in list(rec._settling._navigations) if phase == "dcl"]
            acted = ready[0] / 1000 if ready else began + LOADED_WAIT if time.time() > began + LOADED_WAIT else None
        time.sleep(TEXT_EVERY)
    return acted, [text for text in texts if text]


def save(name, connection, slowing, rec, tab, action, began, acted, texts):
    if slowing and not slowing.is_alive():
        raise RuntimeError("the slowing stopped during the load")
    heard, since = rec._settling, began * 1000
    with contextlib.suppress(cdp.Late):
        picture = tab.call("Page.captureScreenshot", tab.session, 6, nudge=2, format="jpeg", quality=60)["data"]
        (DATA / ("%s-%s-%s.jpg" % (name, connection, action))).write_bytes(base64.b64decode(picture))
    ended, shown = time.time() * 1000, list(heard._batches)
    judged = settle.Settling(since)
    judged._hops, judged._batches, judged._navigations = list(heard._hops), list(shown), list(heard._navigations)
    judged.start(acted * 1000, False)
    counted = judged._counted()
    judged._take_batches(counted)
    after = lambda at: None if at is None else at - since
    requests = [{"sent": after(hop.start), "first": after(hop.response), "last": after(hop.done), "type": hop.kind,
                 "url": places[hop.key], "counted": hop in counted} for hop in judged._hops]
    with open(DATA / ("%s-%s-%s.pkl" % (name, connection, action)), "wb") as file:
        pickle.dump({
            "site": urlsplit(PAGES[name]["url"]).netloc, "at": began, "acted": after(acted * 1000),
            "until": after(ended), "requests": requests, "navigations": [(after(at), *rest) for at, *rest in judged._navigations],
            "navigation_spans": [(after(start), after(end)) for start, end in judged._navigation_spans()],
            "changes": [after(at) for at in judged._changes],
            "animations": [(after(start), after(end)) for start, end in heard._animations],
            "texts": [(after(at), text) for n, (at, text) in enumerate(texts) if not n or text != texts[n - 1][1]]},
            file)
    print(name, connection, action, len(requests), "requests", len(judged._changes), "changes", len(texts[-1][1]),
          "letters", flush=True)


def record(name, connection, port):
    page, slowing = PAGES[name], None
    with chrome(port) as profile:
        tab = Tab(profile)
        if CONNECTIONS[connection]:
            row = next(each for each in network.connections() if each.name == CONNECTIONS[connection])
            slowing = Slowing(profile, tab.target, row, needed(name), "live %s %s" % (name, connection))
            slowing.start()
            if not slowing.ready.wait(20):
                raise RuntimeError("the slowing never started")
        rec = recorder.Recorder(tab.target, lambda: cdp.Browser(profile))
        rec.start()
        while rec._attached is None and rec.is_alive():
            time.sleep(0.02)
        began = time.time()
        rec.open(began)
        gone = tab.call("Page.navigate", tab.session, 40, url=page["url"])
        if "errorText" in gone:
            raise ConnectionError(gone["errorText"])
        save(name, connection, slowing, rec, tab, "load", began, *listen(rec, tab, WATCHED))
        if "action" in page:
            tab.bring_up(page["selector"])
            began = time.time()
            rec.open(began)
            tab.click(page["selector"])
            if page["action"] == "search":
                tab.type(page["text"])
            save(name, connection, slowing, rec, tab, page["action"], began,
                 *listen(rec, tab, WATCHED, time.time()))
        rec.stop()
        if slowing:
            slowing.over.set()
            slowing.join(3)


def wait_for_room():
    give_up_at = time.time() + ROOM_WAIT
    while os.getloadavg()[0] > MOST_LOAD or free_memory() < FREE_MEMORY:
        if time.time() > give_up_at:
            print("the Mac stayed too busy", file=sys.stderr)
            sys.exit(NO_ROOM)
        time.sleep(5)


def free_memory():
    said = subprocess.run(["memory_pressure"], capture_output=True, text=True).stdout
    return int(said.rpartition("percentage: ")[2].partition("%")[0])


def lane(number, jobs):
    ports = [FIRST_PORT + number, FIRST_PORT + number + CHROMES]
    while True:
        try:
            name, connection = jobs.pop(0)
        except IndexError:
            return
        done = subprocess.run([sys.executable, __file__, name, connection, str(ports[0])], capture_output=True,
                              text=True)
        print(done.stdout.strip() or "nothing recorded", flush=True)
        if done.returncode:
            print("FAILED", name, connection, (done.stderr.strip().splitlines() or ["killed"])[-1][:300], flush=True)
        if done.returncode == NO_ROOM:
            return
        ports.reverse()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
        wait_for_room()
        record(sys.argv[1], sys.argv[2], int(sys.argv[3]))
    else:
        jobs = [(name, connection) for name, page in PAGES.items() for connection in CONNECTIONS
                if not (DATA / ("%s-%s-%s.pkl" % (name, connection, page.get("action", "load")))).exists()]
        random.Random(20261224).shuffle(jobs)
        # A slowed load needs its page's unslowed recording.
        for part in ([job for job in jobs if job[1] == "home"], [job for job in jobs if job[1] != "home"]):
            lanes = [threading.Thread(target=lane, args=(number, part)) for number in range(CHROMES)]
            for each in lanes:
                each.start()
            for each in lanes:
                each.join()
