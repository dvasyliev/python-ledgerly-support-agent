"""Run state on disk, so a crashed run can continue: /tmp/ledgerly/runs/<ticket>.json"""

import json
import os

from agent import config


class SimulatedCrash(Exception):
    """A crash on purpose, to show that a run can resume."""


def _path(ticket_id: str):
    return config.RUNS_DIR / f"{ticket_id}.json"


def new(ticket_id: str) -> dict:
    """The state of a run that has not started yet."""
    return {"ticket": ticket_id, "session_id": None, "done": []}


def load(ticket_id: str) -> dict:
    if not _path(ticket_id).exists():
        return new(ticket_id)
    return json.loads(_path(ticket_id).read_text())


def save(state: dict) -> None:
    config.RUNS_DIR.mkdir(parents=True, exist_ok=True)
    _path(state["ticket"]).write_text(json.dumps(state))


def finish_step(state: dict, step: str) -> None:
    """Save a finished step. LEDGERLY_CRASH_AFTER=<step> then stops the run on purpose."""
    if step not in state["done"]:
        state["done"].append(step)
    save(state)
    if os.environ.get("LEDGERLY_CRASH_AFTER") == step:
        raise SimulatedCrash(f"crashed on purpose after the step: {step}")
