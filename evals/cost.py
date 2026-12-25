"""Measure what the golden set costs.

uv run python -m evals.cost --out /tmp/ledgerly/before.json
uv run python -m evals.cost --compare /tmp/ledgerly/before.json /tmp/ledgerly/after.json
"""

import argparse
import asyncio
import contextlib
import json
import time
from pathlib import Path

from claude_agent_sdk import ResultError, ResultMessage, query

from agent import citations, config, db, run, seed
from evals import gate
from evals import run as golden


async def measure(case: dict) -> dict:
    """Run the agent on one case and return its cost, tokens, time and score."""
    ticket = db.get_ticket(case["id"])
    options = run.build_options(ticket, "v1")  # one version, so every call has the same system prompt
    options.fallback_model = config.FALLBACK_MODEL
    result = None
    started = time.monotonic()
    try:
        async with contextlib.aclosing(query(prompt=run.task_prompt(ticket), options=options)) as messages:
            async for message in messages:
                if isinstance(message, ResultMessage):
                    result = message
    except ResultError as error:
        print(f"{case['id']}: run failed: {error}")
    latency = time.monotonic() - started
    usage = (result.usage if result else None) or {}
    passed = await gate.grade(case, citations.last_email(case["id"]) or "")
    row = {
        "id": case["id"],
        "cost_usd": (result.total_cost_usd if result else 0.0) or 0.0,
        "input_tokens": usage.get("input_tokens", 0),
        "cache_read_input_tokens": usage.get("cache_read_input_tokens", 0),
        "latency_s": round(latency, 1),
        "score": int(passed),
    }
    print(f"{row['id']}: ${row['cost_usd']:.4f}  cache_read: {row['cache_read_input_tokens']}  score: {row['score']}")
    return row


async def measure_all(cases: list[dict]) -> list[dict]:
    return [await measure(case) for case in cases]


def totals(path: str) -> dict:
    rows = json.loads(Path(path).read_text())
    keys = ("cost_usd", "input_tokens", "cache_read_input_tokens", "latency_s", "score")
    return {key: sum(row[key] for row in rows) for key in keys} | {"cases": len(rows)}


def compare(before_path: str, after_path: str) -> None:
    before, after = totals(before_path), totals(after_path)
    up = after["cache_read_input_tokens"] > before["cache_read_input_tokens"]
    print(
        f"cache_read: {before['cache_read_input_tokens']} -> {after['cache_read_input_tokens']}"
        f"  cache_read {'up' if up else 'not up'}"
    )
    print(f"input_tokens: {before['input_tokens']} -> {after['input_tokens']}")
    print(f"cost: ${before['cost_usd']:.4f} -> ${after['cost_usd']:.4f}")
    print(f"latency: {before['latency_s']:.1f}s -> {after['latency_s']:.1f}s")
    print(f"score: {before['score']}/{before['cases']} -> {after['score']}/{after['cases']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Measure the cost of the golden set.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--out", help="run the golden set and write the numbers to this file")
    group.add_argument("--compare", nargs=2, metavar=("BEFORE", "AFTER"), help="compare two files")
    args = parser.parse_args()
    if args.compare:
        compare(*args.compare)
        return 0
    cases = golden.load_golden()
    print(seed.seed())
    golden.add_tickets(cases)
    rows = asyncio.run(measure_all(cases))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, indent=1) + "\n")
    print(f"saved: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
