"""The package.json in a GitHub repo for a replayed run: a fake for bench/replay.py's replaying() that answers the
file's page and its raw address on the repo's default branch, if the recording has a page of the repo that lists the
file and the npm page of a package that names the repo. The rest it leaves to addresses.py.

The file was never recorded. It is made of five fields of npm's page: the package's name, description, keywords,
license and repository (npm's full address, however the file writes it). Assumed: they are the same on the branch as in
the last version published on npm. Left out: the version and what it depends on, as the branch may be ahead of that
version, and every other field, such as its homepage and scripts. The page is written by hand, far plainer than GitHub's
own.
"""
import html
import json
import re

from suites import fakes
from suites.fakes import addresses

PACKAGE = "https://www.npmjs.com/package/"
CONTEXT = "window.__context__ = "
LISTED = re.compile(r'href="/([^"/]+/[^"/]+)/blob/([^"/]+)/package\.json"')
FIELDS = ("name", "description", "keywords", "license", "repository")


class Repos(addresses.Addresses):
    def __init__(self, folder):
        super().__init__(folder)
        pages = [(entry["url"].lower(), fakes.body(folder, entry).decode("utf-8")) for entry in fakes.entries(folder)
                 if entry["type"] == "Document" and entry["status"] == 200 and entry.get("body")]
        files, self._answers = {}, {}
        for url, page in pages:
            if url.startswith(PACKAGE):
                package = json.JSONDecoder().raw_decode(page.split(CONTEXT, 1)[1])[0]["context"]["packument"]
                file = {name: package[name] for name in FIELDS if package.get(name)}
                files[(package.get("repository") or "").lower()] = json.dumps(file, indent=2, ensure_ascii=False) + "\n"
        for url, page in pages:
            if url in files and (listed := LISTED.search(page)):
                repo, branch = listed.groups()
                self._answers[("https://raw.githubusercontent.com/%s/%s/package.json" % (repo, branch)).lower()] = (
                    "text/plain; charset=utf-8", files[url])
                self._answers[("https://github.com/%s/blob/%s/package.json" % (repo, branch)).lower()] = (
                    "text/html; charset=utf-8", _page(repo, branch, files[url]))

    def answer(self, request, recorded):
        file = self._answers.get(request["url"].lower())
        if file and request["method"] == "GET" and request["type"] == "Document" and not recorded(**request):
            kind, text = file
            return 200, [{"name": "Content-Type", "value": kind}], text.encode("utf-8")
        return super().answer(request, recorded)


def _page(repo, branch, file):
    title = "%s/package.json at %s · %s · GitHub" % (repo.partition("/")[2], branch, repo)
    return '<!doctype html><title>%s</title><p><a href="/%s">%s</a></p><h1>package.json</h1><pre>%s</pre>' % (
        html.escape(title), repo, repo, html.escape(file))
