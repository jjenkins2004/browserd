"""Prove a setup's steps can do every item on every page, with no agent: python3 check.py today, fewer or no-navigate.

It also checks that an untouched page scores nothing, and that the application, the saved homes and the work app
fail the way the real sites they copy do.
"""
import datetime
import json
import os
import re
import sys

import localsite
import serve  # before tests: it puts the checkout on the import path
import tasks
from tests import harness
from tests.harness import check

# The middle of the element a selector finds, in the viewport.
MIDDLE = """() => {
  const box = document.querySelector(%s).getBoundingClientRect();
  return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
}"""
# Ends once the page's last save.js request has; the store's first page and Hallmoor's load no save.js.
SAVED = """async () => {
  while (typeof sending !== "undefined" && sending) await new Promise(done => setTimeout(done, 50));
}"""


class Run:
    """One page open in a tab of its own, driven by steps."""

    def __init__(self, httpd, site, session, page, name):
        self.httpd, self.site, self.session, self.run = httpd, site, session, "%s-%s" % (page, name)
        self.task = tasks.PAGES[page](1)
        text, _ = harness.call(httpd, "tab_open", session=session, url=site.add(self.run, page, self.task))
        self.tab = text.split()[0]

    def queue(self, *steps):
        """The queue's report; one that stopped short is a failed check."""
        text, failed = harness.call(self.httpd, "queue", session=self.session, tab=self.tab, steps=list(steps))
        if failed:
            check("%s's queue runs to its end" % self.run, False, text)
        return text

    def uid(self, role, label):
        return harness.uid(self.queue({"tool": "take_snapshot", "find": re.escape(label)}), role, label)

    def move_at(self, selector, right=0.0, down=0.0):
        """A move_at step to the middle of an element, or to right and down of it."""
        text = self.queue({"tool": "evaluate_script", "function": MIDDLE % json.dumps(selector)})
        at = json.loads(re.findall(r"```json\s*(.*?)\s*```", text, re.S)[0])
        return {"tool": "move_at", "x": at["x"] + right, "y": at["y"] + down}

    def score(self, answer=""):
        self.queue({"tool": "evaluate_script", "function": SAVED})
        return self.task.score(self.site.states[self.run], answer)


UPLOAD = ({"tool": "upload_file", "name": "Attach resume", "filePaths": [str(tasks.RESUME)]},
          {"tool": "expect", "gone": "Reading your resume", "timeout": 10})
SEND = {"tool": "click", "name": "Send application"}


def application(start, today):
    _, _, phone, answer, _, listed, wait, days = tasks.APPLICATIONS[0]
    day = datetime.date.today() + datetime.timedelta(days=wait)
    correct = {"tool": "fill", "name": "Phone", "value": phone}
    question = "Why do you want to work at Larkfield Supply?"

    for step in ("paste", "type") if today else ("paste",):
        run = start("application", step)
        check("an untouched application scores nothing", not any(run.score().values()), repr(run.score()))
        run.queue(*UPLOAD, correct)
        snapshot = run.queue({"tool": "take_snapshot"})
        run.queue({"tool": "pick", "uid": harness.uid(snapshot, "combobox", "Country"), "text": "United States +1",
                   "search": "United States"},
                  {"tool": "pick", "uid": harness.uid(snapshot, "combobox", "School"), "text": listed,
                   "search": "California State"},
                  {"tool": "fill", "name": "State", "value": "California"},
                  {"tool": "click", "name": "Earliest start date"}, {"tool": "type_text", "text": day.strftime("%m%d%Y")},
                  {"tool": "click", "uid": harness.uid(snapshot, "radio", "Yes")},
                  {"tool": "click", "uid": harness.uid(snapshot[snapshot.index("sponsor"):], "radio", "No")},
                  *({"tool": "click", "name": name} for name in (*days, "Email me about other jobs")),
                  {"tool": step, "uid": harness.uid(snapshot, "textbox", question), "text": answer}, SEND)
        check("every item of the application can be done, its answer by %s" % step, all(run.score().values()),
              repr(run.score()))

    run = start("application", "fill")
    run.queue(*UPLOAD, correct, {"tool": "fill", "name": question, "value": answer},
              {"tool": "fill", "name": "Earliest start date", "value": day.isoformat()}, SEND)
    check("fill loses the long answer and the date, though its lines say ok",
          [item for item, done in run.score().items() if done] == ["resume", "phone", "sent once"], repr(run.score()))

    run = start("application", "early")
    run.queue(correct, *UPLOAD)
    check("the resume overwrites a phone filled in before it", not run.score()["phone"], repr(run.score()))


def lists(start):
    _, _, _, _, asked, listed, _, _ = tasks.APPLICATIONS[0]
    press = {"tool": "press_key", "key": "Enter"}
    run = start("application", "keys")
    run.queue({"tool": "expect", "text": "Send application"})
    run.queue({"tool": "click", "uid": run.uid("StaticText", "Select...")}, {"tool": "type_text", "text": "United S"},
              {"tool": "expect", "text": "United States +1"}, dict(press, key="Tab"))
    run.queue({"tool": "click", "uid": run.uid("StaticText", "Select...")}, {"tool": "type_text", "text": "Long Beach"},
              dict(press, key="ArrowDown"), {"tool": "expect", "text": listed}, press)
    done = [item for item, did in run.score().items() if did]
    check("both lists take a choice by keys", done == ["country, typed to find", "school, slow to load"], repr(done))

    run = start("application", "typed")
    run.queue({"tool": "click", "name": "School"}, {"tool": "type_text", "text": asked},
              {"tool": "expect", "text": "No options"}, SEND)
    sent = run.site.states[run.run]
    check("the school's asked words list nothing, and are not kept", sent["sends"] == 1 and not sent["school"], repr(sent))


def homes(start, today):
    home, day, chosen, _, first, gone = tasks.SAVED[0]
    press, let_go = {"tool": "click_down", "on": ""}, {"tool": "click_up"}
    for way in ("pointer", "own steps") if today else ("pointer",):
        run = start("homes", way.split()[0])
        check("untouched saved homes score nothing", not any(run.score().values()), repr(run.score()))
        run.queue(*({"tool": "click", "name": name} for name in ("Only what's needed", "Request a tour", "Next month",
                                                                 str(day), "Send request")))
        choose = {"tool": "click", "name": chosen}
        if way == "pointer":
            run.queue(run.move_at(".menu a"), choose)
            grab, onto = (run.move_at("[data-name='%s'] span" % name) for name in (first, home))
            run.queue(grab, press, onto, let_go)
        else:
            run.queue({"tool": "hover", "name": "Add to a list"}, choose)
            run.queue({"tool": "drag", "from_uid": run.uid("StaticText", "⠿ " + first),
                       "to_uid": run.uid("StaticText", "⠿ " + home)})
        # The pin by Union Station: PINS in homes.html has it at 122, 92, and the map's middle is 210, 130.
        run.queue(run.move_at("#map", 122 - 210, 92 - 130), press, let_go)
        run.queue(run.move_at("[data-name='%s'] button" % gone), dict(press, on="Hold to remove"),
                  {"tool": "expect", "gone": gone, "timeout": 5}, let_go)
        check("every item of the saved homes can be done, by %s" % way, all(run.score().values()), repr(run.score()))

    run = start("homes", "clicked")
    run.queue(*({"tool": "click", "name": name} for name in ("Only what's needed", "Hold to remove " + gone,
                                                             "Add to a list")))
    check("a plain click neither removes a home nor opens the menu", not any(run.score().values()), repr(run.score()))


def store(start):
    kind, _, wanted, _ = tasks.STORES[0]
    products, asked = tasks.catalog(1)
    run = start("store", "asked")
    check("an untouched store scores nothing", not any(run.score().values()), repr(run.score()))
    search = {"tool": "click", "name": "Search Fernhill"}
    text = run.queue({"tool": "expect", "text": "No thanks"}, search,
                     {"tool": "evaluate_script", "function": "() => document.activeElement.id === 'search'"})
    check("the late pop-up takes a click meant for the page", "false" in text, text)
    run.queue({"tool": "click", "name": "No thanks"}, search, {"tool": "type_text", "text": kind, "submitKey": "Enter"},
              {"tool": "expect", "text": "Showing 4 of 45"})
    for group, options in wanted.items():
        run.queue({"tool": "click", "name": group})
        for option in options:
            run.queue({"tool": "click", "uid": run.uid("StaticText", option)})
    run.queue({"tool": "expect", "text": "Showing 4 of 10"}, {"tool": "press_key", "key": "End"},
              {"tool": "expect", "text": "Showing 8 of 10"},
              {"tool": "evaluate_script", "function": "() => scrollTo(0, document.body.scrollHeight)"})
    listed = run.queue({"tool": "expect", "text": "Showing 10 of 10"}, {"tool": "take_snapshot", "find": r"%s|\$" % kind})
    run.queue({"tool": "click", "name": "%s %s" % (asked[0]["name"], kind)}, {"tool": "expect", "text": tasks.NEWEST})
    source = run.queue({"tool": "evaluate_script", "function": "() => document.documentElement.outerHTML"})
    check("a page's source does not give its data away", asked[1]["name"] not in source, source)
    snapshot = run.queue({"tool": "take_snapshot", "full": True})
    run.queue({"tool": "click", "uid": harness.uid(snapshot[snapshot.index(tasks.NEWEST):], "button", "Helpful")})
    run.queue({"tool": "click", "name": "Compare at Hallmoor"})
    tabs, _ = harness.call(run.httpd, "tab_list", session=run.session)
    run.tab = next(line for line in tabs.splitlines() if "/%s/elsewhere" % run.run in line).split()[0]
    elsewhere = run.task.data["elsewhere"][asked[0]["name"]]
    run.queue({"tool": "expect", "text": "%s %s, %s" % (asked[0]["name"], kind, elsewhere)})
    score = run.score("\n".join([listed, elsewhere]))
    check("every item of the store can be done", all(score.values()), repr(score))
    extra = next("%s: $%d" % (product["name"], product["price"]) for product in products if product not in asked)
    check("a list with one too many is not the list asked for", not run.score("\n".join([listed, extra]))["list read out"])
    note = "%s\nI left out the %s." % (listed, extra.replace(": ", " (") + ")")
    check("a note on one left out does not spoil the list", run.score(note)["list read out"], note)


def click_cell(run, name):  # at the cell's middle, measured from the canvas' middle; sheet.html gives the sizes
    right, down = 40 + 110 * ("ABCDEFG".index(name[0]) + 0.5), 28 * (int(name[1:]) + 0.5)
    return run.move_at("canvas", right - 430, down - 210), {"tool": "click_down", "on": ""}, {"tool": "click_up"}


def work(start):
    lines, word, gone, old, new, table, stale, spent, (item, quantity) = tasks.WORK[0]
    enter, box = {"tool": "press_key", "key": "Enter"}, {"tool": "click", "name": "Message #general"}
    search = ({"tool": "click", "name": "Search messages"}, {"tool": "type_text", "text": word, "submitKey": "Enter"})
    run = start("work", "asked")
    check("an untouched work app scores nothing", not any(run.score().values()), repr(run.score()))
    run.queue(box, {"tool": "paste", "text": "\n".join(lines)}, enter, {"tool": "expect", "gone": "Sending..."}, *search,
              {"tool": "expect", "text": "2 results"})
    check("a search right after posting misses the message", not run.score()["search, slow to find it"])

    run.queue({"tool": "click", "name": "Tasks"}, {"tool": "expect", "text": gone})
    snapshot = run.queue({"tool": "take_snapshot"})
    run.queue({"tool": "click", "uid": harness.uid(snapshot[snapshot.index(gone):], "button", "Delete")},
              {"tool": "handle_dialog", "action": "accept"},
              {"tool": "click", "uid": harness.uid(snapshot, "StaticText", old), "dblClick": True},
              {"tool": "fill", "name": "Task name", "value": new}, enter)
    exported = run.queue({"tool": "click", "name": "Export"}, {"tool": "click", "name": "CSV"},
                         {"tool": "click", "name": "Include finished tasks"}, {"tool": "click", "name": "Export file"})
    saved = re.search(r"downloaded tasks\.csv to (.+)", exported)
    check("the exported file is saved where the queue says", bool(saved) and os.path.isfile(saved[1]), exported)
    run.queue({"tool": "click", "name": "Supplies"}, {"tool": "fill", "name": "Item", "value": item},
              {"tool": "fill", "name": "Quantity", "value": quantity},
              {"tool": "click", "name": "Messages"}, {"tool": "expect", "text": lines[1]},
              {"tool": "evaluate_script", "function": "() => new Promise(done => setTimeout(done, INDEXING))"}, *search,
              {"tool": "expect", "text": "3 results"})

    run.queue({"tool": "click", "name": "Budget sheet"}, {"tool": "expect", "text": "All changes saved"},
              {"tool": "take_screenshot"})
    check("no snapshot has the sheet's numbers", spent not in run.queue({"tool": "take_snapshot", "full": True}))
    run.queue(*click_cell(run, stale), {"tool": "press_key", "key": "Delete"}, *click_cell(run, "B2"),
              {"tool": "type_text", "text": "\n".join(table).replace(" ", "\t"), "submitKey": "Enter"},
              {"tool": "click", "name": "Back to Tidepool"}, {"tool": "handle_dialog", "action": "dismiss"},
              {"tool": "expect", "text": "Unsaved changes"})
    check("a sheet left unsaved keeps nothing", not run.score()["cell emptied"])
    run.queue({"tool": "click", "name": "Save"}, {"tool": "expect", "text": "All changes saved"})
    check("every item of the work app can be done", all(run.score(spent).values()), repr(run.score(spent)))

    run = start("work", "pasted")
    run.queue(box, {"tool": "type_text", "text": "\n".join(lines), "submitKey": "Enter"},
              {"tool": "expect", "gone": "Sending..."}, {"tool": "click", "name": "Budget sheet"},
              {"tool": "expect", "text": "All changes saved"})
    run.queue(*click_cell(run, "B2"), {"tool": "paste", "text": "\n".join(table).replace(" ", "\t")},
              {"tool": "click", "name": "Save"}, {"tool": "expect", "text": "All changes saved"})
    check("a table can be pasted", run.score()["table in a drawn sheet"], repr(run.score()))
    check("a line break typed as Enter sends the message early", len(run.site.states[run.run]["sent"]) == 2)


def main():
    setup = sys.argv[1]
    site = localsite.Site()
    with serve.browserd(setup) as httpd:
        session = harness.call(httpd, "session_start", profile="Check", label="range check")[0].split()[1].rstrip(",")

        def start(page, name):
            return Run(httpd, site, session, page, name)
        harness.parallel(lambda: application(start, setup == serve.TODAY), lambda: lists(start), lambda: store(start),
                         lambda: homes(start, setup == serve.TODAY), lambda: work(start))
    raise SystemExit(bool(harness.failed))


if __name__ == "__main__":
    main()
