"""Load-bearing tests for POST /v1/retention/check."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from compliance_enforce.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


class TestRetentionCheck:
    def test_phi_default_policy_days(self, client: TestClient) -> None:
        """PHI created today must yield policy_days=7300 and not be expired."""
        now_iso = datetime.now(UTC).isoformat()
        resp = client.post(
            "/v1/retention/check",
            json={"data_class": "phi", "created_at": now_iso, "jurisdiction": "CA-QC"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["policy_days"] == 7300
        assert body["expired"] is False
        assert body["days_remaining"] >= 7299  # allow for clock rounding

    def test_explicit_policy_days_override_wins(self, client: TestClient) -> None:
        """Caller-supplied policy_days overrides the default table."""
        now_iso = datetime.now(UTC).isoformat()
        resp = client.post(
            "/v1/retention/check",
            json={
                "data_class": "phi",
                "created_at": now_iso,
                "jurisdiction": "CA-QC",
                "policy_days": 30,
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["policy_days"] == 30
        assert "caller" in body["notes"]

    def test_old_record_is_expired(self, client: TestClient) -> None:
        """Record created 400 days ago with a 365-day policy must be expired."""
        old = (datetime.now(UTC) - timedelta(days=400)).isoformat()
        resp = client.post(
            "/v1/retention/check",
            json={"data_class": "logs", "created_at": old, "jurisdiction": "CA-QC"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["expired"] is True
        assert body["days_remaining"] == 0
