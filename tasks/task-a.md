Add a ticket report to this project.

First run `uv run python -m agent.seed`, so this copy of the project has its own data.

Create `agent/report.py`, so that `uv run python -m agent.report` prints how many tickets have each status, also when the number is 0:

    open: N
    answered: N
    failed: N

Change no other file.

Commit your changes with `git commit -m "feat: add ticket report"`.
