"""How the model's reading of a reply is asked for, and what of its answer is believed."""
import json
import unittest
from unittest import mock

from suites.everyday import reading

REPLY = "RESULT: The **Plain** vacuum’s price is $9, `in_stock`.\nDONE: yes ✓"
FACTS = [("The price", ["$8", "$9"]), ("Its colour", ["red"])]


def answer(*each):
    return json.dumps([{"fact": number, "quotes": quotes, "value": value} for number, quotes, value in each])


GOOD = answer((1, ["price is $9"], 2), (2, ["no colour given"], 0))


class Read(unittest.TestCase):
    def read(self, *said):
        self.ask = self.enterContext(mock.patch.object(reading.claude, "ask", side_effect=said))
        return reading.read(REPLY, FACTS, "a-model")

    def test_a_fact_is_met_when_the_reply_reports_any_of_its_values(self):
        self.assertEqual(self.read(GOOD), [(True, ["price is $9"]), (False, ["no colour given"])])

    def test_the_model_is_given_the_reply_and_every_value_numbered(self):
        self.read(GOOD)
        prompt, model = self.ask.call_args.args
        self.assertIn("## The reply\n%s\n" % REPLY, prompt)
        self.assertTrue(prompt.endswith("1. The price\n   (1) $8\n   (2) $9\n2. Its colour\n   (1) red"))
        self.assertIn('[{"fact": <number>', prompt)
        self.assertEqual(model, "a-model")

    def test_a_quote_may_lose_its_markdown_and_have_its_quotation_marks_straightened(self):
        for quote in ("The Plain vacuum's price", "in stock", "✓"):
            with self.subTest(quote):
                self.assertTrue(self.read(answer((1, [quote], 2), (2, [], 0)))[0][0])

    def test_an_answer_that_cannot_be_believed_is_asked_for_once_more(self):
        for wrong, said in {
            "no JSON": "The price is reported.",
            "no list of answers": '{"fact": 1}',
            "a fact left out": answer((1, ["$9"], 2)),
            "facts out of order": answer((2, [], 0), (1, ["$9"], 2)),
            "a value there is not": answer((1, ["$9"], 3), (2, [], 0)),
            "a reported value without a quote": answer((1, [], 2), (2, [], 0)),
            "an empty quote": answer((1, [" "], 2), (2, [], 0)),
            "a quote the reply lacks": answer((1, ["price is $8"], 1), (2, [], 0)),
        }.items():
            with self.subTest(wrong):
                self.assertEqual(self.read(said, GOOD)[0], (True, ["price is $9"]))
                self.assertEqual(self.ask.call_count, 2)

    def test_a_second_such_answer_leaves_the_run_ungraded(self):
        with self.assertRaisesRegex(ValueError, "not in the reply: price is \\$8"):
            self.read(*[answer((1, ["price is $8"], 1), (2, [], 0))] * 2)
