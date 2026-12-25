#!/usr/bin/env bash
# Put the demo back to a clean state: database, outbox, worktrees, Jaeger, temp files, seed data.
cd "$(dirname "$0")/.." || exit 1

rm -rf /tmp/ledgerly .ledgerly

for dir in .claude/worktrees/*; do
  [ -e "$dir" ] || continue
  git worktree unlock "$dir" 2> /dev/null
  git worktree remove --force "$dir"
done
git worktree prune
for branch in $(git branch --list 'worktree-*' --format='%(refname:short)'); do
  git branch -qD "$branch"
done

docker ps -q --filter publish=4318 2> /dev/null | xargs docker rm -f > /dev/null 2>&1
rm -f /tmp/ledgerly_*.txt

uv run python -m agent.seed
