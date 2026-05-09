"""DSR (Data Subject Request) endpoints — P5.6."""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from compliance_enforce.models import DSRRequest
from compliance_enforce.state import StateStore, get_state_store

_log = structlog.get_logger(__name__)

router = APIRouter(prefix="/v1/dsr", tags=["dsr"])

# Jurisdiction → SLA window in days
_JURISDICTION_DAYS: dict[str, int] = {
    "CA-QC": 30,
    "EU": 30,
    "UK": 30,
    "CA": 30,
    "US-CA": 45,
}
_DEFAULT_DAYS = 30

_DSR_KEY_PREFIX = "dsr:"


def _key(request_id: str) -> str:
    return f"{_DSR_KEY_PREFIX}{request_id}"


def _deadline(received_at: datetime, jurisdiction: str) -> datetime:
    days = _JURISDICTION_DAYS.get(jurisdiction, _DEFAULT_DAYS)
    return received_at + timedelta(days=days)


async def _load_or_404(store: StateStore, request_id: str) -> DSRRequest:
    raw = await store.get(_key(request_id))
    if raw is None:
        raise HTTPException(status_code=404, detail=f"DSR request not found: {request_id}")
    return DSRRequest.model_validate_json(raw)


async def _save(store: StateStore, dsr: DSRRequest) -> None:
    await store.set(_key(dsr.request_id), dsr.model_dump_json())


# ---------------------------------------------------------------------------
# Request/response schemas
# ---------------------------------------------------------------------------


class IntakeInput(BaseModel):
    subject_id: str
    request_type: Literal["access", "deletion", "portability", "rectification"]
    jurisdiction: str
    metadata: dict[str, object] = {}


class DispatchInput(BaseModel):
    request_id: str
    downstream_systems: list[str]


class FulfillInput(BaseModel):
    request_id: str
    outcome: Literal["fulfilled", "rejected"]
    notes: str | None = None


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

StoreDep = Annotated[StateStore, Depends(get_state_store)]


@router.post("/intake", response_model=DSRRequest, status_code=201)
async def intake(body: IntakeInput, store: StoreDep) -> DSRRequest:
    now = datetime.now(tz=UTC)
    dsr = DSRRequest(
        request_id=str(uuid4()),
        subject_id=body.subject_id,
        request_type=body.request_type,
        received_at=now,
        status="received",
        jurisdiction=body.jurisdiction,
        deadline_at=_deadline(now, body.jurisdiction),
    )
    await _save(store, dsr)
    _log.info(
        "dsr.intake",
        request_id=dsr.request_id,
        status=dsr.status,
        jurisdiction=dsr.jurisdiction,
        deadline_at=dsr.deadline_at.isoformat(),
    )
    return dsr


@router.post("/dispatch", response_model=DSRRequest)
async def dispatch(body: DispatchInput, store: StoreDep) -> DSRRequest:
    dsr = await _load_or_404(store, body.request_id)
    if dsr.status != "received":
        raise HTTPException(
            status_code=409,
            detail=f"Cannot dispatch DSR in status '{dsr.status}'; expected 'received'.",
        )
    updated = dsr.model_copy(
        update={
            "status": "dispatched",
            "dispatched_at": datetime.now(tz=UTC),
        }
    )
    await _save(store, updated)
    _log.info(
        "dsr.dispatch",
        request_id=updated.request_id,
        status=updated.status,
        jurisdiction=updated.jurisdiction,
        deadline_at=updated.deadline_at.isoformat(),
        downstream_systems=body.downstream_systems,
    )
    return updated


@router.post("/fulfill", response_model=DSRRequest)
async def fulfill(body: FulfillInput, store: StoreDep) -> DSRRequest:
    dsr = await _load_or_404(store, body.request_id)
    if dsr.status not in ("received", "dispatched"):
        raise HTTPException(
            status_code=409,
            detail=(
                f"Cannot fulfill DSR in status '{dsr.status}'; "
                "expected 'received' or 'dispatched'."
            ),
        )
    updated = dsr.model_copy(
        update={
            "status": body.outcome,
            "fulfilled_at": datetime.now(tz=UTC),
            "fulfillment_notes": body.notes,
        }
    )
    await _save(store, updated)
    _log.info(
        "dsr.fulfill",
        request_id=updated.request_id,
        status=updated.status,
        jurisdiction=updated.jurisdiction,
        deadline_at=updated.deadline_at.isoformat(),
    )
    return updated


@router.get("/{request_id}", response_model=DSRRequest)
async def get_dsr(request_id: str, store: StoreDep) -> DSRRequest:
    return await _load_or_404(store, request_id)
