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
    """The JSON value an evaluate_script answer carries, or None when it carries none."""
    found = RETURNED.search(text)
    if not found:
        return None
    try:
        return json.loads(found.group(1))
    except ValueError:
        return None


class Worker:
    """One tab's chrome-devtools-mcp and page id. Hold `lock` for anything that uses them, but for queue_cancel's
    `pause`, which stops the process under the run that holds it."""

    def __init__(self, tab, target_id, profile, log_dir, connect=None, carried=False, downloads_of=None):
        """
        Args:
            tab (str): the tab id, used in messages and the log name.
            target_id (str): the DevTools target id behind the tab id.
            profile (Profile): whose Chrome holds the tab.
            log_dir (str): where <tab>.log, its chrome-devtools-mcp's stderr, goes.
            connect (callable | None): opens a proven connection to that Chrome; a cdp.Browser unless a check passes a
                stand-in.
            carried (bool): the tab is older than this server, so an earlier server's process may have given out uids
                that are gone.
            downloads_of (callable | None): a profile's downloads.Folder, or None, as Chromes.downloads gives it;
                without it the tab's downloads are heard with no Folder to say where they went.
        """
        self.tab = tab
        self.target_id = target_id
        self.profile = profile
        self.lock = threading.Lock()
        self._log_dir = log_dir
        self.connect = connect or (lambda: cdp.Browser(profile))
        self._downloads_of = downloads_of or (lambda profile: None)
        self._devtools = None
        self._carried = carried
        self.page_id = None
        self.watcher = None  # the tab's downloads.Watcher, from ensure until stop or pause
        self.recorder = None  # the tab's Recorder, from ensure until stop or pause

    def ensure(self):
        """(Devtools, page id, restarted): the running process, starting and pairing one when there is none.

        restarted is True when uids this tab was given may be gone: an earlier process for it ended (it died, its
        session was paused, queue_cancel stopped it, or it was closed after "No page found"), or the tab is carried over
        from an earlier server, whose processes stopped with it.
        """
        self._record()
        if self._devtools is not None and self._devtools.alive():
            self._listen()
            return self._devtools, self.page_id, False
        # _devtools keeps an ended process (died, paused, or closed after "No page found") until a new one pairs, so
        # not None here means one ended.
        restarted = self._devtools is not None or self._carried
        # Bot checks refused form submits and stopped logins at a reCAPTCHA page while the processes sent pages
        # Runtime.enable.
        devtools = Devtools(os.path.join(self._log_dir, "%s.log" % self.tab), self.profile.endpoint,
                            no_runtime_enable=True, no_wait=True)
        try:
            self.page_id = self._pair(devtools)
            # Selected, so chrome-devtools-mcp gives the page its own timeouts: a click or fill fails after 5s, not
            # Puppeteer's 30s (measured: 5.1s against 30.1s), and a navigation after 10s (steps.NAVIGATE_TIMEOUT
            # lengthens it). Never bringToFront, which would take the user's focus.
            devtools.text("select_page", {"pageId": self.page_id})
        except Exception:
            devtools.close()  # stored nowhere yet, so nothing else could ever stop it
            raise
        self._devtools, self._carried = devtools, False
        self._listen()
        return devtools, self.page_id, restarted

    def _record(self):
        """Record what the page does after each action step, starting a Recorder again if the last one ended. Not
        waited for: it attaches while a new process pairs, which takes longer, and a step that begins before it has
        says so in its line."""
        if self.recorder is None or not self.recorder.is_alive():
            self.recorder = Recorder(self.target_id, self.connect)
            self.recorder.start()

    def _listen(self):
        """Hear the tab's downloads, starting a Watcher again if the last one ended, as one that lost the tab does."""
        if self.watcher is None or not self.watcher.is_alive():
            self.watcher = downloads.Watcher(self.target_id, self.connect, lambda: self._downloads_of(self.profile))
            self.watcher.start_listening()

    def _pair(self, devtools):
        """This tab's page id in chrome-devtools-mcp, whose page ids mean nothing to DevTools: a random value is set on
        the tab through the server's own connection and looked for through chrome-devtools-mcp, pages at the tab's URL
        first, then deleted."""
        listing = devtools.text("list_pages", {})
        pages = [(int(found.group(1)), found.group(2)) for found in PAGE_LINE.finditer(listing)]
        refused = []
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
        """Stop the process, to free its memory or to fail the step it runs (queue_cancel), and return whether one was
        running. The ended process stays, so ensure reports the uids gone."""
        return self._shut(wait=False)  # queue_cancel answers without waiting on the recorder

    def _shut(self, wait=True):
        """Stop the tab's Watcher, close its chrome-devtools-mcp, then stop its Recorder, given wait waiting up to its
        STOP_WAIT for it on a busy page; return whether the chrome-devtools-mcp was running. stop_all may do the same as
        the server stops."""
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
    """Every tab's Worker, made on the tab's first queue and stopped when the tab closes."""

    def __init__(self, log_dir, connect=None, downloads_of=None):
        """
        Args:
            log_dir (str): where each Worker's <tab>.log goes.
            connect (callable | None): passed to each Worker.
            downloads_of (callable | None): passed to each Worker.
        """
        self._log_dir = log_dir
        self._connect = connect
        self._downloads_of = downloads_of
        self._lock = threading.Lock()
        self._workers = {}
        self.started = time.time()

    def get(self, tab, target_id, profile, made=None):
        """A tab's Worker, made on its first use.

        Args:
            tab (str): the tab id.
            target_id (str): the DevTools target id behind it.
            profile (Profile): whose Chrome holds it.
            made (float | None): when the tab was given its id; one older than this server is carried over.
        """
        with self._lock:
            worker = self._workers.get(tab)
            if worker is None:
                carried = made is not None and made < self.started
                worker = self._workers[tab] = Worker(tab, target_id, profile, self._log_dir, self._connect, carried,
                                                     self._downloads_of)
            return worker

    def drop(self, tab):
        """Stop and forget a tab's Worker, once any queue running on it has finished."""
        with self._lock:
            worker = self._workers.pop(tab, None)
        if worker is not None:
            with worker.lock:
                worker.stop()

    def drop_closed(self, closed):
        """Stop and forget the Worker of every tab closed(tab) says is closed."""
        with self._lock:
            gone = [tab for tab in self._workers if closed(tab)]
        for tab in gone:
            self.drop(tab)

    def pause(self, tabs, still):
        """Stop the process of each of these tabs, once any queue running on it has finished and if still() holds then,
        and return how many were running.

        Args:
            tabs (list[str]): tab ids, a paused session's.
            still (callable): whether the session is paused still, asked once each queue has let go of its tab.
        """
        with self._lock:
            workers = [self._workers[tab] for tab in tabs if tab in self._workers]
        stopped = 0
        for worker in workers:
            with worker.lock:
                stopped += still() and worker.pause()
        return stopped

    def stop_all(self):
        with self._lock:
            workers, self._workers = list(self._workers.values()), {}
        for worker in workers:
            worker.stop()
