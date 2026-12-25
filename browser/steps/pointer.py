"""A queue's pointer steps, click_at and move_at: real mouse input browserd sends the tab over its own connection, at a
viewport screenshot's CSS pixels, as a hand moves, presses and lets go.

README.md, "Agent Gotchas & Invariants", says how a handle_dialog step answers a dialog a step opens.
"""

import contextlib
import time

from ..chrome import cdp
from ..protocol.ws import WebSocketError
from . import hit

BUTTONS = {"left": 1, "right": 2, "middle": 4}  # CDP's buttons bit for each
MOST_COUNT = 3  # a triple click selects a paragraph; no page counts further
MOST_HOLD = 10
# Seconds a step waits for the page to take its input: a dialog it opens holds the input until answered (measured: it
# waited out the whole 20s cdp.CALL_WAIT).
DIALOG_WAIT = 5.0
KEYS = {"click_at": {"tool", "x", "y", "on", "to_x", "to_y", "count", "button", "hold"}, "move_at": {"tool", "x", "y"}}
STEPS = tuple(KEYS)
REFUSED = "Not pressed: "  # how a refused press's reply begins: Missed's message


class Missed(cdp.CdpError):
    """A press not sent: what is at the point does not carry the words its on names, or could not be read."""


class Busy(cdp.CdpError):
    """Input sent that the page had not yet taken: it lands once the page is free."""


def problem(step):
    """Why a pointer step cannot run as written, or None. The queue asks this of each one before any step runs."""
    tool = step["tool"]
    extra = set(step) - KEYS[tool]
    if extra:
        return "%s does not take %s" % (tool, ", ".join(sorted(extra)))
    if not _point(step, "x", "y"):
        return "%s needs x and y, a point's CSS coordinates in a viewport screenshot, as numbers from 0" % tool
    if tool == "move_at":
        return None
    if ("to_x" in step or "to_y" in step) and not _point(step, "to_x", "to_y"):
        return "click_at's to_x and to_y go together, the point to let go at, as numbers from 0"
    if not isinstance(step.get("on"), str):
        return ('click_at needs on: a few words of what it presses, as the screenshot shows them (a button\'s label, '
                'a menu item\'s text), or "" for what has none (a canvas, a map, a drag\'s handle)')
    if str(step.get("button", "left")) not in BUTTONS:
        return "click_at's button must be left, right or middle"
    count, hold = step.get("count", 1), step.get("hold", 0)
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= MOST_COUNT:
        return "click_at's count must be 1, 2 or 3"
    if isinstance(hold, bool) or not isinstance(hold, (int, float)) or not 0 <= hold <= MOST_HOLD:
        return "click_at's hold must be a number of seconds from 0 to %d" % MOST_HOLD
    return None


def _point(step, *keys):
    return all(isinstance(step.get(key), (int, float)) and not isinstance(step[key], bool) and step[key] >= 0
               for key in keys)


def describe():
    """The pointer steps, in steps.describe's one-line-per-tool format."""
    return "\n".join([
        "  click_at(x: number, y: number, on: string, to_x?: number, to_y?: number, count?: integer, button?: string, "
        "hold?: number) - Click at a point's CSS coordinates in a viewport screenshot; on names what it presses (Pixels, "
        "above); to_x and to_y, let go there instead (a drag); count 2 or 3, a double or triple click; button, left "
        "(default), right or middle; hold, seconds to keep the button down",
        "  move_at(x: number, y: number) - Move the pointer to a point's CSS coordinates in a viewport screenshot, "
        "over what is there (a hover)",
    ])


def _events(step):
    here = {"x": step["x"], "y": step["y"]}
    events = [{"type": "mouseMoved", **here, "button": "none", "buttons": 0}]
    if step["tool"] == "move_at":
        return events
    button, presses = step.get("button", "left"), step.get("count", 1)
    held = {"button": button, "buttons": BUTTONS[button]}
    for count in range(1, presses + 1):
        events.append({"type": "mousePressed", **here, **held, "clickCount": count})
        if "to_x" in step and count == presses:
            here = {"x": step["to_x"], "y": step["to_y"]}
            events.append({"type": "mouseMoved", **here, **held})
        events.append({"type": "mouseReleased", **here, "button": button, "buttons": 0, "clickCount": count})
    return events


def run(step, target, connect):
    """(content, failed) for one pointer step: a line for each mouse event sent, or why one was not.

    Args:
        step (dict): a pointer step that problem has passed.
        target (str | None): the tab's target id, which the input is sent to.
        connect (callable | None): opens a proven connection to the tab's Chrome, a cdp.Browser.
    """
    if target is None or connect is None:
        return _said("this queue was not given the tab's target id, so no input was sent"), True
    events, lines = _events(step), []
    try:
        with contextlib.closing(connect()) as browser:
            for event in events:
                # The first press may change what is there, so only it is checked against on.
                dialog, said = _send(browser, target, event, step["on"] if event.get("clickCount") == 1 else "")
                lines += said
                if dialog is not None:
                    lines.append(_blocked(dialog))
                    break  # it would drop the rest
                if event["type"] == "mousePressed":
                    time.sleep(step.get("hold", 0))
    except Missed as exc:
        return _said(str(exc)), True
    except Busy as exc:
        unsent = "; the rest of the click was not sent" if len(lines) < len(events) - 1 else ""
        return _said("\n".join([*lines, "sent the input, but %s%s" % (exc, unsent)])), True
    except (cdp.CdpError, WebSocketError, OSError) as exc:
        return _said("\n".join([*lines, "could not send the input: %s" % exc])), True
    return _said("\n".join(lines)), False


def _line(event, landed):
    x, y, button, nth = event["x"], event["y"], event["button"], _nth(event.get("clickCount", 1))
    return {"mouseMoved": "the pointer is at %g,%g%s" % (x, y, ", the %s button down" % button if event["buttons"] else ""),
            "mousePressed": "pressed the %s button at %g,%g %s%s" % (button, x, y, landed, nth),
            "mouseReleased": "let go of the %s button at %g,%g%s" % (button, x, y, nth)}[event["type"]]


def _blocked(dialog):
    message = dialog.get("message")
    return ("(the %s%s it opened blocks the page, so the step counts as done; answer it with a handle_dialog step, and "
            "put one right after such a step to skip this %gs)"
            % (dialog.get("type", "dialog"), ' "%s"' % message if message else "", DIALOG_WAIT))


def _send(browser, target, event, on):
    """Send one mouse event to the tab, and return (dialog, said): dialog is the {type, message} of a dialog the step
    opened that kept the page from taking the input in time, or None; said is the event's line, or none when the dialog
    was open before it could be sent, as after a hold. Raises Missed (nothing sent); CdpError (nothing sent) when a
    dialog the step did not open holds the page; Busy when the page has not taken the input after DIALOG_WAIT and no
    dialog opened."""
    # A session for each event, so a dialog an earlier one opened is not taken for this one's.
    session = browser.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
    try:
        browser.call("Page.enable", session, DIALOG_WAIT)  # Page.javascriptDialogOpening, should the input open one
    except cdp.Late:  # a dialog open already holds it, and would drop the input unseen
        try:
            return browser.wait_for("Page.javascriptDialogOpening", timeout=0), []
        except cdp.CdpError:
            raise cdp.CdpError("the page did not answer in %gs, as when a dialog is open on it: answer it with a "
                               "handle_dialog step first" % DIALOG_WAIT)
    landed = _landed(browser, session, event["x"], event["y"], on) if event["type"] == "mousePressed" else None
    try:
        browser.call("Input.dispatchMouseEvent", session, DIALOG_WAIT, **event)
    except cdp.Late:
        try:
            return browser.wait_for("Page.javascriptDialogOpening", session, 0), [_line(event, landed)]
        except cdp.CdpError:
            raise Busy("the page had not taken it after %gs, and takes it once free" % DIALOG_WAIT)
    return None, [_line(event, landed)]


def _landed(browser, session, x, y, on):
    """What a press at (x, y) lands on, read just before it goes out, for its report. Raises Missed, so nothing is sent,
    when on is not "" and what is there does not carry its words, or could not be read."""
    try:
        what = hit.read(browser, session, x, y)
    except cdp.CdpError as exc:
        if on:
            raise Missed(REFUSED + 'browserd could not read what is at %g,%g (%s), so not whether it is "%s"; give '
                         'on as "" to press there anyway' % (x, y, exc, on))
        return "(browserd could not read what is there: %s)" % exc
    if on and not hit.carries(what, on):
        raise Missed(REFUSED + 'at %g,%g is %s, not "%s". The page may have changed since your screenshot: take '
                     'one, or give on as "" to press there anyway' % (x, y, hit.described(what), on))
    return "on " + hit.described(what)


def _nth(count):
    return "" if count == 1 else ", as click %d of a %s click" % (count, "double" if count == 2 else "triple")


def _said(text):
    return [{"type": "text", "text": text}]
