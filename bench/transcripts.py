"""What a run did, read off its claude -p stream-json transcript: its events and content blocks."""
import json
import re

PRESSES = ("click_down", "click_at")  # browserd's steps that press at a point; click_at is a whole click in one step
# A press's report names what it landed on: "pressed the left button at 5,6 on button "Go"", and after a click_down
# "; it stays down ...". A name that holds a line break is not read.
LANDED = re.compile(r'pressed the \w+ button at [\d.]+,[\d.]+ on ([^"\n]*?(?:".*?")?)(?:, as click \d of a \w+ click)?'
                    r"(?:; it stays down|$)", re.M)
# The line browserd's report of a stopped queue begins with (its steps.STOPPED), after tab_open's tab line if any;
# such a report is not an error result.
STOPPED = re.compile(r"^--- stopped ", re.M)


def events(transcript):
    """A transcript's events, passing over a line that is not JSON, as the last of a run stopped mid-write is."""
    for line in transcript.splitlines():
        try:
            yield json.loads(line)
        except ValueError:
            continue


def blocks(transcript):
    """Every content block of a run's transcript, in order."""
    for event in events(transcript):
        content = (event.get("message") or {}).get("content")
        yield from content if isinstance(content, list) else []


def text(block):
    """A tool_result block's text."""
    inner = block.get("content")
    return inner if isinstance(inner, str) else "\n".join(
        part.get("text", "") for part in inner or [] if isinstance(part, dict))


def failed(block):
    """Whether a tool_result block failed: an error result, or a browserd queue that stopped."""
    return bool(block.get("is_error")) or STOPPED.search(text(block)) is not None
