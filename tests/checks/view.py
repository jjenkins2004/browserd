"""Checks what a view of a snapshot shows, and where the whole of it is saved."""

import contextlib
import os
import re

from browser.steps import steps, view
from checks.steps import folder, recorded, run_queue
from harness import FakeDevtools, check, text_of


SNAPSHOT = """uid=1_0 RootWebArea "Apply" url="https://example.com/apply"
  uid=1_1 generic
    uid=1_2 heading "Your details" level="2"
    uid=1_3 LabelText
      uid=1_4 StaticText "Country"
    uid=1_5 combobox "Country" expandable haspopup="menu" invalid="true" value="United States"
      uid=1_6 option "Canada" selectable value="Canada"
      uid=1_7 option "United States" selectable selected value="United States"
    uid=1_8 textbox "Why us?" multiline value="Line one
Line two"
    uid=1_9 textbox
  uid=2_0 combobox "Clearance" expandable haspopup="listbox"
  uid=2_1 listbox
    uid=2_2 option "Say "yes" here" selectable value="Say "yes" here"
  uid=2_3 image
  uid=2_4 LineBreak "
"
  uid=2_5 StaticText " "
  uid=3_0 combobox "Skills"
    uid=3_1 option "Python" selectable
      uid=3_2 button "Remove Python"
    uid=3_3 searchbox "Search skills"
  uid=3_4 textbox "Cover letter" multiline value="Dear team,
#LI-Remote
I build things."
  uid=3_5 generic"""
REPLY = "Clicked.\n## Latest page snapshot\n" + SNAPSHOT + "\n\n## Console messages\nnone"


@contextlib.contextmanager
def saving():
    with folder() as workdir:
        path = os.path.join(workdir, "001-step1-snapshot.txt")
        yield path, lambda extension: path


def handbook():
    rows, n = [], 1
    for part in range(1, 61):
        rows.append('  uid=1_%d heading "Part %d" level="2"' % (n, part))
        rows.extend('  uid=1_%d StaticText "Row %d of part %d, with some words in it to fill a line"' % (n + k, k, part)
                    for k in range(1, 13))
        n += 13
    big = "## Latest page snapshot\n" + 'uid=1_0 RootWebArea "Handbook" url="https://example.com/"\n' + "\n".join(rows)
    return rows, big


def view_lines():
    with saving() as (path, keep):
        text, missing = view.view(REPLY, keep)
        lines = text.split("\n")
        check("a view keeps what came before and after the snapshot", lines[0] == "Clicked." and lines[-2:] == ["## Console messages", "none"], text)
        check("a view's header names where the whole snapshot is saved", lines[1] == "## Latest page snapshot (view; saved whole to %s)" % path, lines[1])
        check("the whole snapshot is saved there", open(path, encoding="utf-8").read() == SNAPSHOT + "\n")
        check("a view keeps lines with words and controls, drops the rest, and indents by the kept lines it sits under",
              lines[2:-3] == ['uid=1_0 RootWebArea "Apply" url="https://example.com/apply"',
                              '  uid=1_2 heading "Your details" level="2"',
                              '  uid=1_4 StaticText "Country"',
                              '  uid=1_5 combobox "Country" = "United States" invalid="true" (2 options)',
                              '  uid=1_8 textbox "Why us?" multiline value="Line one',
                              'Line two"',
                              '  uid=1_9 textbox',
                              '  uid=2_0 combobox "Clearance" expandable haspopup="listbox"',
                              '  uid=2_1 listbox',
                              '    uid=2_2 option "Say "yes" here" selectable value="Say "yes" here"',
                              '  uid=3_0 combobox "Skills"',
                              '    uid=3_1 option "Python" selectable',
                              '      uid=3_2 button "Remove Python"',
                              '    uid=3_3 searchbox "Search skills"',
                              '  uid=3_4 textbox "Cover letter" multiline value="Dear team,',
                              '#LI-Remote',
                              'I build things."'] and not missing,
              "\n".join(lines))
        text, missing = view.view(REPLY, keep, under="1_5")
        check("a view under a native select lists its options",
              text.split("\n")[2:5] == ['uid=1_5 combobox "Country" expandable haspopup="menu" invalid="true" value="United States"',
                                         '  uid=1_6 option "Canada" selectable value="Canada"',
                                         '  uid=1_7 option "United States" selectable selected value="United States"'], text)
        text, missing = view.view(REPLY, keep, under="2_1", full=True)
        check("full under a uid gives that element's lines as they were written",
              text.split("\n")[1:4] == ["## Latest page snapshot (full under 2_1; saved whole to %s)" % path, "  uid=2_1 listbox",
                                         '    uid=2_2 option "Say "yes" here" selectable value="Say "yes" here"'], text)
        text, missing = view.view(REPLY, keep, full=True)
        check("full gives the whole snapshot", SNAPSHOT + "\n\n## Console" in text and not missing, text)
        text, missing = view.view(REPLY, keep, under="9_9")
        check("a view under a uid the snapshot lacks says so", missing and "(view under 9_9;" in text
              and "no element has uid=9_9" in text, text)
        os.remove(path)
        check("a reply with no snapshot is left alone and saves nothing",
              view.view("Clicked.", keep) == ("Clicked.", False) and not os.path.exists(path))


def view_elements():
    with saving() as (path, keep):
        odd = "\n".join(['uid=1_0 RootWebArea "Odd" url="data:text/html,x"',
                         '  uid=1_1 combobox "Pick "one" required" expandable haspopup="menu" required value="foo" bar baz"',
                         '    uid=1_2 option "foo" bar baz" selectable selected value="foo" bar baz"',
                         '    uid=1_3 option "plain" selectable value="plain"',
                         '  uid=1_4 textbox "Letter" multiline value="hello', '', '## Fake heading', 'more"',
                         '  uid=1_5 StaticText "Last"', '    uid=1_6 InlineTextBox "Last"'])
        text, _ = view.view("## Latest page snapshot\n" + odd, keep)
        check("a collapsed select keeps a name and value holding quotes followed by words",
              'uid=1_1 combobox "Pick "one" required" = "foo" bar baz" required (2 options)' in text, text)
        check("a value's own blank line and ## line do not end the snapshot, in the view or the saved file",
              'uid=1_5 StaticText "Last"' in text and open(path, encoding="utf-8").read() == odd + "\n", text)
        check("a verbose snapshot's InlineTextBox copies of the text above them are left out", "InlineTextBox" not in text, text)
        view.view('## Latest page snapshot\nuid=1_0 RootWebArea "Cut \ud83d"', keep)
        check("a snapshot holding a lone surrogate, as a page's text cut inside an emoji holds, is saved with it escaped",
              open(path, encoding="utf-8").read() == 'uid=1_0 RootWebArea "Cut \\ud83d"\n')
        marked = ('uid=1_0 RootWebArea "M"\n  uid=1_1 combobox "Country" expandable haspopup="menu" value="Canada" '
                  '[selected in the DevTools Elements panel]\n    uid=1_2 option "Canada" selectable selected value="Canada"')
        text, _ = view.view("## Latest page snapshot\n" + marked, keep)
        check("a collapsed select keeps its value when DevTools has it selected", '= "Canada" (1 options)' in text, text)
        dated = "\n".join(['uid=1_0 RootWebArea "D"', '  uid=1_1 StaticText "Birthday"',
                           '  uid=1_2 Date "Birthday" value="1957-08-01"',
                           '    uid=1_3 spinbutton "Month Month" value="8" valuemax="12" valuemin="1" valuetext=""',
                           '    uid=1_4 StaticText "/"',
                           '    uid=1_5 button "Show date picker Show date picker" haspopup="menu"',
                           '  uid=1_6 InputTime "Start"', '    uid=1_7 spinbutton "Hours Hours" value="0"',
                           '  uid=1_8 DateTime "Month"', '    uid=1_9 spinbutton "Year Year" value="0"'])
        text, _ = view.view("## Latest page snapshot\n" + dated, keep)
        check("a date, time or month field is one line in a view, its parts and picker button left out",
              text.split("\n")[1:] == ['uid=1_0 RootWebArea "D"', '  uid=1_1 StaticText "Birthday"',
                                       '  uid=1_2 Date "Birthday" value="1957-08-01"', '  uid=1_6 InputTime "Start"',
                                       '  uid=1_8 DateTime "Month"'], text)
        text, _ = view.view("## Latest page snapshot\n" + dated, keep, under="1_2")
        check("and a view under its uid shows its parts", 'uid=1_3 spinbutton "Month Month"' in text, text)
        words = "\n".join(['uid=5_0 RootWebArea "Deck"', '  uid=5_1 StaticText "Project"', '  uid=5_2 StaticText "objective"',
                           '  uid=5_3 StaticText "Lorem"', '  uid=5_4 StaticText " "', '  uid=5_5 StaticText "ipsum"',
                           '  uid=5_9 StaticText "Size"', '  uid=5_10 StaticText "Width"', '  uid=5_11 StaticText "bold" description="b"',
                           '  uid=5_12 button "Next"', '  uid=5_13 StaticText "Two words"', '  uid=5_14 StaticText "a"',
                           '  uid=5_15 StaticText "b"', '  uid=5_16 StaticText "c"'])
        text, _ = view.view("## Latest page snapshot\n" + words, keep)
        check("three or more one-word lines whose uids count up are one line; a blank, a gap, two words, an attribute end one",
              text.split("\n")[2:] == ['  uid=5_1..3 StaticText "Project objective Lorem"', '  uid=5_5 StaticText "ipsum"',
                                        '  uid=5_9 StaticText "Size"', '  uid=5_10 StaticText "Width"',
                                        '  uid=5_11 StaticText "bold" description="b"', '  uid=5_12 button "Next"',
                                        '  uid=5_13 StaticText "Two words"', '  uid=5_14..16 StaticText "a b c"'], text)


def view_cut():
    rows, big = handbook()
    with saving() as (_, keep):
        text, missing = view.view(big, keep)
        shown = text.split("\n--- cut: ")[0]
        note = text.split("\n--- cut: ")[1] if "\n--- cut: " in text else ""
        last = re.findall(r"uid=(1_\d+)", shown)[-1]
        check("a view over VIEW_MOST is cut at a line, its first line not counted",
              not missing and len("\n".join(shown.split("\n")[2:])) <= view.VIEW_MOST and shown.endswith('"'), len(shown))
        check("and its note says how many lines are left, the call to read on, and names the first HEADINGS_MOST headings "
              "below the cut, counting the rest",
              note.startswith("%d more lines below. Read on with take_snapshot {\"after\": \"%s\"}, or from a heading" % (
                  len(rows) + 1 - len(shown.split("\n")) + 1, last))
              and [line for line in note.split("\n") if ' heading "Part ' in line][0] == 'uid=1_144 heading "Part 12" level="2"'
              and len([line for line in note.split("\n") if ' heading "Part ' in line]) == view.HEADINGS_MOST
              and note.endswith("(and 9 more headings)"), note[:300])
        text, missing = view.view(big, keep, after=last)
        check("after reads on from the line after that uid, with its own cut",
              not missing and "after %s" % last in text.split("\n")[0]
              and text.split("\n")[1].startswith("  uid=1_%d " % (int(last.split("_")[1]) + 1)) and "--- cut: " in text,
              text[:300])
        text, _ = view.view(big, keep, find="Row")
        check("the call to read on keeps the view's own options", '{"find": "Row", "after": "1_' in text, text[-400:])
        rooted = big.replace('url="https://example.com/"', 'url="data:text/html,%s"' % ("x" * 12000))
        text, _ = view.view(rooted, keep)
        check("a long first line, like a data: page's url, does not eat the view",
              text.split("\n")[1].startswith('uid=1_0 RootWebArea') and len(text.split("\n--- cut: ")[0]) > 12000 + 9000, len(text))
        text, _ = view.view(big, keep, find=r"^\s*uid=\S+ heading")
        check("a view within VIEW_MOST, like a find's, is not cut", "--- cut: " not in text and text.count(" heading ") == 60, text[:200])
        text, _ = view.view(big, keep, find="heading|Row [123] of")
        shown, note = text.split("\n--- cut: ")
        check("a cut find view's note counts the lines it left below, not the lines saying what find left out", int(
            note.split(" ")[0]) + sum(1 for line in shown.split("\n")[1:] if " uid=" in line) == 240, note[:80])


def view_after():
    with saving() as (_, keep):
        runs = "## Latest page snapshot\n" + "\n".join(['uid=1_0 RootWebArea "Words"', '  uid=1_1 heading "Top" level="1"'] + [
            '  uid=1_%d StaticText "w%d"' % (k, k) for k in range(2, 7)] + ['  uid=1_7 StaticText "End of the words"'])
        text, missing = view.view(runs, keep, after="1_4")
        check("after takes any uid of the snapshot, one folded into a run of words included",
              not missing and text.split("\n")[1:] == ['  uid=1_7 StaticText "End of the words"'], text)
        text, missing = view.view(runs, keep, after="3_4")
        check("an after uid the snapshot lacks fails the step, saying so",
              missing and text.endswith("no element has uid=3_4 in this snapshot"), text)
        mixed = "## Latest page snapshot\n" + "\n".join(['uid=1_0 RootWebArea "Feed"', '  uid=1_1 StaticText "Old post"',
                                                         '  uid=2_7 StaticText "New post"', '  uid=1_2 StaticText "Footer"'])
        text, missing = view.view(mixed, keep, after="1_1")
        check("after goes by place, as a snapshot taken after the page changed mixes 1_x and 2_x uids",
              not missing and text.split("\n")[1:] == ['  uid=2_7 StaticText "New post"', '  uid=1_2 StaticText "Footer"'], text)


def view_urls():
    with saving() as (path, keep):
        hotels = "https://www.google.com/travel/search?q=" + "h" * 300
        linked = "\n".join(['uid=1_0 RootWebArea "Hotels" url="%s"' % hotels,
                            '  uid=1_1 link "Hotel Lux" description="4 stars" url="%s"' % hotels,
                            '  uid=1_2 link "Ad" url="https://www.google.com/aclk#%s"' % ("a" * 300),
                            '  uid=1_3 link "10-K" url="https://www.sec.gov/Archives/edgar/data/1341439/orcl-20250531.htm?x=1"',
                            '  uid=1_4 link "Deck" url="https://docs.google.com/presentation/d/%s/edit"' % ("d" * 300),
                            '  uid=1_5 Iframe', '    uid=1_6 RootWebArea url="%s"' % hotels])
        text, _ = view.view("## Latest page snapshot\n" + linked, keep)
        check("a view cuts a url over URL_MOST characters after its scheme, host and path, at its ? or #; a shorter one, one "
              "with no query or fragment, and the page's own stay whole, while a frame's is cut",
              text.split("\n")[2:] == [
                  '  uid=1_1 link "Hotel Lux" description="4 stars" url="https://www.google.com/travel/search?…"',
                  '  uid=1_2 link "Ad" url="https://www.google.com/aclk#…"',
                  '  uid=1_3 link "10-K" url="https://www.sec.gov/Archives/edgar/data/1341439/orcl-20250531.htm?x=1"',
                  '  uid=1_4 link "Deck" url="https://docs.google.com/presentation/d/%s/edit"' % ("d" * 300),
                  '  uid=1_6 RootWebArea url="https://www.google.com/travel/search?…"']
              and text.split("\n")[1] == 'uid=1_0 RootWebArea "Hotels" url="%s"' % hotels
              and open(path, encoding="utf-8").read() == linked + "\n", text)
        text, _ = view.view("## Latest page snapshot\n" + linked, keep, find="q=hhh")
        check("find matches a url whole, the part a view cuts included, and shows the line cut",
              text.split("\n")[1:] == ['uid=1_0 RootWebArea "Hotels" url="%s"' % hotels,
                                       '  uid=1_1 link "Hotel Lux" description="4 stars" url="https://www.google.com/travel/search?…"',
                                       '  (3 lines left out by find)',
                                       '  uid=1_6 RootWebArea url="https://www.google.com/travel/search?…"'], text)
        text, _ = view.view("## Latest page snapshot\n" + linked, keep, full=True)
        check("and full: true keeps every url whole", text.count(hotels) == 3 and "…" not in text, text)


def view_find():
    _, big = handbook()
    with saving() as (path, keep):
        text, _ = view.view(REPLY, keep, find="country|WHY")
        check("find keeps only the view lines its regex matches, ignoring case, and says how many",
              text.split("\n")[1:6] == ['## Latest page snapshot (view, lines matching "country|WHY": 3 of 14; saved whole to %s)' % path,
                                         '  uid=1_4 StaticText "Country"',
                                         '  uid=1_5 combobox "Country" = "United States" invalid="true" (2 options)',
                                         '  uid=1_8 textbox "Why us?" multiline value="Line one', 'Line two"'], text)
        role = "## Latest page snapshot\n" + "\n".join([
            'uid=1_0 RootWebArea "SYSTEM_PROMPT.txt"', '  uid=1_1 StaticText "You are a helpful agent."',
            '  uid=1_2 StaticText "<ROLE>"', '  uid=1_3 StaticText "Your primary role is to assist users."',
            '  uid=1_4 StaticText "* If the user asks a question, just answer it."', '  uid=1_5 StaticText "</ROLE>"',
            '  uid=1_6 StaticText "Take care."'])
        text, _ = view.view(role, keep, find="ROLE")
        check("between two lines find matches, a line says how many it left out there; none before the first or after "
              "the last", text.split("\n")[1:] == ['  uid=1_2 StaticText "<ROLE>"',
                                                   '  uid=1_3 StaticText "Your primary role is to assist users."',
                                                   '  (1 line left out by find)', '  uid=1_5 StaticText "</ROLE>"'], text)
        text, _ = view.view(big, keep, find=r"^\s*uid=\S+ heading", after="1_14")
        check("and after keeps those lines, still none before the first match", text.split("\n")[1:4] == [
            '  uid=1_27 heading "Part 3" level="2"', '  (12 lines left out by find)', '  uid=1_40 heading "Part 4" level="2"'],
              text[:300])


def view_in_a_queue():
    with folder() as workdir:
        fake = FakeDevtools([([{"type": "text", "text": "## Latest page snapshot\n" + 'uid=1_0 RootWebArea "P"\n  uid=1_1 textbox "Notes" multiline value="a\n## Pages\nb"'}], False)])
        report = text_of(run_queue(fake, 3, [{"tool": "take_snapshot"}], recorded(workdir))["content"])
        check("a value's own ## Pages line inside a snapshot is kept", "## Pages" in report, report)
        fake = FakeDevtools([([{"type": "text", "text": "## Latest page snapshot\n" + SNAPSHOT}], False)])
        report = text_of(run_queue(fake, 3, [{"tool": "take_snapshot", "under": "2_1", "full": False, "verbose": True}],
                                   recorded(workdir))["content"])
        check("take_snapshot's under and full are not sent on to chrome-devtools-mcp", fake.calls == [("take_snapshot", {"verbose": True, "pageId": 3})],
              repr(fake.calls))
        found = re.search(r"\(view under 2_1; saved whole to (\S+)\)", report)
        check("and its reply comes back as a view, the whole snapshot saved in a new file in the outputs folder",
              found is not None and os.path.dirname(found.group(1)) == workdir and found.group(1).endswith(".txt")
              and "uid=2_0" in open(found.group(1), encoding="utf-8").read() and "uid=2_0" not in report, report)
        fake = FakeDevtools([([{"type": "text", "text": "## Latest page snapshot\n" + SNAPSHOT}], False)])
        report = text_of(run_queue(fake, 3, [{"tool": "take_snapshot", "under": "9_9"}, {"tool": "click", "uid": "1_9"}],
                                   recorded(workdir))["content"])
        check("a take_snapshot under a uid it does not find fails the queue", "--- 1 take_snapshot FAILED" in report
              and "; not run: 2 click" in report, report)


GROUPS = (view_lines, view_elements, view_cut, view_after, view_urls, view_find, view_in_a_queue)
