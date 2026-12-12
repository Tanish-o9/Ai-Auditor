"""Audit score calculation out of 100."""


def compute_score(findings: list) -> int:
    """Compute 0-100 score; only Done counts as passed, never Unverified or Not checked."""
    if not findings:
        return 0
    passed = sum(1 for f in findings if getattr(f, "status", None) == "Done")
    return round((passed / len(findings)) * 100)
