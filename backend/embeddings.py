"""Embedding storage and pgvector similarity retrieval for code chunks."""

import hashlib
import logging
import math
import os
import re
import litellm
from sqlalchemy.orm import Session
from db import CodeChunk

logger = logging.getLogger(__name__)

EMBED_DIM = 768


def _fallback_vector(text: str) -> list[float]:
    """Deterministic unit vector fallback when no embedding API is configured."""
    vec = [0.0] * EMBED_DIM
    for token in re.findall(r"[a-z0-9]+", text.lower()):
        idx = int(hashlib.sha256(token.encode("utf-8")).hexdigest(), 16) % EMBED_DIM
        vec[idx] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def embed_text(text: str) -> list[float]:
    """Generate a 768-dim embedding via LiteLLM or deterministic fallback."""
    model = os.getenv("EMBEDDING_MODEL", "").strip()
    if model:
        try:
            res = litellm.embedding(model=model, input=[text[:4000]])
            vec = list(res.data[0]["embedding"])
            if len(vec) >= EMBED_DIM:
                return vec[:EMBED_DIM]
            return vec + [0.0] * (EMBED_DIM - len(vec))
        except Exception as exc:
            logger.warning("Embedding model failed, using fallback: %s", type(exc).__name__)
    return _fallback_vector(text)


def store_chunks(db: Session, scan_id: int, chunks: list[dict[str, str]]) -> None:
    """Embed and store up to 120 code chunks for a scan."""
    rows = [
        CodeChunk(
            scan_id=scan_id,
            file=c["file"],
            name=c["name"],
            content=c["content"],
            embedding=embed_text(f"{c['file']} {c['name']}\n{c['content']}"),
        )
        for c in chunks[:120]
    ]
    db.add_all(rows)
    db.commit()


def _cosine_sim(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two vectors."""
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def query_relevant_chunks(db: Session, scan_id: int, query: str, limit: int = 8) -> str:
    """Return top relevant chunks formatted as context for an agent."""
    q_vec = embed_text(query)
    if not db.bind.dialect.name.startswith("sqlite"):
        rows = (
            db.query(CodeChunk)
            .filter(CodeChunk.scan_id == scan_id)
            .order_by(CodeChunk.embedding.cosine_distance(q_vec))
            .limit(limit)
            .all()
        )
    else:
        all_rows = db.query(CodeChunk).filter(CodeChunk.scan_id == scan_id).all()
        rows = sorted(all_rows, key=lambda r: _cosine_sim(q_vec, r.embedding), reverse=True)[:limit]
    return "\n\n".join(f"--- FILE: {r.file} ({r.name}) ---\n{r.content}" for r in rows)


def delete_scan_chunks(db: Session, scan_id: int) -> None:
    """Delete all temporary code chunks for a scan."""
    db.query(CodeChunk).filter(CodeChunk.scan_id == scan_id).delete()
    db.commit()
