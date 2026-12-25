"""How each run first pressed a thing that no name picks out (not in the snapshot, or sharing its name), on three tasks:
python3 presses.py <results folder> ..."""
import argparse
import re

import transcripts

THINGS = {
    "maps-places-01": "pizza near .*",
    "price-compare-03": "price:? low to high",
    "web-app-records-05": "open( in side peek.*)?",
}
LABEL = re.compile(r'uid=(\w+) \w+ "((?:[^"\\]|\\.)*)"')


def first_press(run):
    labels = {}
    for step in run.steps:
        if step.press:
            aimed_at = step.sent.get("name") or step.sent.get("on") or labels.get((step.tab, step.sent.get("uid")), "")
            if re.fullmatch(THINGS[run.task], aimed_at, re.I):
                return step
        labels.update({(step.tab, uid): label for uid, label in LABEL.findall(step.said)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="+", metavar="folder")
    for folder in parser.parse_args().folders:
        print(folder)
        presses = [(run, first_press(run)) for run in transcripts.read_batch(folder) if run.task in THINGS]
        for run, step in presses:
            if step:
                said = re.search("^(?!the pointer is at).+", step.said, re.M)
                print("  %-18s r%s  reply %2d  %-10s  %-7s  %.90s" % (
                    run.task, run.number, step.reply, step.press, step.ended, said[0] if said else ""))
            else:
                print("  %-18s r%s  never pressed it" % (run.task, run.number))
        print("  by name first in %d of %d runs\n" % (
            sum(step is not None and step.press == "by name" for _, step in presses), len(presses)))


if __name__ == "__main__":
    main()
