"""OpenAPI schema must be served with the correct title and all G02 endpoint paths."""

from fastapi.testclient import TestClient

# All 9 G02 contract endpoints — any omission is a breaking API change.
_EXPECTED_PATHS = {
    "/healthz",
    "/v1/info",
    "/v1/scrub-pii",
    "/v1/audit/event",
    "/v1/dsr/intake",
    "/v1/dsr/dispatch",
    "/v1/dsr/fulfill",
    "/v1/dsr/{request_id}",
    "/v1/consent/receipt",
    "/v1/consent/status",
    "/v1/retention/check",
    "/v1/bias/four-fifths",
    "/v1/policy/evaluate",
}


def test_openapi_title(client: TestClient) -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    data = response.json()
    assert data["info"]["title"] == "compliance-enforce"


def test_openapi_all_g02_paths_present(client: TestClient) -> None:
    """All G02 contract paths must appear in the OpenAPI schema."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = set(response.json()["paths"].keys())
    missing = _EXPECTED_PATHS - paths
    assert not missing, f"G02 contract paths missing from OpenAPI schema: {missing}"
