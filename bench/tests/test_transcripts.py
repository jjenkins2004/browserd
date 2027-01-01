import json
import unittest

import transcripts


def event(content):
    return json.dumps({"type": "user", "message": {"content": content}})


class Transcripts(unittest.TestCase):
    def test_a_last_line_cut_off_in_the_middle_is_passed_over(self):
        self.assertEqual(list(transcripts.events('{"type": "system"}\n{"type": "assist')), [{"type": "system"}])

    def test_an_event_whose_text_holds_another_kind_of_line_end_is_one_event(self):
        said = json.dumps({"result": "one\u2028two\x85three"}, ensure_ascii=False)
        self.assertEqual(list(transcripts.events(said + "\n")), [{"result": "one\u2028two\x85three"}])

    def test_the_blocks_come_in_order_past_events_that_hold_none(self):
        said = "\n".join([event([{"id": 1}, {"id": 2}]), event("only text"), '{"type": "result"}', event([{"id": 3}])])
        self.assertEqual([block["id"] for block in transcripts.blocks(said)], [1, 2, 3])

    def test_a_results_text_is_its_text_parts_or_the_text_it_is(self):
        parts = [{"type": "text", "text": "one"}, {"type": "image"}, {"type": "text", "text": "two"}]
        self.assertEqual(transcripts.text({"content": parts}), "one\n\ntwo")
        self.assertEqual(transcripts.text({"content": "plain"}), "plain")
        self.assertEqual(transcripts.text({}), "")
