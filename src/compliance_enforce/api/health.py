"""GET /healthz — liveness probe.  GET /demo-info — demo limitations banner."""

import os
from typing import Any

from fastapi import APIRouter

from compliance_enforce import __version__
from compliance_enforce.models import HealthResponse

router = APIRouter()


@router.get("/healthz", response_model=HealthResponse)
async def healthz() -> HealthResponse:
    return HealthResponse(status="ok", version=__version__)


@router.get("/demo-info")
async def demo_info() -> dict[str, Any]:
    """Return demo-mode status and known limitations.

    When DEMO_MODE=1 the service runs with reduced capabilities:
    - State is in-process (memory backend); each cold invocation starts fresh.
    - Presidio is not installed; PII scrubbing falls back to regex patterns only.
    - The /v1/policy/evaluate endpoint is disabled (no OPA binary available).
    """
    is_demo = os.environ.get("DEMO_MODE") == "1"
    return {
        "mode": "demo" if is_demo else "full",
        "limitations": (
            [
                "state not persisted across requests",
                "PII regex-only (presidio not installed)",
                "policy endpoint disabled (no OPA binary)",
            ]
            if is_demo
            else []
        ),
    }
