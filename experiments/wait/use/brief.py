"""Print the run brief for one flow, or with no argument the order to run every flow in.

The order deals the categories round-robin, so flows running side by side are from different categories (all but the
last few) and rarely hit the same site.
"""
import json
import sys
from itertools import zip_longest
from pathlib import Path

HERE = Path(__file__).parent
FLOWS = HERE.parents[2] / "bench" / "tasks" / "flows"
ACCOUNTS = {
    None: "not needed for this task",
    "google": "yes: the Testbed profile is signed in to its Google test account (Gmail, Drive, Docs, Calendar)",
    "microsoft": "yes: the Testbed profile is signed in to its Microsoft test account (Outlook, Office online)",
    "github": "yes: the Testbed profile is signed in to its GitHub test account",
    "slack": "yes: the Testbed profile is signed in to the test Slack workspace 'browserd Testbed'",
    "notion": "yes: the Testbed profile is signed in to its Notion test account",
    "reddit": "yes: the Testbed profile is signed in to its Reddit test account",
    "amazon": "yes: the Testbed profile is signed in to its Amazon test account",
    "linkedin": "yes: the Testbed profile is signed in to its LinkedIn test account",
}


def flows():
    by_category = [json.loads(path.read_text()) for path in sorted(FLOWS.glob("*.json"))]
    return [flow for row in zip_longest(*by_category) for flow in row if flow]


def brief(flow):
    fields = {
        "ID": flow["id"], "CATEGORY": flow["category"], "START": flow["start"], "SITES": ", ".join(flow["sites"]),
        "GOAL": flow["goal"], "GETS": flow["gets"], "DONE": flow["done_when"], "NEVER": flow["never"],
        "ACCOUNT": ACCOUNTS[flow["account"]], "MINUTES": str(flow["minutes"]),
    }
    text = (HERE / "briefs" / "flow-run.md").read_text()
    for key, value in fields.items():
        text = text.replace("{" + key + "}", value)
    return text


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(brief({flow["id"]: flow for flow in flows()}[sys.argv[1]]))
    else:
        print("\n".join(flow["id"] for flow in flows()))
