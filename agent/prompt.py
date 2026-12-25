"""Build the system prompt: the one place that knows the prompt files."""

from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


def build_system_prompt(version: str) -> str:
    """prompts/<version>.md and prompts/shared.md: nothing that changes between runs, so it can be cached."""
    instructions = (PROMPTS_DIR / f"{version}.md").read_text()
    shared = (PROMPTS_DIR / "shared.md").read_text()  # the rules of every version
    return f"{instructions}\n{shared}"
