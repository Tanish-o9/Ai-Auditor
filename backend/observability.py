"""Langfuse observability for LLM calls with source code and secrets masked."""

import logging
import os
from langfuse import Langfuse

logger = logging.getLogger(__name__)


def _get_client() -> Langfuse | None:
    """Return a Langfuse client if credentials are configured."""
    pub = os.getenv("LANGFUSE_PUBLIC_KEY", "").strip()
    sec = os.getenv("LANGFUSE_SECRET_KEY", "").strip()
    if not pub or not sec:
        return None
    return Langfuse(
        public_key=pub,
        secret_key=sec,
        host=os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com"),
    )


def record_llm_call(
    category: str,
    model: str,
    latency_ms: float,
    prompt_tokens: int,
    completion_tokens: int,
    cost_usd: float,
) -> None:
    """Log LLM tokens, cost, and latency to Langfuse without source code or secrets."""
    client = _get_client()
    if not client:
        return
    try:
        trace = client.trace(name=f"audit:{category}", metadata={"latency_ms": round(latency_ms, 2)})
        trace.generation(
            name=f"agent:{category}",
            model=model,
            input={"category": category, "code": "[REDACTED]"},
            output={"summary": "[FINDINGS_REDACTED]"},
            usage={"input": prompt_tokens, "output": completion_tokens, "total": prompt_tokens + completion_tokens},
            metadata={"latency_ms": round(latency_ms, 2), "cost_usd": cost_usd},
        )
        client.flush()
    except Exception as exc:
        logger.warning("Langfuse logging failed: %s", type(exc).__name__)
