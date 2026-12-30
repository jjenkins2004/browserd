"""A thread that listens to one tab on a connection of its own, until it is stopped or the tab goes."""

import contextlib
import threading

from . import cdp


class Listener(threading.Thread):
    READY_WAIT = 10.0  # seconds

    def __init__(self, target, connect):
        super().__init__(daemon=True)
        # Public names: Thread keeps its own under an underscore, like _handle in Python 3.13 and _stop before it.
        self.target, self.connect = target, connect
        self.stopping, self.ready = threading.Event(), threading.Event()

    def start_listening(self):
        self.start()
        self.ready.wait(self.READY_WAIT)

    def run(self):
        try:
            # Suppressed: the tab closed or could not be reached, so there is nothing more to hear.
            with contextlib.suppress(*cdp.FAILED), contextlib.closing(self.connect()) as browser:
                session = cdp.attach(browser, self.target)
                browser.call("Page.enable", session)
                self.listen(browser, session)
        finally:
            self.ready.set()

    def listen(self, browser, session):
        raise NotImplementedError

    def stop(self):
        self.stopping.set()
