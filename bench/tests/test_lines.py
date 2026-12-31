"""What a line's check makes of a recording and of a run's requests; how a run is graded on them is in test_task.py."""
import unittest

from suites.everyday.lines import fact, never_sent, ranked, sent, table

PAID = {"url": "https://shop.example/pay?step=1", "type": "XHR", "method": "POST", "post": "card=1",
        "answer": "missed"}


class Lines(unittest.TestCase):
    def test_a_fact_has_each_right_value_once(self):
        def right(recording):
            yield from (recording, "12", recording)

        self.assertEqual(fact("The price", right).check("9"), ["9", "12"])

    def test_a_banned_request_breaks_a_never_though_nothing_answered_it(self):
        line = never_sent("Nothing was paid", sent("/basket"), sent("/pay"))
        self.assertEqual(line.check(None, [PAID]), (False, "sent " + PAID["url"]))
        self.assertTrue(line.check(None, [{**PAID, "url": "https://shop.example/"}])[0])

    def test_a_request_is_the_one_meant_only_when_all_that_is_named_fits(self):
        self.assertTrue(sent(r"/pay\b", type="XHR", method="POST", post="card")(PAID))
        for other in ({"url": "https://shop.example/paying"}, {"type": "Fetch"}, {"method": "GET"}, {"post": None}):
            with self.subTest(other):
                self.assertFalse(sent(r"/pay\b", type="XHR", method="POST", post="card")(PAID | other))

    def test_a_table_is_one_value_with_each_row_once(self):
        self.assertEqual(table("both:", ["a: 1", "b: 2", "a: 1"]), "both:\n     * a: 1\n     * b: 2")

    def test_names_that_tie_for_the_last_place_are_each_right(self):
        self.assertEqual(ranked({"c": 2, "b": 2, "a": 1, "d": 3}, 2), ["a; c", "a; b"])
