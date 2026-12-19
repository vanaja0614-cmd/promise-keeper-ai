"""Pytest configuration for the unified PromiseKeeper backend test suite.

The backend directory also contains standalone manual/exploratory scripts that
import the application and make live Groq/Hindsight calls at import time. Those
are intentionally excluded from automated pytest collection; the six proper
pytest suites below are the canonical automated suite.
"""

import os

import pytest

os.environ.setdefault("ENV", "test")

# Procedural scripts requiring live credentials / seeded production-like DB.
collect_ignore = [
    "test_customer_context.py",
    "test_customer_memory.py",
    "test_groq.py",
    "test_hindsight.py",
    "test_hindsight_operations.py",
    "test_latest_memory.py",
    "test_memory_isolation.py",
    "test_support_ai.py",
    "test_ticket_memory.py",
    "test_validation.py",
]


@pytest.fixture(autouse=True)
def _reset_fallback_rate_limiter():
    """Prevent cross-test rate-limit state from leaking between test modules."""
    try:
        from app.core.security import limiter

        reset = getattr(limiter, "reset", None)
        if callable(reset):
            reset()
    except Exception:
        pass
    yield
    try:
        from app.core.security import limiter

        reset = getattr(limiter, "reset", None)
        if callable(reset):
            reset()
    except Exception:
        pass
