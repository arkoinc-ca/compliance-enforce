"""Load-bearing tests for POST /v1/bias/four-fifths."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from compliance_enforce.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


class TestFourFifths:
    def test_classic_adverse_impact(self, client: TestClient) -> None:
        """Textbook example: A=50/100 (0.5), B=30/100 (0.3) → ratio=0.6, fails."""
        resp = client.post(
            "/v1/bias/four-fifths",
            json={
                "groups": [
                    {"label": "A", "selected": 50, "total": 100},
                    {"label": "B", "selected": 30, "total": 100},
                ]
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert abs(body["ratio"] - 0.6) < 1e-9
        assert body["passes"] is False
        assert body["reference_group"] == "A"

    def test_equal_rates_passes(self, client: TestClient) -> None:
        """Equal selection rates → ratio=1.0, passes=True."""
        resp = client.post(
            "/v1/bias/four-fifths",
            json={
                "groups": [
                    {"label": "X", "selected": 40, "total": 100},
                    {"label": "Y", "selected": 40, "total": 100},
                ]
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["ratio"] == pytest.approx(1.0)
        assert body["passes"] is True

    def test_422_on_zero_total(self, client: TestClient) -> None:
        """Group with total=0 must be rejected with 422."""
        resp = client.post(
            "/v1/bias/four-fifths",
            json={
                "groups": [
                    {"label": "A", "selected": 0, "total": 0},
                    {"label": "B", "selected": 10, "total": 50},
                ]
            },
        )
        assert resp.status_code == 422
