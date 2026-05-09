"""Load-bearing tests for POST /v1/policy/evaluate."""

from __future__ import annotations

import shutil

import pytest
from fastapi.testclient import TestClient

from compliance_enforce.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


class TestPolicyEvaluate:
    def test_opa_not_available_returns_503(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """When OPA binary is absent, endpoint must return 503."""
        monkeypatch.setenv("OPA_BINARY", "/nonexistent/opa")
        # Need a fresh client so the env is picked up at request time.
        fresh = TestClient(create_app())
        resp = fresh.post(
            "/v1/policy/evaluate",
            json={"policy": "dsr_authorization", "input": {"role": "dpo"}},
        )
        assert resp.status_code == 503
        assert "OPA binary not available" in resp.json()["detail"]

    @pytest.mark.skipif(
        shutil.which("opa") is None,
        reason="OPA binary not on PATH; skipping real-OPA integration test",
    )
    def test_dsr_authorization_allow_dpo(self, client: TestClient) -> None:
        """role=dpo must yield decision=allow via real OPA evaluation."""
        resp = client.post(
            "/v1/policy/evaluate",
            json={"policy": "dsr_authorization", "input": {"role": "dpo"}},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["decision"] == "allow"
        assert body["policy"] == "dsr_authorization"

    @pytest.mark.skipif(
        shutil.which("opa") is None,
        reason="OPA binary not on PATH; skipping real-OPA integration test",
    )
    def test_dsr_authorization_deny_non_dpo(self, client: TestClient) -> None:
        """role=user must yield decision=deny via real OPA evaluation."""
        resp = client.post(
            "/v1/policy/evaluate",
            json={"policy": "dsr_authorization", "input": {"role": "user"}},
        )
        assert resp.status_code == 200
        assert resp.json()["decision"] == "deny"
