"""Tests for Phase 6 score calculation."""

from models import Finding
from scoring import compute_score


def test_unverified_and_not_checked_never_count_as_passed() -> None:
    """Only Done findings increase the score; Unverified and Not checked do not."""
    findings = [
        Finding(check="auth", category="security", status="Done", severity="info", file="a.py", evidence="ok", fix="None"),
        Finding(check="semgrep", category="security", status="Not checked", severity="info", evidence="missing", fix="install"),
        Finding(check="evals", category="ai_quality", status="Unverified", severity="info", evidence="no key", fix="add key"),
        Finding(check="tests", category="production_readiness", status="Missing", severity="high", evidence="none", fix="add tests"),
    ]
    assert compute_score(findings) == 25
    assert compute_score([]) == 0
