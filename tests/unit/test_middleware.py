"""AGPL §13 compliance and body-size middleware tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

from compliance_enforce.auth import verify_token
from compliance_enforce.main import create_app
from compliance_enforce.state import MemoryStateStore, get_state_store

_TEST_KEY = "test-api-key-fixture"


def _make_chunked_app() -> object:
    """App with auth bypassed — suitable for body-size tests."""
    app = create_app()
    app.dependency_overrides[get_state_store] = lambda: MemoryStateStore()
    app.dependency_overrides[verify_token] = lambda: _TEST_KEY
    return app


async def _oversize_gen() -> object:
    """Async generator that yields > _MAX_BODY_BYTES total.

    httpx sends Transfer-Encoding: chunked (no Content-Length) when content
    is an async iterable, so this exercises the strict counting path of
    _BodySizeLimitMiddleware — not the fast Content-Length pre-check.
    """
    # First chunk: 1 KB
    yield b"x" * 1024
    # 2000 more chunks of 1 KB → 2001 KB total > 1 MB cap
    for _ in range(2000):
        yield b"x" * 1024


@pytest.mark.asyncio
async def test_chunked_oversize_body_scrub_pii_returns_413() -> None:
    """Regression: _BodySizeLimitMiddleware must enforce the cap on chunked bodies
    reaching /v1/scrub-pii (no Content-Length header — strict counting path).

    The prior Content-Length-only tests used bytes bodies, which caused httpx to
    set Content-Length and only exercise the fast-path check. This test forces
    Transfer-Encoding: chunked to hit the ASGI iterator counting path.
    """
    app = _make_chunked_app()
    async with AsyncClient(
        transport=ASGITransport(app=app),  # type: ignore[arg-type]
        base_url="http://test",
    ) as ac:
        resp = await ac.post(
            "/v1/scrub-pii",
            content=_oversize_gen(),  # type: ignore[arg-type]
            headers={
                "Authorization": f"Bearer {_TEST_KEY}",
                "Content-Type": "application/json",
            },
        )
    assert resp.status_code == 413


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["/v1/audit/event", "/v1/policy/evaluate"])
async def test_chunked_oversize_body_other_endpoints_return_413(path: str) -> None:
    """Regression: _BodySizeLimitMiddleware strict counting path applies to
    /v1/audit/event and /v1/policy/evaluate with chunked Transfer-Encoding.

    These endpoints accept structured JSON bodies and must be capped at 1 MB
    regardless of whether a Content-Length header is sent.
    """
    app = _make_chunked_app()
    async with AsyncClient(
        transport=ASGITransport(app=app),  # type: ignore[arg-type]
        base_url="http://test",
    ) as ac:
        resp = await ac.post(
            path,
            content=_oversize_gen(),  # type: ignore[arg-type]
            headers={
                "Authorization": f"Bearer {_TEST_KEY}",
                "Content-Type": "application/json",
            },
        )
    assert resp.status_code == 413, (
        f"{path} did not reject chunked oversize body — _BodySizeLimitMiddleware counting-path gap"
    )


def test_source_header_present(client: TestClient) -> None:
    """Missing Source header is an AGPL §13 violation — this test is load-bearing."""
    response = client.get("/healthz")
    assert "arkoinc-ca/compliance-enforce" in response.headers.get("source", "")


def test_source_header_present_on_422_error(client: TestClient) -> None:
    """Source header must be present even on 422 validation-error responses."""
    response = client.post(
        "/v1/dsr/intake",
        json={"subject_id": "u1", "request_type": "INVALID_TYPE", "jurisdiction": "GDPR"},
    )
    assert response.status_code == 422
    assert "arkoinc-ca/compliance-enforce" in response.headers.get("source", "")


def test_source_header_present_on_metrics(client: TestClient) -> None:
    """E-M7: SourceHeaderMiddleware must cover /metrics (sub-mounted ASGI app).

    /metrics is mounted via application.mount() which runs *outside* the main
    router but the SourceHeaderMiddleware is added to the outer ASGI application,
    so it must still wrap sub-mounts.  If the middleware order is wrong the
    Prometheus app responds before the Source header is injected.
    """
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "arkoinc-ca/compliance-enforce" in response.headers.get("source", ""), (
        "Source header missing on /metrics — AGPL §13 violation on sub-mounted ASGI app"
    )
