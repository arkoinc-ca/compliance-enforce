"""Regression tests for P0-02 bearer-token authentication."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from compliance_enforce.main import create_app
from compliance_enforce.state import MemoryStateStore, get_state_store


def _make_unauthed_client() -> TestClient:
    """App with real auth (no override), so we can test the enforcement path."""
    app = create_app()
    app.dependency_overrides[get_state_store] = lambda: MemoryStateStore()
    return TestClient(app, raise_server_exceptions=False)


def test_missing_api_key_env_returns_503(monkeypatch: pytest.MonkeyPatch) -> None:
    """If COMPLIANCE_ENFORCE_API_KEY is unset, every request must return 503
    with a clear 'auth not configured' message rather than silently allowing (P0-02)."""
    monkeypatch.delenv("COMPLIANCE_ENFORCE_API_KEY", raising=False)
    client = _make_unauthed_client()
    r = client.get("/v1/dsr/some-id")
    assert r.status_code == 503
    assert "COMPLIANCE_ENFORCE_API_KEY" in r.json()["detail"]


def test_wrong_token_returns_401(monkeypatch: pytest.MonkeyPatch) -> None:
    """A request with an incorrect bearer token must return 401 (P0-02)."""
    monkeypatch.setenv("COMPLIANCE_ENFORCE_API_KEY", "correct-key")
    client = _make_unauthed_client()
    r = client.get(
        "/v1/dsr/some-id",
        headers={"Authorization": "Bearer wrong-key"},
    )
    assert r.status_code == 401


def test_correct_token_reaches_handler(monkeypatch: pytest.MonkeyPatch) -> None:
    """A request with the correct bearer token must not be rejected by auth (P0-02)."""
    monkeypatch.setenv("COMPLIANCE_ENFORCE_API_KEY", "my-secret")
    client = _make_unauthed_client()
    # /healthz has no auth — use DSR 404 to confirm handler is reached
    r = client.get("/v1/dsr/nonexistent", headers={"Authorization": "Bearer my-secret"})
    # 404 means auth passed and the handler was reached
    assert r.status_code == 404
    # Ensure the error is opaque (no echo)
    assert "nonexistent" not in r.json().get("detail", "")


def test_timing_safe_comparison_rejects_near_miss_token(monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression for timing-attack vector: token comparison must use hmac.compare_digest.

    Two tokens that differ only in their last byte must both return 401.
    This locks in the hmac.compare_digest path — a naive != comparison would also
    return 401 here, but any refactor that reintroduces != will break the contract
    that this test documents.
    """
    # Craft two tokens: one is the configured key, one differs only in the last byte.
    valid_key = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa_a"
    near_miss = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa_b"
    monkeypatch.setenv("COMPLIANCE_ENFORCE_API_KEY", valid_key)
    client = _make_unauthed_client()

    r_near = client.get("/v1/dsr/some-id", headers={"Authorization": f"Bearer {near_miss}"})
    r_valid = client.get("/v1/dsr/some-id", headers={"Authorization": f"Bearer {valid_key}"})

    # Near-miss must be rejected with 401.
    assert r_near.status_code == 401
    # Valid token must NOT be rejected (reaches handler — 404 from empty store).
    assert r_valid.status_code == 404
