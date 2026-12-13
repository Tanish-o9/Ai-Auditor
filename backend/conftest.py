"""Shared pytest fixtures to keep tests isolated."""

import pytest
import auth as auth_mod


@pytest.fixture(autouse=True)
def _reset_rate_limiter() -> None:
    """Clear in-memory per-user rate-limit state before each test."""
    auth_mod._REQUEST_LOG.clear()
