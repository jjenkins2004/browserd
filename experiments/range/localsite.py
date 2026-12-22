"""The local site the agents work on: serves each run its pages, and keeps the state they send back.

    site = Site()
    url = site.add("application-1", "application", task)  # the page's address, for the run's agent
    site.states["application-1"]                          # its state, merged from what its pages sent
"""
import http.server
import json
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = {"/save.js": HERE / "pages/save.js",
           "/make.js": HERE / "pages/make.js",
           "/react.js": HERE / "node_modules/react/umd/react.production.min.js",
           "/react-dom.js": HERE / "node_modules/react-dom/umd/react-dom.production.min.js"}
# Ends every page: a script that has run goes, or an agent reads the answers in it and skips the controls.
FORGET = "<script>for (const script of document.querySelectorAll('script')) script.remove();</script>"


class Site:
    def __init__(self):
        self.states, self._runs = {}, {}  # each by run
        site = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def _answer(self, body=b"", kind="text/html; charset=utf-8", status=200):
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                # Going back to a page kept by Chrome would post the state it started from over the work since.
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path in SCRIPTS:
                    return self._answer(SCRIPTS[self.path].read_bytes(), "text/javascript")
                run, slash, name = self.path[1:].partition("/")
                # Without its slash a page would post its state to the wrong address.
                if run not in site._runs or not slash:
                    return self._answer(status=404)
                page, data = site._runs[run]
                file = HERE / "pages" / ("%s.html" % (name.partition("/")[0] or page))
                if not file.exists():
                    return self._answer(status=404)
                text = file.read_text().replace("__DATA__", json.dumps(dict(data, state=site.states[run])))
                self._answer((text + FORGET).encode())

            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                site.states[self.path.split("/")[1]].update(json.loads(body))  # a run's pages each send their own part
                self._answer()

            def log_message(self, format, *args):
                pass

        self._httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self._httpd.serve_forever, daemon=True).start()

    def add(self, run, page, task):
        self._runs[run], self.states[run] = (page, task.data), task.state
        return "http://127.0.0.1:%d/%s/" % (self._httpd.server_address[1], run)
