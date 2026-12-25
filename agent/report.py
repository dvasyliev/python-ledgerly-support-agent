"""Count the tickets of each status: python -m agent.report"""

from agent import db

STATUSES = ["open", "answered", "failed"]


def main() -> None:
    with db.connect() as conn:
        counts = dict(conn.execute("SELECT status, COUNT(*) FROM tickets GROUP BY status").fetchall())
    for status in STATUSES:
        print(f"{status}: {counts.get(status, 0)}")


if __name__ == "__main__":
    main()
