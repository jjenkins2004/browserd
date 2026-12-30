"""The browserd command: starts, stops and restarts the browser MCP server in the background, and says whether it runs;
setup chooses its ports (ports), uninstall removes an install (installs), mcp relays an agent's MCP (relay)."""

import contextlib
import json
import os
import subprocess
import sys
import time

from .. import server, system
from ..config import paths, ports
from ..dashboard import page
from ..protocol import mcp
from ..records.state import State
from . import installs, relay

START_WAIT = 40.0
STOP_WAIT = 25.0
LOCK_FILE = os.path.join(server.RUN, "start.lock")
# install.sh, install.ps1, Formula/browserd.rb and README.md print CONNECT too.
CONNECT = "claude mcp add --scope user browserd -- browserd mcp"
DISCONNECT = "claude mcp remove --scope user browserd"
_COLORS = {"bold": "1", "dim": "2", "red": "31", "green": "32", "yellow": "33", "cyan": "36"}


def _colored(stream):
    # Piped output stays plain, since the installers read it.
    return (stream.isatty() and not os.environ.get("NO_COLOR") and os.environ.get("TERM") != "dumb"
            and system.ansi(stream))


OUT = _colored(sys.stdout)
ERR = _colored(sys.stderr)


def paint(text, *styles, err=False):
    if not styles or not (ERR if err else OUT):
        return text
    return "\033[%sm%s\033[0m" % (";".join(_COLORS[style] for style in styles), text)


STOPPED = "%s the browser MCP server and every profile's Chrome, and closed every session" % paint(
    "stopped", "green", "bold")


def answering():
    hello = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "start", "version": "1"}}}
    with contextlib.suppress(system.Unanswered):
        # Asked first: on Windows a connection nothing listens for takes 2s to be refused.
        if not system.listeners(server.PORT):
            return None
    with contextlib.suppress(OSError, ValueError, KeyError, TypeError), relay.send(server.URL, hello, wait=2) as answer:
        return json.loads(answer.read())["result"]["serverInfo"]["name"]
    return None


def _pid():
    with contextlib.suppress(OSError, ValueError), open(server.PID_FILE) as handle:
        return int(handle.read().strip())
    return None


def _is_server(pid):
    # A stale pid file can name a pid reused by anything.
    try:
        return "-m browser.server" in system.command(pid)
    except system.Unanswered as exc:
        raise SystemExit("could not check pid %d (%s)" % (pid, exc))


def _log_since(offset):
    with contextlib.suppress(OSError), open(server.LOG_FILE, encoding="utf-8", errors="replace") as handle:
        handle.seek(offset)
        return handle.read().strip() or "(the log is empty)"
    return "(no log at %s)" % server.LOG_FILE


def _locked(run):
    # Two starts at once would both find nothing up and both start a server, and a start during a restart would find the
    # old one answering as it stops.
    os.makedirs(server.RUN, exist_ok=True)
    with open(LOCK_FILE, "a+") as lock:
        system.lock(lock)
        return run()


def _home(path):
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path == home or path.startswith(home + os.sep) else path


def _block(said, pid=None, served=None):
    mark, color = ("\u25cb ", "yellow") if said == "not running" else ("\u25cf ", "green")
    head = (paint(mark, color) if OUT else "") + paint(said, color, "bold")
    if pid:
        head += "  " + paint("pid %s" % pid, "dim")
    mcp_port, page_port = (paint(str(port), "bold", "cyan") for port in served or (server.PORT, page.PORT))
    return "\n".join([head,
                      "  MCP        http://%s:%s%s" % (server.HOST, mcp_port, mcp.PATH),
                      "  dashboard  http://%s:%s/" % (server.HOST, page_port),
                      "  records    %s" % paint(_home(server.RUN), "dim")])


def _start():
    name = answering()
    if name == server.NAME:
        return _block("already running", _pid() or "unknown")
    if name is not None:
        raise SystemExit("port %d answers as %r, not the browser MCP server; quit that program first"
                         % (server.PORT, name))
    # UTF-8 whatever the OS's own code page: the log holds page titles, URLs and what was typed.
    env = dict(os.environ, PYTHONPATH=server.ROOT, BROWSERD_HOME=server.RUN, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    os.makedirs(os.path.dirname(server.LOG_FILE), exist_ok=True)
    with open(server.LOG_FILE, "a") as log:
        offset = log.tell()
        child = system.spawn_detached([sys.executable, "-m", "browser.server"], cwd=server.ROOT, env=env,
                                      stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
    deadline = time.time() + START_WAIT
    while time.time() < deadline:
        if child.poll() is not None:
            raise SystemExit("the browser MCP server stopped while starting:\n%s" % _log_since(offset))
        if answering() == server.NAME:
            return _block("running", _pid() or child.pid)
        time.sleep(0.3)
    # Asked to stop as browserd stop asks, so any Chrome it started is quit; one not yet listening is ended outright.
    try:
        system.request_stop(child.pid, server.RUN, restart=False)
    except system.Unanswered:
        child.terminate()
    raise SystemExit("the browser MCP server did not answer within %gs, so it was asked to stop:\n%s"
                     % (START_WAIT, _log_since(offset)))


def start():
    return _locked(_start)


def _stop(restart):
    pid = _pid()
    if pid is None or not _is_server(pid):
        if answering() == server.NAME:
            raise SystemExit("the browser MCP server answers on port %d but %s names no live pid; stop it by hand"
                             % (server.PORT, server.PID_FILE))
        return False
    system.request_stop(pid, server.RUN, restart)
    deadline = time.time() + STOP_WAIT
    while time.time() < deadline:
        if not _is_server(pid):
            return True
        time.sleep(0.25)
    raise SystemExit("the browser MCP server (pid %d) is still running after %gs; see %s"
                     % (pid, STOP_WAIT, server.LOG_FILE))


def stop():
    return STOPPED if _locked(lambda: _stop(restart=False)) else paint("not running", "yellow")


def restart():
    def run():
        stopped = _stop(restart=True)
        said = paint("restarted", "green", "bold") + ", every Chrome and session kept" if stopped else "was not running"
        return "%s\n%s" % (said, _start())
    return _locked(run)


def status():
    return _block("running", _pid() or "unknown") if answering() == server.NAME else _block("not running")


def version():
    return "%s (%s)" % (paint("browserd %s" % paths.version(), "bold"), paint(_home(paths.ROOT), "dim"))


def uninstall():
    install = installs.find(paths.ROOT)
    print("browserd uninstall stops browserd, which quits every profile's Chrome and closes every session, and "
          "removes:", *install.removes(), sep="\n  ")
    print(paint("It keeps your records, %s, and each profile's Chrome-<name> folder in %s, logins and all."
                % (_home(server.RUN), _home(system.CHROME_DATA)), "dim"))
    if install.by == "install.ps1":
        print(paint("Quit every Claude Code session first: each runs browserd mcp from this folder, and Windows "
                    "keeps a folder a running program works in.", "yellow"))
    try:
        answer = input(paint("Uninstall? [y/N] ", "bold"))
    except EOFError:
        answer = ""
    if answer.strip().lower() not in ("y", "yes"):
        return paint("nothing removed", "yellow")
    if _locked(lambda: _stop(restart=False)):
        print(STOPPED)
    print(*installs.remove(install), sep="\n")
    return "\nTo disconnect Claude Code, run:\n  %s" % paint(DISCONNECT, "cyan")


def setup():
    mcp_now, page_now = ports.load()
    running = answering() == server.NAME
    taken = _profile_ports()
    mcp_port = _ask("MCP port", mcp_now, taken, running)
    page_port = _ask("dashboard port", page_now, {**taken, mcp_port: "the MCP port"}, running)
    if (mcp_port, page_port) == (mcp_now, page_now):
        print(paint("kept the ports", "dim"))
    else:
        ports.save(mcp_port, page_port)
        if running:
            # A process of its own reads the new ports as it starts; this one has the old ones.
            if subprocess.run([sys.executable, "-m", "browser.cli.service", "restart"], cwd=paths.ROOT).returncode:
                raise SystemExit("saved the ports, but browserd restart did not finish; run it yourself")
            if mcp_port != mcp_now:
                print(paint("The MCP port changed: an agent that runs browserd mcp follows it, but one connected "
                            "over HTTP needs the new address.", "yellow"))
        else:
            print(_block("saved", served=(mcp_port, page_port)))
            print(paint("browserd start serves on them", "dim"))
    return "\nTo connect Claude Code, run:\n  %s\n%s" % (paint(CONNECT, "cyan"), paint(
        "Claude Code then runs browserd mcp, which starts the server whenever it is not running. Another agent runs "
        "that command too, or connects over HTTP at http://%s:%d%s while the server runs."
        % (server.HOST, mcp_port, mcp.PATH), "dim"))


def _profile_ports():
    if not os.path.exists(server.STATE_FILE):
        return {}
    with contextlib.closing(State(server.STATE_FILE)) as state:
        return {profile.port: "the %s profile's Chrome port" % profile.name for profile in state.profiles()}


def _ask(label, now, taken, running):
    while True:
        try:
            answer = input("%s %s: " % (label, paint("[%d]" % now, "dim"))).strip()
        except EOFError:
            print()
            return now
        try:
            port = int(answer or now)
        except ValueError:
            port = None
        problem = ports.problem(port) or _held(port, taken, running)
        if problem is None:
            return port
        print(paint(problem, "red"))


def _held(port, taken, running):
    if port in taken:
        return "%d is %s; pick another" % (port, taken[port])
    own = _pid() if running else None
    try:
        pid = next((pid for pid in system.listeners(port) if pid != own), None)
    except system.Unanswered as exc:
        print(paint("could not check who listens on %d (%s)" % (port, exc), "yellow"))
        return None
    return None if pid is None else (
        "%d is in use by pid %d (%s); quit it, or pick another" % (port, pid, _program(pid)))


def _program(pid):
    try:
        line = system.command(pid)
    except system.Unanswered:
        return "a program this user cannot see"
    if "-m browser.server" in line:
        return "another browserd"
    return line if len(line) <= 60 else line[:57] + "..."


COMMANDS = {
    "setup": (setup, "choose the ports, and get the command that connects Claude Code"),
    "start": (start, "start the server in the background; each profile's Chrome starts on its first use"),
    "stop": (stop, "stop the server, which quits every profile's Chrome with it and closes every session"),
    "restart": (restart, "restart the server alone: every Chrome keeps running and every session stays open"),
    "status": (status, "say whether the server is running, on which ports, and where its records are"),
    "version": (version, "say which browserd this is, and where it is installed"),
    "uninstall": (uninstall, "stop the server and remove browserd, keeping its records and every profile's Chrome "
                             "folder"),
    "mcp": (relay.main, "for an agent to run: MCP over stdin and stdout, starting the server when it is not running"),
}


def usage(err=False):
    lines = ["  %s %s" % (paint("%-9s" % name, "bold", err=err), said) for name, (_, said) in COMMANDS.items()]
    return "\n".join([
        "usage: browserd <command>", "", *lines, "", "To connect Claude Code: %s" % CONNECT,
        "Other agents run browserd mcp too, or connect over HTTP at %s while the server runs." % server.URL])


def main():
    if problem := system.python_problem():
        raise SystemExit(problem)
    args = sys.argv[1:]
    if args in (["help"], ["-h"], ["--help"]):
        print(usage())
        return
    name = "version" if args == ["--version"] else " ".join(args)
    if name not in COMMANDS:
        if args:
            print(paint("browserd: no command %s" % name, "red", err=True), file=sys.stderr)
        print(usage(err=True), file=sys.stderr)
        raise SystemExit(1)
    if name == "mcp":
        return relay.main()  # stdout carries MCP alone
    try:
        print(COMMANDS[name][0]())
    except KeyboardInterrupt:
        print()
        raise SystemExit(130)
    except (SystemExit, system.Unanswered) as exc:
        print(paint(str(exc), "red", err=True), file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
