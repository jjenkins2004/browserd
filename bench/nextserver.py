"""browserd's server from a worktree, run beside the main one on ports of its own, with that worktree's own .run/ for
its state, logs and records, so the main server (9230) is never restarted. Only the ports differ from the tree's code.

    python bench/nextserver.py --tree PATH [--port N]      serve, in the foreground: MCP on N, the page on N+1
    python bench/nextserver.py --tree PATH --profile NAME [--from N]  first add a profile (its own Chrome folder, and
                                                                    a port from N up) there, unless it has it

The tree is a git worktree of its own, never the checkout the main server runs from, whose .run/ it would share; the
port defaults to 9250.
"""
import argparse
import os
import sys

BENCH_PORT = 9240  # the first Chrome port a bench profile may take, unless --from gives another

parser = argparse.ArgumentParser()
parser.add_argument("--tree", required=True)
parser.add_argument("--port", type=int, default=9250)
parser.add_argument("--profile")
parser.add_argument("--from", dest="first", type=int, default=BENCH_PORT,
                    help="the first Chrome port the profile may take: each bench server beside another needs its own")
args = parser.parse_args()
args.tree = os.path.abspath(args.tree)
if not os.path.isfile(os.path.join(args.tree, ".git")):  # a worktree has a .git file; a main checkout, a folder
    raise SystemExit("%s is not a git worktree, so its server could share the main one's records; serve a worktree of "
                     "its own (git worktree add)" % args.tree)
if os.environ.get("BROWSERD_HOME"):  # it would name another server's records over the tree's .run/
    raise SystemExit("BROWSERD_HOME is set, but this server keeps its records in %s: unset it"
                     % os.path.join(args.tree, ".run"))
sys.path.insert(0, args.tree)
os.chdir(args.tree)
from browser import server  # noqa: E402
from browser.chrome import profiles  # noqa: E402
from browser.dashboard import page  # noqa: E402
from browser.records.state import State  # noqa: E402

server.PORT, page.PORT = args.port, args.port + 1
server.URL = "http://%s:%d/mcp" % (server.HOST, server.PORT)

if args.profile:
    os.makedirs(server.RUN, exist_ok=True)
    state = State(server.STATE_FILE)
    # The main server gives its own profiles' Chrome the first free ports from profiles.FIRST_PORT up, so a bench
    # profile takes one from --from (BENCH_PORT unless given) up, where a profile the main server makes later does not
    # land on it. Its Chrome folder is one per machine, so a worktree after the first takes over the folder an earlier
    # one made.
    folder = profiles.PREFIX + args.profile
    taken_over = folder if folder in profiles.free_folders(state.profiles()) else None
    print(state.profile(args.profile) or profiles.make(state, args.profile, folder=taken_over,
                                                       reserved=range(profiles.FIRST_PORT, args.first)))
    state.close()
else:
    server.serve()
