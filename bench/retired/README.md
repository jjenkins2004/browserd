# retired

## Module TL;DR

The suites measured before `everyday`, retired on 2026-12-17: never use one to measure a browserd change, since
`everyday` (`../README.md`) is the benchmark. They stay runnable for the write-ups that cite them
(`../../experiments/findings/benchmark.md`, `own-profiles.md`, `text-check.md` and others) and for browserd's numbers
against other browser MCP servers, on the bench's runner, arms and rules (`python bench/run.py --suite <suite>`;
`../README.md`). `../../.claude/skills/benchmark/SKILL.md` walks an agent through a rerun.

| Suite | What it measures | Tasks | Scored by |
|---|---|---|---|
| `mcpuniverse` | research on live sites (arXiv, Hugging Face, sports stats), a JSON answer | 24, run twice (`--k 2`) | MCP-Universe's exact JSON match, and a lenient score |
| `formfactory` | actions: fill 25 real-world forms from a document, 2 records each | 50 | the submission the form server got, field by field |
| `botwall` | real live sites known for bot checks: search, name the first result | 20 | a result reported and no block (the bench's own probe) |
| `webgames` | widgets, timing, games, puzzles | 51 | the challenge's password in the answer |
| `miniwob` | synthetic form and widget drills | 38 × 2 seeds | the page's own reward |
| `clicks`, `haystack` | click accuracy on small targets; finding a fact on long pages | 9; 12 | the bench's own |
| `canvas` | pixel clicks in apps that draw (Excalidraw, Desmos, GeoGebra, diagrams.net, Maps, EtherCalc) | 6 | the app's own state, read through browserd after the run |
| `popups` | first-visit consent banners, welcome dialogs and look-alike buttons on 7 live sites (Forbes, HubSpot, Kayak, CNN, BBC, the Guardian, Sephora) | 7 | the popup seen, the press on the right button or the page's state after, and no press on its look-alike |
| `slides` | edits to a new, blank Google Slides deck per run, on the `experiments` arm's profile signed in to Google | 6 | the deck's own pptx export, read in the run's tab after the run |
| `traps` | clicks an agent never meant: a fake editor whose timed traps go up over its next target | 12 seeds | the page's own log of every trusted click and key |

The last run of the other servers' arms (2026-10-06, `pub3`) was `mcpuniverse`, `formfactory`, `webgames` and
`miniwob`. `botwall` has not been run in full.

    python bench/retired/setup.py                    fill the data folder once
    python bench/retired/sites.py start [site...]    the local sites the suites need, all or those named
    python bench/retired/sites.py stop

## Directory Layout

    retired/
      <suite>.py      a module per suite, named as the suite (mcpuniverse.py for mcpuniverse)
      ffserver.py, mwserver.py, clickserver.py, hayserver.py, trapserver.py
                      the local sites, which sites.py starts as `python -m retired.<server>`: FormFactory's Flask app
                      (5055), MiniWoB++ (4390), clicks (4395), haystack (4396), traps' editor trapapp.html (4397)
      sample.pdf      the file a FormFactory run uploads, which setup.py copies to the data folder's assets/
      setup.py        clones each benchmark at its pinned commit, builds WebGames, fetches its tasks, Flask venv
      sites.py        start|stop the local sites, detached, logs in the data folder
      cheats.py       WebGames runs whose calls read the source or name the password
      represses.py    an experiment's presses read again off its transcripts, for a suite with a STATE
      trapcheck.py    traps' scoring on synthetic logs; a real run's log against its layout history

    <data folder>/    as ../README.md says, and from setup.py and sites.py:
      MCP-Universe/, formfactory/, webgames/, miniwob-plusplus/    the benchmarks' repos
      webgames-data/hf-test.jsonl, .venv/, *.log, sites.json
      assets/sample.pdf                         formfactory.UPLOAD

## Core Abstractions & Shared Pieces

- Each `<suite>.py` here is a suite as `../README.md` defines one, listed in `run.SUITES`. `sites.py`, `setup.py`,
  `cheats.py`, `represses.py` and `trapcheck.py` put `bench/` on the import path themselves, so they run as scripts.
- **MCP-Universe's scoring** gives the benchmark's own strict score and `mcpuniverse.lenient`, which forgives
  formatting alone:
  - the JSON is taken from any text around it, unless the text holds several JSON values that differ;
  - a task whose format names keys its evaluator does not use (`Name_of_the_paper_1` where it wants the paper's
    title) is scored on its values alone, exactly, so two IDs swapped between papers still pass;
  - otherwise a value may go on after the expected one past a space (`"Onboarding — Set you up…"` for
    `"Onboarding"`), and case, spacing and a period ending a line are ignored; a value that starts with the format's
    own placeholder (`"Y or N"`) fails;
  - it leaves out `huggingface_task_0002`: its GAIA.py sits in a gated dataset that needs a Hugging Face login, which
    no arm has.
- **FormFactory's scoring:** its own evaluator scores a model's text, not a browser's submission, so `formfactory.py`
  scores the submission: a gold key names the field whose label it is (exactly, then by the field's name, then by
  prefix; `ALIASES` for one that matches none); values match after lower-casing and spacing, dates and numbers by
  value, phones by digits, a select or radio by its value or text, a gold "None" by an empty field; a textarea or list
  passes at 80% of the gold's words of 4 or more letters; `EQUIVALENT` maps 6 gold values no option says in the same
  words; file fields, gold keys naming no field, repeatable groups and "Paper Category" are not scored. A run passes
  when every scored field is right; `report.py` also gives the share of fields right.

## Agent Gotchas & Invariants (⚠️)

- **Never measure a browserd change with a suite here:** run `everyday`.
- **On MCP-Universe every arm gets one line of the bench's own,** "Find every answer with the browser, not from
  memory", after MCP-Universe's instruction; without it an arm can pass from memory. `report.py`'s `noBrowse`
  counts runs with no tool call.
- **Deviations from MCP-Universe:** only its 24 tasks scored by `playwright.is_dict_equal` run (7 Google Maps tasks need
  an API key, 4 booking tasks re-scrape booking.com when scored); the `date` server is left out; Playwright attaches to
  a signed-in profile's headed Chrome (`--cdp-endpoint`), not `--headless --isolated`; the agent is Claude Code, not its
  ReAct agent, with 30 turns, not 20.
- **WebGames** passwords sit in its site's bundle, so its system line forbids reading the source, scripts or network
  responses; `cheats.py` checks transcripts for it. Its Patience keeps its start time in 127.0.0.1:4380's
  localStorage, which the runner never resets, so clear that origin's data in each arm's profile before running
  WebGames there again. **MiniWoB++** episodes start with the page (no START cover) and last 30 minutes, not 10 to 30
  seconds; only the first counts. Its copy-paste tasks use the OS clipboard, which every arm shares: run them first
  with `--tasks copy-paste --jobs 1`. **botwall** answers are not checked against the sites. **FormFactory**'s pages
  are served with no file field required (`ffserver.py` says why).
