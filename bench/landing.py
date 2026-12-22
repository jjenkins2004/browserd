"""Where a run's or a route's recording is kept until it is checked, so that nothing cut off or bad ever reaches the
task's recording (manifest.RECORDINGS), which replays answer from.

    folder = start(task_id, token)          what the run or route named token records goes here
    walls(folder, hosts)                    what stands in it where a page should be
    add(task_id, token)                     checked: into the task's recording, after what that holds
    landed(task_id)                         the tokens of all that was added to it
    set_aside(name, why, *files)            bad: out of the way, with the reason, never deleted
"""
import json
import os
import re
import shutil
import time
import urllib.parse

import manifest
import paths

LANDINGS = paths.DATA / "recordings" / "landing"  # <token>/: a recording not checked yet, as replay.py writes one
# The statuses a refusal comes with. 401 is not one: a page may say so itself, as Hugging Face's of a gated model does.
REFUSED = {403, 429, 503}
# The path of a bot check or a sign-in page (/checkpoint/continue, /ap/signin, /authwall) a site sends a run on to.
WALL = re.compile(r"[/-](?:log-?in|sign-?in|authwall|checkpoint|(?:validate)?captcha|blocked)(?:/|$)", re.I)
# What a bot check or wait page served at the page's own URL holds, and no real page recorded so far does: the scripts
# of Cloudflare's, Akamai's, Anubis's and AWS WAF's, and the titles of others'.
CHECK = re.compile(rb"_cf_chl_opt|sec-if-cpt|/\.within\.website/x/cmd/anubis|awsWafCookieDomainList|<title[^>]*>\s*(?:"
                   rb"attention required|access denied|robot or human|bot or not|are you a robot"
                   rb"|pardon our interruption|security (?:check|verification))", re.I)


def start(task_id, token):
    """A new folder for what token records, on the clock of the task's recording, if it has one. What an earlier
    attempt of token left there, cut off before it was checked, is set aside."""
    folder = LANDINGS / token
    if folder.exists():
        set_aside("%s-%s" % (task_id, token), "cut off before it was checked", folder)
    folder.mkdir(parents=True)
    clock = manifest.RECORDINGS / task_id / "clock.json"
    if clock.exists():
        shutil.copy(clock, folder)
    return folder


def walls(folder, hosts):
    """What stands in folder where a page of hosts should: a line for each bot check, sign-in page or refusal."""
    found = []
    for line in (folder / "entries.jsonl").read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        url = urllib.parse.urlsplit(entry["url"])
        if entry["type"] != "Document" or not any(
                url.hostname == host or (url.hostname or "").endswith("." + host) for host in hosts):
            continue
        body = (folder / "bodies" / entry["body"]).read_bytes() if entry.get("body") else b""
        # A redirect to a sign-in page may come straight back signed in, as YouTube's does.
        if entry["status"] in REFUSED or CHECK.search(body) or (entry["status"] == 200 and WALL.search(url.path)):
            found.append("a bot check, sign-in page or refusal at %s (%d)" % (entry["url"][:200], entry["status"]))
    return found


def add(task_id, token):
    """Move what token recorded, checked, into the task's recording, after what that holds."""
    folder, recording = LANDINGS / token, manifest.RECORDINGS / task_id
    (recording / "bodies").mkdir(parents=True, exist_ok=True)
    # Linked, so that an add() stopped here can be done again and no file the recording holds is ever half written.
    for path in [*(folder / "bodies").iterdir(), folder / "clock.json"]:
        held = recording / path.relative_to(folder)
        if not held.exists():
            os.link(path, held)
    with (recording / "entries.jsonl").open("ab") as entries:
        entries.write((folder / "entries.jsonl").read_bytes())
    with (recording / "landed.txt").open("a", encoding="utf-8") as tokens:
        tokens.write(token + "\n")
    shutil.rmtree(folder)


def landed(task_id):
    """The tokens of all that add() moved into the task's recording."""
    path = manifest.RECORDINGS / task_id / "landed.txt"
    return path.read_text(encoding="utf-8").split() if path.exists() else []


def set_aside(name, why, *files):
    """Move those of files (a folder is one too) that exist to a new folder of results/_invalid/, named after name,
    with why in its why.txt. Returns that folder."""
    aside = paths.RESULTS / "_invalid" / ("%s-%d" % (name, time.time()))
    aside.mkdir(parents=True)
    (aside / "why.txt").write_text(why + "\n", encoding="utf-8")
    for path in files:
        if path.exists():
            os.replace(path, aside / path.name)
    return aside
