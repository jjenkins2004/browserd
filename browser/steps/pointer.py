"""The pointer steps, click_at and move_at: real mouse input browserd sends the tab over its own connection, at the CSS
pixels of a viewport screenshot."""

import contextlib
import time

from ..chrome import cdp
from ..protocol import mcp
from . import dialogs, hit

BUTTONS = {"left": 1, "right": 2, "middle": 4}  # CDP's bit for each
NTH = {1: "", 2: ", as click 2 of a double click", 3: ", as click 3 of a triple click"}  # no page counts further
MOST_HOLD = 10
# Seconds: a dialog the input opens holds it until answered (measured: it waited out the whole 20s cdp.CALL_WAIT).
DIALOG_WAIT = 5.0
STEPS = {"click_at": {"tool", "x", "y", "on", "to_x", "to_y", "count", "button", "hold"}, "move_at": {"tool", "x", "y"}}
REFUSED = "Not pressed: "  # steps.run knows a refused press by it


class Missed(cdp.CdpError):
    pass


def problem(step):
    tool, count, hold = step["tool"], step.get("count", 1), step.get("hold", 0)
    extra = ", ".join(sorted(set(step) - STEPS[tool]))
    return next((said for wrong, said in (
        (extra, "%s does not take %s" % (tool, extra)),
        (not _point(step, "x", "y"),
         "%s needs x and y, a point's CSS coordinates in a viewport screenshot, as numbers from 0" % tool),
        (("to_x" in step or "to_y" in step) and not _point(step, "to_x", "to_y"),
         "click_at's to_x and to_y go together, the point to let go at, as numbers from 0"),
        (tool == "click_at" and not isinstance(step.get("on"), str),
         'click_at needs on: a few words of what it presses, as the screenshot shows them (a button\'s label, a menu '
         'item\'s text), or "" for what has none (a canvas, a map, a drag\'s handle)'),
        (str(step.get("button", "left")) not in BUTTONS, "click_at's button must be left, right or middle"),
        (type(count) is not int or count not in NTH, "click_at's count must be 1, 2 or 3"),
        (type(hold) not in (int, float) or not 0 <= hold <= MOST_HOLD,
         "click_at's hold must be a number of seconds from 0 to %d" % MOST_HOLD),
    ) if wrong), None)


def _point(step, *keys):
    return all(type(step.get(key)) in (int, float) and step[key] >= 0 for key in keys)


def describe():
    return ("  click_at(x: number, y: number, on: string, to_x?: number, to_y?: number, count?: integer, "
            "button?: string, hold?: number) - Click at a point's CSS coordinates in a viewport screenshot; on names "
            "what it presses (Pixels, above); to_x and to_y, let go there instead (a drag); count 2 or 3, a double or "
            "triple click; button, left (default), right or middle; hold, seconds to keep the button down\n"
            "  move_at(x: number, y: number) - Move the pointer to a point's CSS coordinates in a viewport screenshot, "
            "over what is there (a hover)")


def _events(step):
    button, here = step.get("button", "left"), {"x": step["x"], "y": step["y"]}
    held, free = {"button": button, "buttons": BUTTONS[button]}, {"button": button, "buttons": 0}
    events = [{"type": "mouseMoved", **here, "button": "none", "buttons": 0}]
    clicks = step.get("count", 1) if step["tool"] == "click_at" else 0
    for count in range(1, clicks + 1):
        events += [{"type": "mousePressed", **here, **held, "clickCount": count},
                   {"type": "mouseReleased", **here, **free, "clickCount": count}]
    if "to_x" in step:  # the last press lets go there instead
        there = {"x": step["to_x"], "y": step["to_y"]}
        events[-1:] = [{"type": "mouseMoved", **there, **held}, {**events[-1], **there}]
    return events


def run(step, target, connect):
    if target is None or connect is None:
        return mcp.said("this queue was not given the tab's target id, so no input was sent"), True
    events, lines, failed = _events(step), [], None
    try:
        with contextlib.closing(connect()) as browser:
            for event in events:
                # The first press may change what is there, so only it is checked against on.
                on = step["on"] if event.get("clickCount") == 1 else ""
                said, failed = _send(browser, target, event, on, event is events[-1])
                lines += said
                if failed is not None:  # a dialog open would drop the rest
                    break
                if event["type"] == "mousePressed":
                    time.sleep(step.get("hold", 0))
    except Missed as exc:
        lines, failed = [str(exc)], True
    except cdp.GONE as exc:
        lines, failed = [*lines, "could not send the input: %s" % exc], True
    return mcp.said("\n".join(lines)), bool(failed)


def _line(event, landed):
    button, point = event["button"], "%g,%g" % (event["x"], event["y"])
    if event["type"] == "mouseMoved":
        return "the pointer is at %s%s" % (point, ", the %s button down" % button if event["buttons"] else "")
    did = "pressed" if landed else "let go of"
    return "%s the %s button at %s%s%s" % (did, button, point, landed, NTH[event["clickCount"]])


def _send(browser, target, event, on, last):
    # A session for each event, so a dialog an earlier one opened is not taken for this one's.
    session, lines = cdp.attach(browser, target), []
    try:
        # Page.enable, to hear Page.javascriptDialogOpening should the input open one.
        dialogs.ask(browser, "Page.enable", session, DIALOG_WAIT)
        landed = _landed(browser, session, event["x"], event["y"], on) if event["type"] == "mousePressed" else ""
        lines = [_line(event, landed)]
        browser.call("Input.dispatchMouseEvent", session, DIALOG_WAIT, **event)
        return lines, None
    except cdp.Late:
        # Before the input goes out, a dialog open already holds the page, and would drop the input unseen. It is heard
        # on any session: an earlier event of this step opened it, as after a hold.
        blocked = _blocked(browser, session if lines else None)
        if blocked:
            return [*lines, blocked], False
        if not lines:
            raise
        return ["sent the input, but the page had not taken it after %gs, and takes it once free%s"
                % (DIALOG_WAIT, "" if last else "; the rest of the click was not sent")], True


def _blocked(browser, session):
    try:
        dialog = browser.wait_for("Page.javascriptDialogOpening", session, 0)
    except cdp.CdpError:
        return None
    message = dialog.get("message")
    return ("(the %s%s it opened blocks the page, so the step counts as done; answer it with a handle_dialog step, and "
            "put one right after such a step to skip this %gs)"
            % (dialog.get("type", "dialog"), ' "%s"' % message if message else "", DIALOG_WAIT))


def _landed(browser, session, x, y, on):
    anyway = 'give on as "" to press there anyway'
    try:
        what = hit.read(browser, session, x, y)
    except cdp.CdpError as exc:
        if not on:
            return " (browserd could not read what is there: %s)" % exc
        raise Missed(REFUSED + 'browserd could not read what is at %g,%g (%s), so not whether it is "%s"; %s'
                     % (x, y, exc, on, anyway))
    if on and not hit.carries(what, on):
        raise Missed(REFUSED + 'at %g,%g is %s, not "%s". The page may have changed since your screenshot: take one, '
                     'or %s' % (x, y, hit.described(what), on, anyway))
    return " on " + hit.described(what)
