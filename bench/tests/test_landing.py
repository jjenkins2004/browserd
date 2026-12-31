import itertools
import json
import os
import tempfile
import typing
import unittest
from pathlib import Path
from unittest import mock

import landing
import manifest
import paths
from tests import pretend


class Entry(typing.NamedTuple):
    url: str
    type: str = "Document"
    status: int = 200
    body: bytes = b"<title>Shoes</title>"


class Case(unittest.TestCase):
    def setUp(self):
        self.data = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for target, name, value in (
                (landing, "LANDINGS", self.data / "landing"), (paths, "INVALID", self.data / "_invalid"),
                (manifest, "RECORDINGS", self.data / "recordings"),
                (landing, "machine", pretend.machine(replace=os.replace))):
            self.enterContext(mock.patch.object(target, name, value))

    def record(self, token, *entries, clock="{}"):
        folder = landing.start("shop-filter-04", token)
        (folder / "bodies").mkdir()
        lines = []
        for number, entry in enumerate(entries):
            name = "%s-%d" % (token, number)
            (folder / "bodies" / name).write_bytes(entry.body)
            lines.append(json.dumps(entry._asdict() | {"body": name}) + "\n")
        (folder / "entries.jsonl").write_text("".join(lines), encoding="utf-8")
        if not (folder / "clock.json").exists():
            (folder / "clock.json").write_text(clock, encoding="utf-8")
        return folder


class Walls(Case):
    tokens = map(str, itertools.count())  # one again within a millisecond would be set aside under the same name

    def found(self, entry):
        return landing.walls(self.record(next(self.tokens), entry), ["shop.com"])

    def test_a_page_or_data_call_that_is_a_bot_check_a_sign_in_or_a_refusal_is_a_wall(self):
        for page in (Entry("https://shop.com/", body=b"<title>Just a moment</title><script>window._cf_chl_opt"),
                     Entry("https://shop.com/", body=b"<title> Robot or human?</title>"),
                     Entry("https://www.shop.com/ap/signin"), Entry("https://shop.com/checkpoint/continue"),
                     Entry("https://shop.com/shoes", status=403),
                     Entry("https://shop.com/api/items", "XHR", 412, b'{"blockScript":"/x.js"}')):
            with self.subTest(page):
                self.assertEqual(len(self.found(page)), 1)

    def test_what_a_site_does_in_normal_use_is_no_wall(self):
        for page in (Entry("https://shop.com/shoes"),
                     Entry("https://shop.com/signin", status=302),  # comes straight back signed in
                     Entry("https://shop.com/model", status=401),
                     Entry("https://shop.com/api/login", "XHR", 403),
                     Entry("https://shop.com/listing/update-cookie-search", "XHR", 403, b"_cf_chl_opt"),
                     Entry("https://shop.com/pixel", "Image", 403),
                     Entry("https://notshop.com/ads", status=403)):
            with self.subTest(page):
                self.assertEqual(self.found(page), [])

    def test_a_line_still_being_written_is_passed_over(self):
        folder = self.record("one", Entry("https://shop.com/", status=403))
        with (folder / "entries.jsonl").open("a", encoding="utf-8") as entries:
            entries.write('{"url": "https://sh')
        self.assertEqual(len(landing.walls(folder, ["shop.com"])), 1)


class Adding(Case):
    def test_what_was_recorded_joins_the_tasks_recording_after_what_that_holds(self):
        self.record("one", Entry("https://shop.com/1", body=b"1"), clock='{"anchor": 1}')
        landing.add("shop-filter-04", "one")
        folder = self.record("two", Entry("https://shop.com/2", body=b"2"), clock='{"anchor": 2}')
        self.assertEqual(json.loads((folder / "clock.json").read_text()), {"anchor": 1})  # the recording's
        landing.add("shop-filter-04", "two")
        recording = manifest.RECORDINGS / "shop-filter-04"
        entries = [json.loads(line) for line in (recording / "entries.jsonl").read_text().splitlines()]
        self.assertEqual([(entry["url"], (recording / "bodies" / entry["body"]).read_bytes()) for entry in entries],
                         [("https://shop.com/1", b"1"), ("https://shop.com/2", b"2")])
        self.assertEqual(landing.landed("shop-filter-04"), ["one", "two"])
        self.assertFalse(folder.exists())

    def test_adding_that_was_stopped_can_be_done_again(self):
        self.record("one", Entry("https://shop.com/1"), Entry("https://shop.com/2"))
        with (mock.patch.object(os, "link", side_effect=[mock.DEFAULT, KeyboardInterrupt], wraps=os.link),
              self.assertRaises(KeyboardInterrupt)):
            landing.add("shop-filter-04", "one")
        self.assertEqual(landing.landed("shop-filter-04"), [])
        landing.add("shop-filter-04", "one")
        self.assertEqual(len(list((manifest.RECORDINGS / "shop-filter-04" / "bodies").iterdir())), 2)


class SettingAside(Case):
    def test_an_earlier_attempt_that_was_cut_off_goes_and_nothing_of_it_is_lost(self):
        self.record("one", Entry("https://shop.com/1"))
        self.assertEqual(list(landing.start("shop-filter-04", "one").iterdir()), [])
        [aside] = paths.INVALID.iterdir()
        self.assertEqual((aside / "why.txt").read_text(), "cut off before it was checked\n")
        self.assertTrue((aside / "one" / "entries.jsonl").exists())

    def test_a_reason_cut_in_the_middle_of_a_character_is_kept_and_a_missing_file_passed_over(self):
        aside = landing.set_aside("shop-filter-04-r1", "it said \ud83d", self.data / "gone.part")
        self.assertEqual((aside / "why.txt").read_text(), "it said ?\n")
