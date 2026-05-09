"""Contract test: verify scrub_pii sends the correct URL path, method, and body.

This guards against URL typos (e.g. /v1/scrub_pii vs /v1/scrub-pii) that
would silently break every caller without an error at import time.
"""

from __future__ import annotations

import json

import httpx
import pytest

from compliance_enforce_sdk import Client


class _CapturingTransport(httpx.AsyncBaseTransport):
    """Records the last request for assertion."""

    def __init__(self, response_body: dict) -> None:
        self._response_body = response_body
        self.last_request: httpx.Request | None = None

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.last_request = request
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            content=json.dumps(self._response_body).encode(),
        )


@pytest.mark.asyncio
async def test_scrub_pii_contract() -> None:
    """scrub_pii must POST to /v1/scrub-pii with text, language, anonymizer in body."""
    transport = _CapturingTransport(
        {"scrubbed": "Hello <PERSON>", "findings": []}
    )
    async with Client("http://localhost:8888") as client:
        client._http = httpx.AsyncClient(
            base_url="http://localhost:8888",
            transport=transport,
        )
        result = await client.scrub_pii("Hello Alice", language="en", anonymizer="redact")

    assert transport.last_request is not None
    req = transport.last_request

    # Path must match the OpenAPI spec exactly (hyphen, not underscore)
    assert req.url.path == "/v1/scrub-pii"
    assert req.method == "POST"

    body = json.loads(req.content)
    assert body["text"] == "Hello Alice"
    assert body["language"] == "en"
    assert body["anonymizer"] == "redact"

    # Response model is correctly parsed
    assert result.scrubbed == "Hello <PERSON>"
    assert result.findings == []
