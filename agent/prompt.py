"""Build the system prompt: the one place that knows the prompt files."""

from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


def build_system_prompt(version: str, customer: str, now: str) -> str:
    """The time and the customer of this run, then prompts/<version>.md and prompts/shared.md."""
    instructions = (PROMPTS_DIR / f"{version}.md").read_text()
    shared = (PROMPTS_DIR / "shared.md").read_text()  # the rules of every version
    return f"Now: {now}. Customer: {customer}.\n\n{instructions}\n{shared}"
