"""Build the system prompt: the one place that knows the prompt files."""

from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


def build_system_prompt(version: str, customer: str, now: str) -> str:
    """The time and the customer of this run, then the instructions in prompts/<version>.md."""
    return f"Now: {now}. Customer: {customer}.\n\n" + (PROMPTS_DIR / f"{version}.md").read_text()
