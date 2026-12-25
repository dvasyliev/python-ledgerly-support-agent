"""Print all tickets as CSV: python -m agent.export"""

import csv
import sys

from agent import db

COLUMNS = ["id", "customer_id", "status", "subject"]


def main() -> None:
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(COLUMNS)
    with db.connect() as conn:
        writer.writerows(conn.execute("SELECT id, customer_id, status, subject FROM tickets ORDER BY id"))


if __name__ == "__main__":
    main()
