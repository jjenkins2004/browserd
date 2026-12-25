"""Clicks or types in a recorded page gone quiet, the step's first data request held back HOLD ms, and saves and prints
what followed. Usage: BROWSERD_EVERYDAY=<checkout of everyday-bench> python3 step.py STEP HOLD [--port 9430]"""
import argparse
import json
import time

import slowload

ADD = "button", "/add to cart/i"
ADD_IN_DIALOG = "[class*=ReactModal__Content] button, [role=dialog] button", "/add to cart/i"
STEPS = {
    "target-stock": {"page": "target", "before": [], "click": ADD, "type": "", "held": "product_fulfillment_v1"},
    "target-product": {"page": "target", "before": [], "click": ADD, "type": "", "held": "web/product_v1"},
    "target-cart": {"page": "target", "before": [ADD], "click": ADD_IN_DIALOG, "type": "",
                    "held": "web_checkouts/v1/cart_items"},
    "mapquest-type": {"page": "mapquest", "before": [], "click": ("input", "/./"), "type": "Pasadena",
                      "held": "graphql.aws.mapquest.com"},
}
SHOWN = 60
FIND = """(() => {
    const words = (e) => [e.innerText, e.getAttribute('aria-label'), e.placeholder].join(' ');
    const found = [...document.querySelectorAll(%s)].find((e) => {
        const box = e.getBoundingClientRect();
        return box.width > 4 && box.height > 4 && getComputedStyle(e).visibility !== 'hidden' && %s.test(words(e));
    });
    found.scrollIntoView({block: 'center', behavior: 'instant'});
    const box = found.getBoundingClientRect();
    return [box.x + box.width / 2, box.y + box.height / 2];
})()"""


def find(tab, selector, pattern):
    expression = FIND % (json.dumps(selector), pattern)
    tab.evaluate(expression)
    time.sleep(1)  # the page can move or load more as it is scrolled
    return tab.evaluate(expression)


def click(tab, place):
    x, y = place
    tab.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
    for kind in ("mousePressed", "mouseReleased"):
        tab.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1)


def take(step, held_back, port):
    page = slowload.PAGES[step["page"]]
    with slowload.opened(page, slowload.recorded, port) as tab:
        tab.call("Emulation.setFocusEmulationEnabled", enabled=True)
        tab.record(lambda: tab.open(page["address"]), 2_500, 12_000)
        for target in step["before"]:
            click(tab, find(tab, *target))
            time.sleep(4)
        place = find(tab, *step["click"])
        tab.answers.model = slowload.hold(step["held"], held_back)

        def act():
            click(tab, place)
            if step["type"]:
                tab.call("Input.insertText", text=step["type"])
        return tab.record(act, 3_500, 9_000)


def followed(saved):
    rows = [(at, "change  " + mark) for at, mark in saved["marks"]]
    for sent, kind, _, _, _, response, done, about in saved["hops"]:
        answered = done or response
        given = about.get("given")
        rows.append((sent, "%s %s %s, answered %s%s" % (
            kind, about["method"], about["stable"][:90], round(answered - saved["began"]) if answered else "never",
            ", held back" if given and given["new_ms"] > given["ms"] else "")))
    return sorted(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=STEPS)
    parser.add_argument("hold", type=int)
    parser.add_argument("--port", type=int, default=9430)
    args = parser.parse_args()
    saved = take(STEPS[args.step], args.hold, args.port)
    slowload.save(saved, "steps", "%s-%d" % (args.step, args.hold))
    for at, what in followed(saved)[:SHOWN]:
        print("%6.0f %s" % (at - saved["began"], what))
