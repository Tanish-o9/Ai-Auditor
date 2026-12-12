"""JWT authentication, Fernet token encryption, and per-user rate limiting."""

import base64
import hashlib
import os
import time
from collections import defaultdict
import jwt
from cryptography.fernet import Fernet
from fastapi import Depends, HTTPException, Header
from sqlalchemy.orm import Session
from db import User, get_db

RATE_LIMIT_PER_MIN = int(os.getenv("RATE_LIMIT_PER_MIN", "20"))
_REQUEST_LOG: dict[int, list[float]] = defaultdict(list)


def _auth_secret() -> str:
    """Return the shared HS256 secret used to verify Auth.js API tokens."""
    return os.getenv("AUTH_SECRET", "dev-insecure-secret-change-me")


def _fernet() -> Fernet:
    """Return Fernet cipher derived from TOKEN_ENCRYPTION_KEY or AUTH_SECRET."""
    raw = os.getenv("TOKEN_ENCRYPTION_KEY", "").strip()
    if raw:
        return Fernet(raw.encode("utf-8"))
    digest = hashlib.sha256(_auth_secret().encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_token(token: str) -> str:
    """Encrypt a GitHub access token before storing in the database."""
    return _fernet().encrypt(token.encode("utf-8")).decode("utf-8")


def decrypt_token(ciphertext: str | None) -> str | None:
    """Decrypt a stored GitHub access token for cloning."""
    if not ciphertext:
        return None
    return _fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")


def enforce_rate_limit(user_id: int) -> None:
    """Enforce a sliding 60-second per-user request limit."""
    now = time.time()
    recent = [t for t in _REQUEST_LOG[user_id] if now - t < 60.0]
    if len(recent) >= RATE_LIMIT_PER_MIN:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    recent.append(now)
    _REQUEST_LOG[user_id] = recent


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    """Verify Bearer JWT on every request and return or create the User."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        payload = jwt.decode(token, _auth_secret(), algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid token") from exc

    github_id = str(payload.get("sub", "")).strip()
    if not github_id:
        raise HTTPException(status_code=401, detail="Invalid token subject")

    user = db.query(User).filter(User.github_id == github_id).first()
    if not user:
        user = User(github_id=github_id, email=payload.get("email"))
        db.add(user)
        db.commit()
        db.refresh(user)
    enforce_rate_limit(user.id)
    return user
