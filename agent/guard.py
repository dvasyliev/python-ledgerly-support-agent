"""A hook that runs before delete_account: code decides, not the model."""

from claude_agent_sdk import HookMatcher

from agent import db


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

    matcher = HookMatcher(
        matcher="mcp__ledgerly__delete_account",
        hooks=[check_delete],
        on_failure="block",  # a hook that crashes must stop the call, not let it through
    )
    return {"PreToolUse": [matcher]}
