"""The Testbed profile's Chrome, driven over its DevTools port apart from the browserd under test, for everyday's
prepare and during: it clears sites' cookies and storage, and resets the test accounts before a run (Google through
the web app of testbed_reset.gs, Outlook through its own pages), so each run of a task starts from the same state.

    with devtools(mcp_url, session, "Testbed") as call:
        clear(call, ["https://www.walmart.com"])
        reset_google(call, "email-03")
"""
import contextlib
import json
import os
import pathlib
import time
import urllib.request

import browserd_call
import paths
from browser.chrome import cdp, profiles
from browser.protocol.ws import WebSocket

# The file holding the URL of testbed_reset.gs's web app: the test account's own, so it lives in the data folder.
GOOGLE_RESET = paths.DATA / "testbed-google-reset.txt"
OUTLOOK_RESET = pathlib.Path(__file__).with_name("testbed_outlook.js")
OUTLOOK = {"mail": "https://outlook.live.com/mail/0/", "calendar": "https://outlook.live.com/calendar/0/view/month"}


def port(profile):
    """The DevTools port of the running Chrome holding profile's folder; RuntimeError when none is."""
    pid = cdp.owner(os.path.join(profiles.GOOGLE, profiles.PREFIX + profile))
    if pid is None:
        raise RuntimeError("the %s Chrome is not running" % profile)
    found = cdp.port_of(pid)
    if found is None:
        raise RuntimeError("the %s Chrome has no DevTools port" % profile)
    return found


@contextlib.contextmanager
def devtools(mcp_url, session, profile):
    """call(method, target_session=None, **params) on the Chrome holding profile's folder, started first by a tab in
    session when it is not running."""
    folder = os.path.join(profiles.GOOGLE, profiles.PREFIX + profile)
    if cdp.owner(folder) is None:
        text, failed = browserd_call.evaluate_once(mcp_url, session, "about:blank", "() => true")
        if failed:
            raise RuntimeError("could not start the %s Chrome: %s" % (profile, text[:300]))
    version = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/json/version" % port(profile), timeout=10).read())
    # A reset is one evaluate, answered only when it ends: the Outlook reset takes up to a few minutes.
    with WebSocket(version["webSocketDebuggerUrl"], timeout=300) as ws:
        sent = 0

        def call(method, target_session=None, **params):
            nonlocal sent
            sent += 1
            ws.send(json.dumps(dict({"id": sent, "method": method, "params": params},
                                    **({"sessionId": target_session} if target_session else {}))))
            while (answer := json.loads(ws.recv())).get("id") != sent:
                pass
            if "error" in answer:
                raise RuntimeError("%s: %s" % (method, answer["error"]))
            return answer["result"]

        yield call


def clear(call, origins):
    """Delete the cookies and storage of origins (like https://www.walmart.com)."""
    hosts = [origin.split("://", 1)[1] for origin in origins]
    # clearDataForOrigin deletes no cookie set for a parent domain (.walmart.com), so each cookie a host is sent is set
    # again, expired.
    for cookie in call("Storage.getCookies")["cookies"]:
        domain = cookie["domain"].lstrip(".")
        if any(host == domain or host.endswith("." + domain) for host in hosts):
            call("Storage.setCookies", cookies=[dict({key: cookie[key] for key in (
                "name", "value", "domain", "path", "secure", "httpOnly", "sameSite", "partitionKey")
                if key in cookie}, expires=1)])
    # Storage.clearDataForOrigin fails on the browser target ("Internal error"), so it goes through a tab's.
    tab = next((info["targetId"] for info in call("Target.getTargets")["targetInfos"] if info["type"] == "page"),
               None)  # with none, attachToTarget fails as a RuntimeError
    attached = call("Target.attachToTarget", targetId=tab, flatten=True)["sessionId"]
    try:
        for origin in origins:
            call("Storage.clearDataForOrigin", attached, origin=origin, storageTypes="all")
    finally:
        call("Target.detachFromTarget", sessionId=attached)


@contextlib.contextmanager
def page(call, url):
    """evaluate(expression): its value, awaited, in a new background tab opened at url and closed after."""
    target = call("Target.createTarget", url=url, background=True)["targetId"]
    try:
        attached = call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        # A background tab is hidden and runs no animation frames, which Outlook waits on to draw its views; emulating
        # focus makes it visible.
        call("Emulation.setFocusEmulationEnabled", attached, enabled=True)

        def evaluate(expression):
            return call("Runtime.evaluate", attached, expression=expression, returnByValue=True,
                        awaitPromise=True)["result"].get("value")

        yield evaluate
    finally:
        call("Target.closeTarget", targetId=target)


def until(evaluate, expression, seconds):
    """expression's first truthy value, tried every half second for up to seconds."""
    end = time.time() + seconds
    while time.time() < end:
        with contextlib.suppress(RuntimeError):  # the tab between two documents
            value = evaluate(expression)
            if value:
                return value
        time.sleep(0.5)
    raise RuntimeError("waited %ds for %s" % (seconds, expression[:100]))


def reset_google(call, task_id):
    """Run testbed_reset.gs for task_id: Gmail, Calendar and Drive cleared of what the tasks leave, and the task's own
    start set up."""
    with page(call, GOOGLE_RESET.read_text(encoding="utf-8").strip() + "?task=" + task_id) as evaluate:
        # The web app's reply is the page's whole text.
        text = until(evaluate, "/^(ok|error) /.test(document.body?.innerText) && document.body.innerText", 120)
    if not text.startswith("ok "):
        raise RuntimeError("the Google reset failed: %s" % text[:300])


def reset_outlook(call):
    """Run testbed_outlook.js's mail() and calendar(), each on its own Outlook page: the test Microsoft account cleared
    of what the tasks leave."""
    for run, url in OUTLOOK.items():
        with page(call, url) as evaluate:
            until(evaluate, "document.readyState === 'complete' && location.host === 'outlook.live.com'", 60)
            text = evaluate(OUTLOOK_RESET.read_text(encoding="utf-8") + "\ntestbedOutlook(%s)" % json.dumps(run))
        if not text.startswith("ok "):
            raise RuntimeError("the Outlook reset's %s failed: %s" % (run, text[:300]))
