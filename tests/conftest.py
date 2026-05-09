"""Shared pytest fixtures."""

import pytest
from fastapi.testclient import TestClient

from compliance_enforce.api.audit import audit_buffer
from compliance_enforce.main import create_app
from compliance_enforce.state import MemoryStateStore, get_state_store


@pytest.fixture
def client() -> TestClient:
    """Return a TestClient with a FRESH MemoryStateStore and cleared audit buffer.

    Overrides ``get_state_store`` via dependency_overrides so that each test
    gets isolated state — no leakage from shared module-level singletons.
    """
    app = create_app()
    fresh_store = MemoryStateStore()
    app.dependency_overrides[get_state_store] = lambda: fresh_store
    # Clear the audit ring buffer so audit-related assertions are isolated.
    audit_buffer.clear()
    return TestClient(app)
