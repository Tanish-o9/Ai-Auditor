"""Tests for Phase 7 authentication, scan isolation, token encryption, and rate limits."""

from pathlib import Path
from unittest.mock import patch
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import auth as auth_mod
import db as db_mod
from main import app


@pytest.fixture()
def auth_client(tmp_path: Path):
    """Provide a TestClient with an isolated DB and clean rate limit state."""
    eng = create_engine(f"sqlite:///{tmp_path / 'auth.db'}", connect_args={"check_same_thread": False})
    session_cls = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    db_mod.Base.metadata.create_all(bind=eng)
    auth_mod._REQUEST_LOG.clear()
    with patch.object(db_mod, "engine", eng), patch.object(db_mod, "SessionLocal", session_cls):
        yield TestClient(app)


def _bearer(sub: str) -> dict[str, str]:
    """Create an Authorization header with a signed HS256 JWT."""
    token = jwt.encode({"sub": sub, "email": f"{sub}@example.com"}, auth_mod._auth_secret(), algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


def test_unauthenticated_requests_rejected(auth_client: TestClient) -> None:
    """Requests without a valid Bearer token return 401."""
    assert auth_client.get("/scans").status_code == 401
    assert auth_client.post("/scans", json={"repo_url": "https://github.com/octocat/Hello-World"}).status_code == 401


def test_user_isolation_blocks_other_accounts(auth_client: TestClient) -> None:
    """A second user cannot view or open the first user's scan or report."""
    with patch("main.run_scan_task.delay"):
        res = auth_client.post("/scans", json={"repo_url": "https://github.com/octocat/Hello-World"}, headers=_bearer("user-1"))
    scan_id = res.json()["scan_id"]

    assert auth_client.get(f"/scans/{scan_id}", headers=_bearer("user-2")).status_code == 404
    assert auth_client.get(f"/scans/{scan_id}/report", headers=_bearer("user-2")).status_code == 404
    assert auth_client.get("/scans", headers=_bearer("user-2")).json() == []


def test_token_encryption_and_rate_limit(auth_client: TestClient) -> None:
    """Tokens are encrypted at rest and per-user rate limit returns 429."""
    raw = "ghp_super_secret_token_value"
    enc = auth_mod.encrypt_token(raw)
    assert raw not in enc
    assert auth_mod.decrypt_token(enc) == raw

    with patch.object(auth_mod, "RATE_LIMIT_PER_MIN", 2):
        h = _bearer("rate-user")
        assert auth_client.get("/scans", headers=h).status_code == 200
        assert auth_client.get("/scans", headers=h).status_code == 200
        assert auth_client.get("/scans", headers=h).status_code == 429
