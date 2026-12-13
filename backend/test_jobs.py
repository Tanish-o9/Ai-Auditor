"""Tests for Phase 4 database persistence, Celery job lifecycle, and APIs."""

from pathlib import Path
from unittest.mock import patch
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from auth import _auth_secret
import db as db_mod
import worker as worker_mod
from main import app
from models import Finding
from repo import check_repo_size


@pytest.fixture()
def test_client(tmp_path: Path):
    """Provide a TestClient backed by an isolated temporary SQLite database."""
    url = f"sqlite:///{tmp_path / 'test.db'}"
    eng = create_engine(url, connect_args={"check_same_thread": False})
    session_cls = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    db_mod.Base.metadata.create_all(bind=eng)
    with patch.object(db_mod, "engine", eng), patch.object(db_mod, "SessionLocal", session_cls), \
         patch.object(worker_mod, "SessionLocal", session_cls), patch.object(worker_mod, "init_db"):
        yield TestClient(app)


def test_scan_queues_and_transitions_to_done(test_client: TestClient, tmp_path: Path) -> None:
    """POST /scans returns queued ID immediately and worker marks it done with report."""
    headers = {"Authorization": f"Bearer {jwt.encode({'sub': 'gh-job-user'}, _auth_secret(), algorithm='HS256')}"}
    with patch("main.run_scan_task.delay") as mock_delay:
        res = test_client.post("/scans", json={"repo_url": "https://github.com/octocat/Hello-World"}, headers=headers)
    assert res.status_code == 202
    body = res.json()
    assert body["status"] == "queued"
    scan_id = body["scan_id"]
    mock_delay.assert_called_once_with(scan_id, "https://github.com/octocat/Hello-World")

    fake_repo = tmp_path / "repo"
    fake_repo.mkdir()
    (fake_repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    sample = [Finding(check="bandit", category="security", status="Done", severity="info", file="README.md", evidence="ok", fix="None")]
    with patch("worker.clone_repo_shallow", return_value=fake_repo), \
         patch("worker.run_all_scanners", return_value=sample), \
         patch("worker.run_audit_agents", return_value=[]):
        worker_mod.run_scan_task(scan_id, "https://github.com/octocat/Hello-World")

    assert test_client.get(f"/scans/{scan_id}", headers=headers).json()["status"] == "done"
    assert len(test_client.get(f"/scans/{scan_id}/report", headers=headers).json()) == 1
    assert len(test_client.get("/scans", headers=headers).json()) == 1
    assert test_client.delete(f"/scans/{scan_id}", headers=headers).status_code == 204
    assert test_client.get(f"/scans/{scan_id}", headers=headers).status_code == 404


def test_repo_size_limit_and_404(test_client: TestClient, tmp_path: Path) -> None:
    """Repo size check raises on oversized repos and unknown scan returns 404."""
    headers = {"Authorization": f"Bearer {jwt.encode({'sub': 'gh-job-user'}, _auth_secret(), algorithm='HS256')}"}
    big_file = tmp_path / "big.bin"
    big_file.write_bytes(b"x" * (2 * 1024 * 1024))
    with pytest.raises(ValueError, match="exceeds 1 MB"):
        check_repo_size(tmp_path, max_mb=1)
    assert test_client.get("/scans/9999", headers=headers).status_code == 404
