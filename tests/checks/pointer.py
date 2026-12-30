"""Checks the pointer's steps: the mouse events they send, what a press lands on, and when one is not sent."""

import json
import os
from unittest import mock

from browser.chrome import cdp
from browser.protocol import mcp
from browser.steps import hit, plan, pointer, screenshot, steps
from checks.steps import folder, recorded, run_queue
from harness import FakeDevtools, check, refusal, text_of


def ax(role, name="", node=1, parent=None, backend=None, **more):
    return dict({"nodeId": str(node), "role": {"value": role}, "name": {"value": name}}, **(
        {"parentId": str(parent)} if parent else {}), **({"backendDOMNodeId": backend} if backend else {}), **more)


GO = [ax("button", "Go", 2, 1, backend=7), ax("RootWebArea", "page", 1), ax("StaticText", "Go", 3, 2)]


class Hand:
    def __init__(self, dialog=None, late=False, held=False, nodes=GO, hit=7, scroll=(0, 0), frame=None, unread=False,
                 dom=()):
        self.events, self.dialog, self.late, self.held = [], dialog, late or dialog is not None, held
        self.nodes, self.hit, self.scroll, self.frame, self.asked = nodes, hit, scroll, frame, []
        self.unread, self.dom, self.resolved = unread, list(dom), []

    def call(self, method, session=None, wait=None, **params):
        if method == "Target.attachToTarget":
            return {"sessionId": "S1"}
        if method == "Page.enable" and self.held:
            raise cdp.Late("Page.enable did not answer in time")
        if method == "Page.getLayoutMetrics":
            return {"cssVisualViewport": {"pageX": self.scroll[0], "pageY": self.scroll[1]}}
        if method == "DOM.getNodeForLocation":
            self.asked.append((params["x"], params["y"]))
            if self.hit is None:
                raise cdp.CdpError("DOM.getNodeForLocation: No node found at given location")
            return {"backendNodeId": self.hit, "frameId": "F1"}
        if method == "Accessibility.getPartialAXTree":
            if self.unread:
                raise cdp.CdpError("Accessibility.getPartialAXTree: the page went away")
            return {"nodes": self.nodes}
        if method == "DOM.describeNode":
            return {"node": {"nodeName": "IFRAME", "attributes": ["src", self.frame] if self.frame else []}}
        if method == "DOM.resolveNode":
            self.resolved.append(params["backendNodeId"])
            return {"object": {"objectId": "O%d" % params["backendNodeId"]}}
        if method == "Runtime.callFunctionOn":
            return {"result": {"type": "object", "value": self.dom}}
        if method == "Input.dispatchMouseEvent":
            self.events.append(params)
            if self.late in (True, params["type"]):
                raise cdp.Late("Input.dispatchMouseEvent did not answer in time")
        return {}

    def wait_for(self, event, session=None, timeout=20.0):
        if self.dialog is None:
            raise cdp.CdpError("%s never arrived" % event)
        return self.dialog

    def close(self):
        pass


def at(**more):
    return dict({"tool": "click_at", "x": 10, "y": 20, "on": "Go"}, **more)


def landed(nodes, hit_=7, **more):
    return hit.described(hit.read(Hand(nodes=nodes, hit=hit_, **more), "S1", 10.4, 20.6))


def press(on, hand, **more):
    try:
        return pointer.run(dict({"tool": "click_at", "x": 5, "y": 6, "on": on}, **more), "P5", lambda: hand)
    except mcp.ToolError as exc:  # which a queue makes a failed step
        return mcp.said(str(exc)), True


def problem(step):
    return refusal(lambda: plan.check([step], {}), mcp.ToolError).removeprefix("step 1: ") or None


def pressed(hand):
    return [event["type"] for event in hand.events].count("mousePressed")


def pointer_refuses():
    for step, wrong in (({"tool": "move_at", "x": 10}, "move_at needs x and y"),
                        ({"tool": "move_at", "x": -1, "y": 5}, "move_at needs x and y"),
                        ({"tool": "move_at", "x": True, "y": 5}, "move_at needs x and y"),
                        ({"tool": "move_at", "x": 1, "y": 5, "uid": "1_1"}, "move_at does not take uid"),
                        ({"tool": "click_at", "on": "Go"}, "click_at needs x and y"),
                        ({"tool": "click_at", "x": 1, "y": 5}, "click_at needs on"),
                        (at(on=3), "click_at needs on"),
                        (at(button="side"), "click_at's button must be left, right or middle"),
                        (at(count=4), "click_at's count must be 1, 2 or 3"),
                        (at(count=True), "click_at's count must be 1, 2 or 3"),
                        (at(hold=11), "click_at's hold must be a number of seconds from 0 to 10"),
                        (at(hold="1"), "click_at's hold must be a number of seconds from 0 to 10"),
                        (at(to_x=5), "click_at's to_x and to_y go together"),
                        (at(to_x=5, to_y=-1), "click_at's to_x and to_y go together")):
        check("pointer refuses %s" % json.dumps(step), (problem(step) or "").startswith(wrong), problem(step))
    check("and passes a move_at of fractional pixels, a right double click, a drag held half a second, and a press "
          "naming nothing", [problem(step) for step in (
              {"tool": "move_at", "x": 10.5, "y": 0}, at(button="right", count=2), at(to_x=0, to_y=5, hold=0.5),
              at(on=""))] == [None] * 4)
    try:
        plan.check([{"tool": "move_at", "x": 1, "y": 2}, at(count=2)], {})
        passed_check = True
    except mcp.ToolError:
        passed_check = False
    check("a queue of pointer steps passes the queue's check", passed_check)
    check("and one with a bad pointer step is refused before any step runs",
          "step 1: move_at needs x and y" in refusal(lambda: plan.check([{"tool": "move_at"}], {}), mcp.ToolError))
    check("the steps argument's description lists them", all("  %s(" % name in plan.describe({}) for name in pointer.STEPS))


def pointer_events():
    moved = {"type": "mouseMoved", "x": 10, "y": 20, "buttons": 0, "button": "none"}
    down = lambda **more: dict({"type": "mousePressed", "x": 10, "y": 20, "buttons": 1, "button": "left", "clickCount": 1}, **more)
    up = lambda **more: dict({"type": "mouseReleased", "x": 10, "y": 20, "buttons": 0, "button": "left", "clickCount": 1}, **more)
    hand = Hand()
    content, failed = pointer.run(at(), "P1", lambda: hand)
    check("a click_at moves the pointer there, presses and lets go, with a line for each",
          not failed and hand.events == [moved, down(), up()] and content[0]["text"].split("\n") == [
              "the pointer is at 10,20", 'pressed the left button at 10,20 on button "Go"',
              "let go of the left button at 10,20"], repr((content, hand.events)))
    hand = Hand()
    content, failed = pointer.run(at(to_x=50.5, to_y=60), "P1", lambda: hand)
    check("one with to_x and to_y is a drag: the move to there carries the button held, and it lets go there",
          not failed and hand.events == [moved, down(), {"type": "mouseMoved", "x": 50.5, "y": 60, "buttons": 1, "button": "left"},
                                         up(x=50.5, y=60)]
          and content[0]["text"].split("\n")[2:] == ["the pointer is at 50.5,60, the left button down",
                                                     "let go of the left button at 50.5,60"], repr((content, hand.events)))
    hand = Hand()
    content, failed = pointer.run(at(button="right", count=2), "P1", lambda: hand)
    right = {"button": "right", "buttons": 2}
    check("a right double click is two presses and let-gos, counted 1 and 2",
          not failed and hand.events == [moved, down(**right), up(button="right"), down(**right, clickCount=2),
                                         up(button="right", clickCount=2)]
          and "as click 2 of a double click" in content[0]["text"], repr((content, hand.events)))
    hand, slept = Hand(), []
    with mock.patch.object(pointer.time, "sleep", lambda seconds: slept.append((seconds, hand.events[-1]["type"]))):
        pointer.run(at(hold=1.5), "P1", lambda: hand)
    check("hold keeps the button down that long before it lets go", slept == [(1.5, "mousePressed")], repr(slept))
    hand, there = Hand(), {"x": 30, "y": 40}
    pointer.run(at(to_x=30, to_y=40, count=2), "P1", lambda: hand)
    check("a drag with count 2 clicks once, then drags from the second press",
          hand.events == [moved, down(), up(), down(clickCount=2),
                          {"type": "mouseMoved", **there, "buttons": 1, "button": "left"}, up(**there, clickCount=2)],
          repr(hand.events))
    opened = []
    pointer.run(at(count=3), "P1", lambda: opened.append(1) or Hand())
    check("a triple click takes one connection", len(opened) == 1, repr(opened))


def pointer_unanswered():
    moved = {"type": "mouseMoved", "x": 10, "y": 20, "buttons": 0, "button": "none"}
    down = lambda **more: dict({"type": "mousePressed", "x": 10, "y": 20, "buttons": 1, "button": "left", "clickCount": 1}, **more)
    hand = Hand({"type": "alert", "message": "hi"}, late="mousePressed")
    content, failed = pointer.run(at(count=2), "P1", lambda: hand)
    check("a dialog that opens before the last mouse event ends the step, which counts as done",
          not failed and hand.events == [moved, down()] and content[0]["text"].startswith("the pointer is at 10,20\npressed")
          and 'the alert "hi" it opened blocks the page' in content[0]["text"], repr((content, hand.events)))
    hand = Hand()
    with mock.patch.object(pointer.time, "sleep", lambda _: vars(hand).update(held=True, dialog={"type": "confirm", "message": "Sure?"})):
        content, failed = pointer.run(at(hold=1), "P1", lambda: hand)
    check("and so does one that opens during a hold, with no line for a let-go that was not sent",
          not failed and hand.events == [moved, down()] and 'the confirm "Sure?" it opened blocks' in content[0]["text"]
          and "let go" not in content[0]["text"], repr((content, hand.events)))
    hand = Hand(late="mousePressed")
    content, failed = pointer.run(at(), "P1", lambda: hand)
    check("a page too busy to take the press fails the step, saying the rest of the click was not sent",
          failed and hand.events == [moved, down()] and content[0]["text"] == "the pointer is at 10,20\nsent the input, but "
          "the page had not taken it after 5s, and takes it once free; the rest of the click was not sent", repr(content))
    content, failed = pointer.run({"tool": "move_at", "x": 1, "y": 2}, "P2", lambda: Hand({"type": "alert", "message": "hi"}))
    check("input the page could not take for a dialog it opened counts as done, and says so",
          not failed and 'the alert "hi" it opened blocks the page, so the step counts as done' in content[0]["text"],
          repr(content))
    content, failed = pointer.run({"tool": "move_at", "x": 1, "y": 2}, "P3", lambda: Hand(late=True))
    check("input a busy page has not taken in time, with no dialog open, fails, saying it lands once the page is free",
          failed and content[0]["text"] == "sent the input, but the page had not taken it after 5s, and takes it once "
                                           "free", repr(content))
    hand = Hand(held=True)
    content, failed = pointer.run({"tool": "move_at", "x": 3, "y": 4}, "P3", lambda: hand)
    check("a page that does not answer before any input is sent, as with a dialog open, fails the step and sends nothing",
          failed and "as when a dialog is open on it: answer it with a handle_dialog step first" in content[0]["text"]
          and hand.events == [], repr(content))


def pointer_in_a_queue():
    with folder() as workdir:
        fake = FakeDevtools([])
        result = run_queue(fake, 7, [{"tool": "move_at", "x": 5, "y": 6}], recorded(workdir), target="P4",
                           connect=lambda: Hand())
        check("a queue's pointer step never reaches chrome-devtools-mcp", fake.calls == [] and not text_of(result["content"]).startswith(steps.STOPPED),
              repr(result))
        shots = []
        image = {"type": "image", "data": "AAAA", "mimeType": "image/jpeg"}

        def viewport(step, target, connect):
            shots.append(step)
            return [{"type": "text", "text": "Took a screenshot"}, image], False

        called = recorded(workdir)
        with mock.patch.object(screenshot, "viewport", viewport):
            result = run_queue(FakeDevtools([]), 7, [{"tool": "click_at", "x": 5, "y": 6, "on": "Buy"}],
                               called, target="P6", connect=lambda: Hand())
        report = text_of(result["content"])
        check("a queue stopped by a refused press ends with a screenshot of the page now at SHOT_SCALE, after the line "
              "naming where it is saved",
              len(shots) == 1 and os.path.dirname(shots[0].get("filePath", "")) == workdir
              and shots[0] == {"tool": "take_screenshot", "filePath": shots[0]["filePath"], "scale": steps.SHOT_SCALE}
              and shots[0]["filePath"].endswith(".jpeg")
              and report.endswith("take_snapshot or take_screenshot step shows it\nTook a screenshot")
              and result["content"][1:] == [image], report)


def hit_named():
    check("a press on an icon in a button lands on the button, by its name",
          landed([ax("RootWebArea", "page", 1), ax("button", "Bold (Ctrl+B)", 2, 1), ax("image", "", 3, 2),
                  ax("none", "", 4, 3, backend=7, ignored=True)]) == 'button "Bold (Ctrl+B)"')
    menu = [ax("RootWebArea", "page", 1), ax("menu", "", 2, 1, backend=5), ax("menuitem", "Table", 3, 2, backend=7),
            ax("StaticText", "Table", 4, 3), ax("menuitem", "Image", 5, 2), ax("StaticText", "Image", 6, 5)]
    check("a press on a menu item lands on it", landed(menu) == 'menuitem "Table"')
    gap = hit.read(Hand(nodes=menu, hit=5), "S1", 1, 2)
    check("and one in the menu between its items lands on none of them, and carries none of their words",
          hit.described(gap) == "menu, which has no words" and gap.words == [], repr(gap))
    check("a press on plain text lands on that text, by its words",
          landed([ax("RootWebArea", "page", 1), ax("paragraph", "", 2, 1, backend=7),
                  ax("StaticText", "About Seattle weather.", 3, 2)]) == 'text "About Seattle weather."')
    check("a press on a canvas names it, which has no words",
          landed([ax("RootWebArea", "page", 1), ax("Canvas", "", 2, 1, backend=7)]) == "canvas, which has no words")
    check("a press on the page itself names no control or words of the page's",
          landed([ax("RootWebArea", "page", 1), ax("generic", "", 2, 1, backend=7), ax("button", "Go", 3, 2)])
          == "a part of the page, which has no words")
    long = "word " * 30
    check("a long name is cut", landed([ax("RootWebArea", "page", 1), ax("link", long, 2, 1, backend=7)])
          == 'link "%s…"' % long[:hit.SHOWN - 1].rstrip())
    check("a frame from another site, which Chrome keeps in another process, is named by where it is from",
          landed([ax("RootWebArea", "page", 1), ax("Iframe", "", 2, 1, backend=7)], frame="https://consent.example/x")
          == "a frame from consent.example, which browserd cannot read into")
    check("a point off the page lands on nothing", landed(GO, None) == "nothing browserd could name")
    hand = Hand(scroll=(0, 500))
    hit.read(hand, "S1", 10.4, 20.6)
    check("a scrolled page's point is read at its place in the document, in whole pixels", hand.asked == [(10, 521)],
          repr(hand.asked))


def hit_by_the_pages_words():
    tile = [ax("RootWebArea", "page", 1), ax("generic", "", 2, 1), ax("none", "", 3, 2, backend=7, ignored=True)]
    hand = Hand(nodes=tile, dom=["Segment"])
    read = hit.read(hand, "S1", 1, 2)
    check("an element the tree names nothing, like a tool tile drawn as plain divs or a dialog under aria-hidden, is "
          "named by the page's own words for it", hit.described(read) == 'text "Segment"' and hit.carries(read, "Segment")
          and hand.resolved == [7], "%r %r" % (read, hand.resolved))
    thumb = [ax("RootWebArea", "page", 1), ax("link", "", 2, 1, backend=9), ax("none", "", 3, 2, backend=7, ignored=True)]
    hand = Hand(nodes=thumb, dom=["Rectangle"])
    read = hit.read(hand, "S1", 1, 2)
    check("and so is a control the tree names nothing, by its own element's words",
          hit.described(read) == 'link "Rectangle"' and hand.resolved == [9], "%r %r" % (read, hand.resolved))
    hand = Hand(dom=["Never asked"])
    hit.read(hand, "S1", 1, 2)
    check("a control the tree names is never asked of the DOM", hand.resolved == [], repr(hand.resolved))
    check("and a canvas, with no words in the DOM either, still has none",
          landed([ax("RootWebArea", "page", 1), ax("Canvas", "", 2, 1, backend=7)]) == "canvas, which has no words")


def hit_carries():
    def carries(said, on):
        return hit.carries(hit.What("text", said, [said]), on)

    check("on is carried by a name holding its words, whole, in order, case aside",
          carries("Bold (Ctrl+B)", "bold") and carries("Clicks so far: 12", "so far") and carries("CAFÉ", "café"))
    check("but not by one holding them only inside other words, or out of order",
          not carries("Clicks so far: 12", "1") and not carries("Clicks so far: 12", "far so")
          and not carries("Insert link", "Ins"))
    check("an on of no words, a symbol, is carried by a name holding it", carries("+ New", "+") and not carries("Close", "x"))
    check("an on's word of 4 letters or more may begin a longer word of the name, a shorter one may not",
          carries("Closer", "Close") and carries("Accept all cookies", "Accept all") and not carries("Insert", "Ins")
          and not carries("12 items", "1") and not carries("Room 10245", "1024"))


def on_checked():
    hand = Hand()
    content, failed = press("go", hand)
    check("a press whose on names what is there goes out",
          not failed and pressed(hand) == 1 and 'on button "Go"' in content[0]["text"], repr(content))
    hand = Hand()
    content, failed = press("Buy", hand)
    check("one whose on names something else is not sent, and says what is there",
          failed and not pressed(hand) and content[0]["text"].startswith(
              'Not pressed: at 5,6 is button "Go", not "Buy". The page may have changed since your screenshot'),
          repr(content))
    content, failed = press("", hand)
    check("and a press with on \"\" goes out there", not failed and pressed(hand) == 1, repr(content))

    class Answered(Hand):
        def call(self, method, session=None, wait=None, **params):
            if params.get("type") == "mouseReleased":
                self.nodes = [ax("RootWebArea", "page", 1), ax("textbox", "Rename", 2, 1, backend=7)]
            return super().call(method, session, wait, **params)

    hand = Answered()
    content, failed = press("Go", hand, count=2)
    check("the second press of a double click goes out unchecked, since the first may have changed what is there",
          not failed and pressed(hand) == 2 and 'on textbox "Rename", as click 2' in content[0]["text"], repr(content))


def on_text_box():
    title = [ax("RootWebArea", "page", 1), ax("textbox", "Rename", 2, 1, backend=7,
                                              value={"type": "string", "value": "Untitled spreadsheet"}), ax("generic", "", 3, 2)]
    hand = Hand(nodes=title)
    content, failed = press("Untitled spreadsheet", hand)
    check("a press whose on names what a text box shows, its value, goes out, naming the box by its name",
          not failed and pressed(hand) and 'on textbox "Rename"' in content[0]["text"], repr(content))
    content, failed = press("Untitled spreadsheet", Hand(nodes=[
        ax("RootWebArea", "page", 1),
        ax("textbox", "", 2, 1, backend=7, value={"type": "string", "value": "Untitled spreadsheet"})]))
    check("and a text box nothing else names is named by its value",
          not failed and 'on textbox "Untitled spreadsheet"' in content[0]["text"], repr(content))
    editor = [ax("RootWebArea", "page", 1),
              ax("textbox", "Body", 2, 1, value={"type": "string", "value": "Dear team, please press Bold to save"}),
              ax("paragraph", "", 3, 2, backend=7), ax("StaticText", "Thanks", 4, 3)]
    hand = Hand(nodes=editor)
    content, failed = press("Bold", hand)
    check("but one whose on is only further in a text box's value, as in an editor's text, is not sent",
          failed and not pressed(hand) and content[0]["text"].startswith('Not pressed: at 5,6 is textbox "Body", not "Bold"'),
          repr(content))


def on_unreadable():
    frame = [ax("RootWebArea", "page", 1), ax("Iframe", "", 2, 1, backend=7)]
    content, failed = press("Accept all", Hand(nodes=frame, frame="https://consent.example/"))
    check("one at a frame from another site is not sent for any on but \"\", naming where the frame is from",
          failed and "is a frame from consent.example, which browserd cannot read into" in content[0]["text"],
          repr(content))
    for where, hand in (("at a frame from another site", Hand(nodes=frame, frame="https://consent.example/")),
                        ("on a canvas", Hand(nodes=[ax("RootWebArea", "page", 1), ax("Canvas", "", 2, 1, backend=7)]))):
        content, failed = press(" ", hand)
        check("nor one whose on is only a space %s" % where, failed and not pressed(hand), repr(content))
    content, failed = press("Go", Hand(unread=True))
    check("nor at a point browserd could not read",
          failed and content[0]["text"].startswith('Not pressed: browserd could not read what is at 5,6'), repr(content))
    hand = Hand(unread=True)
    content, failed = press("", hand)
    check("but with on \"\" it goes out there, saying it could not read what is there",
          not failed and pressed(hand) and "(browserd could not read what is there:" in content[0]["text"], repr(content))


GROUPS = (pointer_refuses, pointer_events, pointer_unanswered, pointer_in_a_queue, hit_named, hit_by_the_pages_words,
          hit_carries, on_checked, on_text_box, on_unreadable)
