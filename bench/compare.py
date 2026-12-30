"""Says whether a new browserd is cheaper and faster than an old one, on the runs that both their folders have."""
import math
import random
import statistics

FEWEST = 10  # tasks; the range of fewer calls a change where there is none in more than one case of ten
APART = 3600  # seconds between a run and its counterpart past which their times are not judged
DRAWS = 4000
MEASURES = {"cents": ("cost", "CHEAPER", "DEARER"), "seconds": ("time", "FASTER", "SLOWER")}
# The change from which each is called, if two tasks in three agree. Then what 95% of quick runs' sizes are within, and
# the change that 5% of those left unclear still hide, in points. Worked out from the stored runs of the quick tasks on
# Sonnet 5.6, 2 runs a side.
QUICK = {"cents": (-0.10, 0.11, 10, 14), "seconds": (-0.12, 0.14, 14, 18)}


def _percent(log):
    return round(100 * math.expm1(log))


def _range(changes):
    draw = random.Random(1)
    means = [statistics.fmean(draw.choices(changes, k=len(changes))) for _ in range(DRAWS)]
    low, *_, high = statistics.quantiles(means, n=40)
    return low, high


def _judge(measure, changes, quick):
    name, less, more = MEASURES[measure]
    if len(changes) < FEWEST:
        return "NOT JUDGED in %s: only %d tasks to compare, and it takes %d" % (name, len(changes), FEWEST)
    change = statistics.fmean(changes)
    fell = sum(one < 0 for one in changes)
    rose = sum(one > 0 for one in changes)
    low, high = _range(changes)
    said = "" if quick else " (95%% range %+d%% to %+d%%)" % (_percent(low), _percent(high))
    down, up, off, hidden = QUICK[measure]
    agree = math.ceil(len(changes) * 2 / 3)
    lower, higher = (change <= math.log1p(down), change >= math.log1p(up)) if quick else (high < 0, low > 0)
    if quick and (lower and fell < agree or higher and rose < agree):
        return "NO CLEAR CHANGE in %s: %+d%%, but too few tasks agree: lower in %d of %d, higher in %d." % (
            name, _percent(change), fell, len(changes), rose)
    if not lower and not higher:
        return "NO CLEAR CHANGE in %s: %+d%%%s, lower in %d of %d tasks. Luck alone can do this%s." % (
            name, _percent(change), said, fell, len(changes),
            ", and a real change of up to about %d%% can hide here" % hidden if quick else "")
    return "%s by about %d%%%s, in %d of %d tasks.%s" % (
        less if lower else more, abs(_percent(change)), said, fell if lower else rose, len(changes),
        " Trust the direction; the size can be off by %d points." % off if quick else "")


def verdict(configs, columns):
    versions = [config.get("pins", {}).get("claude_code") for config in configs]
    if versions[0] != versions[1]:
        return ["NOT JUDGED: the runs are not known to be of one version of Claude Code: %s and %s" % tuple(versions)]
    quick = any(config.get("quick") for config in configs)
    before, after = ({(run["task"], run["rep"]): run for run in runs} for runs in columns)
    both = sorted(before.keys() & after.keys())
    if not both:
        return ["NOT JUDGED: the two folders have no run in common"]
    tasks = {task: [run for run in both if run[0] == task] for task, _ in both}
    lines = ["%s against %s, on the %d runs of %d tasks that both have" % (
        configs[1]["browser_version"], configs[0]["browser_version"], len(both), len(tasks))]
    apart = statistics.median(abs(after[run]["ended"] - before[run]["ended"]) for run in both)
    for measure in MEASURES:
        if measure == "seconds" and apart > APART:
            lines.append("NOT JUDGED in time: the two ran %.1f hours apart, and the machine's load alone can change "
                         "times by a fifth. To judge it, run both, one after the other." % (apart / 3600))
            continue
        changes = []
        for runs in tasks.values():
            pairs = [(before[run][measure], after[run][measure]) for run in runs
                     if before[run][measure] is not None and after[run][measure] is not None]
            if pairs:
                was, now = map(statistics.fmean, zip(*pairs))
                changes.append(math.log(now / was))
        lines.append(_judge(measure, changes, quick))
    for name, runs in tasks.items():
        failed = [sum(side[run]["passed"] is False for run in runs) for side in (before, after)]
        if failed[1]:
            lines.append("CHECK: %s failed in %d of %d runs, and in %d with the old version." % (
                name, failed[1], len(runs), failed[0]))
    blank = ["%s-r%d" % run for run in both if after[run]["passed"] is None]
    if blank:
        lines.append("NOT GRADED: " + ", ".join(blank))
    passed = [sum(bool(side[run]["passed"]) for run in both) for side in (before, after)]
    lines.append("Passed: %d of %d runs, and %d with the old version." % (passed[1], len(both), passed[0]))
    return lines
