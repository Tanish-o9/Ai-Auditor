"""Tests for Phase 8 Langfuse observability and code/secret masking."""

from unittest.mock import MagicMock, patch
from observability import record_llm_call


def test_langfuse_logs_metrics_without_code_or_secrets() -> None:
    """Langfuse trace records tokens, cost, latency, and masks code/secrets."""
    fake_trace = MagicMock()
    fake_client = MagicMock()
    fake_client.trace.return_value = fake_trace

    with patch("observability._get_client", return_value=fake_client):
        record_llm_call(
            category="security",
            model="gemini/gemini-2.5-flash",
            latency_ms=123.45,
            prompt_tokens=100,
            completion_tokens=40,
            cost_usd=0.0005,
        )

    fake_client.trace.assert_called_once()
    gen_kwargs = fake_trace.generation.call_args.kwargs
    assert gen_kwargs["usage"] == {"input": 100, "output": 40, "total": 140}
    assert gen_kwargs["metadata"]["cost_usd"] == 0.0005
    assert gen_kwargs["metadata"]["latency_ms"] == 123.45
    assert gen_kwargs["input"]["code"] == "[REDACTED]"
    assert gen_kwargs["output"]["summary"] == "[FINDINGS_REDACTED]"
