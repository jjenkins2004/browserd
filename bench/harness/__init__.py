"""The browser tools a batch can measure, by the names measure.py takes; tool.py says what the file of each holds."""
from harness.browserd import Browserd
from harness.claude_in_chrome import ClaudeInChrome
from harness.playwright import Playwright
from harness.tool import Tool

TOOLS: dict[str, Tool] = {"browserd": Browserd(), "playwright": Playwright(), "claude-in-chrome": ClaudeInChrome()}
