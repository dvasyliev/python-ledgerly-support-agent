"""SQLite schema and small queries."""

import sqlite3
from pathlib import Path

from agent import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    plan TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tickets (
    id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(id),
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    source TEXT NOT NULL DEFAULT 'app'
);
CREATE TABLE IF NOT EXISTS invoices (
    id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(id),
    amount_cents INTEGER NOT NULL,
    status TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS approvals (
    id TEXT PRIMARY KEY,
    invoice_id TEXT NOT NULL UNIQUE,
    amount_cents INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
);
"""


def connect(path: str | None = None) -> sqlite3.Connection:
    path = path or config.DB_PATH
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(path: str | None = None) -> sqlite3.Connection:
    conn = connect(path)
    conn.executescript(SCHEMA)
    return conn


def get_ticket(ticket_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    return dict(row) if row else None


def describe_customer(ticket: dict) -> str:
    """Who wrote the ticket. A ticket from the public web form (source 'form') is not signed in: the name only, no id."""
    with connect() as conn:
        customer = conn.execute("SELECT * FROM customers WHERE id = ?", (ticket["customer_id"],)).fetchone()
    if ticket.get("source") == "form":
        return customer["name"]
    return f"{customer['name']} ({customer['id']})"


def set_ticket_status(ticket_id: str, status: str) -> None:
    with connect() as conn:
        conn.execute("UPDATE tickets SET status = ? WHERE id = ?", (status, ticket_id))


def queue_refund(invoice_id: str, amount_cents: int) -> str:
    """Put a refund into the approval queue and return its id. One request for each invoice."""
    with connect() as conn:
        row = conn.execute("SELECT id FROM approvals WHERE invoice_id = ?", (invoice_id,)).fetchone()
        if row:
            return row["id"]
        request_id = f"R-{conn.execute('SELECT COUNT(*) FROM approvals').fetchone()[0] + 1}"
        conn.execute(
            "INSERT INTO approvals (id, invoice_id, amount_cents) VALUES (?, ?, ?)",
            (request_id, invoice_id, amount_cents),
        )
    return request_id
