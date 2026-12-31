"""What a run is graded on: its final reply, its requests and its recording."""
import json
import tempfile
import unittest
from pathlib import Path

from suites.everyday import evidence


def said(*results):
    return "\n".join(json.dumps({"type": "result", "result": result}) for result in results)


class Reply(unittest.TestCase):
    def test_the_reply_is_the_last_result(self):
        self.assertEqual(evidence.final_reply(said("first", "last") + '\n{"type": "assistant"}'), "last")

    def test_a_run_that_ended_without_one_has_an_empty_reply(self):
        for transcript in ("", said(None)):
            with self.subTest(transcript):
                self.assertEqual(evidence.final_reply(transcript), "")


class Markup(unittest.TestCase):
    def test_the_text_of_markup_is_its_words_without_tags_or_entities(self):
        self.assertEqual(evidence.text_of('<b class="x">Salt&nbsp;&amp;</b>\n <i>pepper</i>'), "Salt & pepper")

    def test_a_page_that_lacks_what_a_line_reads_stops_the_grade(self):
        self.assertEqual(evidence.found(r"<b>(.*?)</b> (\d)", "<b>a\nb</b> 1"), ("a\nb", "1"))
        with self.assertRaisesRegex(ValueError, "shows nothing like"):
            evidence.found("<b>(.*?)</b>", "<i>a</i>")


class Requests(unittest.TestCase):
    def test_a_request_that_nothing_answered_is_not_among_the_answered(self):
        requests = evidence.Requests({"url": "https://shop.example/cart", "answer": answer}
                                     for answer in ("served", "missed", "fake"))
        self.assertEqual([request["answer"] for request in requests.answered("/cart")], ["served", "fake"])
        self.assertEqual(requests.answered("/checkout"), [])


class Recording(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (folder / "bodies").mkdir()
        entries = [("/list?p=1", 200, "one"), ("/list?p=2", 200, "two"), ("/list?p=3", 404, "gone"),
                   ("/list?p=4", 200, None), ("/item", 200, "item")]
        lines = []
        for path, status, body in entries:
            lines.append(json.dumps({"url": "https://shop.example" + path, "status": status}
                                    | ({"body": body} if body else {})))
            if body:
                (folder / "bodies" / body).write_text(body + " é", encoding="utf-8")
        (folder / "entries.jsonl").write_text("\n".join(lines), encoding="utf-8")
        self.recording = evidence.Recording(folder)

    def test_its_pages_at_an_address_are_the_good_answers_there(self):
        self.assertEqual(self.recording.pages("/list"), ["one é", "two é"])

    def test_an_address_with_no_good_answer_stops_the_grade(self):
        with self.assertRaisesRegex(LookupError, "nothing recorded at"):
            self.recording.pages("p=[34]")
