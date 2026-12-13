"""Tests for structured plain-language report explanation endpoint."""

import json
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
def exp_client(tmp_path: Path):
    """Provide an authenticated TestClient backed by an isolated SQLite DB."""
    eng = create_engine(f"sqlite:///{tmp_path / 'exp.db'}", connect_args={"check_same_thread": False})
    session_cls = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    db_mod.Base.metadata.create_all(bind=eng)
    with patch.object(db_mod, "engine", eng), patch.object(db_mod, "SessionLocal", session_cls):
        yield TestClient(app), session_cls


def test_explain_report_llm_and_fallback(exp_client) -> None:
    """POST /scans/{id}/explain returns structured LLM explanation or fallback."""
    client, session_cls = exp_client
    headers = {"Authorization": f"Bearer {jwt.encode({'sub': 'exp-user'}, auth_mod._auth_secret(), algorithm='HS256')}"}
    with patch("main.run_scan_task.delay"):
        scan_id = client.post("/scans", json={"repo_url": "https://github.com/octocat/Hello-World"}, headers=headers).json()["scan_id"]

    db = session_cls()
    db.add(db_mod.FindingRow(scan_id=scan_id, check="README", category="production_readiness", status="Missing", severity="medium", evidence="Missing README", fix="Add README"))
    db.commit()
    db.close()

    payload = {"verdict": "Needs a README.", "good": ["No secrets"], "fix_first": ["Add README.md"], "ignore_note": "Semgrep skipped."}
    msg = type("Msg", (), {"content": json.dumps(payload)})()
    resp = type("Resp", (), {"choices": [type("C", (), {"message": msg})()]})()
    with patch("explain.litellm.completion", return_value=resp):
        res = client.post(f"/scans/{scan_id}/explain", headers=headers)
    assert res.status_code == 200
    assert res.json()["verdict"] == "Needs a README."

    with patch("explain.litellm.completion", side_effect=RuntimeError("offline")):
        fb = client.post(f"/scans/{scan_id}/explain", headers=headers)
    assert fb.status_code == 200
    assert "0 passed out of 1 checks" in fb.json()["verdict"]
