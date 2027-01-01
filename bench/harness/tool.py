"""What the driver asks of a browser tool. The driver opens every Chrome, prepares it, replays into it and reads its
tabs, the same for each tool; a tool's file holds the rest, and a tool that needs nothing at one of these moments leaves
it as it is here."""
import contextlib
import re
import typing


class Agent(typing.NamedTuple):
    mcp: dict  # the MCP servers of its claude -p
    system: str  # its line of the system prompt: the same in each run on a Chrome, or the prompt cache misses
    flags: tuple = ()  # claude -p's, besides those every run has
    tools: str = ""  # Claude Code's own that it has


class Kept(typing.NamedTuple):
    name: str  # its Chromes are Chrome-<name>1, 2 and so on
    hosts: tuple  # what they reach besides the replay


class Step(typing.NamedTuple):
    name: str
    url: str = ""  # the address it opens
    seconds: float | None = None  # None where the tool tells none
    ended: str = ""  # how, where not well


class Tool:
    idle: tuple = ()  # its calls that can succeed with no page reached
    without: tuple = ()  # the tasks it cannot do, for a reason in README.md
    kept: Kept | None = None  # the Chromes a person has signed in to for it; without any they start empty
    names: frozenset  # its calls and the steps inside them: export.py writes any other as "unlisted"
    whys: dict = {}  # a word for each way one fails -> the pattern of what it then answers

    def version(self, *given) -> str:
        """What its results are filed under; SystemExit for a version that cannot be measured."""
        raise NotImplementedError

    def agent(self, chrome, hosts) -> Agent:
        """What a run on chrome gives its agent; hosts are its task's sites."""
        raise NotImplementedError

    def check(self, names, opened):
        """Before a batch of its own and before every full batch: RuntimeError when a batch of it on the Chromes named
        could not run. opened(port, folder, reach) opens one."""

    def start(self, version, chromes, log, start):
        """Once a batch, its Chromes open. start(kind, argv, **popen) starts what the batch's end is to close."""

    def beside(self, chrome) -> contextlib.AbstractContextManager:
        """Around the agent, on a Chrome that is ready."""
        return contextlib.nullcontext()

    def after(self, chrome, blocks) -> str | None:
        """Once the run's tabs are read; blocks are its transcript's. Why the run is void, or None."""

    def failed(self, text) -> bool:
        """Whether a call failed whose result, text, is not marked as an error."""
        return False

    def why(self, text) -> str:
        return next((why for why, pattern in self.whys.items() if re.search(pattern, text)), "failed")

    def ended(self, text, error) -> str:
        """How a call ended whose result is text, None without one: "" for well."""
        if text is None:
            return "no answer"
        return self.why(text) if error or self.failed(text) else ""

    def steps(self, name, given, text, error) -> list[Step]:
        """What a call was, then each step inside it in order; name is without its server's, given its arguments."""
        return [Step(name, str(given.get("url", "")), ended=self.ended(text, error))]
