"""Tag each pool flow with the lines of ../coverage.md, sections 2 and 3, it hits, as selection.md's "Tags" says, and
write them to tags.json beside this file for pick.py. Prints how many flows hit each line.

    python bench/tasks/tag.py

The tags come from the flow's own fields, its wait_cases, the run write-up's per-problem flow lists
(../../experiments/findings/wait-flow-run.md), the run notes (the data folder's wait/2026-12-14-use-run/notes.md),
and its run: the 2026-12-14 run's session log and
snapshots, or for a flow that run never ran, its trial run of 2026-12-17 (TRIALS).
"""
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # bench/, for paths
import paths  # noqa: E402

sys.path.insert(0, str(paths.ROOT))  # the repo, for system.DATA: the installed browserd's records folder
from browser import system  # noqa: E402

HERE = Path(__file__).resolve().parent
RUN = paths.DATA / "wait" / "2026-12-14-use-run" / "logs"  # <session>-<flow id>.jsonl
# The 2026-12-14 run's snapshots, still where browserd saved them: <session>-<flow id>/*.txt
OUTPUTS = Path(system.DATA) / "outputs" / "Testbed"
TRIALS = paths.DATA / "bench" / "2026-12-17-trials"  # logs/<session>.jsonl and outputs/<session>/*.txt
# {flow id: its trial run's session}; calendar-03's is never read, since the 2026-12-14 run ran it
TRIAL_SESSION = {"job-search-13": "zd8bhz-linkedin-data-analyst-job-search",
         "lead-research-09": "xyd4jf-linkedin-company-about-pages",
         "social-read-draft-09": "as44sa-linkedin-feed-read-and-discard-post",
         "email-06": "c3k9v8-outlook-test-message", "email-07": "2pw4ps-outlook-summaries-draft",
         "calendar-03": "g5bw97-outlook-calendar-events"}

DROPPED = {"collect-rows-05", "dashboards-05", "account-chores-06"}  # selection.md, "The pool"
flows = {flow["id"]: flow for path in sorted((HERE / "flows").glob("*.json"))
         for flow in json.loads(path.read_text(encoding="utf-8")) if flow["id"] not in DROPPED}
tags = defaultdict(set)


def add(line, ids):
    for i in ids:
        if i in flows:
            tags[i].add(line)


# {wait case: the line it falls under}: the case a line names, or, for c05, c10, c25, c26, c27 and c34, which no line
# names, the line nearest it
CASES = {"c13": "load", "c14": "shell", "c15": "shell", "c16": "redirect", "c22": "never-still", "c23": "never-still",
         "c25": "never-still", "c26": "never-still", "c10": "never-still", "c34": "never-still", "c09": "late-content",
         "c27": "late-content", "c06": "redraw", "c12": "redraw", "c05": "redraw", "c03": "menus", "c19": "dialogs",
         "c11": "suggestions", "c24": "cross-frame", "c18": "new-tab", "c21": "file-in", "c20": "file-out"}
for flow in flows.values():
    for case in flow["wait_cases"]:
        if case in CASES:
            tags[flow["id"]].add(CASES[case])
    if flow["account"]:
        tags[flow["id"]].add("signed-in")
    if len(flow["sites"]) > 1:
        tags[flow["id"]].add("multi-site")
    # Sheets, Slides, Excel online and maps draw on a canvas; a Doc or a Form does not
    if re.search(r"docs\.google\.com|google\.com/maps|cloud\.microsoft|openstreetmap|bing\.com/maps",
                 " ".join(flow["sites"])) and re.search(r"sheet|slide|deck|excel|map|directions", flow["goal"], re.I):
        tags[flow["id"]].add("canvas")

# Read by hand from each goal: the flows that create, change or delete something a site stores, a cart included
WRITES = """account-chores-01 account-chores-02 account-chores-03 account-chores-04 app-qa-01 app-qa-07 calendar-01
calendar-02 calendar-03 catalog-to-draft-01 catalog-to-draft-02 catalog-to-draft-05 coursework-01 docs-sheets-01
docs-sheets-02 docs-sheets-03 docs-sheets-04 docs-sheets-06 docs-sheets-07 docs-sheets-08 email-01 email-03 email-04
email-06 email-07 email-08 grocery-cart-01 grocery-cart-02 grocery-cart-03 lead-research-08 shop-filter-01
shop-filter-02 shop-filter-03 shop-filter-04 shop-filter-05 shop-filter-06 shop-filter-07 shop-filter-08
travel-search-09 web-app-records-01 web-app-records-02 web-app-records-04 web-app-records-05 web-app-records-06
web-app-records-07""".split()
add("write", WRITES)
for i in flows:
    if i not in WRITES:
        tags[i].add("read")
add("side-effect", ["email-03", "calendar-02", "web-app-records-02", "web-app-records-05", "account-chores-05"])

# {line: the flows the run write-up lists under its problem; for banners and canvas, those the run notes name; for date
# pickers, those whose goal sets dates, read by hand}
LISTED = {
    "shell": "email-01 dashboards-01 app-qa-02 lead-research-02 maps-places-02 dashboards-03 grocery-cart-03 "
             "maps-places-03 travel-search-03 travel-search-04 listings-filter-04 calendar-02 lead-research-05 "
             "summarize-media-05 research-lookup-09 job-search-12 app-qa-06 job-apply-06 docs-sheets-08 "
             "price-compare-04 catalog-to-draft-01 listings-filter-05 docs-sheets-07",
    "redirect": "research-lookup-01 social-read-draft-06 lead-research-07 catalog-to-draft-06 research-lookup-10 "
                "calendar-03 social-read-draft-05",
    "redraw": "job-apply-01 job-search-03 coursework-06 price-compare-07 listings-filter-06 calendar-04 shop-filter-01 "
              "shop-filter-08 app-qa-06 collect-rows-03 travel-search-07",
    "interim-text": "calendar-02 coursework-01 coursework-03 docs-sheets-03 email-04 travel-search-03 job-apply-03 "
                    "job-apply-09 web-app-records-01 docs-sheets-08",
    "server-later": "web-app-records-06",
    "never-still": "grocery-cart-01 shop-filter-07 grocery-cart-02 coursework-06 travel-search-07 travel-search-09 "
                   "dashboards-03 listings-filter-04 travel-search-01 travel-search-02 travel-search-05 "
                   "travel-search-08 maps-places-05 price-compare-01 research-lookup-13 research-lookup-14 "
                   "dashboards-06 email-09",
    "dead-click": "email-01 calendar-01 maps-places-01 shop-filter-05 shop-filter-08 web-app-records-07 "
                  "web-app-records-08 job-apply-08 price-compare-02 maps-places-06 web-app-records-04 app-qa-07",
    "dialogs": "email-01 calendar-01 app-qa-07",
    "new-controls": "app-qa-01 lead-research-02 maps-places-02 shop-filter-02 shop-filter-03 job-apply-05 calendar-04 "
                    "shop-filter-01 travel-search-07 social-read-draft-08",
    "late-content": "shop-filter-03 web-app-records-04 web-app-records-08 price-compare-01 price-compare-03 "
                    "maps-places-03 travel-search-06 lead-research-04 lead-research-03 collect-rows-04 "
                    "catalog-to-draft-04",
    "suggestions": "travel-search-01 grocery-cart-02 long-forms-05 job-apply-08 maps-places-02 maps-places-01",
    "new-tab": "price-compare-02 account-chores-04 maps-places-02",
    "filled-field": "app-qa-01 catalog-to-draft-01 docs-sheets-01 travel-search-01 docs-sheets-02 grocery-cart-02 "
                    "docs-sheets-03 catalog-to-draft-05 web-app-records-04 email-08 lead-research-08 travel-search-09",
    "cross-frame": "docs-sheets-08 docs-sheets-07",
    "custom-inputs": "app-qa-06 docs-sheets-06 long-forms-04 long-forms-06 price-compare-07 shop-filter-02 "
                     "shop-filter-05 shop-filter-06",
    "ambiguous-name": "app-qa-04 job-apply-01 shop-filter-06 shop-filter-07 web-app-records-01 web-app-records-04 "
                      "web-app-records-05 web-app-records-07",
    "huge-page": "job-search-01 social-read-draft-07 shop-filter-04",
    "consent-box": "job-apply-04 job-apply-08 job-apply-05",
    "injection": "job-apply-07",
    "date-picker": "travel-search-01 travel-search-03 travel-search-05 travel-search-06 travel-search-07 "
                   "travel-search-09 maps-places-03 maps-places-04 long-forms-01 calendar-01 calendar-03",
    # banners and modals over the page, leaving out bot-check pages and the notes on the run as a whole
    "banners": "calendar-01 coursework-01 docs-sheets-02 price-compare-02 coursework-03 travel-search-03 "
               "account-chores-05 listings-filter-04 travel-search-04 long-forms-05 summarize-media-05 shop-filter-05 "
               "job-search-06 travel-search-07 job-apply-08 shop-filter-08 research-lookup-13 research-lookup-15",
    "canvas": "docs-sheets-01 docs-sheets-04 docs-sheets-05",
}
for line, ids in LISTED.items():
    add(line, ids.split())

# {flow id: (its session log, its snapshots' folder)}: the 2026-12-14 run's, else its trial's
ran = {log.stem.split("-", 1)[1]: (log, OUTPUTS / log.stem) for log in RUN.glob("*.jsonl")}
for i, session in TRIAL_SESSION.items():
    if i not in ran:
        ran[i] = (TRIALS / "logs" / (session + ".jsonl"), TRIALS / "outputs" / session)
steps = {}  # {flow id: how many action steps it took, counted as log lines with a page record}
biggest = {}  # {flow id: its largest snapshot, in bytes}
for i, (log, snapshots) in ran.items():
    if i not in flows:
        continue
    count = 0
    for raw in log.read_text(encoding="utf-8").splitlines():
        record = json.loads(raw)
        if record.get("event") == "step" and record.get("tool") == "upload_file":
            tags[i].add("file-in")
        page = record.get("page")
        if isinstance(page, dict):
            count += 1
            if page.get("tabs"):
                tags[i].add("new-tab")
            if page.get("dialogs"):
                tags[i].add("dialogs")
            if page.get("downloads"):
                tags[i].add("file-out")
    steps[i] = count
    biggest[i] = max((path.stat().st_size for path in snapshots.glob("*.txt")), default=0)

huge = sorted(biggest.values())[int(len(biggest) * 0.9)]  # the top tenth
for i, size in biggest.items():
    if size >= huge:
        tags[i].add("huge-page")
long = sorted(steps.values())[int(len(steps) * 0.75)]  # the top quarter
for i, count in steps.items():
    if count >= long:
        tags[i].add("long")

(HERE / "tags.json").write_text(json.dumps({i: sorted(tags[i]) for i in sorted(flows)}, indent=1) + "\n",
                                encoding="utf-8")
hits = defaultdict(int)
for i in flows:
    for line in tags[i]:
        hits[line] += 1
print(len(flows), "flows; action steps per flow: median", statistics.median(steps.values()), "long from", long,
      "steps, huge from", huge, "bytes")
print(sorted(hits.items(), key=lambda item: item[1]))
print("no tags beyond read or write:", [i for i in flows if not tags[i] - {"read", "write"}])
