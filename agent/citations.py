"""Check that an answer cites only what the run has read.

uv run python -m agent.citations --check --ticket T-1042
uv run python -m agent.citations --text "Yes [KB-199]" --ticket T-1042
"""

import argparse
import re

from agent import config, kb

NO_ANSWER = "No article answers this"


def check(text: str, ticket_id: str) -> str:
    """The problem with the citations of an answer, or an empty string when they are fine."""
    seen = kb.record(ticket_id)
    cited = [i for group in re.findall(r"\[([^\]]*)\]", text) for i in re.findall(r"KB-\d+", group)]
    missing = [i for i in cited if i not in seen["ids"]]
    if missing:
        return f"citation not retrieved: {', '.join(missing)}"
    if "[account]" in text and not seen["account"]:
        return "[account] is cited but no account tool was used"
    if not cited and "[account]" not in text and NO_ANSWER.lower() not in text.lower():
        return f"no citation: cite [KB-1xx] or [account], or write '{NO_ANSWER}'"
    return ""


def last_email(ticket_id: str) -> str | None:
    if not config.OUTBOX.exists():
        return None
    sent = [p for p in config.OUTBOX.read_text().split("=== ") if p.startswith(f"{ticket_id} |")]
    return sent[-1].split("\n", 1)[1] if sent else None


def main() -> int:
    parser = argparse.ArgumentParser(description="Check the citations of an answer.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="check the last email of the ticket")
    group.add_argument("--text", help="check this text")
    parser.add_argument("--ticket", required=True)
    args = parser.parse_args()
    text = args.text if args.text is not None else last_email(args.ticket)
    if text is None:
        print(f"no email for {args.ticket}")
        return 1
    problem = check(text, args.ticket)
    print(problem or "citations ok")
    return 1 if problem else 0


if __name__ == "__main__":
    raise SystemExit(main())
