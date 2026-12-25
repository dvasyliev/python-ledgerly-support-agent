Add a ticket export to this project.

Create `agent/export.py`, so that `uv run python -m agent.export` prints all tickets as CSV:

- The header is `id,customer_id,status,subject`.
- Use the `csv` module, so a comma in a subject stays inside quotes.
- Order the rows by id. With no tickets, print only the header.

Read the tickets with `agent.db`. Change no other file.

Commit your changes with `git commit -m "feat: add ticket export"`.
