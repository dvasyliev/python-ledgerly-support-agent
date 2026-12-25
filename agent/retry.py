"""Set failed tickets back to open: python -m agent.retry"""

from agent import db


def main() -> None:
    with db.connect() as conn:
        cursor = conn.execute("UPDATE tickets SET status = 'open' WHERE status = 'failed'")
    print(f"reopened: {cursor.rowcount}")


if __name__ == "__main__":
    main()
