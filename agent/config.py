"""Paths and settings read from environment variables."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

MODEL = os.environ.get("LEDGERLY_MODEL", "claude-haiku-4-5")
# used when the main model is overloaded
FALLBACK_MODEL = os.environ.get("LEDGERLY_FALLBACK_MODEL", "claude-sonnet-5-6")

WORK_DIR = Path("/tmp/ledgerly")
DB_PATH = os.environ.get("LEDGERLY_DB", str(WORK_DIR / "ledgerly.db"))
OUTBOX = WORK_DIR / "outbox.txt"
RUNS_DIR = WORK_DIR / "runs"

COMPANY_EMAIL = "support@ledgerly.example"
