"""Checks the steps browserd reads back itself, pick and expect, and the fills it judges before they run."""

import json
from unittest import mock

from browser.chrome import cdp
from browser.steps import checked, steps
from checks.steps import folder, recorded, run_queue
from harness import Clock, FakeDevtools, check, text_of


class Page:
    def __init__(self, page):
        self.page, self.taken = page, 0

    def text(self, tool, arguments, wait=None):
        self.taken += 1
        return "## Latest page snapshot\n" + self.page(self.taken)


class Swapping(Page):
    def __init__(self, page, swap, error):
        super().__init__(page)
        self.swap, self.error = swap, error

    def text(self, tool, arguments, wait=None):
        if self.taken + 1 == self.swap:
            self.taken += 1
            raise cdp.CdpError(self.error)
        return super().text(tool, arguments, wait)


class Widget:
    def __init__(self, options=(), takes=True, shows=lambda text: text, in_box=False, elsewhere=(), parse=4):
        self.options, self.takes, self.shows, self.in_box, self.elsewhere = options, takes, shows, in_box, elsewhere
        self.parse, self.parsing, self.calls = parse, 0, []
        self.typed, self.shown, self.open, self.focus, self.selected = "", "", False, None, False

        def field(kind, value, fill):
            read = dict({"kind": kind, "value": value}, **({"parts": [value]} if kind == "shown" else {}))
            return {"read": read, "fill": fill}

        box = {"kind": "box"}
        self.fields = {
            "1_2": field("value", "Joshua Jenkins", box),
            "1_3": field("checked", "true", {"kind": "toggle"}),
            "1_4": field("aria-pressed", "true", {"kind": "other"}),
            "1_5": field("select", "Select", {"kind": "select", "options": ["Select", "US Citizen"]}),
            "1_6": field("shown", "White (Not Hispanic or Latino)", {"kind": "other"}),
            "1_7": field("value", "", box),
            "1_9": field("value", "fixed", {"kind": "box", "readonly": True}),
            "1_10": field("value", "off", {"kind": "box", "disabled": True}),
            "1_11": field("value", "", box),
        }

    def listed(self):
        return [text for text in self.options if self.open and self.typed.lower() in text.lower()]

    def call(self, tool, arguments, wait=None):
        return [{"type": "text", "text": self.text(tool, arguments)}], False

    def text(self, tool, arguments, wait=None):
        self.calls.append((tool, arguments))
        if self.parsing:
            self.parsing -= 1
            if not self.parsing:
                self.fields["1_11"]["read"]["value"] = "Los Angeles"
        if tool == "take_snapshot":
            lines = ['uid=1_0 RootWebArea "Widgets"', '  uid=1_1 combobox "Clearance"']
            if self.elsewhere:
                lines.append('  uid=9_0 listbox "Languages known" multiselectable')
                lines += ['    uid=9_%d option "%s" selectable value="%s"' % (n, text, text)
                          for n, text in enumerate(self.elsewhere, 1)]
            if self.parsing:
                lines.append('  uid=3_1 StaticText "Parsing your resume%s"' % ("." * (self.parsing % 4)))
            if self.listed():
                lines.append("  uid=2_0 listbox")
                lines += ['    uid=2_%d option "%s" selectable value="%s"' % (n, text, text)
                          for n, text in enumerate(self.listed(), 1)]
            return "## Latest page snapshot\n" + "\n".join(lines)
        if tool == "evaluate_script":
            return "Script ran on page and returned:\n```json\n%s\n```" % json.dumps(
                self.script(arguments["function"], arguments["args"]))
        if tool == "click":
            at = arguments["uid"]
            if at == "1_12":
                self.parsing, self.fields["1_11"]["read"]["value"] = self.parse, ""
            elif at.startswith("2_") and self.takes:
                chosen = self.listed()[int(at[2:]) - 1]
                self.open = False
                self.typed, self.shown = (self.shows(chosen), self.shown) if self.in_box else ("", self.shows(chosen))
            elif at == "1_1" or at in self.fields:
                self.focus, self.selected = at, False
        elif tool == "type_text":
            self.put(lambda held: held + arguments["text"])
            self.open = self.open or self.focus == "1_1"
        elif tool == "press_key" and arguments["key"] == "Backspace":
            self.put(lambda held: held[:-1])
        elif tool == "press_key" and arguments["key"] == "Escape":
            self.open = False
        return "Successfully did %s" % tool

    def put(self, edit):
        if self.focus == "1_1":
            self.typed = edit("" if self.selected else self.typed)
        elif self.focus in self.fields:
            read = self.fields[self.focus]["read"]
            read["value"] = edit("" if self.selected else read["value"])
        self.selected = False

    def script(self, function, uids):
        at = uids[0]
        if function == checked.CENTER_JS:
            return None
        if function == checked.READ_JS:
            if at != "1_1":
                return self.fields[at]["read"]
            if self.typed:
                return {"kind": "value", "value": self.typed}
            return {"kind": "shown", "value": self.shown, "parts": [self.shown] if self.shown else []}
        if function == checked.CLEAR_JS:
            self.focus, self.selected = at, True
            return len(self.typed if at == "1_1" else self.fields[at]["read"]["value"])
        if checked.FILL_JS not in function:
            raise AssertionError("not one of checked's scripts: %s" % function[:80])
        found = [self.fields[element]["fill"] for element in uids]
        return found if function.startswith("(...els)") else found[0]


class Form(FakeDevtools):
    def __init__(self, answers, reads=None):
        super().__init__(answers)
        self.reads = reads or {}

    def text(self, tool, arguments, wait=None):
        if tool != "evaluate_script":
            return super().text(tool, arguments, wait)
        self.calls.append((tool, arguments))
        turns = [self.reads.get(uid, [{"kind": "box"}]) for uid in arguments["args"]]
        found = [answers.pop(0) if answers[1:] else answers[0] for answers in turns]
        return "```json\n%s\n```" % json.dumps(found if found[1:] else found[0])


def tools(widget):
    return [tool for tool, _ in widget.calls]


def clicked(widget):
    return [arguments["uid"] for tool, arguments in widget.calls if tool == "click"]


def expect_waits():
    with mock.patch.object(checked, "time", Clock()):
        root = 'uid=1_0 RootWebArea "Form" url="https://example.com/Parsing"'
        going = Page(lambda n: root + ('\n  uid=1_1 StaticText "Parsing your resume"' if n < 3 else ""))
        said, failed = checked.run(going, 1, {"tool": "expect", "gone": "Parsing your resume", "timeout": 30})
        check("an expect for text to go passes once a snapshot no longer holds it",
              not failed and "is off the page" in said and going.taken == 3, said)
        late = Page(lambda n: root + ('\n  uid=1_1 StaticText "Parsing your resume"' if 2 <= n < 4 else ""))
        said, failed = checked.run(late, 1, {"tool": "expect", "gone": "Parsing your resume", "timeout": 30})
        check("an expect for text to go waits for it to show first, when the page starts its work late",
              not failed and "is off the page" in said and late.taken == 4, said)
        for text in ("Parsing", "RootWebArea"):
            said, failed = checked.run(Page(lambda n: root), 1, {"tool": "expect", "gone": text, "timeout": 1})
            check("an expect for text found only in a url, uid or role to go fails once its time to show is up (%s)"
                  % text, failed and "did not show on the page in expect's first 1s" in said, said)
        said, failed = checked.run(Page(lambda n: root), 1, {"tool": "expect", "gone": "Form", "timeout": 0.5})
        check("an expect for text that stays to go fails at its timeout, saying so",
              failed and "still on the page after 0.5s" in said, said)
        shown = Page(lambda n: root + ('\n  uid=1_1 heading "Application received"' if n >= 3 else ""))
        said, failed = checked.run(shown, 1, {"tool": "expect", "text": "Application received", "timeout": 10})
        check("an expect for text passes once a snapshot holds it",
              not failed and "is on the page" in said and shown.taken == 3, said)
        said, failed = checked.run(Page(lambda n: root + '\n  uid=1_1 heading "Results" level="1"'), 1,
                                   {"tool": "expect", "text": "1"})
        check("an expect for text found only in an attribute, like a heading's level, fails", failed, said)
        said, failed = checked.run(Page(lambda n: root + '\n  uid=1_1 StaticText "Enter the required details below"'), 1,
                                   {"tool": "expect", "text": "the required details"})
        check("but text holding an attribute's name, like required, still matches", not failed, said)
        said, failed = checked.run(Page(lambda n: root), 1, {"tool": "expect", "text": "Parsing"})
        check("an expect for text found only in a url fails after SETTLE, saying why text can fail to match",
              failed and "is not on the page after %gs" % checked.SETTLE in said and "separate snapshot lines" in said, said)
        swapped = "Protocol error (DOM.resolveNode): Node with given id does not belong to the document"

        def parsing(n):
            return root + ('\n  uid=1_1 StaticText "Parsing your resume"' if n < 4 else "")
        said, failed = checked.run(Swapping(parsing, 2, swapped), 1,
                                   {"tool": "expect", "gone": "Parsing your resume", "timeout": 3})
        check("an expect goes on past a snapshot the page changed under midway", not failed and "off the page" in said,
              said)
        said, failed = checked.run(Swapping(parsing, 2, "Error: No page found"), 1,
                                   {"tool": "expect", "gone": "Parsing your resume", "timeout": 3})
        check("but fails at a snapshot that failed another way", failed and "No page found" in said, said)


def options_read():
    snapshot = "\n".join([
        'uid=1_0 RootWebArea "form"',
        '  uid=1_2 combobox "Auth" expandable haspopup="menu" value="Select"',
        '    uid=1_3 option "Select" selectable selected value="Select"',
        '  uid=2_0 listbox orientation="vertical"',
        '    uid=2_1 generic',
        '      uid=2_2 option "Los Angeles, California, United States" selectable value="Los Angeles, California, United States"',
        '      uid=2_3 option "Currently hold a "Secret" clearance" selectable value="Currently hold a "Secret" clearance"',
        '      uid=2_4 option "Level "3" or above" selectable selected value="Level "3" or above"',
        '      uid=2_5 option "Last"',
        '  uid=3_0 textbox "Name"',
    ])
    found = checked._options(snapshot)
    check("options are read from an option list, however deep, and not from a native select",
          [u for u, _ in found] == ["2_2", "2_3", "2_4", "2_5"], repr(found))
    check("an option's name ends where its value attribute says, quotes and words inside it kept",
          [t for _, t in found] == ["Los Angeles, California, United States", 'Currently hold a "Secret" clearance',
                                    'Level "3" or above', "Last"], repr(found))


def pick_confirms():
    near = ["East Los Angeles, California, United States", "Los Angeles, California, United States",
            "Los Angeles County, California, United States"]
    with mock.patch.object(checked, "time", Clock()):
        widget = Widget(near, in_box=True)
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_1", "text": near[1], "search": "Los Angeles"})
        check("pick types search and chooses the exact option among near matches",
              not failed and said == 'picked "%s"; the field holds "%s"' % (near[1], near[1])
              and clicked(widget) == ["1_1", "2_2"], said)
        widget = Widget(["United States +1", "United Kingdom +44"], shows=lambda text: text.split(" ")[-1])
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_1", "text": "United States +1"})
        check("pick accepts a field that shows a short form of the choice, and says what it shows",
              not failed and said.endswith('the field now shows "+1"'), said)
        times = ["10:00am (0 mins)", "10:30am (30 mins)"]
        widget = Widget(times, in_box=True, shows=lambda text: text.split(" ")[0])
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_1", "text": times[1], "search": "10:30am"})
        check("pick accepts a text box that takes a short form of the choice, the part typed, once its list closed",
              not failed and said == 'picked "10:30am (30 mins)"; the field holds "10:30am"', said)
        widget = Widget(times, takes=False)
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_1", "text": times[1], "search": "10:30am"})
        check("but not while the option list is still open",
              failed and 'holds "10:30am" (read as value; that is only what was typed, and the option list is still '
              'open)' in said, said)
        roles = ["Software Engineer", "Software Engineer II"]
        widget = Widget(roles, in_box=True, shows=lambda text: roles[0])
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_1", "text": roles[1], "search": "Software Eng"})
        check("nor when the text box holds another option the list offered, though its text is part of the choice",
              failed and 'expected "Software Engineer II", but the field holds "Software Engineer" (read as value)'
              in said, said)
        islands = "United States Minor Outlying Islands"
        widget = Widget([islands], in_box=True, shows=lambda text: "United States")
        widget.typed = "United States"
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_1", "text": islands,
                                                "search": "United States Minor"})
        check("nor when it holds again what it held before the pick, saying so",
              failed and 'but the field holds "United States" (read as value); it held that before this pick, so the '
              'pick cannot be confirmed' in said, said)


def pick_fails():
    near = ["East Los Angeles, California, United States", "Los Angeles, California, United States",
            "Los Angeles County, California, United States"]
    with folder() as workdir, mock.patch.object(checked, "time", Clock()):
        queue = lambda widget, *planned: run_queue(widget, 7, list(planned), recorded(workdir))
        widget = Widget(near, in_box=True)
        result = queue(widget, {"tool": "pick", "uid": "1_1", "text": "Los Angeles, Chile", "search": "Los Angeles"},
                       {"tool": "expect", "uid": "1_3", "value": "true"})
        report = text_of(result["content"])
        check("a pick with no exact option fails the queue and says what typing showed",
              report.startswith(steps.STOPPED) and 'no option is exactly "Los Angeles, Chile"' in report
              and 'typing "Los Angeles" showed %s' % ", ".join(json.dumps(text) for text in near) in report, report)
        check("and the steps after it do not run", "; not run: 2 expect" in report, report)
        check("a failed pick leaves no typed text behind to pass for an answer, and closes the list",
              widget.typed == "" and not widget.listed() and "the text box was emptied" in report, report)
        widget = Widget(["Python"], takes=False)
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_1", "text": "Python"})
        check("a pick whose option click takes nothing fails, though the box holds the typed text",
              failed and 'but the field holds "Python" (read as value; that is only what was typed' in said, said)
        check("and the typed text is cleared", widget.typed == "" and said.endswith("the text box was emptied"), said)
        widget = Widget(["Python", "Rust"], elsewhere=["Python"])
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_1", "text": "Python"})
        check("pick chooses in its own dropdown, not an option with the same words elsewhere on the page",
              not failed and clicked(widget) == ["1_1", "2_1"] and said == 'picked "Python"; the field holds "Python"',
              said)
        widget = Widget()
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_7", "text": "90210"})
        check("pick on a field that lists nothing as you type says to fill it, and empties the field",
              failed and "so fill it" in said and widget.fields["1_7"]["read"]["value"] == "", said)
        widget = Widget()
        said, failed = checked.run(widget, 7, {"tool": "pick", "uid": "1_5", "text": "US Citizen"})
        check("pick refuses a native select before clicking or typing into it, so its choice is left alone",
              failed and "element 1_5 is a native select, so nothing was typed" in said
              and tools(widget) == ["evaluate_script"], said)


def expect_values():
    with folder() as workdir, mock.patch.object(checked, "time", Clock()):
        queue = lambda widget, *planned: run_queue(widget, 7, list(planned), recorded(workdir))
        widget = Widget()
        held = [checked.run(widget, 7, {"tool": "expect", "uid": element, "value": value})
                for element, value in (("1_3", "true"), ("1_4", "true"), ("1_5", "Select"), ("1_2", "Joshua Jenkins"))]
        check("expect passes on what a checkbox, a pressed button, a select and a text box hold, as READ_JS reads them",
              not any(failed for _, failed in held), repr(held))
        said, failed = checked.run(widget, 7, {"tool": "expect", "uid": "1_6", "value": "Hispanic or Latino"})
        check("expect does not pass on a value that is only part of what a dropdown shows", failed, said)
        said, failed = checked.run(widget, 7, {"tool": "expect", "uid": "1_6", "value": "White (Not Hispanic or Latino)"})
        check("expect passes on the whole of what a dropdown shows", not failed, said)
        said, failed = checked.run(widget, 7, {"tool": "expect", "uid": "1_2", "value": "Someone Else"})
        check("expect fails on a value the field does not hold, naming what it holds",
              failed and 'expected "Someone Else", but the field holds "Joshua Jenkins"' in said, said)

        widget = Widget()
        report = text_of(queue(widget, {"tool": "click", "uid": "1_12"},
                               {"tool": "expect", "uid": "1_11", "value": "Los Angeles", "timeout": 2})["content"])
        reads = [arguments for tool, arguments in widget.calls if tool == "evaluate_script"]
        check("expect for a value waits until the field holds it, read again as the page changes it",
              "--- 2 expect ok" in report and 'the field holds "Los Angeles"' in report and len(reads) == widget.parse
              and all(read["function"] == checked.READ_JS for read in reads), report)


def fill_refuses():
    for label, found, value, words in (
            ("a disabled box", {"kind": "box", "disabled": True}, "x", "is disabled"),
            ("a read-only box", {"kind": "box", "readonly": True}, "x", "is read-only, and fill would empty it"),
            ("a checkbox given words", {"kind": "toggle"}, "yes", 'with "true" or "false"'),
            ("a select given text none of its options has", {"kind": "select", "options": ["Canada"]}, "Atlantis",
             'no option of the select 1_4 is exactly "Atlantis"'),
            ("a part of a date field", {"kind": "datepart", "type": "date"}, "08",
             "one part of the date field on the Date line above it (fill that line"),
            ("a part of a disabled date field, whose line the snapshot lacks",
             {"kind": "datepart", "type": "date", "disabled": True}, "08", "is disabled"),
            ("a date Chrome would leave empty", {"kind": "date", "type": "date", "takes": False}, "08/01/1957",
             'leaves empty given "08/01/1957"; it takes only a real one as YYYY-MM-DD, like 1957-08-01'),
            ("a time Chrome would leave empty", {"kind": "date", "type": "time", "takes": False}, "2:30 PM",
             "HH:MM on a 24-hour clock"),
            ("a disabled date field", {"kind": "date", "type": "date", "disabled": True, "takes": True},
             "1957-08-01", "is disabled")):
        said = checked._unfillable(found, "1_4", value)
        check("fill refuses %s" % label, said is not None and words in said, repr(said))
    check("fill takes a select's option exactly as labelled, a checkbox's true, and a plain box",
          checked._unfillable({"kind": "select", "options": ["United States"]}, "1_4", "United States") is None
          and checked._unfillable({"kind": "toggle"}, "1_4", "true") is None
          and checked._unfillable({"kind": "box"}, "1_4", "x") is None)
    check("fill takes a date or time field given a value Chrome takes",
          all(checked._unfillable({"kind": "date", "type": kind, "takes": True}, "1_4", "x") is None
              for kind in checked.DATES))
    check("fill refuses a select's option with spacing its label lacks, which chrome-devtools-mcp would not match",
          checked._unfillable({"kind": "select", "options": ["United States"]}, "1_4", " United  States ") is not None)

    with folder() as workdir:
        queue = lambda widget, *planned: run_queue(widget, 7, list(planned), recorded(workdir))
        widget = Widget()
        reports = [text_of(queue(widget, {"tool": "fill", "uid": element, "value": "x"})["content"])
                   for element in ("1_9", "1_10")]
        check("fill refuses a read-only box, which it would empty, and a disabled one, from a read of each, filling neither",
              "element 1_9 is read-only, and fill would empty it, so nothing was filled" in reports[0]
              and "element 1_10 is disabled, so nothing was filled" in reports[1] and "fill" not in tools(widget),
              "\n".join(reports))
        result = queue(widget, {"tool": "fill", "uid": "1_5", "value": "Atlantis"})
        report = text_of(result["content"])
        check("fill refuses a select given text none of its options has",
              report.startswith(steps.STOPPED) and 'no option of the select 1_5 is exactly "Atlantis"' in report
              and "fill" not in tools(widget), report)


def fills_in_a_row():
    with folder() as workdir:
        ok = ([{"type": "text", "text": "Filled"}], False)
        run = [{"tool": "fill", "uid": "1_2", "value": "a"}, {"tool": "fill", "uid": "1_3", "value": "b"},
               {"tool": "fill", "uid": "1_4", "value": "c"}]
        fake = Form([ok, ok, ok, ok])
        report = text_of(run_queue(fake, 7, run + [{"tool": "click", "uid": "1_5"}],
                                   recorded(workdir))["content"])
        check("fills in a row are read in one call, and each text box is filled without a read of its own",
              [tool for tool, _ in fake.calls] == ["evaluate_script", "fill", "fill", "fill", "click"]
              and fake.calls[0][1]["args"] == ["1_2", "1_3", "1_4"]
              and all("--- %d fill ok" % n in report for n in (1, 2, 3)), repr(fake.calls) + report)
        fake = Form([ok], {"1_3": [{"kind": "box", "disabled": True}]})
        result = run_queue(fake, 7, run, recorded(workdir))
        report = text_of(result["content"])
        check("a fill the one read refuses is read again at its own step, and fails when its own read refuses too",
              [tool for tool, _ in fake.calls] == ["evaluate_script", "fill", "evaluate_script", "take_snapshot"]
              and fake.calls[2][1]["args"] == ["1_3"] and report.startswith(steps.STOPPED) and "--- 2 fill FAILED" in report
              and "element 1_3 is disabled" in report and "; not run: 3 fill" in report, repr(fake.calls) + report)
        fake = Form([ok, ok, ok], {"1_3": [{"kind": "box", "disabled": True}, {"kind": "box"}]})
        result = run_queue(fake, 7, run, recorded(workdir))
        check("and is filled when its own read, after the fills before it, passes",
              [tool for tool, _ in fake.calls] == ["evaluate_script", "fill", "evaluate_script", "fill", "fill"]
              and not text_of(result["content"]).startswith(steps.STOPPED), repr(fake.calls))
        fake = Form([ok, ok, ok], {"1_3": [{"kind": "select", "options": ["b"]}]})
        run_queue(fake, 7, run, recorded(workdir))
        check("a fill that is not a text box, and each after it, reads its own element, as filling it may change the rest",
              [tool for tool, _ in fake.calls] == ["evaluate_script", "fill", "evaluate_script", "fill", "evaluate_script",
                                                    "fill"], repr(fake.calls))
        fake = Form([ok, ok, ok], {"1_2": [{"kind": "select", "options": ["a"]}]})
        run_queue(fake, 7, run, recorded(workdir))
        check("a run's first fill is judged by the one read whatever it reads, as that read is as fresh as its own",
              [tool for tool, _ in fake.calls] == ["evaluate_script", "fill", "evaluate_script", "fill", "evaluate_script",
                                                    "fill"], repr(fake.calls))
        fake = FakeDevtools([ok, ok])
        run_queue(fake, 7, run[:2], recorded(workdir))
        check("when the one read fails, each fill reads its own element", [tool for tool, _ in fake.calls] == [
            "evaluate_script", "evaluate_script", "fill", "evaluate_script", "fill"], repr(fake.calls))


GROUPS = (expect_waits, options_read, pick_confirms, pick_fails, expect_values, fill_refuses, fills_in_a_row)
