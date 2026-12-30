"""A tab's own chrome-devtools-mcp, paired with that tab, and the lock that makes the tab's work run in turn."""

import contextlib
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
MARK = "window[Symbol.for('resume-tools-tab')]"


def returned(text):
    found = RETURNED.search(text)
    try:
        return json.loads(found.group(1)) if found else None
    except ValueError:
        return None


class Worker:
    def __init__(self, tab, target_id, profile, log_dir, connect=None, carried=False,
                 downloads_of=lambda profile: None):
        self.tab, self.target_id, self.profile = tab, target_id, profile
        # Hold it for anything that uses the process or page_id. Only queue_cancel's pause, which stops the process
        # under the run that holds it, and stop_all go without.
        self.lock = threading.Lock()
        self.connect = connect or (lambda: cdp.Browser(profile))
        self._log_dir, self._carried, self._downloads_of = log_dir, carried, downloads_of
        self._devtools = self.page_id = self.watcher = self.recorder = None

    def ensure(self):
        if self.recorder is None or not self.recorder.is_alive():
            self.recorder = Recorder(self.target_id, self.connect)
            # Not waited for: it attaches while a new process pairs, which takes longer, and a step that begins before
            # it has says so in its line.
            self.recorder.start()
        # _devtools keeps an ended process (died, paused, or closed after "No page found") until a new one pairs, so not
        # None here means one ended; _carried, that an earlier server's did. Either way the uids it gave out are gone.
        devtools = self._devtools
        restarted = self._carried if devtools is None else not devtools.alive()
        if devtools is None or restarted:
            devtools = self._devtools = self._started()
            self._carried = False
        if self.watcher is None or not self.watcher.is_alive():
            self.watcher = downloads.Watcher(self.target_id, self.connect, lambda: self._downloads_of(self.profile))
            self.watcher.start_listening()
        return devtools, self.page_id, restarted

    def _started(self):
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
        return devtools

    def _pair(self, devtools):
        pages = [(int(page), label) for page, label in PAGE_LINE.findall(devtools.text("list_pages", {}))]
        # chrome-devtools-mcp's page ids mean nothing to DevTools, so a random value is set on the tab through the
        # server's own connection and looked for on each page through chrome-devtools-mcp.
        nonce, refused = secrets.token_hex(8), []
        with contextlib.closing(self.connect()) as browser:
            try:
                url = browser.call("Target.getTargetInfo", targetId=self.target_id)["targetInfo"].get("url", "")
            except cdp.CdpError as exc:
                if "No target with given id" not in str(exc):
                    raise
                # Closed since Tabs.target found it a moment before.
                raise cdp.CdpError("tab %s's page is gone from Chrome; tab_open opens a new tab" % self.tab) from exc
            session = cdp.attach(browser, self.target_id)
            browser.call("Runtime.evaluate", session=session, expression="%s = %s" % (MARK, json.dumps(nonce)))
            try:
                likely = [page for page, label in pages if url and url in label]
                for page in likely + [page for page, _ in pages if page not in likely]:
                    try:
                        answer = devtools.text("evaluate_script", {
                            "pageId": page, "function": "() => %s" % MARK,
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
                with contextlib.suppress(cdp.CdpError):  # a page that navigated took the marker with it
                    browser.call("Runtime.evaluate", session=session, expression="delete %s" % MARK)
        raise cdp.CdpError("tab %s: chrome-devtools-mcp, which runs the steps, cannot find this tab among its pages, "
                           "so no step can run on it%s. Open %s again with tab_open first, then close this tab "
                           "with tab_close; closing this tab first can leave the new tab just as unreachable"
                           % (self.tab, " (pages at its url that refused the check: %s)" % "; ".join(refused)
                              if refused else "", url or "its page"))

    def stop(self):
        self.pause(wait=True)
        self._devtools = None

    def pause(self, wait=False):  # queue_cancel answers without waiting on the recorder
        # _devtools keeps the ended process, unlike in stop, so ensure reports the uids gone.
        # Each taken once: stop_all may stop this Worker, and clear them, at the same time as the server stops.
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
    def __init__(self, log_dir, connect=None, downloads_of=lambda profile: None):
        self._log_dir, self._connect, self._downloads_of = log_dir, connect, downloads_of
        self._workers = {}  # each use below is one step of the dict's own, so calls at once need no lock
        self.started = time.time()

    def get(self, tab, target_id, profile, made=None):
        carried = made is not None and made < self.started
        return self._workers.setdefault(
            tab, Worker(tab, target_id, profile, self._log_dir, self._connect, carried, self._downloads_of))

    def drop(self, *tabs):
        for tab in tabs:
            worker = self._workers.pop(tab, None)
            if worker is not None:
                with worker.lock:  # once any queue running on the tab has finished
                    worker.stop()

    def drop_closed(self, closed):
        self.drop(*[tab for tab in list(self._workers) if closed(tab)])

    def pause(self, tabs, still):
        stopped, workers = 0, [self._workers.get(tab) for tab in tabs]
        for worker in filter(None, workers):
            with worker.lock:  # once any queue running on the tab has finished, which may have resumed the session
                stopped += still() and worker.pause()
        return stopped

    def stop_all(self):
        workers, self._workers = self._workers, {}
        for worker in list(workers.values()):
            worker.stop()  # without its lock, so under any run still going: the server is stopping
