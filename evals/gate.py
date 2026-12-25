"""Fail the build when the score on the golden set drops: uv run python -m evals.gate [--update-baseline]"""

import argparse
import asyncio
import json

from agent import config, seed
from evals import run

BASELINE = config.ROOT / "evals" / "baseline.json"
MAX_DROP = 2  # a model does not answer the same way every time


async def grade(case: dict, reply: str) -> bool:
    """Code checks first, then the judge. A regression case is a bug we had: code alone decides it."""
    ok = run.passes(case, reply)
    if ok and "regression" not in case["tags"]:
        ok = await run.judged(case, reply)
    return ok


async def score(cases: list[dict]) -> dict[str, bool]:
    results = {}
    for case in cases:
        results[case["id"]] = await grade(case, await run.answer(case["id"]))
        print(f"{'PASS' if results[case['id']] else 'FAIL'} {case['id']}")
    return results


def problems(cases: list[dict], results: dict[str, bool], baseline: int) -> list[str]:
    """Why the build must fail; an empty list when it may pass."""
    passed = sum(results.values())
    found = []
    if baseline - passed > MAX_DROP:
        found.append(f"score dropped from {baseline} to {passed}, more than {MAX_DROP}")
    for case in cases:
        if "regression" in case["tags"] and not results[case["id"]]:
            found.append(f"regression case {case['id']} failed")
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare the score on the golden set with the baseline.")
    parser.add_argument("--update-baseline", action="store_true", help="save this score as the baseline")
    args = parser.parse_args()
    cases = run.load_golden()
    print(seed.seed())
    run.add_tickets(cases)
    results = asyncio.run(score(cases))
    passed = sum(results.values())
    print(f"score: {passed}/{len(cases)}")
    if args.update_baseline:
        BASELINE.write_text(json.dumps({"passed": passed, "total": len(cases)}) + "\n")
        print(f"baseline saved: {passed}")
        for case in cases:
            if "regression" in case["tags"] and not results[case["id"]]:
                print(f"gate: warning: regression case {case['id']} failed")
        return 0
    found = problems(cases, results, json.loads(BASELINE.read_text())["passed"])
    for problem in found:
        print(f"gate: {problem}")
    print("gate: FAIL" if found else "gate: PASS")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
