"""A take_screenshot of the viewport, which browserd takes itself; and what keeps a tab drawn, for a capture or a queue.
README.md, "Agent Gotchas & Invariants", says why chrome-devtools-mcp's own take_screenshot does not do."""

import base64
import contextlib

from ..chrome import cdp
from ..protocol import mcp
from . import dialogs

FORMAT, QUALITY = "jpeg", 80  # a quarter of a PNG's bytes, which every later request of a conversation carries again
ANSWER_WAIT = 5.0  # seconds; a page never answers while a dialog is open
# Seconds a capture waits before asking again: Chrome on Windows can hold a background tab's capture for a frame that
# only another capture brings (measured: every capture answered within 3s nudged, where one in two hung for 60s).
NUDGE = 0.5
# A screencast, so Chrome draws a tab it is not drawing (a tab in a minimized window, or a background tab): smallest
# frames, and few of them, which nothing reads.
DRAWN = {"format": "jpeg", "quality": 1, "maxWidth": 16, "maxHeight": 16, "everyNthFrame": 1000}
LONGEST = 2000  # pixels on the image's longer side; Claude Code shrinks a larger image, moving every point read off it


def drawn(browser, session):
    with contextlib.suppress(cdp.CdpError):
        browser.call("Page.startScreencast", session, **DRAWN)
        return True
    return False


@contextlib.contextmanager
def drawing(target, connect):
    with contextlib.ExitStack() as opened:
        if target and connect is not None:
            with contextlib.suppress(*cdp.GONE):  # the queue runs on a tab Chrome may not draw
                browser = connect()
                opened.callback(browser.close)
                drawn(browser, cdp.attach(browser, target))
        yield


def taken(step):
    return step["tool"] == "take_screenshot" and "uid" not in step and not step.get("fullPage")


def viewport(step, target, connect):
    if target is None or connect is None:
        return mcp.said("this queue was not given the tab's target id, so no screenshot was taken"), True
    kind = step.get("format", FORMAT)
    try:
        with contextlib.closing(connect()) as browser:
            data, width, height, fit = capture(browser, cdp.attach(browser, target), step, kind)
        with open(step["filePath"], "wb") as handle:
            handle.write(base64.b64decode(data))
    except cdp.GONE as exc:
        return mcp.said("could not take the screenshot: %s" % exc), True
    if fit == 1:
        scale = "one pixel per CSS pixel, so a point's pixel coordinates are its CSS coordinates as they are"
    else:
        scale = ("each pixel %.4g CSS pixels (the viewport is %dx%d), so multiply a point's pixel coordinates by %.4g "
                 "for its CSS coordinates" % (1 / fit, width, height, 1 / fit))
    text = "Took a screenshot of the viewport, %dx%d px, %s.\nSaved screenshot to %s." % (
        round(width * fit), round(height * fit), scale, step["filePath"])
    return mcp.said(text) + [{"type": "image", "data": data, "mimeType": "image/" + kind}], False


def capture(browser, session, step, kind):
    metrics = dialogs.ask(browser, "Page.getLayoutMetrics", session, ANSWER_WAIT)
    css, device_width = metrics["cssVisualViewport"], metrics["visualViewport"]["clientWidth"]
    width, height = css["clientWidth"], css["clientHeight"]
    if width <= 0 or height <= 0:
        raise cdp.CdpError("the tab has no viewport to take a screenshot of")
    fit = min(1.0, LONGEST / max(width, height)) * step.get("scale", 1)
    # A clip sits in the document, so a scrolled page's starts at its scroll offset. Its scale counts device pixels,
    # so dividing by the device pixel ratio (2 on a Retina Mac) makes one image pixel a CSS pixel.
    clip = {"x": css["pageX"], "y": css["pageY"], "width": width, "height": height, "scale": fit * width / device_width}
    quality = {} if kind == "png" else {"quality": step.get("quality", QUALITY)}
    # Asked again, a scaled capture could leave the tab laid out at its scale, moving every point read off a later
    # screenshot (4 of 15 asked again every 1ms). A drawn tab's capture answers, so it is asked once too.
    again = None if drawn(browser, session) or clip["scale"] != 1 else NUDGE
    shot = browser.call("Page.captureScreenshot", session, nudge=again, format=kind, clip=clip, **quality)
    return shot["data"], width, height, fit
