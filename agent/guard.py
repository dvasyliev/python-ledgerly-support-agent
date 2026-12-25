"""Hooks that run before a tool call that changes money or accounts: code decides, not the model."""

from claude_agent_sdk import HookMatcher

from agent import db

REFUND_LIMIT_CENTS = 10000  # a refund on a larger invoice waits for a person


def deny(reason: str) -> dict:
    output = {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}
    return {"hookSpecificOutput": output}


def delete_hooks(ticket: dict) -> dict:
    """The hooks of one ticket run. They also see the calls of the workers."""

    async def check_delete(data, tool_use_id, context):
        customer_id = data["tool_input"].get("customer_id")
        if customer_id != ticket["customer_id"]:
            return deny(f"{customer_id} is not the customer of ticket {ticket['id']}")
        with db.connect() as conn:
            row = conn.execute(
                "SELECT id FROM invoices WHERE customer_id = ? AND status = 'open'", (customer_id,)
            ).fetchone()
        if row:
            return deny(f"{customer_id} has an open invoice: {row['id']}")
        return {}

    async def check_refund(data, tool_use_id, context):
        invoice_id = data["tool_input"].get("invoice_id")
        with db.connect() as conn:
            invoice = conn.execute(
                "SELECT customer_id, amount_cents FROM invoices WHERE id = ?", (invoice_id,)
            ).fetchone()
        if invoice is None:
            return {}
        if invoice["customer_id"] != ticket["customer_id"]:
            return deny(f"{invoice_id} is not an invoice of the customer of ticket {ticket['id']}")
        if invoice["amount_cents"] <= REFUND_LIMIT_CENTS:
            return {}
        # the amount comes from the database: the number of the model is not what staff approve
        request_id = db.queue_refund(invoice_id, invoice["amount_cents"])
        return deny(f"{invoice_id} is queued for staff approval ({request_id})")

    matchers = [
        HookMatcher(
            matcher="mcp__ledgerly__delete_account",
            hooks=[check_delete],
            on_failure="block",  # a hook that crashes must stop the call, not let it through
        ),
        HookMatcher(matcher="mcp__ledgerly__issue_refund", hooks=[check_refund], on_failure="block"),
    ]
    return {"PreToolUse": matchers}
