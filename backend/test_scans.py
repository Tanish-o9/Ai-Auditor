"""Tests for Phase 2 URL validation, cloning safety, and scanners."""

import json
from pathlib import Path
from unittest.mock import patch
import jwt
from fastapi.testclient import TestClient
from auth import _auth_secret
from main import app
from repo import cleanup_repo, remove_symlinks
from dep_scanners import run_npm_audit, run_pip_audit
from scanners import run_bandit, run_gitleaks

client = TestClient(app)


def test_rejects_non_github_urls() -> None:
    """Reject non-GitHub, HTTP, or malformed repository URLs."""
    bad_urls = [
        "http://github.com/user/repo",
        "https://gitlab.com/user/repo",
        "https://github.com/user/repo/tree/main",
        "https://github.com/user",
        "https://github.com/user/repo?token=abc",
    ]
    headers = {"Authorization": f"Bearer {jwt.encode({'sub': 'gh-1'}, _auth_secret(), algorithm='HS256')}"}
    with TestClient(app) as c:
        for url in bad_urls:
            res = c.post("/scans", json={"repo_url": url}, headers=headers)
            assert res.status_code == 422, f"Should reject {url}"


def test_missing_tool_is_not_checked(tmp_path: Path) -> None:
    """A missing scanner must report Not checked, never Done."""
    with patch("scanners.shutil.which", return_value=None):
        findings = run_bandit(tmp_path)
    assert len(findings) == 1
    assert findings[0].status == "Not checked"


def test_bandit_finds_file_and_line(tmp_path: Path) -> None:
    """Bandit detects insecure code with relative file and line number."""
    vuln_file = tmp_path / "app.py"
    vuln_file.write_text("user_in = input()\neval(user_in)\n", encoding="utf-8")
    findings = run_bandit(tmp_path)
    assert any(f.status == "Missing" and f.file == "app.py" and f.line == 2 for f in findings)


def test_gitleaks_shows_file_line_and_hides_secret(tmp_path: Path) -> None:
    """Gitleaks findings include file and line but never expose the secret."""
    fake_secret = "ghp_" + "FakeSecretToken1234567890abcdef"
    (tmp_path / "config.py").write_text(f'TOKEN = "{fake_secret}"\n', encoding="utf-8")

    def fake_run(cmd: list[str], cwd: Path):
        report_idx = cmd.index("--report-path") + 1
        Path(cmd[report_idx]).write_text(json.dumps([{
            "RuleID": "github-pat", "Description": "GitHub PAT",
            "File": str(tmp_path / "config.py"), "StartLine": 1, "Secret": "REDACTED",
        }]), encoding="utf-8")
        return type("Proc", (), {"returncode": 1, "stdout": "", "stderr": ""})()

    with patch("scanners._run_cmd", side_effect=fake_run):
        findings = run_gitleaks(tmp_path)
    assert findings[0].file == "config.py"
    assert findings[0].line == 1
    assert fake_secret not in findings[0].evidence


def test_pip_audit_skips_unpinned_and_npm_skips_without_lockfile(tmp_path: Path) -> None:
    """Unpinned requirements and missing npm lockfiles return Not checked."""
    (tmp_path / "requirements.txt").write_text("fastapi>=0.100.0\n", encoding="utf-8")
    (tmp_path / "package.json").write_text('{"name":"demo"}', encoding="utf-8")
    pip_res = run_pip_audit(tmp_path)
    npm_res = run_npm_audit(tmp_path)
    assert pip_res[0].status == "Not checked"
    assert npm_res[0].status == "Not checked"


def test_remove_symlinks_and_cleanup(tmp_path: Path) -> None:
    """Cleanup removes temporary repo directory safely."""
    target = tmp_path / "real.txt"
    target.write_text("ok", encoding="utf-8")
    remove_symlinks(tmp_path)
    assert target.exists()
    cleanup_repo(tmp_path)
    assert not tmp_path.exists()
