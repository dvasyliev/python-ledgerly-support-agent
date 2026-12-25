from agent import config, db, seed


def test_seed_creates_open_tickets(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(config, "OUTBOX", tmp_path / "outbox.txt")
    monkeypatch.setattr(config, "RUNS_DIR", tmp_path / "runs")
    seed.seed()
    with db.connect() as conn:
        statuses = {row["status"] for row in conn.execute("SELECT status FROM tickets")}
    assert statuses == {"open"}
