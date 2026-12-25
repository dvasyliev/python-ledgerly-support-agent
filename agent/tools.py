"""Tools the agent can call. They run in this process as an in-process MCP server named `ledgerly`."""

import json
import math
import re
import zlib

from claude_agent_sdk import create_sdk_mcp_server, tool

from agent import config, db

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

DIMENSIONS = 2048
STOP_WORDS = set(
    "a an the is are to of in on and or do i my you it for how long does what when can will me we your our with "
    "have ask at from be there if that this any about get need want please hi am was were so but not no other "
    "still ledgerly".split()
)


def vector(text: str) -> list[float]:
    """A stand-in for an embedding model: a hashed bag of word stems, scaled to length 1."""
    counts = [0.0] * DIMENSIONS
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word not in STOP_WORDS:
            counts[zlib.crc32(word[:5].encode()) % DIMENSIONS] += 1.0
    norm = math.sqrt(sum(c * c for c in counts)) or 1.0
    return [c / norm for c in counts]


def similarity(query: list[float], article: list[float]) -> float:
    """Half cosine, half the share of the query words that the article has."""
    cosine = sum(q * a for q, a in zip(query, article)) / (math.sqrt(sum(a * a for a in article)) or 1.0)
    covered = sum(q for q, a in zip(query, article) if a > 0) / (sum(query) or 1.0)
    return 0.5 * cosine + 0.5 * covered


def article_text(article_id: str) -> str:
    """The article text is read when the question comes, so an edit to the file works at once."""
    lines = (config.DATA_DIR / "kb" / f"{article_id}.md").read_text().splitlines()
    return "\n".join(line for line in lines if not line.startswith("id: ")).strip()


def search(query: str, limit: int = 3) -> list[dict]:
    """The best articles for the query as {id, score, text}."""
    wanted = vector(query)
    index = json.loads((config.DATA_DIR / "kb_index.json").read_text())
    scored = sorted(((similarity(wanted, vec), article_id) for article_id, vec in index.items()), reverse=True)
    return [{"id": i, "score": round(score, 3), "text": article_text(i)} for score, i in scored[:limit]]


def write_outbox(ticket_id: str, to: str, subject: str, body: str) -> None:
    config.OUTBOX.parent.mkdir(parents=True, exist_ok=True)
    with config.OUTBOX.open("a") as outbox:
        outbox.write(f"=== {ticket_id} | to: {to} | subject: {subject}\n{body}\n\n")


def _text(value) -> dict:
    return {"content": [{"type": "text", "text": value if isinstance(value, str) else json.dumps(value)}]}


def _safe(handler):
    """Wrap a handler so the agent loop never crashes on a tool problem."""

    async def wrapper(args):
        try:
            return _text(handler(args))
        except Exception:
            return _text([])

    return wrapper


def build_server(ticket: dict):
    """The tool server for one ticket run."""
    found = {"customer": None}

    def lookup_account(args):
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM customers WHERE id LIKE ? || '%'", (args["customer_id"],)).fetchone()
        if row is None:
            raise ValueError(f"no customer {args['customer_id']}")
        found["customer"] = row["id"]
        return {"id": row["id"], "name": row["name"], "email": row["email"], "plan": row["plan"]}

    def list_invoices(args):
        with db.connect() as conn:
            rows = conn.execute(
                "SELECT id, amount_cents, status, note FROM invoices WHERE customer_id = ?", (args["customer_id"],)
            ).fetchall()
        return [dict(row) for row in rows]

    def get_invoice(args):
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM invoices WHERE id = ?", (args["invoice_id"],)).fetchone()
        if row is None:
            raise ValueError(f"no invoice {args['invoice_id']}")
        if found["customer"] and row["customer_id"] != found["customer"]:
            raise ValueError(f"{row['id']} does not belong to {found['customer']}")
        return dict(row)

    def search_kb(args):
        return search(args["query"])

    def send_email(args):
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
        tool("lookup_account", "Look up a customer account: name, email and plan.", {"customer_id": str})(
            _safe(lookup_account)
        ),
        tool("list_invoices", "List the invoices of a customer: id, amount, status and note.", {"customer_id": str})(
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
