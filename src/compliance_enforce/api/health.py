"""GET /healthz — liveness probe."""

from fastapi import APIRouter

from compliance_enforce import __version__
from compliance_enforce.models import HealthResponse

router = APIRouter()


@router.get("/healthz", response_model=HealthResponse)
async def healthz() -> HealthResponse:
    return HealthResponse(status="ok", version=__version__)
