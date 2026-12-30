"""Checks the control a step given a name acts on, waits for, or will not guess between."""

import contextlib
import json
from unittest import mock

from browser.steps import checked, hit, names, steps, view
from checks.steps import folder, recorded, run_queue
from harness import Clock, FakeDevtools, check, text_of


MENU = """uid=1_0 RootWebArea "Deck"
  uid=1_1 menubar
    uid=1_2 menuitem "Format"
    uid=1_3 menuitem "Insert"
  uid=2_0 menu
    uid=2_1 menuitem "Table b ►"
      uid=2_2 StaticText "Table b ►"
    uid=2_3 menuitem "Image i ►"
    uid=2_4 menuitem "Format options"
  uid=2_5 button "Insert Image"
  uid=2_6 button "New slide (Ctrl+M)"
  uid=2_7 menuitem "New slide n Ctrl+M"
  uid=2_8 heading "Tables"
  uid=2_9 textbox "Width" value="5\""""
DIALOG = """uid=1_0 RootWebArea "Deck"
  uid=1_1 button "Copy"
  uid=3_0 dialog "Share"
    uid=3_1 heading "Share"
    uid=3_2 button "Copy link"
    uid=3_3 button "Copy image\""""


class Named(FakeDevtools):
    def __init__(self, answers, snapshots):
        super().__init__(answers)
        self.snapshots = list(snapshots)

    def text(self, tool, arguments, wait=None):
        self.calls.append((tool, arguments))
        if tool == "evaluate_script":
            return "```json\n%s\n```" % json.dumps([{"kind": "box"}] * len(arguments["args"])
                                                   if arguments["args"][1:] else {"kind": "box"})
        return view.SNAPSHOT + "\n" + (self.snapshots.pop(0) if self.snapshots[1:] else self.snapshots[0])


@contextlib.contextmanager
def queueing():
    clock = Clock()
    with folder() as workdir, mock.patch.object(steps, "time", clock), mock.patch.object(checked, "time", clock):
        def run(planned, snapshots, answers=1):
            fake = Named([([{"type": "text", "text": "Successfully clicked on the element"}], False)] * answers,
                         snapshots)
            report = text_of(run_queue(fake, 7, planned, recorded(workdir))["content"])
            return fake, report

        yield run, clock


def names_ranked():
    check("a name is ranked by where its words sit: all of the name, its start, or further in",
          [hit.fit("Format", "format"), hit.fit("Table b ►", "Table"), hit.fit("Insert Image", "Image"),
           hit.fit("Insert", "Ins"), hit.fit("+ New", "+")] == [0, 1, 2, None, 1])
    check("a word that only begins a longer one is no exact fit, so Comment fits \"Comment\" before \"Comments\"",
          [hit.fit("Comment", "Comment"), hit.fit("Comments", "Comment"), hit.fit("Format", "Form")] == [0, 1, 1])


def names_found():
    with queueing() as (run, _):
        fake, report = run([{"tool": "click", "name": "Table"}], ['uid=1_0 RootWebArea "Deck"', MENU])
        check("a click by name waits for a snapshot to show its control, then clicks that control's uid",
              [call for call in fake.calls if call[0] == "click"] == [("click", {"uid": "2_1", "pageId": 7})]
              and [tool for tool, _ in fake.calls].count("take_snapshot") == 2, repr(fake.calls))
        check("and its line says which control the name fit, not text inside it",
              'name "Table" is uid=2_1 menuitem "Table b ►"\nSuccessfully clicked' in report
              and "--- 1 click ok" in report, report)
        for name, uid_ in (("Format options", "2_4"), ("Image", "2_3")):
            fake, report = run([{"tool": "click", "name": name}], [MENU])
            check("a name that is a control's whole name, or else begins it, fits best: %s" % name,
                  ("click", {"uid": uid_, "pageId": 7}) in fake.calls, repr(fake.calls))
        fake, report = run([{"tool": "click", "name": "Copy"}], [
            'uid=1_0 RootWebArea "Deck"\n  uid=1_1 StaticText "$ id\nuid=1000(josh) gid=1000(josh)"\n'
            '  uid=1_2 button "Copy"'])
        check("a line in a name that only looks like an element's, as a terminal's id output, breaks no name step",
              ("click", {"uid": "1_2", "pageId": 7}) in fake.calls, repr(fake.calls))
        fake, report = run([{"tool": "fill", "uid": "1_9", "value": "a"}, {"tool": "fill", "name": "Width", "value": "9"},
                            {"tool": "fill", "uid": "1_8", "value": "b"}], [MENU], answers=3)
        check("a fill by name joins no run of fills: it reads its own element once its uid is found, and fills that uid",
              fake.calls == [("evaluate_script", fake.calls[0][1]), ("fill", {"uid": "1_9", "value": "a", "pageId": 7}),
                             ("take_snapshot", {"pageId": 7}), ("evaluate_script", fake.calls[3][1]),
                             ("fill", {"uid": "2_9", "value": "9", "pageId": 7}), ("evaluate_script", fake.calls[5][1]),
                             ("fill", {"uid": "1_8", "value": "b", "pageId": 7})]
              and [fake.calls[at][1]["args"] for at in (0, 3, 5)] == [["1_9"], ["2_9"], ["1_8"]], repr(fake.calls))


def names_over_the_page():
    with queueing() as (run, _):
        fake, report = run([{"tool": "click", "name": "Format"}], [MENU])
        check("a control in an open menu whose name begins with a name wins over a page control whose name is it",
              ("click", {"uid": "2_4", "pageId": 7}) in fake.calls, repr(fake.calls))
        fake, report = run([{"tool": "click", "name": "Insert"}], [MENU])
        check("a name no control in the open menu carries is ranked among the page's: \"Insert\" before "
              "\"Insert Image\"", ("click", {"uid": "1_3", "pageId": 7}) in fake.calls, repr(fake.calls))
        fake, report = run([{"tool": "click", "name": "Copy"}], [
            'uid=1_0 RootWebArea "Deck"\n  uid=1_1 button "Copy"\n  uid=1_2 dialog "Share"\n    uid=1_3 button "Copy link"'])
        check("but a dialog there since the page's first snapshot, its uid of the root's, is part of the page: a page "
              "control that fits better wins", ("click", {"uid": "1_1", "pageId": 7}) in fake.calls, repr(fake.calls))
        renumbered = ('uid=1_0 RootWebArea "Deck"\n  uid=5_0 navigation\n    uid=5_1 menu\n'
                      '      uid=5_2 menuitem "Text box t"\n  uid=5_3 button "Text box"')
        fake, report = run([{"tool": "click", "name": "Text box"}], [renumbered])
        check("so is a page menu that came back under a new number once a modal dialog closed: the page control whose "
              "name is the name wins", ("click", {"uid": "5_3", "pageId": 7}) in fake.calls, repr(fake.calls))
        fake, report = run([{"tool": "click", "name": "Text box"}],
                           [renumbered + '\n  uid=6_0 menu\n    uid=6_1 menuitem "Text box x"'])
        check("while a menu opened after that is still an open one, and its item wins",
              ("click", {"uid": "6_1", "pageId": 7}) in fake.calls, repr(fake.calls))


def names_tied():
    with queueing() as (run, _):
        fake, report = run([{"tool": "click", "name": "New slide"}, {"tool": "click", "uid": "1_3"}], [MENU])
        check("controls that fit equally well are never guessed between: the step fails, listing them with their uids",
              report.startswith(steps.STOPPED) and not [call for call in fake.calls if call[0] == "click"]
              and '2 controls fit name "New slide" equally well: uid=2_6 button "New slide (Ctrl+M)", '
                  'uid=2_7 menuitem "New slide n Ctrl+M". Give its uid' in report, report)
        nested = ('uid=1_0 RootWebArea "Deck"\n  uid=1_1 toolbar\n    uid=1_2 combobox "Font size" expandable '
                  'haspopup="listbox"\n      uid=1_3 textbox "Font size" value="18"')
        fake, report = run([{"tool": "click", "name": "Font size"}], [nested])
        check("of a combobox and the text box inside it that fit equally well, the text box is acted on",
              ("click", {"uid": "1_3", "pageId": 7}) in fake.calls and "--- 1 click ok" in report, report)
        fake, report = run([{"tool": "click", "name": "Font size"}], [nested + '\n  uid=1_4 button "Font size"'])
        check("but with a third beside them that fits as well, the step fails, listing the text box and the third",
              "--- 1 click FAILED" in report and '2 controls fit name "Font size" equally well: uid=1_3 textbox '
                                                '"Font size", uid=1_4 button "Font size"' in report, report)
        for label, snapshot, listed in (
                ("a native select and its placeholder option of the same name", 'uid=1_0 RootWebArea "Signup"\n'
                 '  uid=1_1 combobox "Month" expandable haspopup="menu" value="Month"\n'
                 '    uid=1_2 option "Month" selectable selected value="Month"\n'
                 '    uid=1_3 option "January" selectable value="January"', ("1_1", "1_2")),
                ("a treeitem and one of the same name inside it", 'uid=1_0 RootWebArea "Repo"\n'
                 '  uid=1_1 tree "Files"\n    uid=1_2 treeitem "Month" expandable expanded\n      uid=1_3 group\n'
                 '        uid=1_4 treeitem "Month" expandable', ("1_2", "1_4"))):
            fake, report = run([{"tool": "click", "name": "Month"}], [snapshot])
            check("controls that fit equally well, nested any other way, still fail as a tie: %s" % label,
                  "--- 1 click FAILED" in report and '2 controls fit name "Month" equally '
                  'well: uid=%s ' % listed[0] in report and ', uid=%s ' % listed[1] in report, report)
        fake, report = run([{"tool": "click", "name": "Copy"}], [DIALOG])
        check("and neither are two in an open dialog, though a page control's name is the name; the failure, "
              "already about the dialog, does not name it again",
              "--- 1 click FAILED" in report and '2 controls fit name "Copy" equally well: uid=3_2 button "Copy link", '
                                                'uid=3_3 button "Copy image"' in report
              and "Open over the page" not in report, report)


def names_waited_for():
    with queueing() as (run, clock):
        fake, report = run([{"tool": "click", "name": "Image"}], ['uid=1_0 RootWebArea "Deck"\n  uid=2_5 button "Insert Image"',
                                                                 MENU])
        check("a control that only carries a name's words further in does not win while the one that begins with "
              "them is still opening", ("click", {"uid": "2_3", "pageId": 7}) in fake.calls, repr(fake.calls))
        layout = 'uid=1_0 RootWebArea "Deck"\n  uid=1_1 button "Apply layout"'
        began = clock.now
        fake, report = run([{"tool": "click", "name": "Layout"}], [layout])
        check("but on a page that has stayed unchanged NAME_STILL, well before NAME_WAIT, it is clicked",
              ("click", {"uid": "1_1", "pageId": 7}) in fake.calls
              and names.NAME_STILL <= clock.now - began < names.NAME_STILL + 1, report)
        fake, report = run([{"tool": "click", "name": "Layout"}],
                           [layout, layout, layout + '\n  uid=2_0 menu\n    uid=2_1 menuitem "Layout"'])
        check("unless a menu holding a better fit opens after a pause shorter than NAME_STILL",
              [call for call in fake.calls if call[0] == "click"] == [("click", {"uid": "2_1", "pageId": 7})],
              repr(fake.calls))
        began = clock.now
        fake, report = run([{"tool": "click", "name": "Tables"}], [MENU])
        check("a name only a line that is no control carries fails once the page has stayed unchanged NAME_STILL, "
              "well before NAME_WAIT, naming that line",
              "--- 1 click FAILED" in report and 'no control\'s name carries the words of name "Tables"' in report
              and 'not controls: uid=2_8 heading "Tables"' in report
              and names.NAME_STILL <= clock.now - began < names.NAME_STILL + 1, report)
        check("and its failure names the menu open over the page, with its controls",
              'to see the names. Open over the page: uid=2_0 menu, holding uid=2_1 menuitem "Table b ►", '
              'uid=2_3 menuitem "Image i ►", uid=2_4 menuitem "Format options"\n' in report, report)
        began = clock.now
        ticking = ['uid=1_0 RootWebArea "Deck"\n  uid=1_1 StaticText "12:00:%02d"' % second for second in range(60)]
        fake, report = run([{"tool": "click", "name": "Tables"}], ticking)
        check("while on a page that keeps changing, as a clock does, it waits NAME_WAIT out",
              "--- 1 click FAILED" in report and names.NAME_WAIT <= clock.now - began < names.NAME_WAIT + 1, report)
        base = 'uid=1_0 RootWebArea "Deck"\n  uid=1_1 button "Insert"'
        fake, report = run([{"tool": "click", "name": "Upload"}],
                           [base, base, base + '\n  uid=2_0 dialog "Insert image"\n    uid=2_1 button "Upload"'])
        check("a dialog that opens after a pause shorter than NAME_STILL, the page unchanged till then, is waited "
              "for",
              ("click", {"uid": "2_1", "pageId": 7}) in fake.calls, report)


def names_failed_under_a_dialog():
    with queueing() as (run, _):
        problem = ('uid=2_0 RootWebArea "Capex - Google Sheets"\n  uid=2_77 generic atomic live="assertive"\n'
                   '    uid=2_78 StaticText "To enable screen reader support, press Ctrl+Alt+Z"\n'
                   '  uid=18_0 alertdialog "There was a problem" description="The name given to this range is '
                   'invalid." focusable focused\n    uid=18_1 heading "There was a problem" level="2"\n'
                   '    uid=18_2 button "Close"\n'
                   '    uid=18_3 StaticText "The name given to this range is invalid."\n    uid=18_4 button "OK"')
        fake, report = run([{"tool": "click", "name": "Insert chart"}], [problem])
        check("a name that fits nothing while a dialog is open fails naming the dialog, its message and controls",
              "--- 1 click FAILED" in report and '. Open over the page: uid=18_0 alertdialog "There was a problem" '
              'description="The name given to this range is invalid.", holding uid=18_2 button "Close", uid=18_4 '
              'button "OK"\n' in report, report)
        fake, report = run([{"tool": "click", "name": "Insert chart"}], [
            'uid=1_0 RootWebArea "Deck"\n  uid=1_1 dialog modal\n    uid=1_2 StaticText "Saved"\n'
            '    uid=1_3 button "Close" focusable focused'])
        check("and so does a native modal dialog, which hides the whole page, so it is the oldest element left",
              '. Open over the page: uid=1_1 dialog, holding uid=1_3 button "Close"\n' in report, report)


def names_disabled():
    with queueing() as (run, clock):
        began = clock.now
        imports = 'uid=1_0 RootWebArea "Deck"\n  uid=1_1 button "Import" disableable%s\n  uid=1_2 button "Cancel"'
        fake, report = run([{"tool": "click", "name": "Import"}], [imports % " disabled"])
        check("a name that fits a disabled control fails once the page is still, saying so, and never clicks it",
              "--- 1 click FAILED" in report and not [call for call in fake.calls if call[0] == "click"]
              and 'name "Import" is uid=1_1 button "Import", which is disabled: do first what enables it' in report
              and names.NAME_STILL <= clock.now - began < names.NAME_STILL + 1, report)
        fake, report = run([{"tool": "click", "name": "Import"}], [imports % " disabled", imports % ""])
        check("but one the page enables while it changes is clicked",
              ("click", {"uid": "1_1", "pageId": 7}) in fake.calls and "--- 1 click ok" in report, report)
        saves = 'uid=1_0 RootWebArea "Form"\n  uid=1_1 button "Save" disableable%s\n  uid=1_2 link "Save as copy"'
        fake, report = run([{"tool": "click", "name": "Save"}], [saves % " disabled", saves % ""])
        check("as is a disabled best fit beside an enabled weaker one, which does not end the wait",
              [call for call in fake.calls if call[0] == "click"] == [("click", {"uid": "1_1", "pageId": 7})],
              report)
        began = clock.now
        fake, report = run([{"tool": "click", "name": "Import"}],
                           [(imports % " disabled") + '\n  uid=1_3 link "Help on Import"'])
        check("and on a still page a disabled best fit fails once NAME_STILL passes, though a weaker fit is "
              "enabled",
              "which is disabled" in report and not [call for call in fake.calls if call[0] == "click"]
              and clock.now - began < names.NAME_STILL + 1, report)


def names_by_value():
    with queueing() as (run, _):
        title = 'uid=1_0 RootWebArea "Deck"\n  uid=1_1 textbox "Rename" value="Untitled presentation"'
        fake, report = run([{"tool": "click", "name": "Untitled presentation"}], [title])
        check("a name no control's name carries fits a text box whose value it is, and the line says so",
              ("click", {"uid": "1_1", "pageId": 7}) in fake.calls
              and 'name "Untitled presentation" fits the value of uid=1_1 textbox "Rename" '
                  'value="Untitled presentation"\nSuccessfully clicked' in report, report)
        fake, report = run([{"tool": "click", "name": "Untitled presentation"}],
                           [title + '\n  uid=1_2 link "Untitled presentation - Google Slides"'])
        check("though a control whose name only begins with it wins over a value that is it",
              ("click", {"uid": "1_2", "pageId": 7}) in fake.calls, repr(fake.calls))
        fake, report = run([{"tool": "click", "name": "presentation"}], [title])
        check("and a value that carries a name only further in, as an editor's long value does, is no fit",
              "--- 1 click FAILED" in report and 'no control\'s name carries' in report, report)
        fake, report = run([{"tool": "click", "name": "Untitled"}],
                           [title + '\n  uid=1_2 searchbox "Find" value="Untitled"'])
        check("value fits are ranked as names are, the one that is the name's words first",
              ("click", {"uid": "1_2", "pageId": 7}) in fake.calls, repr(fake.calls))
        fake, report = run([{"tool": "click", "name": "Untitled"}],
                           [title + '\n  uid=1_2 searchbox "Find" value="Untitled presentation"'])
        check("and two that fit equally well fail as a tie, listing their values",
              "--- 1 click FAILED" in report and '2 controls fit name "Untitled" equally well: uid=1_1 textbox '
              '"Rename" value="Untitled presentation", uid=1_2 searchbox "Find" value="Untitled presentation". '
              "Give its uid, or more of its value's words" in report, report)


GROUPS = (names_ranked, names_found, names_over_the_page, names_tied, names_waited_for, names_failed_under_a_dialog,
          names_disabled, names_by_value)
