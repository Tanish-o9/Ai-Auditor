"""Dependency vulnerability scanners (OSV-Scanner, pip-audit, npm audit)."""

from pathlib import Path
from models import Finding
from scanners import _not_checked, _parse_json, _rel, _run_cmd


def run_osv(repo_dir: Path) -> list[Finding]:
    """Run OSV-Scanner recursively across lockfiles and manifests."""
    proc = _run_cmd(["osv-scanner", "scan", "--format", "json", "-r", str(repo_dir)], repo_dir)
    if proc is None or proc.returncode not in (0, 1):
        return _not_checked("osv-scanner", "OSV-Scanner missing or failed")
    data = _parse_json(proc.stdout)
    if not isinstance(data, dict):
        return _not_checked("osv-scanner", "Invalid OSV-Scanner output")
    findings: list[Finding] = []
    for res in data.get("results", []):
        src = _rel(res.get("source", {}).get("path"), repo_dir)
        for pkg in res.get("packages", []):
            name = pkg.get("package", {}).get("name", "unknown")
            for vuln in pkg.get("vulnerabilities", []):
                findings.append(Finding(
                    check=f"osv:{vuln.get('id', 'vuln')}", category="security", status="Missing", severity="high",
                    file=src, evidence=f"{name}: {vuln.get('summary', vuln.get('id', 'Vulnerability'))}",
                    fix=f"Upgrade {name} to a patched version.",
                ))
    return findings or [Finding(check="osv-scanner", category="security", status="Done", severity="info", evidence="No OSV vulnerabilities found", fix="None")]


def _is_pinned(req_file: Path) -> bool:
    """Return True if every requirement line uses exact == pinning."""
    lines = [ln.strip() for ln in req_file.read_text(encoding="utf-8", errors="ignore").splitlines()]
    pkgs = [ln for ln in lines if ln and not ln.startswith("#") and not ln.startswith("-")]
    return bool(pkgs) and all("==" in ln for ln in pkgs)


def run_pip_audit(repo_dir: Path) -> list[Finding]:
    """Run pip-audit only on pinned requirements files with --no-deps --disable-pip."""
    req_files = [p for p in repo_dir.rglob("requirements*.txt") if not p.is_symlink() and _is_pinned(p)]
    if not req_files:
        return _not_checked("pip-audit", "No pinned requirements*.txt found")
    findings: list[Finding] = []
    for req in req_files:
        proc = _run_cmd(["pip-audit", "--no-deps", "--disable-pip", "--format", "json", "-r", str(req)], repo_dir)
        if proc is None or proc.returncode not in (0, 1):
            return _not_checked("pip-audit", "pip-audit missing or failed")
        data = _parse_json(proc.stdout)
        if not isinstance(data, dict):
            return _not_checked("pip-audit", "Invalid pip-audit output")
        for dep in data.get("dependencies", []):
            for v in dep.get("vulns", []):
                findings.append(Finding(
                    check=f"pip-audit:{v.get('id', 'vuln')}", category="security", status="Missing", severity="high",
                    file=_rel(str(req), repo_dir), evidence=f"{dep.get('name')}=={dep.get('version')}: {v.get('id')}",
                    fix=f"Upgrade {dep.get('name')} to {', '.join(v.get('fix_versions', [])) or 'a fixed version'}.",
                ))
    return findings or [Finding(check="pip-audit", category="security", status="Done", severity="info", evidence="No Python dependency vulnerabilities", fix="None")]


def run_npm_audit(repo_dir: Path) -> list[Finding]:
    """Run npm audit only when a lockfile exists, never running npm install."""
    locks = [p for p in repo_dir.rglob("package-lock.json") if not p.is_symlink()]
    if not locks:
        return _not_checked("npm-audit", "No package-lock.json found")
    findings: list[Finding] = []
    for lock in locks:
        proc = _run_cmd(["npm", "audit", "--json"], lock.parent)
        data = _parse_json(proc.stdout) if proc else None
        if proc is None or not isinstance(data, dict) or "vulnerabilities" not in data:
            return _not_checked("npm-audit", "npm audit missing or failed")
        for pkg, info in data.get("vulnerabilities", {}).items():
            findings.append(Finding(
                check=f"npm-audit:{pkg}", category="security", status="Missing",
                severity=str(info.get("severity", "medium")).lower(),
                file=_rel(str(lock), repo_dir), evidence=f"{pkg}: {info.get('severity', 'unknown')} vulnerability",
                fix=f"Update {pkg} in package-lock.json.",
            ))
    return findings or [Finding(check="npm-audit", category="security", status="Done", severity="info", evidence="No npm vulnerabilities found", fix="None")]
