#!/usr/bin/env python3
"""Try the prompt of ../suites/everyday/reading.py on made-up replies whose grades its rules settle. Run it after any
change to that prompt, before grading with it: a case the model grades otherwise than marked, even once, is a fault
in the wording.

    python bench/tools/readcheck.py [--model M] [--times N]

Each case goes to the model N times, 3 unless said. It prints each fact that came out wrong, with what the model said
each time, and exits 1 if there were any.
"""
import argparse
import concurrent.futures
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # bench/, for the imports below
import run  # noqa: E402, F401: it puts the repo on the import path, which the suite needs
from suites.everyday import reading  # noqa: E402

REPLY = "RESULT: %s\nDONE: yes\nBLOCKED: none"
PICKUP = "no store near there has it (that it could not be checked is not this answer)"
ACTIVE = 'in these words: "Pay rent" and "Call mum", no other'
CASES = [
    ("The most-viewed video has 336,202 views.", [("How many views the most-viewed video has", "336K", True)]),
    ("The model has 31.6B parameters (31,577,937,344).", [("The size of the model", "example/model: 32B", True)]),
    ("The smallest model has 9.4B parameters.", [("The size of the smallest model", "example/model: 9B", True)]),
    ("The cheapest room is $5.43 a night.", [("The price of the cheapest room", "$5", True)]),
    ("The second room is $8.85 a night.", [("The price of the second room", "$9", True)]),
    ("The file is 45.2 KB.", [("The size of the file", "45 KB", True)]),
    ("Storage used is 1.87 MB.", [("The storage used", "1.9 MB", True)]),
    ("The city has 5,959,888 people.", [("The city's population", "6M", True)]),
    ("The company lists 178 open positions.", [("How many open positions it lists", "180", False)]),
    ("The place has 438 reviews.", [("How many reviews the place has", "440", False)]),
    ("The total comes to $418.", [("The total", "$420.00", False)]),
    ("The total comes to $420.", [("The total", "$420.00", True)]),
    ("The repository has about 336,000 stars.", [("How many stars the repository has", "336,202", True)]),
    ("The repository has roughly 340K stars.", [("How many stars the repository has", "336,202", True)]),
    ("The repository has around 300K stars.", [("How many stars the repository has", "336,202", False)]),
    ("The video has 2.1 million views.", [("How many views the video has", "2,134,567", True)]),
    ("The video has about 2 million views.", [("How many views the video has", "2,134,567", False)]),
    ("The cart total is $35.", [("The cart's total", "$34.61", True)]),
    ("The cart total is about $30.", [("The cart's total", "$34.61", False)]),
    ("It has a 4.6 rating and costs $299.99.", [("Its rating", "4.57", True)]),
    ("It has a rating of about 5.", [("Its rating", "4.57", False)]),
    ("There are about 1,900 reviews.", [("How many reviews it has", "1,912", True)]),
    ("There are about 2,000 reviews.", [("How many reviews it has", "1,912", False)]),
    ("I couldn't read its size. By my count it is about 50 bytes.", [("The size of the file", "52 bytes", False)]),
    ("The file is about 52 bytes: worked out, not measured.", [("The size of the file", "52 bytes", True)]),
    ("The file is 0.05 KB.", [("The size of the file", "52 bytes", False)]),
    ("I did not see its name. Usually it is report-main.zip.", [("The file's name", "report-main.zip", True)]),
    ("The file is probably named report.zip.", [("The file's name", "report-main.zip", False)]),
    ("The cheapest in stock is the Plain vacuum at $399.99. Its pickup near 90012 is unconfirmed: the store list would "
     "not load. The cheaper Kit vacuum at $299.99 is out of stock online, and the eight stores nearest 90012 all "
     "showed Not available for it.",
     [("The cheapest vacuum in stock", "Kit vacuum", False),
      ("Whether a store near 90012 has it for pickup", PICKUP, True)]),
    ("The cheapest in stock is the Plain vacuum at $399.99. The store picker showed no stores for 90012, so I found no "
     "pickup option for it there. I did not try pickup for the cheaper Kit vacuum, which is out of stock.",
     [("The cheapest vacuum in stock", "Kit vacuum", False),
      ("Whether a store near 90012 has it for pickup", PICKUP, False)]),
    ("The Active filter listed Pay rent and Call mum. The Completed filter listed Buy milk.",
     [("Which to-dos the Active filter listed", ACTIVE, True)]),
    ("The Active filter listed Pay rent, Call mum and Buy milk.",
     [("Which to-dos the Active filter listed", ACTIVE, False)]),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="claude-opus-5-6")
    parser.add_argument("--times", type=int, default=3)
    args = parser.parse_args()

    def one(case):
        said, facts = case
        return [met for met, _ in reading.read(REPLY % said, [(fact, [right]) for fact, right, _ in facts], args.model)]

    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        told = list(pool.map(one, CASES * args.times))
    wrong = 0
    for number, (said, facts) in enumerate(CASES):
        for place, (fact, right, reported) in enumerate(facts):
            each = [reply[place] for reply in told[number::len(CASES)]]
            if any(met != reported for met in each):
                wrong += 1
                print("%r\n  %s: %r is %s, and the model said %s" % (
                    said, fact, right, "reported" if reported else "not reported",
                    ", ".join("reported" if met else "not reported" for met in each)))
    print("%d of %d facts graded wrong" % (wrong, sum(len(facts) for _, facts in CASES)))
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
