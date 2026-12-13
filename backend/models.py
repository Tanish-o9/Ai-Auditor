"""Pydantic models for scan requests and unified findings."""

import re
from datetime import datetime
from pydantic import BaseModel, ConfigDict, field_validator

GITHUB_REPO_RE = re.compile(r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?$")


class ScanRequest(BaseModel):
    """Input payload for starting a repository scan."""

    repo_url: str

    @field_validator("repo_url")
    @classmethod
    def validate_github_url(cls, value: str) -> str:
        """Accept only https://github.com/user/repo URLs."""
        cleaned = value.strip().rstrip("/")
        if not GITHUB_REPO_RE.match(cleaned) or ".." in cleaned:
            raise ValueError("Only https://github.com/user/repo URLs are allowed")
        return cleaned


class Finding(BaseModel):
    """Unified security or quality finding from a scanner or agent."""

    model_config = ConfigDict(from_attributes=True)
    check: str
    category: str
    status: str
    severity: str
    file: str | None = None
    line: int | None = None
    evidence: str
    fix: str


class ScanCreated(BaseModel):
    """Immediate response when a scan is queued."""

    scan_id: int
    status: str


class ScanSummary(BaseModel):
    """Scan metadata for status and history endpoints."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    repo_url: str
    status: str
    score: int = 0
    done_count: int = 0
    total_count: int = 0
    error: str | None = None
    created_at: datetime


class AttackTestRequest(BaseModel):
    """Target chat API URL and explicit ownership confirmation for attack probes."""

    chat_url: str
    owns_target: bool

    @field_validator("chat_url")
    @classmethod
    def validate_chat_url(cls, value: str) -> str:
        """Accept only http:// or https:// URLs."""
        cleaned = value.strip()
        if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
            raise ValueError("chat_url must start with http:// or https://")
        return cleaned

    @field_validator("owns_target")
    @classmethod
    def must_confirm_ownership(cls, value: bool) -> bool:
        """Require explicit confirmation that the user owns or may test the target."""
        if not value:
            raise ValueError("Confirm owns_target=true before running attack tests")
        return value


class RagSample(BaseModel):
    """Single RAG evaluation item."""

    question: str
    answer: str
    contexts: list[str]
    expected_answer: str


class RagEvalRequest(BaseModel):
    """Batch of RAG samples for evaluation."""

    samples: list[RagSample]

    @field_validator("samples")
    @classmethod
    def validate_count(cls, value: list[RagSample]) -> list[RagSample]:
        """Require 1 to 50 samples per evaluation request."""
        if not 1 <= len(value) <= 50:
            raise ValueError("Provide between 1 and 50 RAG samples")
        return value
