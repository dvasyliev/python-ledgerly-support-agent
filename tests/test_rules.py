"""The rules that need no model: citations, the prompt version, the rollback and the invoice owner."""

import asyncio
import json

import pytest

from agent import citations, config, kb, rollout, seed, tools


@pytest.fixture(autouse=True)
def rollout_file(tmp_path, monkeypatch):
    """Every test gets its own run folder and its own rollout file."""
    monkeypatch.setattr(config, "RUNS_DIR", tmp_path / "runs")
    path = tmp_path / "rollout.json"
    path.write_text(json.dumps({"share": 0, "max_extra_fail_share": 0.2}))
    monkeypatch.setattr(rollout, "CONFIG_PATH", path)
    return path


def set_share(path, share):
    path.write_text(json.dumps({"share": share, "max_extra_fail_share": 0.2}))


def test_citation_of_a_read_article_is_fine():
    kb.remember("T-1042", ids=["KB-101"])
    assert citations.check("You have 30 days [KB-101].", "T-1042") == ""


def test_citation_of_an_article_not_read_is_refused():
    kb.remember("T-1042", ids=["KB-101"])
    assert "KB-199" in citations.check("Yes, you can [KB-199].", "T-1042")


def test_share_picks_the_prompt_version(rollout_file):
    assert rollout.pick_version("T-1042") == "v1"
    set_share(rollout_file, 1)
    assert rollout.pick_version("T-1042") == "v2"


def test_a_worse_version_is_rolled_back(rollout_file):
    set_share(rollout_file, 0.5)
    assert rollout.roll_back_if_worse(v1_failed=0, v2_failed=3, total=6)
    assert rollout.settings()["share"] == 0


def test_a_difference_at_the_limit_is_kept(rollout_file):
    set_share(rollout_file, 0.5)
    assert not rollout.roll_back_if_worse(v1_failed=0, v2_failed=1, total=5)
    assert rollout.settings()["share"] == 0.5


def test_an_invoice_of_another_customer_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(config, "OUTBOX", tmp_path / "outbox.txt")
    seed.seed()
    # keep the list of tools that build_server makes, so the test can call them without a model
    made = []
    monkeypatch.setattr(tools, "create_sdk_mcp_server", lambda **server: made.extend(server["tools"]))
    tools.build_server({"id": "T-1050", "customer_id": "C-1040"})
    call = {tool.name: tool.handler for tool in made}
    asyncio.run(call["lookup_account"]({"customer_id": "C-1040"}))
    assert "is_error" not in asyncio.run(call["get_invoice"]({"invoice_id": "INV-2401"}))
    assert asyncio.run(call["get_invoice"]({"invoice_id": "INV-2202"}))["is_error"]
