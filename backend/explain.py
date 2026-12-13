"""Plain-language summary generator for completed scan reports."""

import os
import litellm


def _fallback_summary(repo_url: str, rows: list) -> str:
    """Return a deterministic summary if LLM explanation is unavailable."""
    done = sum(1 for r in rows if r.status == "Done")
    missing = [r for r in rows if r.status == "Missing"]
    not_checked = sum(1 for r in rows if r.status == "Not checked")
    top = ", ".join(f"{r.check} ({r.file or 'repo'})" for r in missing[:5]) or "None"
    return (
        f"Repository: {repo_url}\n"
        f"Passed: {done}/{len(rows)} Done | Missing: {len(missing)} | Not checked: {not_checked}\n"
        f"Top items to review: {top}"
    )


def explain_report(repo_url: str, rows: list) -> str:
    """Explain the scan report in plain language using LiteLLM or fallback."""
    if not rows:
        return "No findings recorded for this scan yet."
    lines = [
        f"[{r.status}] {r.check} ({r.category}, {r.severity}) {r.file or ''}: {r.evidence[:120]}"
        for r in rows[:40]
    ]
    model = os.getenv("LLM_MODEL", "gemini/gemini-2.5-flash")
    prompt = (
        f"Explain this AI Auditor report for {repo_url} in simple, clear bullet points:\n"
        "1. What is Done / safe\n2. Which Missing items are real issues to fix first\n"
        "3. Why any Not checked / Unverified items happened (e.g. non-AI repo or missing local tool)\n"
        "Keep it concise and practical.\n\n" + "\n".join(lines)
    )
    try:
        res = litellm.completion(model=model, messages=[{"role": "user", "content": prompt}], temperature=0.2, max_tokens=500)
        return (res.choices[0].message.content or "").strip() or _fallback_summary(repo_url, rows)
    except Exception:
        return _fallback_summary(repo_url, rows)
