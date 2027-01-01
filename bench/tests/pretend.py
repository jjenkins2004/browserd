"""Stand-ins for the layers, for the tests of what sits on them. Each has the real one's names, signatures and
constants, so a test fails when they change, and answers as on a healthy day but for what the test sets:

    with mock.patch.object(checks, "machine", pretend.machine(memory_critical=True)):
"""
import contextlib
import threading
from pathlib import Path
from unittest import mock

import machine as real_machine
from chrome import browsers as real_browsers
from chrome import devtools as real_devtools
from chrome import pages as real_pages
from harness import tool as real_tool

SHOP, DOCS = "https://www.shop.com/list", "https://docs.google.com/document/d/1/edit"
EXTENSION = "chrome-extension://abcdef/background.js"


def machine(**answers):
    healthy = {"lid_closed": False, "on_battery": False, "memory_critical": False, "cpu_times": (0, 0), "slept": 0.0,
               "desktop_shown": True, "births": {}, "chrome_pid": None, "chrome_version": "159.0.0.0",
               "typed": " ".join}
    return _module(real_machine, healthy | answers)


def browsers(**answers):
    return _module(real_browsers, answers)


def pages(**answers):
    return _module(real_pages, answers)


def _module(real, answers):
    fake = mock.create_autospec(real, instance=False)
    for name in filter(str.isupper, dir(real)):
        setattr(fake, name, getattr(real, name))
    for name, answer in answers.items():
        setattr(getattr(fake, name), "side_effect" if callable(answer) else "return_value", answer)
    return fake


def chrome(name="BenchRun1", port=9343, files=Path("nowhere")):
    return real_browsers.Chrome(name, port, files)


# Notes what it is sent, answers a call from answers, and tells what the test has it tell. It is handed out by itself:
# mock.patch.object(watching, "Connection", connection).
class Connection(real_devtools.Connection):
    def __init__(self):
        self.sent = []  # (method, session, params), in order
        self.answers = {}  # method -> its answer, or what the call raises
        self._changed = threading.Condition()

    def __call__(self, port, handlers={}, failed=lambda text: None):
        self.handlers, self.failed = handlers, failed
        return self

    def post(self, method, session=None, **params):
        with self._changed:
            self.sent.append((method, session, params))
            self._changed.notify_all()

    def call(self, method, session=None, wait=20, **params):
        self.post("call " + method, session, **params)
        answer = self.answers.get(method, {})
        if isinstance(answer, Exception):
            raise answer
        return answer

    def submit(self, work, *args):
        work(*args)

    def __exit__(self, *exc):
        self.post("closed")

    def tell(self, event, session=None, **params):
        self.handlers[event](params, session)

    def methods(self):
        return [method for method, _, _ in self.sent]

    # The params of every such command, once there are count: another thread may send them.
    def got(self, method, count=1):
        def found():
            return [params for sent, _, params in self.sent if sent == method]
        with self._changed:
            if not self._changed.wait_for(lambda: len(found()) >= count, 2):
                raise AssertionError("no %d of %s, but %s" % (count, method, self.methods()))
            return found()


# A Fetch.requestPaused's params.
def request(url, frame="tab", type="XHR", id="1", method="GET", headers={}, **more):
    return {"requestId": id, "frameId": frame, "resourceType": type,
            "request": {"url": url, "method": method, "headers": headers, **more}}


def target(id, type="page", url="about:blank", **more):
    return {"targetId": id, "type": type, "url": url, **more}


# Notes what it is asked, in told.
class Tool(real_tool.Tool):
    idle = ("look_around",)
    names = frozenset(("look", "open", "many"))

    def __init__(self, void=None):
        self.told, self._void = [], void

    def version(self, *given):
        return "pretend-" + "-".join(given or ("1",))

    def agent(self, chrome, hosts):
        self.told.append(("agent", chrome.name, tuple(hosts)))
        return real_tool.Agent({"pretend": {"command": "none"}}, "Your browser is pretended.")

    def start(self, version, chromes, log, start):
        self.told.append(("start", version, [chrome.name for chrome in chromes]))

    @contextlib.contextmanager
    def beside(self, chrome):
        self.told.append(("beside", chrome.name))
        yield
        self.told.append(("beside ended", chrome.name))

    def after(self, chrome, blocks):
        self.told.append(("after", chrome.name))
        return self._void
