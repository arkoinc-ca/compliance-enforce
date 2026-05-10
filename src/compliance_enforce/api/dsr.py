# SPDX-License-Identifier: AGPL-3.0-or-later
"""DSR (Data Subject Request) endpoints — P5.6."""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from compliance_enforce.auth import verify_token
from compliance_enforce.models import DSRRequest
from compliance_enforce.state import StateStore, get_state_store, tenant_key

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


def _dsr_key(tenant_id: str, request_id: str) -> str:
    return tenant_key(tenant_id, "dsr", request_id)


def _deadline(received_at: datetime, jurisdiction: str) -> datetime:
    days = _JURISDICTION_DAYS.get(jurisdiction, _DEFAULT_DAYS)
    return received_at + timedelta(days=days)


async def _load_or_404(store: StateStore, tenant_id: str, request_id: str) -> DSRRequest:
    raw = await store.get(_dsr_key(tenant_id, request_id))
    if raw is None:
        # Opaque — do not echo request_id (E-H5)
        raise HTTPException(status_code=404, detail="DSR request not found")
    return DSRRequest.model_validate_json(raw)


# ---------------------------------------------------------------------------
# Request/response schemas
# ---------------------------------------------------------------------------


class IntakeInput(BaseModel):
    subject_id: str = Field(max_length=256)
    request_type: Literal["access", "deletion", "portability", "rectification"]
    jurisdiction: str = Field(max_length=64)
    metadata: dict[str, str] = Field(default_factory=dict)


class DispatchInput(BaseModel):
    request_id: str = Field(max_length=128)
    downstream_systems: list[str] = Field(max_length=100)


class FulfillInput(BaseModel):
    request_id: str = Field(max_length=128)
    outcome: Literal["fulfilled", "rejected"]
    notes: str | None = Field(default=None, max_length=2048)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

StoreDep = Annotated[StateStore, Depends(get_state_store)]
PrincipalDep = Annotated[str, Depends(verify_token)]


@router.post("/intake", response_model=DSRRequest, status_code=201)
async def intake(body: IntakeInput, store: StoreDep, principal: PrincipalDep) -> DSRRequest:
    # tenant_id comes from the authenticated principal token claim or defaults to principal
    tenant_id = principal
    now = datetime.now(tz=UTC)
    dsr = DSRRequest(
        request_id=str(uuid4()),
        tenant_id=tenant_id,
        subject_id=body.subject_id,
        request_type=body.request_type,
        received_at=now,
        status="received",
        jurisdiction=body.jurisdiction,
        deadline_at=_deadline(now, body.jurisdiction),
    )
    await store.set(_dsr_key(tenant_id, dsr.request_id), dsr.model_dump_json())
    _log.info(
        "dsr.intake",
        request_id=dsr.request_id,
        tenant_id=tenant_id,
        status=dsr.status,
        jurisdiction=dsr.jurisdiction,
        deadline_at=dsr.deadline_at.isoformat(),
    )
    return dsr


@router.post("/dispatch", response_model=DSRRequest)
async def dispatch(body: DispatchInput, store: StoreDep, principal: PrincipalDep) -> DSRRequest:
    tenant_id = principal
    dsr = await _load_or_404(store, tenant_id, body.request_id)
    if dsr.status != "received":
        raise HTTPException(
            status_code=409,
            detail=f"Cannot dispatch DSR in status '{dsr.status}'; expected 'received'.",
        )

    def _update(raw: str | None) -> str:
        # TOCTOU note: re-check status inside the atomic lock to guard against a
        # concurrent dispatch that completed between the pre-check above and here.
        # Callers must always re-validate current.status inside the callback.
        if raw is None:
            raise HTTPException(status_code=404, detail="DSR request not found")
        existing = DSRRequest.model_validate_json(raw)
        if existing.status != "received":
            raise HTTPException(
                status_code=409,
                detail=f"Cannot dispatch DSR in status '{existing.status}'; expected 'received'.",
            )
        updated = existing.model_copy(
            update={
                "status": "dispatched",
                "dispatched_at": datetime.now(tz=UTC),
            }
        )
        return updated.model_dump_json()

    new_raw = await store.update_atomic(_dsr_key(tenant_id, body.request_id), _update)
    updated = DSRRequest.model_validate_json(new_raw)
    _log.info(
        "dsr.dispatch",
        request_id=updated.request_id,
        tenant_id=tenant_id,
        status=updated.status,
        jurisdiction=updated.jurisdiction,
        deadline_at=updated.deadline_at.isoformat(),
        downstream_systems=body.downstream_systems,
    )
    return updated


@router.post("/fulfill", response_model=DSRRequest)
async def fulfill(body: FulfillInput, store: StoreDep, principal: PrincipalDep) -> DSRRequest:
    tenant_id = principal
    dsr = await _load_or_404(store, tenant_id, body.request_id)
    if dsr.status not in ("received", "dispatched"):
        raise HTTPException(
            status_code=409,
            detail=(
                f"Cannot fulfill DSR in status '{dsr.status}'; "
                "expected 'received' or 'dispatched'."
            ),
        )

    def _update(raw: str | None) -> str:
        if raw is None:
            raise HTTPException(status_code=404, detail="DSR request not found")
        existing = DSRRequest.model_validate_json(raw)
        now = datetime.now(tz=UTC)
        if body.outcome == "rejected":
            # Never populate fulfilled_at on rejection (P0-03)
            updated = existing.model_copy(
                update={
                    "status": "rejected",
                    "rejected_at": now,
                    "fulfillment_notes": body.notes,
                }
            )
        else:
            updated = existing.model_copy(
                update={
                    "status": "fulfilled",
                    "fulfilled_at": now,
                    "fulfillment_notes": body.notes,
                }
            )
        return updated.model_dump_json()

    new_raw = await store.update_atomic(_dsr_key(tenant_id, body.request_id), _update)
    updated = DSRRequest.model_validate_json(new_raw)
    _log.info(
        "dsr.fulfill",
        request_id=updated.request_id,
        tenant_id=tenant_id,
        status=updated.status,
        jurisdiction=updated.jurisdiction,
        deadline_at=updated.deadline_at.isoformat(),
    )
    return updated


@router.get("/{request_id}", response_model=DSRRequest)
async def get_dsr(
    request_id: str, store: StoreDep, principal: PrincipalDep
) -> DSRRequest:
    tenant_id = principal
    return await _load_or_404(store, tenant_id, request_id)
