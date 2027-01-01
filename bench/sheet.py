#!/usr/bin/env python3
"""Writes the result sheet of finished batches into sheets/: a .md page for people and a .csv of every run. The
benchmark-sheet skill says how to use it, and what goes where the page has TO WRITE."""
import argparse
import csv
import statistics
import time

import paths
import report
import state
from suites import everyday

SHEETS = paths.BENCH / "sheets"
PAGE = """\
# Benchmark {version}, {day}

- **When:** {began} to {ended}, {zone}
- **What:** {batches}, each one tool on one model: {tasks} tasks, {repeats} runs of each. {runs:,} runs,
  ${dollars:,.2f} in all at list prices as billed. Runs set aside and done again: {aside}
- **Models:** {models}
- **Machine:** {machine}: TO WRITE. Claude Code {claude}, Chrome {chrome}
- **Settings:** TO WRITE
- **Tools:**
{tools}

## Results

{results}
Passed: the runs that met every line of their task, which are the things that have to be right at its end. ¢: a run's
mean cost in cents at list prices, its first request priced as if it was cached. s: the median run's seconds. A run that
timed out counts as failed and as {timeout} s; its cost is not known, so no cost here includes it. A row is over the
tasks that its tool ran, and two rows close to each other can differ by luck alone. Before you quote a number, read in
[the benchmark's README](../README.md) what is to be said beside it.

{more}
{starts}
## What happened

TO WRITE

## Each task

{each}
## Every run

[{name}.csv]({name}.csv) has a line for each run:

- `live`: whether its task ran on the real site, in a test account, and not on a recording of it.
- `lines_met`, `lines`: how many of its task's lines it met, and how many there are.
- `cents`, `cents_billed`: its cost with the first request priced as if it was cached (¢), and as it was billed.
- `turns`: how often the model was asked. `tokens_in` counts what was read from the cache too.
- `tool_errors`: its calls that failed. `missing_pages`: how often it asked for a page that was not recorded.

List prices, in dollars a million tokens, as input / cache write / cache read / output: {prices}.
"""


def tool_name(config):
    return ("browserd " if config["arm"] == "browserd" else "") + config["browser_version"]


def model_name(model):
    return model.removeprefix("claude-").replace("-", " ", 1).replace("-", ".").capitalize()


def rows(folder, config):
    tasks = everyday.load()
    for run in report.score(folder):
        verdict, late = state.verdict(folder, "%s-r%d" % (run["task"], run["rep"])), run["end"] == "timed out"
        if not verdict:
            raise SystemExit("%s-r%d of %s is not graded" % (run["task"], run["rep"], folder.name))
        yield {
            "tool": tool_name(config), "model": config["model"], "task": run["task"], "rep": run["rep"],
            "live": tasks[run["task"]].signed_in,
            "result": "timed out" if late else "passed" if run["passed"] else "failed",
            "lines_met": sum(line["met"] for line in verdict["items"]), "lines": len(verdict["items"]),
            "seconds": run["seconds"], "turns": run["turns"],
            "cents": None if late else round(run["cents"], 4),
            "cents_billed": None if late else round(run["cents_billed"], 4),
            "tokens_in": None if late else run["tokens_in"], "tokens_out": None if late else run["tokens_out"],
            "tool_calls": run["tool_calls"], "tool_errors": run["tool_errors"], "missing_pages": len(run["gaps"]),
            "ended": time.strftime(state.CLOCK, time.localtime(run["ended"]))}


def figure(shape, middle, runs, column):
    values = [run[column] for run in runs if run[column] is not None]
    return shape.format(middle(values)) if values else "–"


def passed(runs):
    return "%d/%d" % (sum(run["result"] == "passed" for run in runs), len(runs))


def table(words, head, lines):
    return "".join("| %s |\n" % " | ".join(map(str, line)) for line in [
        head, ["---"] * words + ["--:"] * (len(head) - words), *lines])


def folded(title, body):
    return "<details><summary>%s</summary>\n\n%s\n</details>\n" % (title, body)


def results(batches, tools, models):
    def cells(runs):
        return [passed(runs), figure("{:.2f}", statistics.fmean, runs, "cents"),
                figure("{:.0f}", statistics.median, runs, "seconds")] if runs else ["–"] * 3
    return table(1, ["Tool", *(cell for model in models for cell in (model_name(model), "", ""))], [
        ["", *["passed", "¢", "s"] * len(models)],
        *([tool, *(cell for model in models for cell in cells(batches.get((tool, model))))] for tool in tools)])


def more(batches):
    return table(2, ["Model", "Tool", "Lines met", "¢ as billed", "Turns", "Tokens in", "Tokens out", "Failed calls",
                     "Timed out", "Page missing"], [
        [model_name(model), tool, "%.1f%%" % (100 * statistics.fmean(run["lines_met"] / run["lines"] for run in runs)),
         figure("{:.2f}", statistics.fmean, runs, "cents_billed"), figure("{:g}", statistics.median, runs, "turns"),
         *(figure("{:,.0f}", statistics.median, runs, column) for column in ("tokens_in", "tokens_out")),
         sum(run["tool_errors"] for run in runs), sum(run["result"] == "timed out" for run in runs),
         sum(run["missing_pages"] > 0 for run in runs)] for (tool, model), runs in batches.items()])


def starts(folders, configs, batches):
    lines = []
    for folder, config in zip(folders, configs):
        times = [start["time"] for start in config["starts"]]
        for start, until in zip(config["starts"], [*times[1:], "9999"]):
            lines.append([model_name(config["model"]), folder.name, start["time"], start["commit"], sum(
                start["time"] <= run["ended"] < until for run in batches[tool_name(config), config["model"]])])
    return table(4, ["Model", "Folder", "Started", "Benchmark's commit", "Runs"], lines)


def each_task(batches, model):
    columns = {tool: runs for (tool, its), runs in batches.items() if its == model}

    def cell(task, runs):
        if not (runs := [run for run in runs if run["task"] == task]):
            return "–"
        wins = passed(runs) if all(run["result"] == "passed" for run in runs) else "**%s**" % passed(runs)
        return "%s\xa0%s¢\xa0%ss" % (wins, figure("{:#.3g}", statistics.fmean, runs, "cents").removesuffix("."),
                                     figure("{:.0f}", statistics.median, runs, "seconds"))
    return table(1, ["Task", *columns], [[task, *(cell(task, runs) for runs in columns.values())] for task in sorted(
        {run["task"] for runs in columns.values() for run in runs})])


def prices(model):
    said = "%s %s" % (model_name(model), " / ".join("%g" % price for price in report.PRICES[model]))
    if model in report.LONG:
        said += " (for a prompt over {:,} tokens {})".format(
            report.LONG[model][0], " / ".join("%g" % price for price in report.LONG[model][1]))
    return said


def page(name, folders, configs, batches):
    runs = [run for its in batches.values() for run in its]
    tools, models = (list(dict.fromkeys(key[place] for key in batches)) for place in (0, 1))
    left_out = {tool: sorted(set(everyday.TASKS).difference(*(
        config["plan"] for config in configs if tool_name(config) == tool))) for tool in tools}
    ended = max(run["ended"] for run in runs)
    return PAGE.format(
        name=name, day=name[:10], version=configs[0]["benchmark_version"],
        began=min(config["started"] for config in configs)[:16], ended=ended[:16],
        zone=time.strftime("%Z", time.localtime(time.mktime(time.strptime(ended, state.CLOCK)))),
        batches="%d batch%s" % (len(configs), "es" * (len(configs) > 1)),
        tasks=len({run["task"] for run in runs}), runs=len(runs),
        repeats=" or ".join(map(str, sorted({wanted for config in configs for wanted in config["plan"].values()}))),
        aside=sum(map(report.aside, folders)), dollars=sum(run["cents_billed"] or 0 for run in runs) / 100,
        models=", ".join(map(model_name, models)), machine=configs[0]["machine"],
        claude=configs[0]["pins"]["claude_code"],
        chrome=" and ".join(sorted({start["chrome"] for config in configs for start in config["starts"]})),
        tools="\n".join("  - %s: TO WRITE%s" % (tool, "".join(
            "; never ran `%s`" % task for task in left_out[tool])) for tool in tools),
        results=results(batches, tools, models), timeout=state.TIMEOUT,
        more=folded("Each batch: more numbers", more(batches) + "\nLines met, ¢: a run's mean. Turns, tokens: the "
                    "median run's; tokens in count those read from the cache.\nFailed calls: of all runs. Page "
                    "missing: runs that asked for a page that was not recorded.\n"),
        starts=folded("Each batch: when it ran, on which commit of the benchmark, and its folder in the data folder's "
                      "<code>results/</code>", starts(folders, configs, batches)),
        each="".join(folded("%s: runs passed (bold: not all), mean ¢, median seconds" % model_name(model),
                            each_task(batches, model)) for model in models), prices="; ".join(map(prices, models)))


def write(folders, word=""):
    configs = [report.read_config(folder) for folder in folders]
    for what, value in (("version of the benchmark", lambda config: config["benchmark_version"]),
                        ("kind of machine", lambda config: config["machine"]),
                        ("Claude Code", lambda config: config["pins"]["claude_code"])):
        if len(found := {value(config) for config in configs}) > 1:
            raise SystemExit("one sheet is for one %s, and these folders have %s" % (what, " and ".join(sorted(found))))
    day = min(config["started"] for config in configs)[:10]
    name = "_".join(filter(None, [day, configs[0]["benchmark_version"], word]))
    page_file, table_file = (SHEETS / (name + end) for end in (".md", ".csv"))
    if page_file.exists() or table_file.exists():
        raise SystemExit("%s is there already, and a sheet is never written over: --word names another of its day"
                         % name)
    batches = {}
    for folder, config in zip(folders, configs):
        if state.left(folder):
            raise SystemExit("%s is not finished: %s" % (folder.name, state.summary(folder)))
        if (key := (tool_name(config), config["model"])) in batches:
            raise SystemExit("two of these folders are of %s on %s: they take a sheet each" % key)
        batches[key] = list(rows(folder, config))
    text, runs = page(name, folders, configs, batches), [run for its in batches.values() for run in its]
    SHEETS.mkdir(exist_ok=True)
    page_file.write_text(text, encoding="utf-8", newline="\n")
    with table_file.open("w", encoding="utf-8", newline="") as opened:
        lines = csv.DictWriter(opened, runs[0], lineterminator="\n")
        lines.writeheader()
        lines.writerows(runs)
    print("wrote %s and %s" % (page_file, table_file))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folders", nargs="+", metavar="folder")
    parser.add_argument("--word", default="", help="a word more in its name, for a second sheet of one day")
    given = parser.parse_args()
    write([paths.RESULTS / folder for folder in given.folders], given.word)
