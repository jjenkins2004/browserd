"""What is asked of the test Google account's web app, and what is done with each answer. What the scripts do in a real
page is not seen here."""
import contextlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from suites import testbed
from tests import pretend

ADDRESS, ACCOUNT = "https://script.example/macros/s/secret/exec", "bob@example.com"
SIGNED_OUT = testbed.GOOGLE_SIGN_IN


class Case(unittest.TestCase):
    def setUp(self):
        self.data = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name, holds in (("GOOGLE_RESET", ADDRESS), ("GOOGLE_ACCOUNT", ACCOUNT.title())):
            path = self.data / name
            path.write_text(holds + "\n", encoding="utf-8")
            self.enterContext(mock.patch.object(testbed, name, path))
        self.enterContext(mock.patch.object(testbed.paths, "DATA", self.data))
        self.browsers = pretend.browsers(by_hand=lambda name, url: "open %s at %s" % (name, url))
        self.enterContext(mock.patch.object(testbed, "browsers", self.browsers))

    # In turn; an exception is no answer in time.
    def answers(self, *answers):
        self.opened, self.clicked, left = [], [], list(answers)

        @contextlib.contextmanager
        def page(port, url="about:blank"):
            self.assertEqual(port, 9346)
            self.opened.append(url.removeprefix(ADDRESS))
            yield self.clicked.append

        def until(evaluate, expression, seconds):
            answer = left.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        self.enterContext(mock.patch.object(testbed, "pages", pretend.pages(page=page, until=until)))


class Account(Case):
    def test_a_reset_and_a_snapshot_name_their_task(self):
        self.answers("ok done", 'ok {"mail": ["é"]}')
        testbed.reset_google(9346, "email-03")
        self.assertEqual(testbed.snapshot_google(9346, "email-03"), {"mail": ["é"]})
        self.assertEqual(self.opened, ["?task=email-03", "?snapshot=email-03"])

    def test_a_signed_out_account_is_signed_in_by_a_click_on_its_own_tile_made_again_if_it_came_too_early(self):
        self.answers(SIGNED_OUT, True, RuntimeError("30 s"), True, "ok done")
        testbed.reset_google(9346, "email-03")
        self.assertEqual(self.opened, ["?task=email-03", "https://drive.google.com/drive/my-drive", "?task=email-03"])
        self.assertEqual([json.dumps(ACCOUNT) in click for click in self.clicked], [True, True])

    def test_a_sign_in_that_needs_a_person_says_how_and_names_no_address(self):
        self.answers(SIGNED_OUT, RuntimeError("60 s"), "accounts.google.com, Welcome " + ACCOUNT)
        with self.assertRaises(testbed.SignedOut) as raised:
            testbed.reset_google(9346, "email-03")
        self.assertIn("open Testbed at https://drive.google.com", str(raised.exception))
        self.assertNotIn(ACCOUNT, str(raised.exception))

    def test_a_snapshot_never_signs_in_as_the_run_may_have_met_the_sign_out_too(self):
        self.answers(SIGNED_OUT)
        with self.assertRaises(testbed.SignedOut):
            testbed.snapshot_google(9346, "email-03")
        self.assertEqual(self.opened, ["?snapshot=email-03"])

    def test_a_web_app_that_fails_says_what_it_said(self):
        for why, answers in {
            "daily limit .* is used up": ["error Exception: Service invoked too many times for one day"],
            r"failed on \?task=email-03: error Exception: no label": ["error Exception: no label"],
            "gave no answer in 120s; its tab shows script.example: 502": [RuntimeError("120 s"), "script.example: 502"],
        }.items():
            with self.subTest(why):
                self.answers(*answers)
                with self.assertRaisesRegex(testbed.GoogleError, why):
                    testbed.reset_google(9346, "email-03")


class Script(Case):
    def test_the_deployed_script_passes_when_it_is_this_repos(self):
        self.answers("ok " + json.dumps({"version": testbed.script()[1]}))
        testbed.check_google(9346)
        self.assertEqual(self.opened, ["?snapshot=check"])

    def test_another_script_is_refused_and_the_copy_to_deploy_is_written(self):
        self.answers('ok {"version": "0ld"}')
        with self.assertRaisesRegex(testbed.GoogleError, "its version is 0ld, not %s" % testbed.script()[1]):
            testbed.check_google(9346)
        copy = (self.data / "testbed_reset.gs").read_text(encoding="utf-8")
        self.assertIn("const VERSION = '%s';" % testbed.script()[1], copy)
