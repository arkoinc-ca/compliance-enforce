"""Unit tests for POST /v1/scrub-pii — no presidio required."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from compliance_enforce.auth import verify_token
from compliance_enforce.main import create_app
from compliance_enforce.state import MemoryStateStore, get_state_store

_PRINCIPAL = "test-api-key-fixture"


@pytest.fixture
def client() -> TestClient:
    """Client with scrub_pii_engines=None to simulate presidio not installed."""
    app = create_app()
    app.state.scrub_pii_engines = None
    app.dependency_overrides[get_state_store] = lambda: MemoryStateStore()
    app.dependency_overrides[verify_token] = lambda: _PRINCIPAL
    return TestClient(app)


class TestScrubPiiWithoutPresidio:
    def test_returns_503_when_presidio_not_installed(self, client: TestClient) -> None:
        """If presidio is not importable the endpoint must return 503 with an
        actionable install instruction."""
        response = client.post(
            "/v1/scrub-pii",
            json={"text": "Hello world"},
        )
        assert response.status_code == 503
        body = response.json()
        assert "PII extra not installed" in body["detail"]
        assert "pip install compliance-enforce[pii]" in body["detail"]

    def test_text_exceeding_max_length_returns_422(self, client: TestClient) -> None:
        """text field capped at 200,000 chars — exceeding it yields 422."""
        response = client.post(
            "/v1/scrub-pii",
            json={"text": "x" * 200_001},
        )
        assert response.status_code == 422
