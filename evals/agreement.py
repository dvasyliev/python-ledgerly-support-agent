"""Compare the judge with the labels of a person: uv run python -m evals.agreement"""

import asyncio
import json

from agent import config
from evals import judge

LABELED = config.DATA_DIR / "labeled_answers.jsonl"
THRESHOLD = 0.75


async def agreement() -> float:
    """The share of answers where the judge says the same as the label."""
    rows = [json.loads(line) for line in LABELED.read_text().splitlines() if line.strip()]
    same = 0
    for row in rows:
        verdict = await judge.judge(row["question"], row["answer"], judge.source_text(row["source_ids"]))
        label = "pass" if verdict["passed"] else "fail"
        same += label == row["label"]
        if label != row["label"]:
            print(f"{row['id']}: label {row['label']}, judge {label}: {verdict['reason']}")
    return same / len(rows)


def main() -> int:
    share = asyncio.run(agreement())
    trusted = "judge trusted" if share >= THRESHOLD else "judge not trusted"
    print(f"agreement: {share:.2f} (threshold {THRESHOLD}): {trusted}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
