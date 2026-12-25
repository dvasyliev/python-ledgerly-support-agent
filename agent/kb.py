"""Search the knowledge base and remember what a run has read."""

import json
import math
import re
import zlib

from agent import config

MIN_SCORE = 0.35  # weaker articles are not a source for an answer

DIMENSIONS = 2048
STOP_WORDS = set(
    "a an the is are to of in on and or do i my you it for how long does what when can will me we your our with "
    "have ask at from be there if that this any about get need want please hi am was were so but not no other "
    "still ledgerly".split()
)


def vector(text: str) -> list[float]:
    """A stand-in for an embedding model: a hashed bag of word stems, scaled to length 1."""
    counts = [0.0] * DIMENSIONS
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word not in STOP_WORDS:
            counts[zlib.crc32(word[:5].encode()) % DIMENSIONS] += 1.0
    norm = math.sqrt(sum(c * c for c in counts)) or 1.0
    return [c / norm for c in counts]


def similarity(query: list[float], article: list[float]) -> float:
    """Half cosine, half the share of the query words that the article has."""
    cosine = sum(q * a for q, a in zip(query, article)) / (math.sqrt(sum(a * a for a in article)) or 1.0)
    covered = sum(q for q, a in zip(query, article) if a > 0) / (sum(query) or 1.0)
    return 0.5 * cosine + 0.5 * covered


def article_text(article_id: str) -> str:
    """The article text is read when the question comes, so an edit to the file works at once."""
    lines = (config.DATA_DIR / "kb" / f"{article_id}.md").read_text().splitlines()
    return "\n".join(line for line in lines if not line.startswith("id: ")).strip()


def record(ticket_id: str) -> dict:
    """What the run of this ticket has read: {"ids": [...], "account": bool}."""
    path = config.RUNS_DIR / f"{ticket_id}.retrieved.json"
    if not path.exists():
        return {"ids": [], "account": False}
    return json.loads(path.read_text())


def forget(ticket_id: str) -> None:
    """A new run starts with nothing read: an article from an earlier run is not a source."""
    (config.RUNS_DIR / f"{ticket_id}.retrieved.json").unlink(missing_ok=True)


def remember(ticket_id: str, ids: list[str] | None = None, account: bool = False) -> None:
    saved = record(ticket_id)
    saved["ids"] = sorted(set(saved["ids"]) | set(ids or []))
    saved["account"] = saved["account"] or account
    config.RUNS_DIR.mkdir(parents=True, exist_ok=True)
    (config.RUNS_DIR / f"{ticket_id}.retrieved.json").write_text(json.dumps(saved))


def search(query: str, ticket_id: str, limit: int = 3) -> list[dict]:
    """The articles that match the query well enough, as {id, score, text}."""
    wanted = vector(query)
    index = json.loads((config.DATA_DIR / "kb_index.json").read_text())
    scored = sorted(((similarity(wanted, vec), article_id) for article_id, vec in index.items()), reverse=True)
    hits = [
        {"id": i, "score": round(score, 3), "text": article_text(i)} for score, i in scored[:limit] if score >= MIN_SCORE
    ]
    remember(ticket_id, ids=[hit["id"] for hit in hits])
    return hits
