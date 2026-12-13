"""FastAPI application entrypoint for AI Auditor."""

import os
from contextlib import asynccontextmanager
try:
    from dotenv import load_dotenv
    load_dotenv(override=True)
except ImportError:
    pass
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import desc
from sqlalchemy.orm import Session
from attacks import run_attack_tests
from auth import encrypt_token, get_current_user
from db import CodeChunk, FindingRow, Scan, User, get_db, init_db
from explain import explain_report
from models import AttackTestRequest, Finding, RagEvalRequest, ScanCreated, ScanRequest, ScanSummary
from rag_eval import evaluate_rag_samples
from scoring import compute_score
from worker import run_scan_task

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database tables on startup."""
    init_db()
    yield


app = FastAPI(title="AI Auditor API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["GET", "POST", "DELETE"], allow_headers=["*"],
)


class TokenUpdate(BaseModel):
    """Encrypted GitHub read-only token payload."""

    access_token: str

def _owned_scan(scan_id: int, user: User, db: Session) -> Scan:
    """Return a scan owned by user or raise 404."""
    scan = db.get(Scan, scan_id)
    if not scan or scan.user_id != user.id:
        raise HTTPException(status_code=404, detail="Scan not found")
    return scan

def _to_summary(scan: Scan, db: Session) -> ScanSummary:
    """Build ScanSummary with computed score and counts from persisted findings."""
    rows = db.query(FindingRow).filter(FindingRow.scan_id == scan.id).all()
    done_count = sum(1 for r in rows if r.status == "Done")
    return ScanSummary(
        id=scan.id, repo_url=scan.repo_url, status=scan.status,
        score=compute_score(rows), done_count=done_count, total_count=len(rows),
        error=scan.error, created_at=scan.created_at,
    )

@app.get("/health")
def health() -> dict[str, str]:
    """Return service health status."""
    return {"status": "healthy"}

@app.post("/auth/github-token", status_code=204)
def save_github_token(
    payload: TokenUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> None:
    """Encrypt and store a user's GitHub token for private repo cloning."""
    user.encrypted_token = encrypt_token(payload.access_token.strip())
    db.commit()


@app.post("/scans", response_model=ScanCreated, status_code=202)
def create_scan(
    payload: ScanRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ScanCreated:
    """Queue a background repository scan and return its ID immediately."""
    scan = Scan(user_id=user.id, repo_url=payload.repo_url, status="queued")
    db.add(scan)
    db.commit()
    db.refresh(scan)
    try:
        run_scan_task.delay(scan.id, scan.repo_url)
    except Exception:
        background_tasks.add_task(run_scan_task, scan.id, scan.repo_url)
    return ScanCreated(scan_id=scan.id, status=scan.status)


@app.get("/scans", response_model=list[ScanSummary])
def list_scans(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[ScanSummary]:
    """Return recent scans owned by the authenticated user."""
    scans = db.query(Scan).filter(Scan.user_id == user.id).order_by(desc(Scan.id)).limit(50).all()
    return [_to_summary(s, db) for s in scans]


@app.get("/scans/{scan_id}", response_model=ScanSummary)
def get_scan(scan_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> ScanSummary:
    """Return status and metadata for a scan owned by the user."""
    return _to_summary(_owned_scan(scan_id, user, db), db)


@app.delete("/scans/{scan_id}", status_code=204)
def delete_scan(scan_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    """Delete a scan and its findings owned by the authenticated user."""
    scan = _owned_scan(scan_id, user, db)
    db.query(FindingRow).filter(FindingRow.scan_id == scan_id).delete()
    db.query(CodeChunk).filter(CodeChunk.scan_id == scan_id).delete()
    db.delete(scan)
    db.commit()


@app.get("/scans/{scan_id}/report", response_model=list[Finding])
def get_scan_report(
    scan_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> list[FindingRow]:
    """Return all findings for a completed scan owned by the user."""
    _owned_scan(scan_id, user, db)
    return db.query(FindingRow).filter(FindingRow.scan_id == scan_id).all()


@app.post("/scans/{scan_id}/attack-tests", response_model=list[Finding])
def run_scan_attack_tests(
    scan_id: int, payload: AttackTestRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> list[Finding]:
    """Run harmless attack probes against a user-owned chat API and store findings."""
    _owned_scan(scan_id, user, db)
    findings = run_attack_tests(payload.chat_url)
    db.add_all([FindingRow(scan_id=scan_id, **f.model_dump()) for f in findings])
    db.commit()
    return findings


@app.post("/scans/{scan_id}/rag-eval", response_model=list[Finding])
def run_scan_rag_eval(
    scan_id: int, payload: RagEvalRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> list[Finding]:
    """Evaluate RAG samples and persist metric findings into the scan report."""
    _owned_scan(scan_id, user, db)
    findings = evaluate_rag_samples(payload.samples)
    db.add_all([FindingRow(scan_id=scan_id, **f.model_dump()) for f in findings])
    db.commit()
    return findings


@app.post("/scans/{scan_id}/explain")
def explain_scan_report(scan_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, str]:
    """Generate a plain-language explanation for a completed scan report."""
    scan = _owned_scan(scan_id, user, db)
    rows = db.query(FindingRow).filter(FindingRow.scan_id == scan_id).all()
    return {"summary": explain_report(scan.repo_url, rows)}
