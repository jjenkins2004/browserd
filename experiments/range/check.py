"""Prove a setup's steps can do every item on both pages, with no agent: python3 check.py today, or another setup.

It also checks that an untouched page scores nothing, and that each page fails the way the real sites it copies do.
"""
import json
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
        return harness.uid(self.queue({"tool": "take_snapshot"}), role, label)

    def move_at(self, selector, right=0.0, down=0.0):
        """A move_at step to the middle of an element, or to right and down of it."""
        text = self.queue({"tool": "evaluate_script", "function": MIDDLE % json.dumps(selector)})
        at = json.loads(re.findall(r"```json\s*(.*?)\s*```", text, re.S)[0])
        return {"tool": "move_at", "x": at["x"] + right, "y": at["y"] + down}

    def score(self):
        return self.task.score(self.site.states[self.run])


def application(start, today):
    phone, answer = tasks.APPLICATIONS[0][2:]
    upload = ({"tool": "upload_file", "name": "Attach resume", "filePaths": [str(tasks.RESUME)]},
              {"tool": "expect", "gone": "Reading your resume", "timeout": 10})
    correct, send = {"tool": "fill", "name": "Phone", "value": phone}, {"tool": "click", "name": "Send application"}
    question = "Why do you want to work at Larkfield Supply?"

    for step in ("paste", "type") if today else ("paste",):
        run = start("application", step)
        check("an untouched application scores nothing", not any(run.score().values()), repr(run.score()))
        run.queue(*upload, correct)
        run.queue({"tool": step, "uid": run.uid("textbox", question), "text": answer}, send)
        check("every item of the application can be done, its answer by %s" % step, all(run.score().values()),
              repr(run.score()))

    run = start("application", "fill")
    run.queue(*upload, correct, {"tool": "fill", "name": question, "value": answer}, send)
    check("fill loses the long answer and nothing else, though its line says ok",
          [item for item, done in run.score().items() if not done] == ["long answer"], repr(run.score()))

    run = start("application", "early")
    run.queue(correct, *upload)
    check("the resume overwrites a phone filled in before it", not run.score()["phone"], repr(run.score()))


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


def main():
    setup = sys.argv[1]
    site = localsite.Site()
    with serve.browserd(setup) as httpd:
        session = harness.call(httpd, "session_start", profile="Check", label="range check")[0].split()[1].rstrip(",")

        def start(page, name):
            return Run(httpd, site, session, page, name)
        harness.parallel(lambda: application(start, setup == serve.TODAY), lambda: homes(start, setup == serve.TODAY))
    raise SystemExit(bool(harness.failed))


if __name__ == "__main__":
    main()
