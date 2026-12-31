import base64
import functools
import http.server
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from chrome import browsers, pages, watching
from chrome.devtools import Connection
from tests import pretend


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()

    def log_message(self, format, *args):
        pass


# On one headless Chrome, which has one blank tab as each test begins.
class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = Path(cls.enterClassContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
        cls.port = browsers.free_port()
        cls.enterClassContext(browsers.opened(cls.port, cls.folder / "Chrome-Try", (), kept=False, headless=True))

    # It stays open until the test ends. The expression is not waited for.
    def tab(self, html, expression=None):
        with Connection(self.port) as chrome:
            tab = chrome.call("Target.createTarget", url="data:text/html,<!doctype html>" + html, background=True)
            self.addCleanup(self.close, tab["targetId"])
            session = chrome.call("Target.attachToTarget", targetId=tab["targetId"], flatten=True)["sessionId"]
            pages.until(functools.partial(pages.evaluate, chrome, session),
                        "location.protocol === 'data:' && document.readyState === 'complete'", 5)
            if expression:
                chrome.post("Runtime.evaluate", session, expression=expression)
                chrome.call("Target.getTargets")  # by its answer Chrome has read the post

    def close(self, tab):
        with Connection(self.port) as chrome:
            chrome.post("Target.closeTarget", targetId=tab)  # it errs, unread, where the test closed it
            pages.until(lambda tab: tab not in [info["targetId"] for info in chrome.call("Target.getTargets")[
                "targetInfos"]], tab, 5)

    def urls(self):
        return [tab["url"] for tab in pages.left(self.port)]

    def saved(self, html):
        self.tab(html)
        return next(tab for tab in pages.left(self.port) if tab["url"] != "about:blank")

    def test_the_blank_tab_is_there_before_the_last_one_closes_and_sizes_those_after_it(self):
        told = []
        with Connection(self.port, {"Target.targetCreated": lambda params, session: told.append("opened"),
                                    "Target.targetDestroyed": lambda params, session: told.append("closed")}) as chrome:
            chrome.call("Target.setDiscoverTargets", discover=True, filter=[{"type": "page"}])
            told.clear()  # those open already
            pages.blank(self.port)
        self.assertEqual(told, ["opened", "closed"])
        with pages.page(self.port) as evaluate:
            self.assertEqual(evaluate("[innerWidth, innerHeight]"), [1200, 836])

    def test_a_tab_in_an_endless_loop_is_closed(self):
        self.tab("busy", "while (true);")
        began = time.monotonic()
        pages.blank(self.port)
        self.assertLess(time.monotonic() - began, 10)
        self.assertEqual(self.urls(), ["about:blank"])

    def test_what_is_left_of_a_page_is_the_text_a_person_sees(self):
        saved = self.saved("""<title>Cart</title><style>p { color: red }</style><p>Two lamps</p><p hidden>Sold out</p>
            <iframe srcdoc="<p>Pay here"></iframe><iframe srcdoc="<p>Not shown" hidden></iframe>
            <div><template shadowrootmode=open><style>b { color: red }</style><b>Total 40</b></template></div>""")
        self.assertEqual((saved["title"], saved["text"].split("\n")), ("Cart", ["Two lamps", "Pay here", "Total 40"]))

    def test_what_is_left_of_a_form_is_its_questions_and_its_answers(self):
        saved = self.saved("""<form class=was-validated><label>Name <input name=who value=Bob></label>
            <fieldset><legend>Size</legend><label><input type=radio name=size checked> Large</label></fieldset>
            <select aria-label=State><option>Ohio<option selected>Iowa</select>
            <input type=file name=resume hidden><input type=hidden name=token value=x>
            <label><span role=checkbox aria-checked=true><input type=checkbox name=agree></span>I agree</label>
            </form>""")
        self.assertTrue(saved["validated"])
        self.assertEqual([(each["question"], each["label"], each["value"], each["ticked"], each["options"])
                          for each in saved["controls"]],
                         [("", "Name", "Bob", None, None), ("Size", "Large", "on", True, None),
                          ("", "State", "Iowa", None, ["Iowa"]), ("", "", "", None, None),
                          ("", "I agree", "on", True, None)])  # as its box is drawn, though the input is not checked

    def test_a_tab_that_cannot_be_read_is_not_taken_for_an_empty_one(self):
        self.tab("broken", "document.querySelectorAll = null")
        with self.assertRaisesRegex(RuntimeError, "querySelectorAll is not a function"):
            pages.left(self.port)

    def test_a_site_loses_its_parent_domains_cookies_and_no_others(self):
        with Connection(self.port) as chrome:
            chrome.call("Storage.setCookies", cookies=[
                {"name": name, "value": "1", "domain": domain, "path": "/", "secure": True} for name, domain in (
                    ("own", "www.bookshop.example"), ("parent", ".bookshop.example"), ("other", "shop.example"))])
            pages.clear(self.port, ["https://www.bookshop.example"])
            self.assertEqual([cookie["name"] for cookie in chrome.call("Storage.getCookies")["cookies"]], ["other"])

    def test_a_site_loses_only_the_storage_that_is_named(self):
        site = http.server.HTTPServer(("127.0.0.1", 0), Site)
        self.addCleanup(site.server_close)
        self.addCleanup(site.shutdown)
        threading.Thread(target=site.serve_forever, args=(0.01,), daemon=True).start()
        origin = "http://127.0.0.1:%d" % site.server_port
        held = "caches.keys().then(names => [localStorage.length, names.length])"
        with pages.page(self.port, origin) as evaluate:
            pages.until(evaluate, "location.origin === '%s' && document.readyState === 'complete'" % origin, 5)
            evaluate("localStorage.signedIn = 'yes'; caches.open('app').then(() => 0)")
            self.assertEqual(evaluate(held), [1, 1])
            pages.clear_storage(self.port, [origin], "indexeddb,cache_storage")
            self.assertEqual(evaluate(held), [1, 0])
            pages.clear(self.port, [origin])
            self.assertEqual(evaluate(held), [0, 0])

    def test_clearing_a_site_never_asks_chrome_for_all(self):
        with mock.patch.object(pages, "clear_storage") as cleared:
            pages.clear(self.port, ["https://www.bookshop.example"])
        self.assertNotIn("all", cleared.call_args.args[2].split(","))

    def test_a_page_opened_to_ask_something_is_closed_after(self):
        with pages.page(self.port, "data:text/html,asked") as evaluate:
            self.assertEqual(pages.until(evaluate, "Promise.resolve(document.body?.innerText)", 5), "asked")
        pages.until(lambda blank: self.urls() == [blank], "about:blank", 5)

    def test_an_expression_that_throws_raises_what_it_threw(self):
        with pages.page(self.port) as evaluate:
            for throws in "nothing.at.all", "Promise.reject(new Error('nothing'))", "(() => { throw 'nothing' })()":
                with self.subTest(throws), self.assertRaisesRegex(RuntimeError, "nothing"):
                    evaluate(throws)

    def test_a_tab_opened_while_the_block_runs_is_focused(self):
        with pages.focused(self.port):
            self.tab("<title>later</title>", "setInterval(() => document.title = document.hasFocus())")
            with Connection(self.port) as chrome:
                pages.until(lambda title: title in [info["title"] for info in chrome.call("Target.getTargets")[
                    "targetInfos"]], "true", 5)

    def test_a_tab_behind_another_is_drawn_as_fast_as_one_in_front(self):
        with pages.focused(self.port), pages.page(self.port) as evaluate:
            time.sleep(0.4)  # Windows gives a new tab that long before it slows it
            self.assertLess(evaluate("""(async () => { const began = performance.now();
                for (let frame = 0; frame < 6; frame++) {
                    document.body.textContent = frame;
                    await new Promise(requestAnimationFrame);
                }
                return performance.now() - began; })()"""), 2000)

    def test_a_page_whose_click_opens_a_popup_goes_on(self):
        with pages.focused(self.port), pages.page(self.port) as evaluate:
            self.assertIsNone(evaluate("open('data:,', '', 'width=500').close()", userGesture=True))

    def test_a_download_is_saved_in_the_folder_unasked(self):
        folder = self.folder / "downloads"
        with pages.downloading(self.port, folder):
            self.tab("<a download=list.txt href='data:text/plain,lamps'>", "document.querySelector('a').click()")
            pages.until(lambda path: Path(path).exists() and Path(path).read_text(encoding="utf-8") == "lamps",
                        str(folder / "list.txt"), 5)

    def test_a_replays_pages_and_workers_have_its_clock_and_chance_and_no_socket(self):  # watching.SCRIPT, run for real
        (self.folder / "clock.json").write_text('{"anchor": 1797961678123}', encoding="utf-8")
        shows = ("[Math.round((Date.now() - 1797961678123) / 60000), Math.random(), "
                 "new WebSocket('ws://a.b').readyState]")
        site = ("<script>shown = [%s]; const code = new Blob(['postMessage(%s)']); new Worker(URL.createObjectURL("
                "code)).onmessage = said => shown.push(said.data)</script>" % (shows, shows.replace("'", '"')))
        failed = []

        def answer(chrome, asked):
            chrome.post("Fetch.fulfillRequest", requestId=asked["requestId"], responseCode=200,
                        body=base64.b64encode(site.encode()).decode())

        with (watching.watching(self.port, watching.Tabs(), watching.script(self.folder), answer, failed.append),
              pages.page(self.port, "http://shop.com/") as evaluate):
            page, worker = pages.until(evaluate, "shown.length === 2 && shown", 5)
        self.assertEqual((page[0], page[2], worker, failed), (0, 0, page, []))


class Focused(unittest.TestCase):
    def test_a_shared_worker_is_sent_nothing(self):  # let go, it would run before a replay gave it its script
        chrome = pretend.Connection()
        with mock.patch.object(pages, "Connection", chrome), pages.focused(9343):
            for session, kind in ("tab", "page"), ("worker", "shared_worker"):
                chrome.tell("Target.attachedToTarget", sessionId=session, targetInfo=pretend.target(session, kind))
        self.assertEqual({session for _, session, _ in chrome.sent}, {None, "tab"})


class Until(unittest.TestCase):
    def test_a_tab_between_two_documents_is_asked_again(self):
        evaluate = mock.Mock(side_effect=[RuntimeError("Cannot find context"), "ready"])
        self.assertEqual(pages.until(evaluate, "document.title", 5), "ready")

    def test_what_never_comes_true_is_an_error_that_names_it(self):
        with (mock.patch.object(pages, "time", mock.Mock(monotonic=mock.Mock(side_effect=[0, 1, 6]))),
              self.assertRaisesRegex(RuntimeError, "waited 5 s for document.title")):
            pages.until(lambda expression: None, "document.title", 5)
