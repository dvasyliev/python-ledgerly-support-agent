"""Every way a run can end, and what happens to the ticket in each case."""

import contextlib

from claude_agent_sdk import AssistantMessage, ResultError, ResultMessage, query

from agent import db, tools

SAFE_SUBJECT = "Your support request"
SAFE_BODY = "Hello, a person from our team will answer your request.\n\nLedgerly Support"


def send_safe_letter(ticket: dict) -> None:
    """A fixed letter written by code, not by the model."""
    with db.connect() as conn:
        row = conn.execute("SELECT email FROM customers WHERE id = ?", (ticket["customer_id"],)).fetchone()
    tools.write_outbox(ticket["id"], row["email"], SAFE_SUBJECT, SAFE_BODY)


def finish(ticket: dict, status: str, line: str) -> int:
    print(line)
    db.set_ticket_status(ticket["id"], status)
    return 0 if status == "answered" else 1


async def run_ticket(ticket: dict, task: str, options, on_message) -> int:
    """Run the agent and close the ticket according to how the run ended."""
    result = None
    truncated = False
    problem = ""
    try:
        async with contextlib.aclosing(query(prompt=task, options=options)) as messages:
            async for message in messages:
                on_message(message)
                if isinstance(message, AssistantMessage) and message.error == "max_output_tokens":
                    truncated = True
                elif isinstance(message, ResultMessage):
                    result = message
    except ResultError as error:  # raised after a failed result, the result says why
        problem = str(error)
    # the order matters: a cut-off run and a double 529 also have subtype "success"
    if result is None:
        return finish(ticket, "failed", f"failed: no result {problem}".rstrip())
    if truncated:
        return finish(ticket, "failed", "truncated: reply not sent")
    if result.stop_reason == "refusal":
        send_safe_letter(ticket)
        return finish(ticket, "failed", "handoff: refusal")
    if result.subtype == "error_max_turns":
        return finish(ticket, "failed", "escalated: turn limit")
    if result.api_error_status == 529:
        return finish(ticket, "open", "overloaded: ticket stays in queue")
    if result.is_error:
        return finish(ticket, "failed", f"failed: {result.api_error_status or result.subtype}")
    return finish(ticket, "answered", "answered")
