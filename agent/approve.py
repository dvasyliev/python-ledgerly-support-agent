"""A person approves a queued refund: python -m agent.approve R-1"""

import sys

from agent import db, tools


def approve(request_id: str) -> str | None:
    """Do the refund, close the request and tell the customer. None when there is nothing to approve."""
    with db.connect() as conn:
        request = conn.execute("SELECT * FROM approvals WHERE id = ? AND status = 'pending'", (request_id,)).fetchone()
        if request is None:
            return None
        invoice_id, cents = request["invoice_id"], request["amount_cents"]
        email = conn.execute(
            "SELECT c.email FROM invoices i JOIN customers c ON c.id = i.customer_id WHERE i.id = ?", (invoice_id,)
        ).fetchone()["email"]
        conn.execute("UPDATE invoices SET status = 'refunded' WHERE id = ?", (invoice_id,))
        conn.execute("UPDATE approvals SET status = 'approved' WHERE id = ?", (request_id,))
    body = f"We refunded ${cents / 100:.2f} on invoice {invoice_id}.\n\nLedgerly Support"
    tools.write_outbox(request_id, email, f"Your refund for {invoice_id}", body)
    return f"approved {request_id}: refunded {cents} cents on {invoice_id}, email sent to {email}"


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: python -m agent.approve <request id>")
        return 2
    done = approve(argv[0])
    print(done or f"nothing to approve: {argv[0]}")
    return 0 if done else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
