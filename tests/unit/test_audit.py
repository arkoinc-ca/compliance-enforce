"""Unit tests for POST /v1/audit/event."""

from __future__ import annotations

import uuid
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from compliance_enforce.api.audit import audit_buffer
from compliance_enforce.auth import verify_token
from compliance_enforce.main import create_app
from compliance_enforce.state import MemoryStateStore, get_state_store

_PRINCIPAL = "test-api-key-fixture"


@pytest.fixture(autouse=True)
def clear_audit_buffer() -> None:
    """Reset the ring buffer before each test."""
    audit_buffer.clear()


@pytest.fixture
def client() -> TestClient:
    app = create_app()
    store = MemoryStateStore()
    app.dependency_overrides[get_state_store] = lambda: store
    app.dependency_overrides[verify_token] = lambda: _PRINCIPAL
    return TestClient(app)


_VALID_PAYLOAD = {
    "actor": _PRINCIPAL,  # actor must match principal
    "action": "export_data",
    "resource": "dataset",
    "resource_id": "ds-123",
    "outcome": "success",
    "metadata": {"rows": 500},
}


class TestAuditEvent:
    def test_returns_event_id_and_received_at(self, client: TestClient) -> None:
        """Happy path: response must contain a valid uuid4 event_id and a
        parseable ISO-8601 received_at timestamp."""
        response = client.post("/v1/audit/event", json=_VALID_PAYLOAD)
        assert response.status_code == 200
        body = response.json()

        # event_id must be a valid UUID v4
        parsed = uuid.UUID(body["event_id"])
        assert parsed.version == 4

        # received_at must be a parseable ISO-8601 datetime
        dt = datetime.fromisoformat(body["received_at"])
        assert dt.tzinfo is not None  # must be timezone-aware

    def test_event_appended_to_audit_buffer(self, client: TestClient) -> None:
        """The in-memory ring buffer must contain the event after the call."""
        response = client.post("/v1/audit/event", json=_VALID_PAYLOAD)
        event_id = response.json()["event_id"]

        assert len(audit_buffer) == 1
        buffered = audit_buffer[0]
        assert buffered["event_id"] == event_id
        assert buffered["actor"] == _PRINCIPAL
        assert buffered["outcome"] == "success"

    def test_actor_mismatch_rejected(self, client: TestClient) -> None:
        """actor field not matching principal must return 400 (P0-04)."""
        bad_payload = dict(_VALID_PAYLOAD)
        bad_payload["actor"] = "some-other-user"
        response = client.post("/v1/audit/event", json=bad_payload)
        assert response.status_code == 400
        assert "actor" in response.json()["detail"].lower()

    def test_reserved_metadata_key_rejected(self, client: TestClient) -> None:
        """Metadata containing reserved key must return 422 (P0-04)."""
        bad_payload = dict(_VALID_PAYLOAD)
        bad_payload["metadata"] = {"event": "injected"}
        response = client.post("/v1/audit/event", json=bad_payload)
        assert response.status_code == 422

    def test_hash_chain_prev_hash_populated_on_second_event(
        self, client: TestClient
    ) -> None:
        """Second event must have prev_hash set to first event's hash (P0-04)."""
        r1 = client.post("/v1/audit/event", json=_VALID_PAYLOAD)
        assert r1.status_code == 200
        assert r1.json()["prev_hash"] is None  # first event has no predecessor

        r2 = client.post("/v1/audit/event", json=_VALID_PAYLOAD)
        assert r2.status_code == 200
        assert r2.json()["prev_hash"] is not None  # second event chains to first

    def test_raw_metadata_values_not_in_log_message_key(
        self, client: TestClient, capfd: pytest.CaptureFixture[str]
    ) -> None:
        """Structlog must not serialise raw metadata content into a top-level
        'message' or 'event' string that could expose PII embedded in metadata.
        """
        sensitive_payload = dict(_VALID_PAYLOAD)
        sensitive_payload["metadata"] = {"ssn": "999-99-0001"}

        client.post("/v1/audit/event", json=sensitive_payload)

        captured = capfd.readouterr()
        import json

        for line in captured.out.splitlines():
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if record.get("event") == "audit_event":
                assert record.get("metadata", {}).get("ssn") == "999-99-0001"
                assert "999-99-0001" not in record.get("event", "")
                return

        pytest.fail("audit_event log line not found in stdout")
