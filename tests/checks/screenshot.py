"""Checks the viewport screenshots browserd takes itself, over a stand-in connection to the tab."""

import base64
import json
import os

from browser.chrome import cdp
from browser.protocol import mcp
from browser.steps import plan, screenshot, steps
from checks.steps import folder, recorded, run_queue
from harness import FakeDevtools, check, refusal, text_of


class Shots:
    def __init__(self, css=(1200, 792), ratio=2, fails=False, undrawn=False):
        self.calls, self.css, self.ratio, self.fails, self.undrawn = [], css, ratio, fails, undrawn
        self.closed = False

    def call(self, method, session=None, wait=None, **params):
        self.calls.append((method, params))
        if self.fails:
            raise cdp.CdpError("Page.captureScreenshot did not answer in time")
        if self.undrawn and method == "Page.startScreencast":
            raise cdp.CdpError("Page.startScreencast: not supported")
        if method == "Target.attachToTarget":
            return {"sessionId": "S1"}
        if method == "Page.getLayoutMetrics":
            width, height = self.css
            return {"cssVisualViewport": {"pageX": 0, "pageY": 300, "clientWidth": width, "clientHeight": height},
                    "visualViewport": {"clientWidth": width * self.ratio, "clientHeight": height * self.ratio}}
        return {"data": base64.b64encode(b"img").decode()}

    def close(self):
        self.closed = True


def screenshot_captured():
    with folder() as workdir:
        path = os.path.join(workdir, "001-step1-screenshot.jpeg")
        shots = Shots()
        content, failed_ = screenshot.viewport({"tool": "take_screenshot", "filePath": path}, "T1", lambda: shots)
        captured = [params for method, params in shots.calls if method == "Page.captureScreenshot"]
        check("a viewport screenshot is clipped to the scrolled viewport at one pixel per CSS pixel, as a JPEG, asked "
              "once, of a tab Chrome draws", not failed_ and captured == [{
                  "nudge": None, "format": "jpeg", "quality": screenshot.QUALITY, "clip": {
                      "x": 0, "y": 300, "width": 1200, "height": 792, "scale": 0.5}}], repr(shots.calls))
        methods = [method for method, _ in shots.calls]
        check("Chrome draws the tab for the capture, a screencast begun before it that ends as its connection closes, "
              "so a tab in a minimized window keeps its size",
              methods[-2:] == ["Page.startScreencast", "Page.captureScreenshot"]
              and shots.calls[-2][1] == screenshot.DRAWN and shots.closed, repr(shots.calls))
        check("it is saved to the step's filePath", open(path, "rb").read() == b"img")
        nudged = []
        for ratio in (1, 2):
            shots = Shots(ratio=ratio, undrawn=True)
            screenshot.viewport({"tool": "take_screenshot", "filePath": path}, "T1", lambda: shots)
            nudged += [params["nudge"] for method, params in shots.calls if method == "Page.captureScreenshot"]
        check("where Chrome will not draw the tab, a capture at one image pixel per device pixel is asked again while "
              "Chrome holds it, but a scaled one only once, since one asked again can leave the tab laid out at its scale",
              nudged == [screenshot.NUDGE, None], repr(nudged))
        check("and sent back as an image after a line giving its size in CSS pixels and where it is saved",
              content[1:] == [{"type": "image", "data": base64.b64encode(b"img").decode(), "mimeType": "image/jpeg"}]
              and "1200x792 px, one pixel per CSS pixel" in content[0]["text"]
              and content[0]["text"].endswith("Saved screenshot to %s." % path), repr(content))
        content, failed_ = screenshot.viewport({"tool": "take_screenshot", "filePath": path}, "T1", lambda: Shots(fails=True))
        check("a screenshot Chrome does not answer fails its step, saying why",
              failed_ and content == [{"type": "text", "text": "could not take the screenshot: Page.captureScreenshot did "
                                                               "not answer in time"}], repr(content))
        check("browserd takes only the viewport's screenshot, leaving an element's and the whole page's to "
              "chrome-devtools-mcp", screenshot.taken({"tool": "take_screenshot"})
              and not screenshot.taken({"tool": "take_screenshot", "uid": "1_1"})
              and not screenshot.taken({"tool": "take_screenshot", "fullPage": True}))


def screenshot_scaled():
    with folder() as workdir:
        path = os.path.join(workdir, "001-step1-screenshot.jpeg")
        shots = Shots(css=(2560, 1440), ratio=1)
        content, failed_ = screenshot.viewport({"tool": "take_screenshot", "format": "png", "filePath": path}, "T1",
                                               lambda: shots)
        captured = [params for method, params in shots.calls if method == "Page.captureScreenshot"]
        check("a viewport wider than LONGEST is shrunk to it, and the line gives the factor to multiply a point by",
              not failed_ and captured[0]["clip"]["scale"] == screenshot.LONGEST / 2560
              and "2000x1125 px, each pixel 1.28 CSS pixels" in content[0]["text"]
              and "multiply a point's pixel coordinates by 1.28" in content[0]["text"], content[0]["text"])
        check("a PNG is asked for with no quality", "quality" not in captured[0] and content[1]["mimeType"] == "image/png")
        shots = Shots()
        content, failed_ = screenshot.viewport({"tool": "take_screenshot", "scale": 0.5, "filePath": path}, "T1",
                                               lambda: shots)
        captured = [params for method, params in shots.calls if method == "Page.captureScreenshot"]
        check("a scale of 0.5 takes the viewport at half an image pixel per CSS pixel, and the line gives the factor of 2",
              not failed_ and captured[0]["clip"]["scale"] == 0.25 and "600x396 px, each pixel 2 CSS pixels" in content[0]["text"]
              and "multiply a point's pixel coordinates by 2 " in content[0]["text"], content[0]["text"])
        screenshot_tool = {"take_screenshot": {"inputSchema": {"properties": {
            "pageId": {"type": "number"}, "uid": {"type": "string"}, "fullPage": {"type": "boolean"},
            "format": {"type": "string"}, "filePath": {"type": "string"}}}}}
        for step, wrong in (({"tool": "take_screenshot", "scale": 0}, "take_screenshot's scale must be a number above 0"),
                            ({"tool": "take_screenshot", "scale": 2}, "take_screenshot's scale must be a number above 0"),
                            ({"tool": "take_screenshot", "scale": 0.5, "fullPage": True}, "take_screenshot's scale is for a screenshot of the viewport"),
                            ({"tool": "take_screenshot", "scale": 0.5, "uid": "1_1"}, "take_screenshot's scale is for a screenshot of the viewport")):
            check("a queue refuses %s" % json.dumps(step),
                  wrong in refusal(lambda: plan.check([dict(step)], screenshot_tool), mcp.ToolError))
        check("and passes a viewport screenshot's scale of 0.5, listed in the steps argument's description",
              refusal(lambda: plan.check([{"tool": "take_screenshot", "scale": 0.5}], screenshot_tool), mcp.ToolError) == ""
              and "take_screenshot(uid?: string, fullPage?: boolean, format?: string, filePath?: string, scale?: number)"
              in plan.describe(screenshot_tool), plan.describe(screenshot_tool))


def screenshot_in_a_queue():
    with folder() as workdir:
        path = os.path.join(workdir, "001-step1-screenshot.jpeg")
        fake, shots = FakeDevtools([]), Shots()
        result = run_queue(fake, 7, [{"tool": "take_screenshot", "filePath": path}], recorded(workdir),
                           target="T1", connect=lambda: shots)
        check("a queue's viewport screenshot never reaches chrome-devtools-mcp, and its image comes back",
              fake.calls == [] and not text_of(result["content"]).startswith(steps.STOPPED) and result["content"][1]["type"] == "image", repr(result))
        check("a queue has Chrome draw its tab while it runs, on a connection of its own, so a click waits out no 3s",
              shots.calls[:2] == [("Target.attachToTarget", {"targetId": "T1", "flatten": True}),
                                  ("Page.startScreencast", screenshot.DRAWN)], repr(shots.calls[:2]))


GROUPS = (screenshot_captured, screenshot_scaled, screenshot_in_a_queue)
