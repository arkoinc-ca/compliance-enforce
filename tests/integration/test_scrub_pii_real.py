"""Integration test for /v1/scrub-pii with real Presidio execution.

Gated on presidio_analyzer being installed.  Skip gracefully if the [pii]
extra is absent so CI without the extra still passes.

Per CLAUDE.md: "Use the real Presidio analyzer and anonymizer against fixture
strings. Tiny fixtures are fine; real execution is required."
"""

from __future__ import annotations

import pytest

presidio_analyzer = pytest.importorskip(
    "presidio_analyzer",
    reason="presidio_analyzer not installed; install compliance-enforce[pii] to run",
)

from fastapi.testclient import TestClient  # noqa: E402

from compliance_enforce.main import create_app  # noqa: E402


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app())


class TestScrubPiiReal:
    def test_email_address_detected_and_redacted(self, client: TestClient) -> None:
        """Real Presidio must detect an EMAIL_ADDRESS entity and replace it with
        <EMAIL_ADDRESS> when anonymizer=redact."""
        response = client.post(
            "/v1/scrub-pii",
            json={
                "text": "Email me at alice@example.com for details.",
                "language": "en",
                "anonymizer": "redact",
            },
        )
        assert response.status_code == 200
        body = response.json()

        entity_types = [f["entity_type"] for f in body["findings"]]
        assert "EMAIL_ADDRESS" in entity_types

        assert "<EMAIL_ADDRESS>" in body["scrubbed"]
        # Original email must not survive in the scrubbed output
        assert "alice@example.com" not in body["scrubbed"]
