"""Give a new prompt to a part of the tickets, and take it back when it does worse."""

import json
import re
import zlib

from agent import config

CONFIG_PATH = config.ROOT / "config" / "rollout.json"


def settings() -> dict:
    return json.loads(CONFIG_PATH.read_text())


def pick_version(ticket_id: str) -> str:
    """The same ticket always gets the same version; `share` of the tickets get v2."""
    return "v2" if zlib.crc32(ticket_id.encode()) % 100 < settings()["share"] * 100 else "v1"


def _plain(text: str) -> str:
    """Lower case, a hyphen or a dash reads as a space."""
    return re.sub(r"[-–—]", " ", text.lower())


def passes(answer: str, must_include: list[str], must_not_include: list[str]) -> bool:
    """Any form of must_include is in the answer and no form of must_not_include is."""
    text = _plain(answer)
    has = not must_include or any(_plain(word) in text for word in must_include)
    return has and not any(_plain(word) in text for word in must_not_include)


def roll_back_if_worse(v1_failed: int, v2_failed: int, total: int) -> bool:
    """Set the share to 0 when v2 fails more tickets than v1 by more than the limit."""
    current = settings()
    # rounded, so that a difference of exactly the limit is not "more" because of float noise
    if round((v2_failed - v1_failed) / total, 6) <= current["max_extra_fail_share"]:
        return False
    current["share"] = 0
    CONFIG_PATH.write_text(json.dumps(current) + "\n")
    return True
