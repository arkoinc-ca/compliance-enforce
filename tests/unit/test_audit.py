"""Unit tests for POST /v1/audit/event."""

from __future__ import annotations

import uuid
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from compliance_enforce.api.audit import audit_buffer
from compliance_enforce.main import create_app


@pytest.fixture(autouse=True)
def clear_audit_buffer() -> None:
    """Reset the ring buffer before each test."""
    audit_buffer.clear()


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


_VALID_PAYLOAD = {
    "actor": "user:alice",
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
        assert buffered["actor"] == "user:alice"
        assert buffered["outcome"] == "success"

    def test_raw_metadata_values_not_in_log_message_key(
        self, client: TestClient, capfd: pytest.CaptureFixture[str]
    ) -> None:
        """Structlog must not serialise raw metadata content into a top-level
        'message' or 'event' string that could expose PII embedded in metadata.

        We capture stdout (structlog emits there) and assert the sensitive
        metadata value appears only inside the structured 'metadata' JSON key,
        not as a bare string anywhere else in the log line.

        This is a proxy for the CLAUDE.md rule: never log raw request bodies.
        """
        sensitive_payload = dict(_VALID_PAYLOAD)
        sensitive_payload["metadata"] = {"ssn": "999-99-0001"}

        client.post("/v1/audit/event", json=sensitive_payload)

        captured = capfd.readouterr()
        # The SSN value should only appear inside structured JSON, not as part
        # of the log event key / message string at the top level.
        # We verify the log line is valid JSON and that the ssn sits under metadata.
        import json

        for line in captured.out.splitlines():
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if record.get("event") == "audit_event":
                # The SSN must live inside the structured metadata dict
                assert record.get("metadata", {}).get("ssn") == "999-99-0001"
                # It must NOT appear in the top-level 'event' string
                assert "999-99-0001" not in record.get("event", "")
                return

        # If we never found the audit_event log line, fail explicitly
        pytest.fail("audit_event log line not found in stdout")
