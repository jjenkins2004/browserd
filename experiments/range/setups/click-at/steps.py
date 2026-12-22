"""click_at, the step this setup has in place of click_down and click_up: it runs today's pointer steps in one go."""
import json
import time

from browser.steps import pointer, steps

KEYS = {"tool", "x", "y", "on", "to_x", "to_y", "count", "button", "hold"}
STAYS_DOWN = "; it stays down until a click_up"
PRESS_WITH = "press it with "
today = {"problem": pointer.problem, "run": pointer.run, "not_interactive": steps._not_interactive}


def _parts(step):
    button = {"button": step["button"]} if "button" in step else {}
    parts = [{"tool": "move_at", "x": step.get("x"), "y": step.get("y")}]
    for count in range(1, step.get("count", 1) + 1):
        parts.append({"tool": "click_down", "count": count, **button, **({"on": step.get("on")} if count == 1 else {})})
        if "to_x" in step or "to_y" in step:
            parts.append({"tool": "move_at", "x": step.get("to_x"), "y": step.get("to_y")})
        parts.append({"tool": "click_up", "count": count, **button})
    return parts


def problem(step):
    if step["tool"] != "click_at":
        return today["problem"](step)
    extra, hold = set(step) - KEYS, step.get("hold", 0)
    if extra:
        return "click_at does not take %s" % ", ".join(sorted(extra))
    if isinstance(hold, bool) or not isinstance(hold, (int, float)) or not 0 <= hold <= 10:
        return "click_at's hold must be a number of seconds from 0 to 10"
    if type(step.get("count", 1)) is not int or not 1 <= step.get("count", 1) <= pointer.MOST_COUNT:
        return "click_at's count must be 1, 2 or 3"
    wrong = next(filter(None, map(today["problem"], _parts(step))), None)
    return wrong and wrong.replace("move_at", "click_at").replace("click_down", "click_at")


def run(step, target, connect):
    if step["tool"] != "click_at":
        return today["run"](step, target, connect)
    said = []
    for part in _parts(step):
        content, failed = today["run"](part, target, connect)
        if failed:
            pointer._pointers.pop(target, None)  # or a press the page was slow to take would count as held for good
            return content, True
        said.append(content[0]["text"].replace(STAYS_DOWN, ""))
        if part["tool"] == "click_down":
            time.sleep(step.get("hold", 0))
    return [{"type": "text", "text": "\n".join(said)}], False


def not_interactive(*args):
    said, found, parts = today["not_interactive"](*args).partition(PRESS_WITH)
    if not found:
        return said
    move, down, _ = json.loads(parts)
    return said + PRESS_WITH + json.dumps({**move, "tool": "click_at", "on": down["on"]}, ensure_ascii=False)


pointer.STEPS += ("click_at",)
pointer.problem, pointer.run, steps._not_interactive = problem, run, not_interactive
