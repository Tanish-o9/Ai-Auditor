"""Tests for Phase 3 LangGraph agents and secret-safe repo context."""

import json
from pathlib import Path
from unittest.mock import patch
from agents import run_audit_agents
from context import build_repo_context


def _fake_completion(model: str, messages: list[dict], temperature: float = 0, **kwargs):
    """Return mock LiteLLM JSON findings based on the requested category."""
    prompt = messages[0]["content"]
    if "'security'" in prompt:
        items = [{"check": "auth", "status": "Done", "severity": "info", "file": "app.py", "line": 1, "evidence": "JWT check", "fix": "None"}]
    elif "'ai_quality'" in prompt:
        items = [{"check": "prompt injection defence", "status": "Missing", "severity": "high", "file": "app.py", "line": 2, "evidence": "No guard", "fix": "Add guard"}]
    else:
        items = [{"check": "README", "status": "Done", "severity": "info", "file": "nonexistent.md", "line": None, "evidence": "Claimed", "fix": "None"}]
    msg = type("Msg", (), {"content": json.dumps(items)})()
    choice = type("Choice", (), {"message": msg})()
    return type("Resp", (), {"choices": [choice]})()


def test_context_masks_secrets_and_skips_env(tmp_path: Path) -> None:
    """Context builder masks secrets and skips .env files."""
    secret = "sk-" + "testsecretkey1234567890abcdef"
    (tmp_path / ".env").write_text("SECRET=should_not_appear\n", encoding="utf-8")
    (tmp_path / "app.py").write_text(f'KEY = "{secret}"\n', encoding="utf-8")

    context, files = build_repo_context(tmp_path)
    assert "app.py" in files
    assert ".env" not in files
    assert secret not in context
    assert "[REDACTED]" in context


def test_graph_returns_all_three_categories_and_enforces_done_evidence() -> None:
    """Report includes all three categories and downgrades Done without valid file."""
    with patch("agents.litellm.completion", side_effect=_fake_completion):
        findings = run_audit_agents("--- FILE: app.py ---\npass\n", ["app.py"])

    categories = {f.category for f in findings}
    assert categories == {"security", "ai_quality", "production_readiness"}
    by_check = {f.check: f for f in findings}
    assert by_check["auth"].status == "Done"
    assert by_check["prompt injection defence"].status == "Missing"
    assert by_check["README"].status == "Unverified"
