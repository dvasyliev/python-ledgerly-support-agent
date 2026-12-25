Add a check of the knowledge base to this project.

First run `uv run python -m agent.seed`, so this copy of the project has its own data.

Create `agent/kb_check.py`, so that `uv run python -m agent.kb_check` reads every article in `data/kb/`. An article needs an `id:` line and a title line that starts with `# `. Print each article that misses one of them and exit with code 1. When all articles are fine, print `8 articles ok` (the number of articles).

Change no other file.

Commit your changes with `git commit -m "feat: add knowledge base check"`.
