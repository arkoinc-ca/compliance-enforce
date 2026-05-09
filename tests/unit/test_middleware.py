"""AGPL §13 compliance: Source header must be present on every response."""

from fastapi.testclient import TestClient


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
