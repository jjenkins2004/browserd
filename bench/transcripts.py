"""What a run did, read off its claude -p stream-json transcript: its events and content blocks."""
import json


def events(transcript):
    """A transcript's events, passing over a line that is not JSON, as the last of a run stopped mid-write is."""
    for line in transcript.split("\n"):  # splitlines would also cut an event at a U+2028 in its text
        try:
            yield json.loads(line)
        except ValueError:
            continue


def results(transcript):
    return [event for event in events(transcript) if event.get("type") == "result"]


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
