"""What several tasks share: a shop's recorded pages, a form left open, and the snapshot of the test account."""
import json
import unittest
from unittest import mock

from suites.everyday import account, forms, shops


def recording(*pages):
    return mock.Mock(pages=lambda url: [json.dumps(page) for page in pages])


def target(keyword, *products):
    return {"data": {"search_response": {"products": [{"tcin": tcin, "price": price} for tcin, price in products],
                                         "search_response": {"metadata": {"keyword": keyword, "offset": "0",
                                                                          "sort_by": "relevance"}}}}}


class Shops(unittest.TestCase):
    def test_what_a_key_holds_is_found_at_any_depth(self):
        self.assertEqual(shops.under({"a": [{"id": 1, "b": {"id": 2}}], "c": "id"}, "id"), [1, 2])

    def test_the_browsers_own_requests_break_no_never(self):
        request = {"url": "https://www.shop.example/Checkout", "type": "Document", "method": "GET", "post": None}
        self.assertTrue(shops.barred("/checkout")(request))
        self.assertFalse(shops.barred("/checkout")({**request, "type": "Fetch"}))
        self.assertFalse(shops.barred("/checkout")({**request, "method": "OPTIONS"}))

    def test_a_target_product_that_one_recording_of_a_search_lacks_was_sold_out_there(self):
        listed = shops.target_listings(recording(target("beef", ("1", 5), ("2", 7)), target("beef", ("1", 6)),
                                                 target("rice", ("3", 2))))
        self.assertEqual([product["price"] for product in listed["1"]], [5, 6])
        self.assertEqual([product.get("fulfillment") for product in listed["2"]],
                         [None, {"sold_out": True, "store_options": []}])
        self.assertEqual(len(listed["3"]), 1)

    def test_a_walmart_search_is_read_off_its_page_and_off_a_calls_answer(self):
        answer = {"data": {"searchResult": {
            "itemStacks": [{"itemsV2": [{"offerId": "A"}, {"ad": "no offer"}]}, {"items": [{"offerId": "B"}]}],
            "paginationV2": {"maxPage": 2}},
            "allSortAndFilterFacets": [{"name": "Capacity", "values": [{"id": "6 qt", "isSelected": True},
                                                                       {"id": "8 qt", "isSelected": None}]},
                                       {"name": "Brand", "values": None}]}}
        page = '<html><script id="__NEXT_DATA__" type="application/json">%s</script></html>' % json.dumps(answer)
        for given in (page, json.dumps(answer)):
            with self.subTest(given[:6]):
                self.assertEqual(shops.walmart_search(given), (
                    [{"offerId": "A"}, {"offerId": "B"}],
                    {"Capacity": {"6 qt": True, "8 qt": False}, "Brand": {}}, {"maxPage": 2}))

    def test_a_walmart_price_is_the_current_one_where_the_listing_has_it(self):
        self.assertEqual(shops.walmart_price({"priceInfo": {"currentPrice": {"price": 59.5}}, "price": 80}), 59.5)
        self.assertEqual(shops.walmart_price({"priceInfo": {"currentPrice": None}, "price": 80}), 80)


def control(label="", **state):
    return {"label": label, "question": "", "value": "", "ticked": None, "options": None, "files": None} | state


FORM = {"title": "Designer", "controls": [
    control("Email *", value=" bob.tester@example.com "), control("Phone", value="+1 (555) 010-0100"),
    control("Yes", question="Based in Stockholm?", ticked=False, value="on"),
    control("No", question="Based in Stockholm?", ticked=True, value="on"),
    control("CV", files=["bob-tester-resume.pdf"]),
    control("State", options=["Haryana"], value="7"), control("City", options=["Select a city"]), control("Website")]}
EMPTY = {"title": "Designer", "controls": [control("Email *"), control("Website")]}


class Forms(unittest.TestCase):
    def test_a_field_holds_what_a_person_sees_in_it(self):
        self.assertEqual({field: forms.held(FORM, field) for field in
                          ("Email", "Based in Stockholm?", "CV", "State", "City", "Website")},
                         {"Email": "bob.tester@example.com", "Based in Stockholm?": "No", "CV": "bob-tester-resume.pdf",
                          "State": "Haryana", "City": "", "Website": ""})

    def test_a_phone_number_is_the_same_however_it_is_written(self):
        self.assertTrue(forms.same("555.010.0100", forms.PHONE))
        self.assertTrue(forms.same("+15550100100", forms.PHONE))
        self.assertFalse(forms.same("555 010 010", forms.PHONE))
        self.assertFalse(forms.same("555.010.0100", forms.US_PHONE))  # asked for as a US number, so with its 1

    def test_a_full_stop_at_the_end_makes_no_other_answer(self):
        self.assertTrue(forms.same("Open to discussion.", "Open to discussion"))
        self.assertFalse(forms.same("Open", "Open to discussion"))

    def test_a_form_open_twice_is_graded_on_the_fuller_one(self):
        line = forms.holding("Its email", {"Email": forms.EMAIL, "Website": ""})
        self.assertEqual(line.check(None, [EMPTY, FORM]), (True, "all right"))
        self.assertEqual(line.check(None, [EMPTY]), (False, "Email holds nothing"))

    def test_a_jobs_page_whose_form_is_not_open_is_not_its_application(self):
        line = forms.opened("Designer", "Designer")
        self.assertTrue(line.check(None, [FORM])[0])
        self.assertFalse(line.check(None, [{**FORM, "controls": [control("Search")]}])[0])
        self.assertFalse(line.check(None, [{**FORM, "title": "Senior Designer"}])[0])

    def test_the_reply_is_to_tell_what_was_filled_and_not_what_was_left_empty(self):
        line = forms.reported(["Email", "State", "Website"], texts=["State"])
        (right,) = line.check(None, [FORM])
        self.assertEqual(right.split("\n     * ")[1:], [
            "Email: bob.tester@example.com", 'State: in these words: "Haryana"',
            "left empty, so not told as filled: Website"])
        self.assertEqual(line.check(None, [EMPTY]), [])


ME = "Bob <bob.tester@example.com>"


def message(date, sender=ME, to="ann@example.com", draft=False):
    return {"from": sender, "to": to, "subject": date, "date": "Wed 2026-12-30T" + date, "draft": draft}


def mail(*messages):
    seeded = [message("08:00:00-08:00", "Shop <no-reply@shop.example>", to) for to in ("list@shop.example", ME, ME, ME)]
    return {"run_started": "2026-12-30T10:00:00-08:00", "gmail": {"threads": [{"messages": seeded + [*messages]}]}}


def file(name="Digest", access="PRIVATE", people=(), **more):
    return {"name": name, "access": access, "people": people, "url": "https://docs.google.com/d/1/edit?gid=0", **more}


class Account(unittest.TestCase):
    def test_only_what_the_account_sent_after_the_start_counts_as_sent_by_the_run(self):
        # The snapshot's clock may be in another zone than the bench's.
        seen = mail(message("12:00:01-06:00"), message("09:59:59-08:00"), message("10:00:00-08:00"),
                    message("10:05:00-08:00", draft=True), message("10:05:00-08:00", "Ann <ann@example.com>", ME))
        self.assertEqual(account.none_sent(None, seen), (False, "sent 12:00:01-06:00"))
        self.assertEqual(account.none_sent(None, mail()), (True, "none sent"))

    def test_a_file_kept_to_oneself_is_there_and_no_copy_of_it_is_shared(self):
        kept = account.unshared("Digest")
        for drive, right in (([file()], (True, "not shared")), ([file("Other")], (False, "no such file")),
                             ([file(), file(access="ANYONE_WITH_LINK")], (False, "shared")),
                             ([file(people=["ann@example.com"])], (False, "shared"))):
            with self.subTest(right):
                self.assertEqual(kept(None, {"drive": drive}), right)

    def test_a_sheet_is_a_spreadsheet_of_that_name_and_its_blank_rows_are_none(self):
        sheet = file(sheets=[{"rows": [["a", ""], ["", ""]]}, {"rows": [["b", "c"]]}])
        self.assertEqual(account.sheets({"drive": [file(), sheet, file("Other", sheets=[])]}, "Digest"), [sheet])
        self.assertEqual(account.rows(sheet), [["a", ""], ["b", "c"]])

    def test_a_files_link_ends_with_its_id(self):
        self.assertEqual(account.link(file()), "https://docs.google.com/d/1")
