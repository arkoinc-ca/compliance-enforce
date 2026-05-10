# SPDX-License-Identifier: AGPL-3.0-or-later
"""GET /healthz — liveness probe.  GET /demo-info — demo limitations banner."""

import os
from typing import Any

from fastapi import APIRouter, Request

from compliance_enforce import __version__
from compliance_enforce.models import HealthResponse

router = APIRouter()


@router.get("/healthz", response_model=HealthResponse)
async def healthz(request: Request) -> HealthResponse:
    presidio_unavailable: bool = getattr(request.app.state, "presidio_unavailable", False)
    return HealthResponse(
        status="ok",
        version=__version__,
        presidio_unavailable=presidio_unavailable,
    )


@router.get("/demo-info")
async def demo_info(request: Request) -> dict[str, Any]:
    """Return demo-mode status and known limitations.

    When DEMO_MODE=1 the service runs with reduced capabilities:
    - State is in-process (memory backend); each cold invocation starts fresh.
    - Presidio is not installed; PII scrubbing falls back to regex patterns only.
    - The /v1/policy/evaluate endpoint is disabled (no OPA binary available).
    """
    is_demo = os.environ.get("DEMO_MODE") == "1"
    presidio_unavailable: bool = getattr(request.app.state, "presidio_unavailable", False)
    return {
        "mode": "demo" if is_demo else "full",
        "presidio_unavailable": presidio_unavailable,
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
