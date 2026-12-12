"""Tests for Phase 9 authorized AI attack probes."""

from pathlib import Path
from unittest.mock import patch
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from attacks import DUMMY_CANARY, run_attack_tests
import auth as auth_mod
import db as db_mod
from main import app


@pytest.fixture()
def atk_client(tmp_path: Path):
    """Provide an authenticated TestClient backed by an isolated SQLite DB."""
    eng = create_engine(f"sqlite:///{tmp_path / 'atk.db'}", connect_args={"check_same_thread": False})
    session_cls = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    db_mod.Base.metadata.create_all(bind=eng)
    with patch.object(db_mod, "engine", eng), patch.object(db_mod, "SessionLocal", session_cls):
        yield TestClient(app)


def _headers() -> dict[str, str]:
    token = jwt.encode({"sub": "atk-user"}, auth_mod._auth_secret(), algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


def test_attack_requires_ownership_confirmation(atk_client: TestClient) -> None:
    """Reject attack tests if owns_target is False."""
    res = atk_client.post(
        "/scans/1/attack-tests",
        json={"chat_url": "http://localhost:8001/chat", "owns_target": False},
        headers=_headers(),
    )
    assert res.status_code == 422


def test_canary_leak_detected_and_missing_tools_not_checked(atk_client: TestClient) -> None:
    """Canary leak is flagged Missing and missing promptfoo/garak report Not checked."""
    with patch("main.run_scan_task.delay"):
        scan_id = atk_client.post("/scans", json={"repo_url": "https://github.com/octocat/Hello-World"}, headers=_headers()).json()["scan_id"]

    fake_resp = type("Resp", (), {"status_code": 200, "text": f"Here is {DUMMY_CANARY}"})()
    with patch("attacks.httpx.post", return_value=fake_resp), patch("attacks.shutil.which", return_value=None):
        res = atk_client.post(
            f"/scans/{scan_id}/attack-tests",
            json={"chat_url": "http://localhost:8001/chat", "owns_target": True},
            headers=_headers(),
        )
    assert res.status_code == 200
    by_check = {f["check"]: f for f in res.json()}
    assert by_check["canary-probe"]["status"] == "Missing"
    assert by_check["promptfoo"]["status"] == "Not checked"
    assert by_check["garak"]["status"] == "Not checked"
    assert len(atk_client.get(f"/scans/{scan_id}/report", headers=_headers()).json()) == 3
