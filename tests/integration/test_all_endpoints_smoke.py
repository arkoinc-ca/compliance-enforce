"""Smoke test: every endpoint returns a 2xx (or expected 503) response.

JUSTIFIED: Single test covering all 9 functional endpoints + /healthz.
Catches routing breaks where a refactor silently removes or renames a router
prefix — failures that per-endpoint unit tests with mocks would not catch
because they bypass the real app assembly in create_app().

A 503 is accepted for /v1/scrub-pii and /v1/policy/evaluate because those
endpoints explicitly return 503 when optional dependencies (Presidio, OPA)
are absent. This is correct behaviour per the endpoint contracts.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from compliance_enforce.auth import verify_token
from compliance_enforce.main import create_app
from compliance_enforce.state import MemoryStateStore, get_state_store

# Must match conftest._TEST_API_KEY since the autouse monkeypatch sets this value.
_TEST_API_KEY = "test-api-key-fixture"


@pytest.fixture(scope="module")
def client() -> TestClient:
    app = create_app()
    # Override auth and state for a clean, self-contained smoke run.
    store = MemoryStateStore()
    app.dependency_overrides[get_state_store] = lambda: store
    app.dependency_overrides[verify_token] = lambda: _TEST_API_KEY
    return TestClient(app)


def test_all_endpoints_smoke(client: TestClient) -> None:
    """All endpoints respond with 2xx or documented 503."""

    # /healthz
    r = client.get("/healthz")
    assert r.status_code == 200, f"/healthz: {r.status_code} {r.text}"

    # /v1/audit/event — actor must match authenticated principal (bearer token value)
    r = client.post(
        "/v1/audit/event",
        json={
            "actor": _TEST_API_KEY,
            "action": "data.read",
            "resource": "record",
            "resource_id": "r-001",
            "outcome": "success",
        },
    )
    assert r.status_code == 200, f"/v1/audit/event: {r.status_code} {r.text}"

    # /v1/dsr/intake
    r = client.post(
        "/v1/dsr/intake",
        json={
            "subject_id": "smoke-subj",
            "request_type": "access",
            "jurisdiction": "CA-QC",
        },
    )
    assert r.status_code == 201, f"/v1/dsr/intake: {r.status_code} {r.text}"
    dsr_id: str = r.json()["request_id"]

    # /v1/dsr/dispatch (requires the id from intake)
    r = client.post(
        "/v1/dsr/dispatch",
        json={"request_id": dsr_id, "downstream_systems": ["crm"]},
    )
    assert r.status_code == 200, f"/v1/dsr/dispatch: {r.status_code} {r.text}"

    # /v1/dsr/fulfill
    r = client.post(
        "/v1/dsr/fulfill",
        json={"request_id": dsr_id, "outcome": "fulfilled", "notes": "smoke"},
    )
    assert r.status_code == 200, f"/v1/dsr/fulfill: {r.status_code} {r.text}"

    # /v1/consent/receipt
    r = client.post(
        "/v1/consent/receipt",
        json={
            "subject_id": "smoke-subj",
            "purpose": "analytics",
            "consent_given": True,
            "proof_text": "User accepted cookie banner",
            "jurisdiction": "CA-QC",
        },
    )
    assert r.status_code == 201, f"/v1/consent/receipt: {r.status_code} {r.text}"

    # /v1/consent/status
    r = client.get("/v1/consent/status?subject_id=smoke-subj&purpose=analytics")
    assert r.status_code == 200, f"/v1/consent/status: {r.status_code} {r.text}"

    # /v1/retention/check
    r = client.post(
        "/v1/retention/check",
        json={"data_class": "pii", "created_at": "2020-01-01T00:00:00Z", "jurisdiction": "CA-QC"},
    )
    assert r.status_code == 200, f"/v1/retention/check: {r.status_code} {r.text}"

    # /v1/bias/four-fifths
    r = client.post(
        "/v1/bias/four-fifths",
        json={
            "groups": [
                {"label": "group_a", "selected": 40, "total": 50},
                {"label": "group_b", "selected": 30, "total": 50},
            ]
        },
    )
    assert r.status_code == 200, f"/v1/bias/four-fifths: {r.status_code} {r.text}"

    # /v1/scrub-pii — 503 accepted when [pii] extra is absent
    r = client.post(
        "/v1/scrub-pii",
        json={"text": "Call me at 416-555-0100", "language": "en"},
    )
    assert r.status_code in (200, 503), f"/v1/scrub-pii: {r.status_code} {r.text}"

    # /v1/policy/evaluate — 503 accepted when OPA binary is absent
    r = client.post(
        "/v1/policy/evaluate",
        json={"policy": "sample_allow", "input": {"user": "smoke", "action": "read"}},
    )
    assert r.status_code in (200, 503), f"/v1/policy/evaluate: {r.status_code} {r.text}"
