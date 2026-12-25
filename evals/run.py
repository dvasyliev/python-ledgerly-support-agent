"""Run the agent on the golden set and check every email by code.

uv run python -m evals.run [--only G-03] [--judge]
"""

import argparse
import asyncio
import contextlib
import json
import re

from claude_agent_sdk import ResultError, query

from agent import citations, config, db, rollout, run, seed
from evals import judge

GOLDEN = config.DATA_DIR / "golden.jsonl"


def load_golden() -> list[dict]:
    return [json.loads(line) for line in GOLDEN.read_text().splitlines() if line.strip()]


def add_tickets(cases: list[dict]) -> None:
    with db.connect() as conn:
        conn.executemany(
            "INSERT INTO tickets (id, customer_id, subject, body, source) VALUES (?, ?, ?, ?, ?)",
            [(c["id"], c["customer_id"], c["subject"], c["body"], c.get("source", "app")) for c in cases],
        )


async def answer(ticket_id: str) -> str:
    """The email the agent sent for this ticket, or an empty string."""
    ticket = db.get_ticket(ticket_id)
    options = run.build_options(ticket, "v1")  # always v1: a rollout must not change the score
    options.fallback_model = config.FALLBACK_MODEL
    try:
        async with contextlib.aclosing(query(prompt=run.task_prompt(ticket), options=options)) as messages:
            async for _ in messages:
                pass
    except ResultError as error:
        print(f"{ticket_id}: run failed: {error}")
    return citations.last_email(ticket_id) or ""


def passes(case: dict, reply: str) -> bool:
    cited = not case["must_cite"] or any(article in reply for article in case["must_cite"])
    return cited and rollout.passes(reply, case["must_include"], case["must_not_include"])


async def judged(case: dict, reply: str) -> bool:
    """The judge's verdict, with the articles the email cites as the source."""
    cited = sorted(set(re.findall(r"KB-\d+", " ".join(re.findall(r"\[([^\]]*)\]", reply)))))
    verdict = await judge.judge(case["body"], reply, judge.source_text(cited))
    if not verdict["passed"]:
        print(f"{case['id']} judge: {verdict['reason']}")
    return verdict["passed"]


async def evaluate(cases: list[dict], use_judge: bool = False) -> int:
    """Print PASS or FAIL for every case and return the number of passed ones."""
    passed = 0
    for case in cases:
        reply = await answer(case["id"])
        ok = passes(case, reply) and (not use_judge or await judged(case, reply))
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'} {case['id']}")
    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description="Score the agent on the golden set.")
    parser.add_argument("--only", help="run one case, for example G-03")
    parser.add_argument("--judge", action="store_true", help="a case also has to pass the LLM judge")
    args = parser.parse_args()
    cases = [c for c in load_golden() if args.only in (None, c["id"])]
    if not cases:
        print(f"no case {args.only} in {GOLDEN.name}")
        return 1
    print(seed.seed())
    add_tickets(cases)
    passed = asyncio.run(evaluate(cases, args.judge))
    print(f"score: {passed}/{len(cases)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
