"""Load-bearing tests for DSR endpoints (P5.6)."""

from datetime import datetime

import pytest
import structlog
from fastapi.testclient import TestClient

from compliance_enforce.main import create_app
from compliance_enforce.state import MemoryStateStore, get_state_store


@pytest.fixture()
def client() -> TestClient:
    """Fresh app + isolated in-memory store per test."""
    store = MemoryStateStore()
    app = create_app()
    app.dependency_overrides[get_state_store] = lambda: store
    return TestClient(app)


# ---------------------------------------------------------------------------
# Test 1: Happy-path E2E — intake → dispatch → fulfill → GET
# ---------------------------------------------------------------------------


def test_dsr_full_lifecycle(client: TestClient) -> None:
    # --- intake ---
    r = client.post(
        "/v1/dsr/intake",
        json={"subject_id": "user-42", "request_type": "access", "jurisdiction": "EU"},
    )
    assert r.status_code == 201
    body = r.json()
    request_id = body["request_id"]
    assert body["status"] == "received"
    assert body["dispatched_at"] is None
    assert body["fulfilled_at"] is None

    # --- dispatch ---
    r = client.post(
        "/v1/dsr/dispatch",
        json={"request_id": request_id, "downstream_systems": ["crm", "analytics"]},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "dispatched"
    assert body["dispatched_at"] is not None
    assert body["fulfilled_at"] is None

    # --- fulfill ---
    r = client.post(
        "/v1/dsr/fulfill",
        json={"request_id": request_id, "outcome": "fulfilled", "notes": "all data provided"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "fulfilled"
    assert body["fulfilled_at"] is not None
    assert body["fulfillment_notes"] == "all data provided"
    # All three timestamps populated
    assert body["dispatched_at"] is not None

    # --- GET ---
    r = client.get(f"/v1/dsr/{request_id}")
    assert r.status_code == 200
    final = r.json()
    assert final["status"] == "fulfilled"
    assert final["dispatched_at"] is not None
    assert final["fulfilled_at"] is not None


# ---------------------------------------------------------------------------
# Test 2: Deadline calculation by jurisdiction
# ---------------------------------------------------------------------------


def test_dsr_deadline_calc(client: TestClient) -> None:
    # EU → 30 days
    r = client.post(
        "/v1/dsr/intake",
        json={"subject_id": "u1", "request_type": "deletion", "jurisdiction": "EU"},
    )
    assert r.status_code == 201
    body = r.json()
    received = datetime.fromisoformat(body["received_at"])
    deadline = datetime.fromisoformat(body["deadline_at"])
    assert (deadline - received).days == 30

    # US-CA → 45 days
    r = client.post(
        "/v1/dsr/intake",
        json={"subject_id": "u2", "request_type": "portability", "jurisdiction": "US-CA"},
    )
    assert r.status_code == 201
    body = r.json()
    received = datetime.fromisoformat(body["received_at"])
    deadline = datetime.fromisoformat(body["deadline_at"])
    assert (deadline - received).days == 45


# ---------------------------------------------------------------------------
# Test 3: Wrong-state 409 and 404 guard rails
# ---------------------------------------------------------------------------


def test_dsr_state_guards(client: TestClient) -> None:
    # dispatch on nonexistent → 404
    r = client.post(
        "/v1/dsr/dispatch",
        json={"request_id": "does-not-exist", "downstream_systems": []},
    )
    assert r.status_code == 404

    # fulfill on "received" (no dispatch required) → must succeed per spec
    r = client.post(
        "/v1/dsr/intake",
        json={"subject_id": "u3", "request_type": "rectification", "jurisdiction": "CA-QC"},
    )
    assert r.status_code == 201
    request_id = r.json()["request_id"]

    r = client.post(
        "/v1/dsr/fulfill",
        json={"request_id": request_id, "outcome": "rejected"},
    )
    assert r.status_code == 200
    assert r.json()["status"] == "rejected"

    # dispatch on "fulfilled" request → 409
    r = client.post(
        "/v1/dsr/dispatch",
        json={"request_id": request_id, "downstream_systems": []},
    )
    assert r.status_code == 409


# ---------------------------------------------------------------------------
# Test 4: No PII (subject_id) in structlog records during intake
# ---------------------------------------------------------------------------


def test_dsr_intake_no_pii_in_logs(client: TestClient) -> None:
    sentinel = "subject-test-PII-SENTINEL-123"
    log_records: list[dict[str, object]] = []

    def capture_processor(
        logger: object, method: str, event_dict: dict[str, object]
    ) -> dict[str, object]:
        log_records.append(dict(event_dict))
        return event_dict

    # Temporarily prepend our capture processor
    old_processors = structlog.get_config()["processors"]
    structlog.configure(processors=[capture_processor] + list(old_processors))

    try:
        r = client.post(
            "/v1/dsr/intake",
            json={
                "subject_id": sentinel,
                "request_type": "access",
                "jurisdiction": "EU",
            },
        )
        assert r.status_code == 201
    finally:
        structlog.configure(processors=old_processors)

    # Verify sentinel never appears in any log record's stringified content
    for record in log_records:
        serialized = str(record)
        assert sentinel not in serialized, (
            f"PII sentinel found in log record: {record}"
        )
