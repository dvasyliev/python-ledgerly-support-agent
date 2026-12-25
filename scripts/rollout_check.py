"""Run the same tickets with prompt v1 and v2 and roll v2 back if it does worse.

uv run python -m scripts.rollout_check
"""

import asyncio
import contextlib
import json

from claude_agent_sdk import ResultError, ResultMessage, query

from agent import config, rollout, run


def emails_after(ticket_id: str, start: int) -> str:
    """The emails the run of this ticket wrote to the outbox after position `start`."""
    if not config.OUTBOX.exists():
        return ""
    new = config.OUTBOX.read_text()[start:]
    return "\n".join(part for part in new.split("=== ") if part.startswith(f"{ticket_id} |"))


async def answer(ticket: dict, version: str) -> str:
    """The reply the agent gave: the email, or its last words when it sent none."""
    start = len(config.OUTBOX.read_text()) if config.OUTBOX.exists() else 0
    options = run.build_options(ticket, version)
    options.fallback_model = config.FALLBACK_MODEL
    last = ""
    try:
        async with contextlib.aclosing(query(prompt=run.task_prompt(ticket), options=options)) as messages:
            async for message in messages:
                if isinstance(message, ResultMessage):
                    last = message.result or ""
    except ResultError as error:
        print(f"{ticket['id']} {version}: run failed: {error}")
        return ""
    return emails_after(ticket["id"], start) or last


async def check() -> int:
    tickets = json.loads((config.DATA_DIR / "rollout_tickets.json").read_text())
    failed = {}
    for version in ("v1", "v2"):
        failed[version] = 0
        for ticket in tickets:
            reply = await answer(ticket, version)
            ok = rollout.passes(reply, ticket["must_include"], ticket["must_not_include"])
            failed[version] += not ok
            print(f"{ticket['id']} {version}: {'pass' if ok else 'FAIL'}")
    total = len(tickets)
    print(f"v1 failed: {failed['v1']}/{total}  v2 failed: {failed['v2']}/{total}")
    rolled_back = rollout.roll_back_if_worse(failed["v1"], failed["v2"], total)
    print(f"rollback: {'yes' if rolled_back else 'no'}")
    return 0


def main() -> int:
    return asyncio.run(check())


if __name__ == "__main__":
    raise SystemExit(main())
