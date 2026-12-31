import contextlib
import ssl
import types
import unittest
from unittest import mock

import checks
from tests import pretend


# Its 300 seconds pass at once: checks' clock, and its threads one after the other, each from the batch's start.
class Batch:
    def __init__(self):
        self.now, self.ended = 0, []

    def monotonic(self):
        return 1000 + self.now

    def wait(self, every):
        self.now += every
        return self.now > 300

    def is_set(self):
        return False

    def Event(self):
        return self

    def Thread(self, target, args, daemon):
        def start():
            self.now = 0
            target(*args)

        return types.SimpleNamespace(start=start)

    def abort(self, why):
        self.ended.append((self.now, why))

    def offline(self, why):
        self.ended.append((self.now, "offline: " + why))


# What ended a batch and when; machine's facts are functions of the second it is.
def watched(machine={}, idle=50, answers=lambda port: True, online=True):
    batch = Batch()
    busy = {"cpu_times": lambda: (idle * batch.now, 100 * batch.now)}
    facts = {name: (lambda fact=fact: fact(batch.now)) for name, fact in machine.items()}
    with (mock.patch.object(checks, "time", batch), mock.patch.object(checks, "threading", batch),
          mock.patch.object(checks, "machine", pretend.machine(**busy | facts)),
          mock.patch.object(checks, "browsers", pretend.browsers(answers=answers)),
          mock.patch.object(checks, "_answers", lambda host: online)):
        checks.watch(batch.abort, batch.offline, lambda: [9343, 9346])
    return batch.ended


@contextlib.contextmanager
def starts(*seconds):
    with mock.patch.dict(checks._starts, clear=True):
        for each in seconds:
            checks.started("Recorded", each)
        yield


class Before(unittest.TestCase):
    def test_a_closed_lid_a_hidden_desktop_or_an_unread_fact_stops_a_start_and_full_memory_does_not(self):
        def before(**facts):
            with mock.patch.object(checks, "machine", pretend.machine(**facts)):
                return checks.before()

        self.assertEqual(before(memory_critical=True), [])
        lid, power, desktop = before(lid_closed=True, desktop_shown=False,
                                     on_battery=mock.Mock(side_effect=ValueError("pmset answered ''")))
        self.assertIn("lid", lid)
        self.assertIn("pmset answered ''", power)
        self.assertIn("desktop", desktop)


class Watch(unittest.TestCase):
    def test_a_healthy_batch_goes_on(self):
        self.assertEqual(watched({"slept": lambda now: 5000.0}), [])  # what it slept before the batch is no matter

    def test_a_lid_that_closes_aborts_at_once(self):
        self.assertEqual(watched({"lid_closed": lambda now: now >= 7}), [(7, "the machine's lid is closed")])

    def test_a_sleep_of_more_than_a_second_aborts_at_once(self):
        self.assertEqual(watched({"slept": lambda now: 40.0 if now >= 7 else 0.0}),
                         [(7, "the machine slept for 40 seconds")])
        self.assertEqual(watched({"slept": lambda now: 1.0 if now >= 7 else 0.0}), [])

    def test_what_must_last_10_seconds_aborts_then_and_not_before(self):
        for fact, says in ("on_battery", "battery"), ("memory_critical", "memory"):
            with self.subTest(fact):
                (now, why), = watched({fact: lambda now: now >= 20})
                self.assertEqual(now, 30)
                self.assertIn(says, why)
                self.assertEqual(watched({fact: lambda now: now % 20 < 10}), [])

    def test_a_desktop_hidden_for_longer_than_an_administrator_prompt_aborts(self):
        (now, why), = watched({"desktop_shown": lambda now: now < 20})
        self.assertEqual(now, 170)
        self.assertIn("desktop", why)
        self.assertEqual(watched({"desktop_shown": lambda now: not 20 <= now <= 140}), [])

    def test_a_cpu_10_percent_idle_for_10_seconds_aborts(self):
        self.assertEqual(watched(idle=10), [(12, "the machine's CPU is only 10% idle")])
        self.assertEqual(watched(idle=11), [])
        self.assertEqual(watched({"cpu_times": lambda now: (50 * min(now, 100), 100 * now)}),  # idle for 100 s first
                         [(112, "the machine's CPU is only 0% idle")])

    def test_a_chrome_that_does_not_answer_for_30_seconds_aborts(self):
        self.assertEqual(watched(answers=lambda port: port != 9346),
                         [(40, "the benchmark's Chrome on port 9346 does not answer")])

    def test_a_connection_lost_for_15_seconds_is_told_apart_from_the_rest(self):
        (now, why), = watched(online=False)
        self.assertEqual(now, 20)
        self.assertTrue(why.startswith("offline: "), why)

    def test_a_fact_that_cannot_be_read_aborts_only_after_a_minute(self):
        def unread(now):
            raise ValueError("ioreg answered ''")

        (now, why), = watched({"lid_closed": unread})
        self.assertEqual(now, 61)
        self.assertIn("ioreg answered ''", why)


class Slow(unittest.TestCase):
    def test_starts_over_3_and_a_half_times_slower_than_before_abort(self):
        with starts(*[1.0] * 3, *[3.6] * 5):
            (_, why), = watched()
        self.assertIn("3.6 times slower", why)

    def test_starts_that_got_a_little_slower_or_are_too_few_do_not(self):
        for seconds in ([1.0] * 6 + [3.4] * 5, [1.0] * 2 + [9.0] * 5):
            with self.subTest(seconds), starts(*seconds):
                self.assertEqual(watched(), [])


class Connection(unittest.TestCase):
    def test_a_lost_connection_is_told_apart_from_a_service_that_is_down(self):
        with mock.patch.object(checks, "_answers", lambda host: host == checks.LIVE):
            self.assertEqual(checks.connection(), "api.anthropic.com does not answer")
        with mock.patch.object(checks, "_answers", lambda host: False):
            self.assertIn("there is no internet", checks.connection() or "")

    def test_a_wifis_sign_in_page_is_no_connection(self):
        self.assertTrue(checks.TLS.check_hostname and checks.TLS.verify_mode == ssl.CERT_REQUIRED)
        with (mock.patch.object(checks.socket, "create_connection", mock.MagicMock()),
              mock.patch.object(checks, "TLS") as tls):
            self.assertIsNone(checks.connection())
            tls.wrap_socket.side_effect = ssl.SSLCertVerificationError("it is another host's")
            self.assertIn("does not answer", checks.connection() or "")

    def test_the_connection_is_back_only_after_six_good_looks_in_a_row(self):
        looks = [True] * 5 + [False] + [True] * 6
        clock, agents = mock.Mock(), iter(looks)
        with (mock.patch.object(checks, "time", clock),
              mock.patch.object(checks, "_answers", lambda host: host == checks.LIVE or next(agents))):
            checks.wait_online()
        self.assertEqual(clock.sleep.call_count, len(looks))
