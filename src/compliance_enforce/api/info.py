"""GET /v1/info — service metadata."""

from fastapi import APIRouter

from compliance_enforce import __version__, config
from compliance_enforce.models import InfoResponse

router = APIRouter()


@router.get("/v1/info", response_model=InfoResponse)
async def info() -> InfoResponse:
    return InfoResponse(
        name="compliance-enforce",
        version=__version__,
        description=(
            "Runtime sidecar for PII scrubbing, data subject requests, "
            "consent management, retention checking, and bias evaluation."
        ),
        source_url=config.SOURCE_URL,
        license="AGPL-3.0-or-later",
    )
