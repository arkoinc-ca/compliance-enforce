"""Load-bearing tests for DSR endpoints (P5.6)."""

from datetime import datetime

import structlog
from fastapi.testclient import TestClient

from compliance_enforce.auth import verify_token
from compliance_enforce.main import create_app
from compliance_enforce.state import MemoryStateStore, get_state_store

_PRINCIPAL = "test-api-key-fixture"


def _make_client() -> TestClient:
    """Fresh app + isolated in-memory store per test."""
    store = MemoryStateStore()
    app = create_app()
    app.dependency_overrides[get_state_store] = lambda: store
    app.dependency_overrides[verify_token] = lambda: _PRINCIPAL
    return TestClient(app)


# ---------------------------------------------------------------------------
# Test 1: Happy-path E2E — intake → dispatch → fulfill → GET
# ---------------------------------------------------------------------------


def test_dsr_full_lifecycle() -> None:
    client = _make_client()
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
    assert body["tenant_id"] == _PRINCIPAL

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
    assert body["rejected_at"] is None
    assert body["dispatched_at"] is not None

    # --- GET ---
    r = client.get(f"/v1/dsr/{request_id}")
    assert r.status_code == 200
    final = r.json()
    assert final["status"] == "fulfilled"
    assert final["dispatched_at"] is not None
    assert final["fulfilled_at"] is not None


# ---------------------------------------------------------------------------
# Test 2: Rejected outcome sets rejected_at, NOT fulfilled_at (P0-03)
# ---------------------------------------------------------------------------


def test_dsr_rejection_sets_rejected_at_not_fulfilled_at() -> None:
    """Rejecting a DSR must set rejected_at and leave fulfilled_at null (P0-03)."""
    client = _make_client()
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
    body = r.json()
    assert body["status"] == "rejected"
    assert body["rejected_at"] is not None
    assert body["fulfilled_at"] is None, "fulfilled_at must be null on rejection"


# ---------------------------------------------------------------------------
# Test 3: Deadline calculation by jurisdiction
# ---------------------------------------------------------------------------


def test_dsr_deadline_calc() -> None:
    client = _make_client()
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
# Test 4: 404 does not echo request_id (E-H5)
# ---------------------------------------------------------------------------


def test_dsr_404_no_pii_echo() -> None:
    """404 error detail must not echo the user-supplied request_id (E-H5)."""
    client = _make_client()
    sentinel = "sentinel-pii-request-id-123"
    r = client.post(
        "/v1/dsr/dispatch",
        json={"request_id": sentinel, "downstream_systems": []},
    )
    assert r.status_code == 404
    detail = str(r.json().get("detail", ""))
    assert sentinel not in detail, f"request_id echoed in 404 detail: {detail!r}"


# ---------------------------------------------------------------------------
# Test 5: State guards
# ---------------------------------------------------------------------------


def test_dsr_state_guards() -> None:
    client = _make_client()
    # dispatch on nonexistent → 404
    r = client.post(
        "/v1/dsr/dispatch",
        json={"request_id": "does-not-exist", "downstream_systems": []},
    )
    assert r.status_code == 404

    # fulfill on "fulfilled" → 409
    r = client.post(
        "/v1/dsr/intake",
        json={"subject_id": "u4", "request_type": "access", "jurisdiction": "EU"},
    )
    assert r.status_code == 201
    request_id = r.json()["request_id"]

    client.post("/v1/dsr/fulfill", json={"request_id": request_id, "outcome": "fulfilled"})
    r = client.post(
        "/v1/dsr/dispatch",
        json={"request_id": request_id, "downstream_systems": []},
    )
    assert r.status_code == 409


# ---------------------------------------------------------------------------
# Test 6: No PII (subject_id) in structlog records during intake
# ---------------------------------------------------------------------------


def test_dsr_cross_tenant_isolation_returns_opaque_404() -> None:
    """V-B follow-up: P0-03 tenant isolation regression.

    Principal A creates a DSR; principal B (different bearer token) attempts
    to read it. Must return 404, not 403, to avoid confirming the request_id
    exists under another tenant. Also asserts the request_id sentinel is
    NOT echoed in the 404 detail (composes with E-H5).

    This is the only test that exercises the tenant_key isolation claim of
    P0-03 with two distinct principals; without it a refactor that drops
    `tenant_key()` would still pass the suite.
    """
    store = MemoryStateStore()
    app = create_app()
    app.dependency_overrides[get_state_store] = lambda: store

    # Principal A creates a DSR.
    app.dependency_overrides[verify_token] = lambda: "principal-A"
    client_a = TestClient(app)
    r = client_a.post(
        "/v1/dsr/intake",
        json={"subject_id": "subject-A-1", "request_type": "access", "jurisdiction": "EU"},
    )
    assert r.status_code == 201
    request_id = r.json()["request_id"]
    assert r.json()["tenant_id"] == "principal-A"

    # Principal B attempts to read principal A's DSR — must be opaque 404.
    app.dependency_overrides[verify_token] = lambda: "principal-B"
    client_b = TestClient(app)
    r = client_b.get(f"/v1/dsr/{request_id}")
    assert r.status_code == 404, (
        "cross-tenant DSR read must return 404 (opaque) — got "
        f"{r.status_code}; tenant_key isolation may be broken"
    )
    detail = str(r.json().get("detail", ""))
    assert request_id not in detail, (
        f"request_id leaked in 404 detail to a different principal: {detail!r}"
    )


def test_dispatch_already_dispatched_returns_409() -> None:
    """Second dispatch on an already-dispatched DSR must return 409 (state-machine guard).

    JUSTIFIED: +1 because dispatch idempotency is the user-visible consequence of a
    state-machine bug — without the test, item #5 (TOCTOU re-check) is just a comment.
    This tests the re-check inside update_atomic's callback, not the pre-check above it.
    """
    client = _make_client()
    r = client.post(
        "/v1/dsr/intake",
        json={"subject_id": "u-idem", "request_type": "access", "jurisdiction": "EU"},
    )
    assert r.status_code == 201
    request_id = r.json()["request_id"]

    r1 = client.post(
        "/v1/dsr/dispatch",
        json={"request_id": request_id, "downstream_systems": ["crm"]},
    )
    assert r1.status_code == 200
    assert r1.json()["status"] == "dispatched"

    r2 = client.post(
        "/v1/dsr/dispatch",
        json={"request_id": request_id, "downstream_systems": ["crm"]},
    )
    assert r2.status_code == 409, (
        "Second dispatch on already-dispatched DSR must return 409"
    )


def test_dsr_intake_no_pii_in_logs() -> None:
    client = _make_client()
    sentinel = "subject-test-PII-SENTINEL-123"
    log_records: list[dict[str, object]] = []

    def capture_processor(
        logger: object, method: str, event_dict: dict[str, object]
    ) -> dict[str, object]:
        log_records.append(dict(event_dict))
        return event_dict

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

    for record in log_records:
        serialized = str(record)
        assert sentinel not in serialized, (
            f"PII sentinel found in log record: {record}"
        )
