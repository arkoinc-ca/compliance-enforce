"""Integration test: exercise healthz + audit_event through real server via ASGITransport.

This test is the load-bearing replacement for hand-mocked unit tests — it runs
real server code so shape mismatches between the SDK and server models surface
immediately.

The test is skipped if ``compliance_enforce`` is not importable (e.g. running
the SDK in isolation without the server package installed).
"""

from __future__ import annotations

import importlib

import httpx
import pytest

# Conditional skip — server package may not be installed when testing the SDK standalone
_server_available = importlib.util.find_spec("compliance_enforce") is not None

pytestmark = pytest.mark.skipif(
    not _server_available,
    reason="compliance_enforce server package not importable; skipping round-trip test",
)


@pytest.mark.asyncio
async def test_healthz_and_audit_event_round_trip() -> None:
    """SDK healthz and audit_event methods work against the real server ASGI app."""
    from compliance_enforce.main import create_app  # type: ignore[import]

    from compliance_enforce_sdk import Client

    app = create_app()
    transport = httpx.ASGITransport(app=app)  # type: ignore[arg-type]

    async with Client("http://testserver") as client:
        client._http = httpx.AsyncClient(
            base_url="http://testserver",
            transport=transport,
        )

        # healthz
        health = await client.healthz()
        assert health["status"] == "ok"
        assert "version" in health

        # audit_event — validates request + response shapes end-to-end
        ack = await client.audit_event(
            actor="sdk-test",
            action="integration.test",
            resource="test/resource",
            outcome="success",
        )
        assert ack.event_id  # non-empty UUID
        assert ack.received_at  # non-empty timestamp string
