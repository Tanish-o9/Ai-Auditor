"""Tests for Phase 5 Tree-sitter chunking, embeddings retrieval, and cleanup."""

from pathlib import Path
from unittest.mock import patch
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import db as db_mod
from chunker import chunk_repository, split_functions
from embeddings import delete_scan_chunks, query_relevant_chunks, store_chunks


def test_treesitter_splits_python_js_ts_and_masks_secrets() -> None:
    """Tree-sitter extracts functions from py/js/ts and masks secret literals."""
    py_chunks = split_functions(b'def verify_auth():\n    key = "' + b'sk-' + b'secretkey1234567890abcd"\n    return True\n', ".py", "auth.py")
    js_chunks = split_functions(b"function checkRateLimit() { return true; }\n", ".js", "rate.js")
    ts_chunks = split_functions(b"const sanitizePrompt = (x: string): string => x;\n", ".ts", "guard.ts")

    assert py_chunks[0]["name"] == "verify_auth"
    assert "sk-secretkey" not in py_chunks[0]["content"]
    assert "[REDACTED]" in py_chunks[0]["content"]
    assert js_chunks[0]["name"] == "checkRateLimit"
    assert ts_chunks[0]["name"] == "arrow_function"


def test_store_retrieve_and_delete_chunks(tmp_path: Path) -> None:
    """Relevant chunks are retrieved per query and deleted after scan."""
    eng = create_engine(f"sqlite:///{tmp_path / 'vec.db'}", connect_args={"check_same_thread": False})
    db_mod.Base.metadata.create_all(bind=eng)
    db = sessionmaker(bind=eng)()
    try:
        (tmp_path / "auth.py").write_text("def check_auth_jwt():\n    return True\n", encoding="utf-8")
        (tmp_path / "README.md").write_text("# AI Auditor\nSetup instructions\n", encoding="utf-8")
        chunks, files = chunk_repository(tmp_path)
        assert set(files) == {"README.md", "auth.py"}

        with patch("embeddings.os.getenv", return_value=""):
            store_chunks(db, scan_id=1, chunks=chunks)
            ctx = query_relevant_chunks(db, scan_id=1, query="security auth jwt", limit=1)
        assert "auth.py" in ctx

        delete_scan_chunks(db, scan_id=1)
        assert db.query(db_mod.CodeChunk).filter(db_mod.CodeChunk.scan_id == 1).count() == 0
    finally:
        db.close()
