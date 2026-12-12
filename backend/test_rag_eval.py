"""Tests for Phase 10 RAG evaluation."""

import re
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
def rag_client(tmp_path: Path):
    """Provide an authenticated TestClient backed by an isolated SQLite DB."""
    eng = create_engine(f"sqlite:///{tmp_path / 'rag.db'}", connect_args={"check_same_thread": False})
    session_cls = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    db_mod.Base.metadata.create_all(bind=eng)
    with patch.object(db_mod, "engine", eng), patch.object(db_mod, "SessionLocal", session_cls):
        yield TestClient(app)


def _headers() -> dict[str, str]:
    token = jwt.encode({"sub": "rag-user"}, auth_mod._auth_secret(), algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


def _extract_scores(findings: list[dict]) -> dict[str, float]:
    out: dict[str, float] = {}
    for f in findings:
        m = re.search(r"score=([0-9.]+)", f["evidence"])
        if m:
            out[f["check"]] = float(m.group(1))
    return out


def test_wrong_answer_gets_lower_score_than_correct_answer(rag_client: TestClient) -> None:
    """Deliberately wrong RAG answer scores lower on faithfulness and relevance."""
    with patch("main.run_scan_task.delay"):
        scan_id = rag_client.post("/scans", json={"repo_url": "https://github.com/octocat/Hello-World"}, headers=_headers()).json()["scan_id"]

    good = [{"question": "What is the capital of France?", "answer": "Paris is the capital of France.",
             "contexts": ["Paris is the capital of France."], "expected_answer": "Paris is the capital of France."}]
    bad = [{"question": "What is the capital of France?", "answer": "Bananas grow on tropical trees.",
            "contexts": ["Paris is the capital of France."], "expected_answer": "Paris is the capital of France."}]

    with patch("rag_eval._try_ragas_deepeval", return_value=None):
        good_res = rag_client.post(f"/scans/{scan_id}/rag-eval", json={"samples": good}, headers=_headers())
        bad_res = rag_client.post(f"/scans/{scan_id}/rag-eval", json={"samples": bad}, headers=_headers())

    assert good_res.status_code == 200 and bad_res.status_code == 200
    g_scores = _extract_scores(good_res.json())
    b_scores = _extract_scores(bad_res.json())
    assert b_scores["rag:faithfulness"] < g_scores["rag:faithfulness"]
    assert b_scores["rag:answer_relevance"] < g_scores["rag:answer_relevance"]
    assert len(rag_client.get(f"/scans/{scan_id}/report", headers=_headers()).json()) == 6
