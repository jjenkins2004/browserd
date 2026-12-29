"""A tab's own chrome-devtools-mcp, paired with that tab, and the lock that makes the tab's work run in turn."""

import json
import os
import re
import secrets
import threading
import time

from ..chrome import cdp, downloads
from ..records.recorder import Recorder
from .devtools import Devtools

PROBE_WAIT = 15.0
PAGE_LINE = re.compile(r"^(\d+): (.*)$", re.M)
RETURNED = re.compile(r"```json\s*(.*?)\s*```", re.S)
MARK = "Symbol.for('resume-tools-tab')"


def returned(text):
    found = RETURNED.search(text)
    if not found:
        return None
    try:
        return json.loads(found.group(1))
    except ValueError:
        return None


class Worker:
    def __init__(self, tab, target_id, profile, log_dir, connect=None, carried=False, downloads_of=None):
        self.tab = tab
        self.target_id = target_id
        self.profile = profile
        # Hold it for anything that uses the process or page_id. Only queue_cancel's pause, which stops the process
        # under the run that holds it, and stop_all go without.
        self.lock = threading.Lock()
        self._log_dir = log_dir
        self.connect = connect or (lambda: cdp.Browser(profile))
        self._downloads_of = downloads_of or (lambda profile: None)
        self._devtools = None
        self._carried = carried
        self.page_id = None
        self.watcher = None
        self.recorder = None

    def ensure(self):
        self._record()
        if self._devtools is not None and self._devtools.alive():
            self._listen()
            return self._devtools, self.page_id, False
        # _devtools keeps an ended process (died, paused, or closed after "No page found") until a new one pairs, so not
        # None here means one ended; _carried, that an earlier server's did. Either way the uids it gave out are gone.
        restarted = self._devtools is not None or self._carried
        # Bot checks notice Runtime.enable (README.md): they refused form submits and stopped logins at a reCAPTCHA page
        # while these processes sent it.
        devtools = Devtools(os.path.join(self._log_dir, "%s.log" % self.tab), self.profile.endpoint,
                            no_runtime_enable=True, no_wait=True)
        try:
            self.page_id = self._pair(devtools)
            # Selected, so chrome-devtools-mcp gives the page its own timeouts: a click or fill fails after 5s, not
            # Puppeteer's 30s (measured: 5.1s against 30.1s), and a navigation after 10s (NAVIGATE_TIMEOUT lengthens
            # it). Never bringToFront, which would take the user's focus.
            devtools.text("select_page", {"pageId": self.page_id})
        except Exception:
            devtools.close()  # stored nowhere yet, so nothing else could ever stop it
            raise
        self._devtools, self._carried = devtools, False
        self._listen()
        return devtools, self.page_id, restarted

    def _record(self):
        if self.recorder is None or not self.recorder.is_alive():
            self.recorder = Recorder(self.target_id, self.connect)
            # Not waited for: it attaches while a new process pairs, which takes longer, and a step that begins before
            # it has says so in its line.
            self.recorder.start()

    def _listen(self):
        if self.watcher is None or not self.watcher.is_alive():
            self.watcher = downloads.Watcher(self.target_id, self.connect, lambda: self._downloads_of(self.profile))
            self.watcher.start_listening()

    def _pair(self, devtools):
        listing = devtools.text("list_pages", {})
        pages = [(int(found.group(1)), found.group(2)) for found in PAGE_LINE.finditer(listing)]
        refused = []
        # chrome-devtools-mcp's page ids mean nothing to DevTools, so a random value is set on the tab through the
        # server's own connection and looked for on each page through chrome-devtools-mcp.
        nonce = secrets.token_hex(8)
        browser = self.connect()
        try:
            try:
                url = browser.call("Target.getTargetInfo", targetId=self.target_id)["targetInfo"].get("url", "")
            except cdp.CdpError as exc:
                if "No target with given id" not in str(exc):
                    raise
                # Closed since Tabs.target found it a moment before.
                raise cdp.CdpError("tab %s's page is gone from Chrome; tab_open opens a new tab" % self.tab) from exc
            session = browser.call("Target.attachToTarget", targetId=self.target_id, flatten=True)["sessionId"]
            browser.call("Runtime.evaluate", session=session, expression="window[%s] = %s" % (MARK, json.dumps(nonce)))
            try:
                likely = [page for page, label in pages if url and url in label]
                for page in likely + [page for page, _ in pages if page not in likely]:
                    try:
                        answer = devtools.text("evaluate_script", {
                            "pageId": page, "function": "() => window[%s]" % MARK,
                            # Only reads: never answer a dialog on another tab, never wait for its DOM to settle.
                            "dialogAction": "", "waitForStableDom": False}, PROBE_WAIT)
                    except cdp.CdpError as exc:
                        if not devtools.alive():
                            raise
                        if page in likely:
                            refused.append("page %d: %s" % (page, exc))
                        continue  # a page that refuses scripts, like chrome://newtab, is not this tab
                    if returned(answer) == nonce:
                        return page
            finally:
                try:
                    browser.call("Runtime.evaluate", session=session, expression="delete window[%s]" % MARK)
                except cdp.CdpError:
                    pass  # a page that navigated took the marker with it
        finally:
            browser.close()
        raise cdp.CdpError("tab %s: chrome-devtools-mcp, which runs the steps, cannot find this tab among its pages, "
                           "so no step can run on it%s. Open %s again with tab_open first, then close this tab "
                           "with tab_close; closing this tab first can leave the new tab just as unreachable"
                           % (self.tab, " (pages at its url that refused the check: %s)" % "; ".join(refused)
                              if refused else "", url or "its page"))

    def stop(self):
        self._shut()
        self._devtools = None

    def pause(self):
        # _devtools keeps the ended process, unlike in stop, so ensure reports the uids gone.
        return self._shut(wait=False)  # queue_cancel answers without waiting on the recorder

    def _shut(self, wait=True):
        # Each taken once: stop_all may shut this Worker, and clear them, at the same time as the server stops.
        watcher, recorder, self.watcher, self.recorder = self.watcher, self.recorder, None, None
        if watcher is not None:
            watcher.stop()
        devtools = self._devtools
        running = devtools is not None and devtools.alive()
        if devtools is not None:
            devtools.close()
        if recorder is not None:
            recorder.stop(wait)
        return running


class Workers:
    def __init__(self, log_dir, connect=None, downloads_of=None):
        self._log_dir = log_dir
        self._connect = connect
        self._downloads_of = downloads_of
        self._lock = threading.Lock()
        self._workers = {}
        self.started = time.time()

    def get(self, tab, target_id, profile, made=None):
        with self._lock:
            worker = self._workers.get(tab)
            if worker is None:
                carried = made is not None and made < self.started
                worker = self._workers[tab] = Worker(tab, target_id, profile, self._log_dir, self._connect, carried,
                                                     self._downloads_of)
            return worker

    def drop(self, tab):
        with self._lock:
            worker = self._workers.pop(tab, None)
        if worker is not None:
            with worker.lock:  # once any queue running on the tab has finished
                worker.stop()

    def drop_closed(self, closed):
        with self._lock:
            gone = [tab for tab in self._workers if closed(tab)]
        for tab in gone:
            self.drop(tab)

    def pause(self, tabs, still):
        with self._lock:
            workers = [self._workers[tab] for tab in tabs if tab in self._workers]
        stopped = 0
        for worker in workers:
            with worker.lock:  # once any queue running on the tab has finished, which may have resumed the session
                stopped += still() and worker.pause()
        return stopped

    def stop_all(self):
        with self._lock:
            workers, self._workers = list(self._workers.values()), {}
        for worker in workers:
            worker.stop()  # without its lock, so under any run still going: the server is stopping
