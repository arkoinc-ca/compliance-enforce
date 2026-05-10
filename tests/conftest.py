"""Shared pytest fixtures."""


import pytest
from fastapi.testclient import TestClient

from compliance_enforce.api.audit import audit_buffer
from compliance_enforce.auth import verify_token
from compliance_enforce.main import create_app
from compliance_enforce.state import MemoryStateStore, get_state_store

_TEST_API_KEY = "test-api-key-fixture"


@pytest.fixture(autouse=True)
def _set_test_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure COMPLIANCE_ENFORCE_API_KEY is always set during tests."""
    monkeypatch.setenv("COMPLIANCE_ENFORCE_API_KEY", _TEST_API_KEY)


@pytest.fixture
def client() -> TestClient:
    """Return a TestClient with a FRESH MemoryStateStore and cleared audit buffer.

    Overrides ``get_state_store`` via dependency_overrides so that each test
    gets isolated state — no leakage from shared module-level singletons.
    Also overrides ``verify_token`` to bypass auth (returns the test principal).
    """
    app = create_app()
    fresh_store = MemoryStateStore()
    app.dependency_overrides[get_state_store] = lambda: fresh_store
    # Bypass auth for non-auth unit tests — auth itself is tested separately.
    app.dependency_overrides[verify_token] = lambda: _TEST_API_KEY
    # Clear the audit ring buffer so audit-related assertions are isolated.
    audit_buffer.clear()
    return TestClient(app)


@pytest.fixture
def authed_client() -> TestClient:
    """TestClient that sends the real bearer token — used to test auth paths."""
    app = create_app()
    fresh_store = MemoryStateStore()
    app.dependency_overrides[get_state_store] = lambda: fresh_store
    audit_buffer.clear()
    return TestClient(
        app,
        headers={"Authorization": f"Bearer {_TEST_API_KEY}"},
    )
