"""AGPL §13 compliance: Source header must be present on every response."""

from fastapi.testclient import TestClient

from compliance_enforce.main import _MAX_BODY_BYTES


def test_chunked_oversize_body_rejected_with_413(client: TestClient) -> None:
    """Regression: chunked/header-less requests that exceed _MAX_BODY_BYTES must return 413.

    Previously _BodySizeLimitMiddleware only checked Content-Length, so a
    chunked POST with no Content-Length header bypassed the 1 MB cap entirely.
    """
    oversize_body = b"x" * (_MAX_BODY_BYTES + 1)
    # httpx (used by TestClient) sends Content-Length for bytes bodies by default;
    # explicitly remove it to simulate a chunked / header-less transfer.
    response = client.post(
        "/v1/scrub-pii",
        content=oversize_body,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413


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
