"""Structured plain-language summary generator for completed scan reports."""

import json
import os
import litellm


def _fallback_summary(repo_url: str, rows: list) -> dict:
    """Return a clean structured summary if LLM explanation is unavailable."""
    done = [r for r in rows if r.status == "Done"]
    missing = [r for r in rows if r.status == "Missing"]
    skipped = sum(1 for r in rows if r.status in ("Not checked", "Unverified"))
    return {
        "verdict": f"{repo_url.replace('https://github.com/', '')}: {len(done)} passed out of {len(rows)} checks, {len(missing)} need attention.",
        "good": [f"{r.check} ({r.file or 'repo'})" for r in done[:4]] or ["No passing checks recorded yet."],
        "fix_first": [f"{r.check} in {r.file or 'repo'}: {r.fix}" for r in missing[:5]] or ["No critical issues found."],
        "ignore_note": f"{skipped} check(s) were skipped because local tools (like Semgrep/Gitleaks) or AI keys were unavailable.",
    }


def explain_report(repo_url: str, rows: list) -> dict:
    """Explain the scan report in 4 clear, jargon-free sections."""
    if not rows:
        return {"verdict": "No findings recorded for this scan yet.", "good": [], "fix_first": [], "ignore_note": ""}
    lines = [
        f"[{r.status}] {r.check} ({r.category}, {r.severity}) {r.file or ''}: {r.evidence[:120]}"
        for r in rows[:40]
    ]
    model = os.getenv("LLM_MODEL", "gemini/gemini-2.5-flash")
    prompt = (
        f"Explain this AI Auditor scan for {repo_url} to a developer in crisp, point-to-point English.\n"
        "Do NOT use markdown backticks, bold asterisks, or bullet symbols inside strings.\n"
        "Return ONLY valid JSON with keys:\n"
        '- "verdict": 1-2 short, clear sentences on what this repo is and its overall health.\n'
        '- "good": array of 2-4 concise, one-line points on what passed or is safe.\n'
        '- "fix_first": array of 2-5 concise, one-line action points on real issues worth fixing (ignore test-file dummy strings).\n'
        '- "ignore_note": 1-2 short sentences explaining why any Not checked/Unverified or non-applicable checks appeared.\n\n'
        + "\n".join(lines)
    )
    try:
        res = litellm.completion(model=model, messages=[{"role": "user", "content": prompt}], temperature=0.2, max_tokens=1500)
        raw = (res.choices[0].message.content or "").strip()
        raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        data = json.loads(raw)
        if not isinstance(data, dict) or "verdict" not in data:
            raise ValueError("Invalid summary JSON")
        return {
            "verdict": str(data.get("verdict", "")),
            "good": [str(x) for x in data.get("good", [])][:5],
            "fix_first": [str(x) for x in data.get("fix_first", [])][:6],
            "ignore_note": str(data.get("ignore_note", "")),
        }
    except Exception:
        return _fallback_summary(repo_url, rows)
