"""matching.py, on small recordings written for each test."""
import json
import tempfile
import unittest
import urllib.parse
from pathlib import Path

import matching

SHOP = "https://www.shop.com/"


class OnARecording(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        (self.folder / "bodies").mkdir()
        (self.folder / "clock.json").write_text('{"anchor": 1797961678123}', encoding="utf-8")
        self.entries = []

    def record(self, url, body: str | None = "x" * 2000, method="GET", post=None, type="XHR", status=200, headers=(),
               first=10, ms=20, **more):
        entry = {"method": method, "url": url, "post": post, "type": type, "status": status, "first": first, "ms": ms,
                 "headers": [{"name": name, "value": value} for name, value in headers], **more}
        if body:
            entry["body"] = "%d.body" % len(self.entries)
            (self.folder / "bodies" / entry["body"]).write_text(body, encoding="utf-8")
        self.entries.append(entry)

    def run_of(self, fake=None):
        (self.folder / "entries.jsonl").write_text("".join(json.dumps(entry) + "\n" for entry in self.entries),
                                                   encoding="utf-8")
        matching.read.cache_clear()
        return matching.ReplayedRun(self.folder, fake)

    def answer(self, run, url, method="GET"):
        entry = run.answer({"method": method, "url": url, "post": None, "type": "XHR"}, None)
        assert entry
        return entry

    def ask(self, run, url, method="GET", post=None, type="XHR", build=None):
        entry = run.answer({"method": method, "url": url, "post": post, "type": type}, build)
        return entry and run.content(entry).decode()


class Recorded(OnARecording):
    def test_answers_to_one_request_take_turns_and_the_last_is_given_again(self):
        self.record(SHOP + "stock", "3 left")
        self.record(SHOP + "stock", "2 left")
        run = self.run_of()
        self.assertEqual([self.ask(run, SHOP + "stock") for _ in range(3)], ["3 left", "2 left", "2 left"])
        self.assertEqual(run.tally["served"], 3)
        self.assertEqual({each["answer"] for each in run.tally["requests"]}, {"served"})

    def test_page_data_that_was_never_recorded_is_missed_not_answered_with_another_searchs(self):
        self.record(SHOP + "search?q=tea", "teas")
        self.record(SHOP + "api", method="POST", post='{"q": "tea"}')
        run = self.run_of()
        self.assertIsNone(self.ask(run, SHOP + "search?q=coffee"))
        self.assertIsNone(self.ask(run, SHOP + "api", "POST", '{"q": "coffee"}'))
        self.assertEqual([each["answer"] for each in run.tally["requests"]], ["missed", "missed"])

    def test_what_is_new_on_every_load_of_any_site_does_not_count(self):
        self.record(SHOP + "check?id=7&page=2&_=1111", method="POST", post='{"timeTaken": 12.5, "answer": 4}')
        run, later = self.run_of(), SHOP + "check?_=2222&page=2&id=7"
        self.assertIsNotNone(self.ask(run, later, "POST", '{"timeTaken": 99, "answer": 4}'))
        self.assertIsNone(self.ask(run, later, "POST", '{"timeTaken": 99, "answer": 5}'))

    def test_what_is_new_on_every_load_of_one_site_does_not_count_there_and_all_else_does(self):
        captions = "https://www.youtube.com/api/timedtext?v=%s&pot=%s&cbrver=%s&cos=%s&cosver=%s&cplatform=DESKTOP"
        walmart, watch = "https://www.walmart.com/ip/%s/123?%s", "https://www.youtube.com/youtubei/v1/get_watch"
        for name, recorded, same, other in (
                ("captions asked for on Windows, by a newer Chrome",
                 captions % ("a1", "xx", "159.0.0.0", "Macintosh", "10_15_7") + "&cbrand=apple",
                 captions % ("a1", "yy", "160.0.0.0", "Windows", "10.0"),
                 captions % ("b2", "xx", "159.0.0.0", "Macintosh", "10_15_7") + "&cbrand=apple"),
                ("a product, by the words of its name and the list it was in",
                 walmart % ("Green-Tea", "selectedSellerId=5&athbdg=L1600&from=/search"),
                 walmart % ("Tea-Green-20-ct", "selectedSellerId=5"), walmart % ("Green-Tea", "selectedSellerId=6")),
                ("a posting, by the ids inside an address",
                 "https://www.glassdoor.com/job-listing/api/job-details?url=%2Fjob%3Fjl%3D7%26pos%3D101%26guid%3Daa",
                 "https://www.glassdoor.com/job-listing/api/job-details?url=%2Fjob%3Fjl%3D7%26pos%3D102%26guid%3Dbb",
                 "https://www.glassdoor.com/job-listing/api/job-details?url=%2Fjob%3Fjl%3D8%26pos%3D101%26guid%3Daa"),
                ("a field at any depth of a body",
                 (watch, {"playerRequest": {"context": {"client": "Mac"}, "videoId": "a1"}}),
                 (watch, {"playerRequest": {"context": {"client": "PC"}, "videoId": "a1"}}),
                 (watch, {"playerRequest": {"context": {"client": "Mac"}, "videoId": "b2"}})),
                ("ids in a body that is a list",
                 ("https://www.expedia.com/graphql", [{"duaid": "0a-1", "hotel": 7}]),
                 ("https://www.expedia.com/graphql", [{"duaid": "0b-2", "hotel": 7}]),
                 ("https://www.expedia.com/graphql", [{"duaid": "0a-1", "hotel": 8}]))):
            with self.subTest(name):
                self.entries = []
                (url, post), again, another = (
                    (each, None) if isinstance(each, str) else (each[0], json.dumps(each[1], separators=(",", ":")))
                    for each in (recorded, same, other))
                self.record(url, method="POST", post=post)
                run = self.run_of()
                self.assertIsNotNone(self.ask(run, again[0], "POST", again[1]))
                self.assertIsNone(self.ask(run, another[0], "POST", another[1]))

    def test_what_may_change_an_answer_a_little_is_left_out_last(self):
        search = "https://poshmark.com/vm-rest/search?q=tea&pm_version="
        self.record(search + "1", "version 1")
        self.record(search + "2", "version 2")
        run = self.run_of()
        self.assertEqual(self.ask(run, search + "2"), "version 2")
        self.assertEqual(self.ask(run, search + "3"), "version 1")

    def test_a_file_is_found_by_its_path_on_any_of_a_cdns_hosts(self):
        self.record("https://i1.cdn.com/tea.png?w=200", "a picture", type="Image")
        run = self.run_of()
        self.assertEqual(self.ask(run, "https://i24.cdn.com/tea.png?w=400", type="Image"), "a picture")
        self.assertIsNone(self.ask(run, "https://i24.cdn.com/tea.png?w=400", type="XHR"))

    def test_a_path_that_only_acknowledged_answers_any_report(self):
        self.record(SHOP + "log", "ok", "POST", "event 1")
        self.record(SHOP + "both", "ok", "POST", "event 1")
        self.record(SHOP + "both", "x" * matching.ACK, "POST", "a search")
        self.record(SHOP + "moved", None, "POST", "a form", status=302, headers=[("Location", SHOP + "done")])
        self.record("https://career.teamtailor.com/location_suggestions/1", "Pasadena", "POST", "an address")
        run = self.run_of()
        self.assertEqual(self.ask(run, SHOP + "log", "POST", "event 2"), "ok")
        for data in (SHOP + "both", SHOP + "moved", "https://career.teamtailor.com/location_suggestions/1"):
            self.assertIsNone(self.ask(run, data, "POST", "something else"), data)

    def test_a_head_gets_its_gets_answer_without_the_body_and_leaves_its_turn(self):
        self.record(SHOP + "file", "one", first=10, ms=900)
        self.record(SHOP + "file", "two", first=10, ms=900)
        run = self.run_of()
        head = self.answer(run, SHOP + "file", "HEAD")
        self.assertEqual((head["status"], run.content(head), head["ms"]), (200, b"", 10))
        self.assertEqual(self.ask(run, SHOP + "file"), "one")

    def test_a_part_of_a_next_js_page_comes_from_the_asking_pages_build_and_is_never_a_tabs_page(self):
        builds = ["a" * 21, "b" * 21]
        for build in builds:
            self.record(SHOP + "about?_rsc=1", '0:{"b":"%s"}' % build, headers=[("Content-Type", "text/x-component")])
        run = self.run_of()
        self.assertEqual(run.build_of(b'<script>x.push("0:{\\"b\\":\\"%s\\"}")' % builds[1].encode()), builds[1])
        self.assertIn(builds[1], self.ask(run, SHOP + "about?_rsc=1", build=builds[1]) or "")
        self.assertIn(builds[0], self.ask(run, SHOP + "about?_rsc=1", build="a build that was never recorded") or "")
        self.assertIsNone(self.ask(run, SHOP + "about?_rsc=1", type="Document"))

    def test_an_answer_waits_for_the_median_of_its_recorded_times(self):
        for first, ms in ((10, 20), (30, 50), (900, 4000)):
            self.record(SHOP + "api", first=first, ms=ms)
        entry = self.answer(self.run_of(), SHOP + "api")
        self.assertEqual((entry["first"], entry["ms"]), (30, 50))

    def test_a_response_whose_body_was_lost_is_missed(self):
        self.record(SHOP + "api", None, lost=True)
        self.assertIsNone(self.ask(self.run_of(), SHOP + "api"))

    def test_an_answer_has_no_header_that_sends_reports_out_of_the_replays_sight(self):
        self.record(SHOP, headers=[("NEL", "{}"), ("Report-To", "{}"), ("Content-Type", "text/html")])
        entry = self.answer(self.run_of(), SHOP)
        self.assertEqual([header["name"] for header in entry["headers"]], ["Content-Type"])

    def test_a_binary_body_that_is_no_text_can_be_matched(self):
        self.record(SHOP + "upload", method="POST", post="\ud800 part")
        self.assertIsNotNone(self.ask(self.run_of(), SHOP + "upload", "POST", "\ud800 part"))

    def test_the_sites_a_recording_visited_are_those_of_its_pages(self):
        self.record(SHOP + "a", type="Document")
        self.record("https://frame.com/b", type="Document")
        self.record("https://cdn.com/c.js", type="Script")
        self.run_of()
        self.assertEqual(matching.read(self.folder).visited, {"https://www.shop.com", "https://frame.com"})

    def test_two_runs_of_a_recording_read_it_once_and_take_turns_of_their_own(self):
        self.record(SHOP + "stock", "3 left")
        self.record(SHOP + "stock", "2 left")
        runs = self.run_of(), matching.ReplayedRun(self.folder)
        self.assertEqual(matching.read.cache_info().misses, 1)
        for run in runs:
            self.assertEqual([self.ask(run, SHOP + "stock") for _ in range(2)], ["3 left", "2 left"])


class Cart:
    def __init__(self, *holds):
        self.inside, self.holds = "nothing", holds

    def answer(self, request, recorded):
        path = urllib.parse.urlsplit(request["url"]).path
        if path == "/new":
            return 200, [{"name": "Nel", "value": "{}"}], b"made up", *self.holds
        found = recorded(**request)
        if path != "/cart" or found is None:
            return None
        status, headers, body = found
        return status, headers, body.replace(b"CART", self.inside.encode())


class Faked(OnARecording):
    def test_a_fake_edits_a_recorded_answer_and_moves_its_turn_on(self):
        self.record(SHOP + "cart", "first: CART")
        self.record(SHOP + "cart", "then: CART")
        fake = Cart()
        run = self.run_of(fake)
        self.assertEqual(self.ask(run, SHOP + "cart"), "first: nothing")
        fake.inside = "tea"
        self.assertEqual(self.ask(run, SHOP + "cart"), "then: tea")
        self.assertEqual([each["answer"] for each in run.tally["requests"]], ["fake", "fake"])

    def test_what_a_fake_declines_takes_one_turn_of_the_recording(self):
        self.record(SHOP + "stock", "3 left")
        self.record(SHOP + "stock", "2 left")
        run = self.run_of(Cart())
        self.assertEqual([self.ask(run, SHOP + "stock") for _ in range(2)], ["3 left", "2 left"])
        self.assertIsNone(self.ask(run, SHOP + "other"))
        self.assertEqual([each["answer"] for each in run.tally["requests"]], ["served", "served", "missed"])

    def test_a_fakes_answer_takes_the_time_it_names_or_that_of_its_path_or_a_usual_one(self):
        def times(fake):
            entry = self.answer(self.run_of(fake), SHOP + "new?id=9")
            self.assertEqual(entry["headers"], [])
            return entry["first"], entry["ms"]

        self.assertEqual(times(Cart()), (matching.UNTIMED, matching.UNTIMED))
        self.record(SHOP + "new?id=1", first=70, ms=80)
        self.assertEqual(times(Cart()), (70, 80))
        self.assertEqual(times(Cart(25000)), (25000, 25000))


class Missed(OnARecording):
    ASKED = {"method": "GET", "url": SHOP + "gone", "post": None, "type": "Document"}

    def test_a_tabs_page_gets_a_page_that_tells_it_was_not_found_and_is_noted_as_a_gap(self):
        run = self.run_of()
        entry = run.not_found(self.ASKED)
        self.assertEqual(entry["status"], 404)
        self.assertIn("<title>%s</title>" % matching.NOT_FOUND_TITLE, run.content(entry).decode())
        self.assertEqual(run.tally["gaps"], [SHOP + "gone"])

    def test_a_request_asked_again_at_once_fails_later_each_time_up_to_a_limit(self):
        run, now, waits = self.run_of(), 100.0, []
        for _ in range(8):
            failed = run.fails_at(self.ASKED, now)
            waits.append(round(failed - now, 3))
            now = failed + 0.01
        self.assertEqual(waits, [0, 0.1, 0.2, 0.4, 0.8, 1.6, 3.2, 5])
        self.assertEqual(run.fails_at({**self.ASKED, "url": SHOP}, now), now)
        self.assertEqual(run.fails_at(self.ASKED, now + matching.AGAIN), now + matching.AGAIN)
