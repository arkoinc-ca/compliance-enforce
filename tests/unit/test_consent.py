"""Load-bearing tests for POST /v1/consent/receipt and GET /v1/consent/status."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from compliance_enforce.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


_BASE = {
    "subject_id": "subj-001",
    "purpose": "marketing",
    "proof_text": "I agree to receive marketing communications.",
    "jurisdiction": "CA-QC",
}


class TestConsentReceipt:
    def test_create_and_read_back(self, client: TestClient) -> None:
        """Create a consent receipt then verify GET /status returns it."""
        resp = client.post("/v1/consent/receipt", json={**_BASE, "consent_given": True})
        assert resp.status_code == 201
        receipt = resp.json()
        assert receipt["consent_given"] is True
        assert receipt["withdrawn_at"] is None

        status = client.get(
            "/v1/consent/status",
            params={"subject_id": _BASE["subject_id"], "purpose": _BASE["purpose"]},
        )
        assert status.status_code == 200
        data = status.json()
        assert data["receipt_id"] == receipt["receipt_id"]
        assert data["consent_given"] is True

    def test_withdrawal_preserves_granted_at(self, client: TestClient) -> None:
        """Withdraw after grant: withdrawn_at populated, granted_at unchanged."""
        grant = client.post("/v1/consent/receipt", json={**_BASE, "consent_given": True})
        assert grant.status_code == 201
        original_granted_at = grant.json()["granted_at"]

        withdraw = client.post("/v1/consent/receipt", json={**_BASE, "consent_given": False})
        assert withdraw.status_code == 201
        withdrawn = withdraw.json()
        assert withdrawn["consent_given"] is False
        assert withdrawn["withdrawn_at"] is not None
        assert withdrawn["granted_at"] == original_granted_at

    def test_absent_subject_returns_no_receipt(self, client: TestClient) -> None:
        """GET /status for unknown subject returns 200 with consent_given=False."""
        resp = client.get(
            "/v1/consent/status",
            params={"subject_id": "nobody", "purpose": "analytics"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["consent_given"] is False
        assert body["reason"] == "no_receipt"
