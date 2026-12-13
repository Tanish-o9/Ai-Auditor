"""Code and secret security scanners returning unified Finding objects."""

import json
import shutil
import subprocess  # nosec B404
import sys
import tempfile
from pathlib import Path
from models import Finding

TIMEOUT_SEC = 45


def _not_checked(check: str, reason: str) -> list[Finding]:
    """Return a single Not checked finding when a scanner cannot run."""
    return [Finding(
        check=check, category="security", status="Not checked", severity="info",
        evidence=reason, fix=f"Ensure {check} is installed and inputs are valid.",
    )]


def _rel(path_str: str | None, repo_dir: Path) -> str | None:
    """Convert an absolute file path to a repo-relative path."""
    if not path_str:
        return None
    try:
        return str(Path(path_str).resolve().relative_to(repo_dir.resolve())).replace("\\", "/")
    except ValueError:
        return path_str.replace("\\", "/")


def _run_cmd(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str] | None:
    """Run a CLI tool safely without shell interpolation."""
    exe = shutil.which(cmd[0]) or shutil.which(cmd[0], path=str(Path(sys.executable).parent))
    if not exe:
        return None
    try:
        return subprocess.run([exe, *cmd[1:]], cwd=cwd, capture_output=True, text=True, timeout=TIMEOUT_SEC)  # nosec B603
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None


def _parse_json(text: str) -> dict | list | None:
    """Safely parse JSON stdout, returning None on invalid JSON."""
    try:
        return json.loads(text) if text.strip() else None
    except json.JSONDecodeError:
        return None


def run_semgrep(repo_dir: Path) -> list[Finding]:
    """Run Semgrep static analysis on the repository."""
    proc = _run_cmd(["semgrep", "scan", "--config", "auto", "--jobs", "1", "--timeout", "25", "--json", "--quiet", str(repo_dir)], repo_dir)
    if proc is None or proc.returncode not in (0, 1):
        return _not_checked("semgrep", "Semgrep missing or failed")
    data = _parse_json(proc.stdout)
    if not isinstance(data, dict):
        return _not_checked("semgrep", "Invalid Semgrep output")
    results = data.get("results", [])
    if not results:
        return [Finding(check="semgrep", category="security", status="Done", severity="info", evidence="No issues found", fix="None")]
    return [Finding(
        check=f"semgrep:{r.get('check_id', 'rule')}", category="security", status="Missing",
        severity=str(r.get("extra", {}).get("severity", "medium")).lower(),
        file=_rel(r.get("path"), repo_dir), line=r.get("start", {}).get("line"),
        evidence=r.get("extra", {}).get("message", "Semgrep finding"),
        fix=r.get("extra", {}).get("fix") or "Review and remediate the flagged code pattern.",
    ) for r in results]


def run_bandit(repo_dir: Path) -> list[Finding]:
    """Run Bandit Python security linter on the repository."""
    proc = _run_cmd(["bandit", "-r", str(repo_dir), "-s", "B101", "-x", "*/tests/*", "-f", "json", "-q"], repo_dir)
    if proc is None or proc.returncode not in (0, 1):
        return _not_checked("bandit", "Bandit missing or failed")
    data = _parse_json(proc.stdout)
    if not isinstance(data, dict):
        return _not_checked("bandit", "Invalid Bandit output")
    results = data.get("results", [])
    if not results:
        return [Finding(check="bandit", category="security", status="Done", severity="info", evidence="No Python issues found", fix="None")]
    return [Finding(
        check=f"bandit:{r.get('test_id', '')}", category="security", status="Missing",
        severity=str(r.get("issue_severity", "medium")).lower(),
        file=_rel(r.get("filename"), repo_dir), line=r.get("line_number"),
        evidence=r.get("issue_text", "Bandit security issue"),
        fix=f"Fix {r.get('test_name', 'issue')} per Bandit guidance.",
    ) for r in results]


def run_gitleaks(repo_dir: Path) -> list[Finding]:
    """Run Gitleaks secret detection with redaction enabled."""
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
        report_path = Path(tmp.name)
    try:
        proc = _run_cmd([
            "gitleaks", "detect", "--source", str(repo_dir), "--no-git",
            "--redact", "--report-format", "json", "--report-path", str(report_path),
        ], repo_dir)
        if proc is None or proc.returncode not in (0, 1):
            return _not_checked("gitleaks", "Gitleaks missing or failed")
        if proc.returncode == 0:
            return [Finding(check="gitleaks", category="security", status="Done", severity="info", evidence="No secrets detected", fix="None")]
        leaks = _parse_json(report_path.read_text(encoding="utf-8", errors="ignore"))
        if not isinstance(leaks, list):
            return _not_checked("gitleaks", "Invalid Gitleaks report")
        return [Finding(
            check=f"gitleaks:{l.get('RuleID', 'secret')}", category="security", status="Missing", severity="high",
            file=_rel(l.get("File"), repo_dir), line=l.get("StartLine"),
            evidence=f"Potential secret ({l.get('Description', l.get('RuleID', 'secret'))}) [REDACTED]",
            fix="Remove the secret from code, rotate it, and use environment variables.",
        ) for l in leaks]
    finally:
        report_path.unlink(missing_ok=True)


def run_all_scanners(repo_dir: Path) -> list[Finding]:
    """Execute all configured scanners and combine their findings."""
    from dep_scanners import run_npm_audit, run_osv, run_pip_audit

    results: list[Finding] = []
    for fn in (run_semgrep, run_bandit, run_gitleaks, run_osv, run_pip_audit, run_npm_audit):
        results.extend(fn(repo_dir))
    return results
