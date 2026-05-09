"""Prometheus /metrics endpoint must expose request counter and increment it."""

from fastapi.testclient import TestClient


def test_metrics_exposes_request_counter(client: TestClient) -> None:
    # Trigger at least one request so the counter exists in the registry.
    client.get("/healthz")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert b"compliance_enforce_requests_total" in response.content


def test_metrics_counter_increments_on_healthz(client: TestClient) -> None:
    """Hitting /healthz must increment compliance_enforce_requests_total."""
    metrics_before = client.get("/metrics").text
    client.get("/healthz")
    metrics_after = client.get("/metrics").text

    # Extract the counter line for path=/healthz,method=GET
    def _count(text: str) -> float:
        for line in text.splitlines():
            if (
                'compliance_enforce_requests_total{' in line
                and 'path="/healthz"' in line
                and 'method="GET"' in line
                and not line.startswith("#")
            ):
                return float(line.split()[-1])
        return 0.0

    assert _count(metrics_after) > _count(metrics_before)


def test_metrics_uses_route_template_not_raw_uuid(client: TestClient) -> None:
    """DSR GET must label path as /v1/dsr/{request_id}, NOT the raw UUID."""
    import uuid

    raw_uuid = str(uuid.uuid4())
    # This 404s (no such DSR) but still goes through the metrics middleware.
    client.get(f"/v1/dsr/{raw_uuid}")
    metrics = client.get("/metrics").text

    # Raw UUID must NOT appear as a label value.
    assert raw_uuid not in metrics
    # Route template must appear.
    assert '/v1/dsr/{request_id}' in metrics
