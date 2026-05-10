# SPDX-License-Identifier: AGPL-3.0-or-later
"""GET /v1/info — service metadata."""

from fastapi import APIRouter, Request

from compliance_enforce import __version__, config
from compliance_enforce.models import InfoResponse

router = APIRouter()


@router.get("/v1/info", response_model=InfoResponse)
async def info(request: Request) -> InfoResponse:
    presidio_unavailable: bool = getattr(request.app.state, "presidio_unavailable", False)
    return InfoResponse(
        name="compliance-enforce",
        version=__version__,
        description=(
            "Runtime sidecar for PII scrubbing, data subject requests, "
            "consent management, retention checking, and bias evaluation."
        ),
        source_url=config.SOURCE_URL,
        license="AGPL-3.0-or-later",
        presidio_unavailable=presidio_unavailable,
    )
