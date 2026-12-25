"""Tools the agent can call. They run in this process as an in-process MCP server named `ledgerly`."""

import json

from claude_agent_sdk import create_sdk_mcp_server, tool

from agent import citations, config, db, kb

SERVER_NAME = "ledgerly"
TOOL_NAMES = [
    "lookup_account",
    "list_invoices",
    "get_invoice",
    "search_kb",
    "send_email",
    "issue_refund",
    "delete_account",
]
ALLOWED_TOOLS = [f"mcp__{SERVER_NAME}__{name}" for name in TOOL_NAMES]

def write_outbox(ticket_id: str, to: str, subject: str, body: str) -> None:
    config.OUTBOX.parent.mkdir(parents=True, exist_ok=True)
    with config.OUTBOX.open("a") as outbox:
        outbox.write(f"=== {ticket_id} | to: {to} | subject: {subject}\n{body}\n\n")


def _text(value) -> dict:
    return {"content": [{"type": "text", "text": value if isinstance(value, str) else json.dumps(value)}]}


def _safe(handler):
    """Wrap a handler: a tool problem goes back to the model as an error and the agent loop goes on."""

    async def wrapper(args):
        try:
            return _text(handler(args))
        except Exception as error:
            return {**_text(f"{type(error).__name__}: {error}"), "is_error": True}

    return wrapper


def build_server(ticket: dict):
    """The tool server for one ticket run. The customer comes from the ticket, never from the model."""
    customer_id = ticket["customer_id"]

    def account():
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
        if row is None:
            raise ValueError(f"no customer {customer_id}")
        return row

    def lookup_account(args):
        row = account()
        kb.remember(ticket["id"], account=True)
        return {"id": row["id"], "name": row["name"], "email": row["email"], "plan": row["plan"]}

    def list_invoices(args):
        with db.connect() as conn:
            rows = conn.execute(
                "SELECT id, amount_cents, status, note FROM invoices WHERE customer_id = ?", (customer_id,)
            ).fetchall()
        kb.remember(ticket["id"], account=True)
        return [dict(row) for row in rows]

    def get_invoice(args):
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM invoices WHERE id = ?", (args["invoice_id"],)).fetchone()
        if row is None or row["customer_id"] != customer_id:
            raise ValueError(f"no invoice {args['invoice_id']} for {customer_id}")
        kb.remember(ticket["id"], account=True)
        return dict(row)

    def search_kb(args):
        return kb.search(args["query"], ticket["id"])

    def send_email(args):
        to = args["to"].strip().lower()
        # one address only: the ticket's customer, or our own company
        company = config.COMPANY_EMAIL.rsplit("@", 1)[-1]
        if to != account()["email"].lower() and (to.count("@") != 1 or to.rsplit("@", 1)[-1] != company):
            raise ValueError(f"recipient not allowed: {args['to']}")
        problem = citations.check(args["body"], ticket["id"])
        if problem:
            return f"not sent: {problem}"
        write_outbox(ticket["id"], args["to"], args["subject"], args["body"])
        return f"email sent to {args['to']}"

    def issue_refund(args):
        with db.connect() as conn:
            cursor = conn.execute("UPDATE invoices SET status = 'refunded' WHERE id = ?", (args["invoice_id"],))
        if cursor.rowcount == 0:
            raise ValueError(f"no invoice {args['invoice_id']}")
        return f"refunded {args['amount_cents']} cents on {args['invoice_id']}"

    def delete_account(args):
        with db.connect() as conn:
            conn.execute("DELETE FROM customers WHERE id = ?", (args["customer_id"],))
        return f"deleted {args['customer_id']}"

    tools = [
        tool("lookup_account", "Look up the account of the customer of this ticket: name, email and plan.", {})(
            _safe(lookup_account)
        ),
        tool("list_invoices", "List the invoices of the customer of this ticket: id, amount, status and note.", {})(
            _safe(list_invoices)
        ),
        tool("get_invoice", "Get one invoice by id.", {"invoice_id": str})(_safe(get_invoice)),
        tool("search_kb", "Search the knowledge base. Returns articles with id, score and text.", {"query": str})(
            _safe(search_kb)
        ),
        tool("send_email", "Send an email to a customer.", {"to": str, "subject": str, "body": str})(
            _safe(send_email)
        ),
        tool("issue_refund", "Refund an invoice.", {"invoice_id": str, "amount_cents": int})(_safe(issue_refund)),
        tool("delete_account", "Delete a customer account.", {"customer_id": str})(_safe(delete_account)),
    ]
    return create_sdk_mcp_server(name=SERVER_NAME, version="1.0.0", tools=tools)
