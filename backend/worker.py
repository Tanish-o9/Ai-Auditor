"""Celery worker and background scan task for AI Auditor."""

import logging
import os
from pathlib import Path
from celery import Celery
from agents import CATEGORY_CHECKS, run_audit_agents
from auth import decrypt_token
from chunker import chunk_repository
from db import FindingRow, Scan, SessionLocal, User, init_db
from embeddings import delete_scan_chunks, query_relevant_chunks, store_chunks
from repo import check_repo_size, cleanup_repo, clone_repo_shallow
from scanners import run_all_scanners

logger = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

celery_app = Celery("ai_auditor", broker=REDIS_URL, backend=REDIS_URL)
celery_app.conf.update(
    task_soft_time_limit=300,
    task_time_limit=360,
    broker_connection_retry_on_startup=False,
    broker_transport_options={"max_retries": 0, "socket_connect_timeout": 1, "socket_timeout": 1},
)


@celery_app.task(name="run_scan_task")
def run_scan_task(scan_id: int, repo_url: str) -> None:
    """Clone repo, chunk/embed code, run scanners and agents, then clean up."""
    init_db()
    db = SessionLocal()
    repo_dir: Path | None = None
    try:
        scan = db.get(Scan, scan_id)
        if not scan:
            return
        scan.status = "cloning"
        db.commit()

        user = db.get(User, scan.user_id) if scan.user_id else None
        token = decrypt_token(user.encrypted_token) if user else None
        repo_dir = clone_repo_shallow(repo_url, access_token=token)
        check_repo_size(repo_dir)

        scan.status = "scanning"
        db.commit()
        findings = run_all_scanners(repo_dir)

        scan.status = "ai_review"
        db.commit()
        chunks, repo_files = chunk_repository(repo_dir)
        store_chunks(db, scan_id, chunks)
        cat_ctx = {
            cat: query_relevant_chunks(db, scan_id, f"{cat} {' '.join(checks)}", limit=10)
            for cat, checks in CATEGORY_CHECKS.items()
        }
        findings.extend(run_audit_agents("", repo_files, category_contexts=cat_ctx))

        db.add_all([FindingRow(scan_id=scan_id, **f.model_dump()) for f in findings])
        scan.status = "done"
        db.commit()
        logger.info("Scan %s completed with %d findings", scan_id, len(findings))
    except Exception as exc:
        logger.exception("Scan %s failed: %s", scan_id, exc)
        db.rollback()
        scan = db.get(Scan, scan_id)
        if scan:
            scan.status = "failed"
            scan.error = str(exc)[:500]
            db.commit()
    finally:
        delete_scan_chunks(db, scan_id)
        if repo_dir:
            cleanup_repo(repo_dir)
        db.close()
