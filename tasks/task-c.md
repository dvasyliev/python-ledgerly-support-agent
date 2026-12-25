Add a retry command to this project.

First run `uv run python -m agent.seed`, so this copy of the project has its own data.

Create `agent/retry.py`, so that `uv run python -m agent.retry` sets every `failed` ticket back to `open` and prints `reopened: N`, also when N is 0. The command must not seed the database.

Change no other file.

Commit your changes with `git commit -m "feat: add ticket retry"`.
