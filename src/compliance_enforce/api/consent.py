"""POST /v1/consent/receipt — create or withdraw consent receipt.
GET  /v1/consent/status  — fetch latest consent state for subject+purpose.

Storage key: ``consent:{subject_id}:{purpose}`` (JSON-serialised ConsentReceipt).
Absence of a key is meaningful: no receipt → consent_given=false.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from compliance_enforce.models import ConsentReceipt
from compliance_enforce.state import StateStore, get_state_store

_log = structlog.get_logger("compliance_enforce.consent")

router = APIRouter(prefix="/v1/consent", tags=["consent"])

StoreDep = Annotated[StateStore, Depends(get_state_store)]


# ---------------------------------------------------------------------------
# Request models (response model is ConsentReceipt, defined in models.py)
# ---------------------------------------------------------------------------


class ConsentReceiptRequest(BaseModel):
    subject_id: str
    purpose: str
    consent_given: bool
    expires_at: datetime | None = None
    proof_text: str
    jurisdiction: str


class ConsentAbsenceResponse(BaseModel):
    consent_given: bool
    reason: str


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _store_key(subject_id: str, purpose: str) -> str:
    return f"consent:{subject_id}:{purpose}"


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post("/receipt", response_model=ConsentReceipt, status_code=201)
async def create_consent_receipt(
    body: ConsentReceiptRequest,
    store: StoreDep,
) -> ConsentReceipt:
    """Record a consent decision (grant or withdrawal).

    If a prior receipt exists for the same subject+purpose:
    - Withdrawal (consent_given=False): preserves original granted_at; sets withdrawn_at=now.
    - New grant: overwrites entirely with fresh receipt.
    """
    key = _store_key(body.subject_id, body.purpose)
    now = datetime.now(UTC)

    # Load prior receipt to preserve granted_at on withdrawal.
    prior_granted_at: datetime | None = None
    raw = await store.get(key)
    if raw is not None:
        try:
            prior_data = json.loads(raw)
            if prior_data.get("granted_at"):
                prior_granted_at = datetime.fromisoformat(prior_data["granted_at"])
        except (json.JSONDecodeError, KeyError, ValueError):
            pass

    withdrawn_at: datetime | None = None
    if not body.consent_given:
        withdrawn_at = now

    granted_at = prior_granted_at if (not body.consent_given and prior_granted_at) else now

    receipt = ConsentReceipt(
        receipt_id=str(uuid.uuid4()),
        subject_id=body.subject_id,
        purpose=body.purpose,
        consent_given=body.consent_given,
        granted_at=granted_at,
        expires_at=body.expires_at,
        withdrawn_at=withdrawn_at,
        proof_text=body.proof_text,
        jurisdiction=body.jurisdiction,
    )

    await store.set(key, receipt.model_dump_json())
    _log.info(
        "consent_receipt_created",
        subject_id=body.subject_id,
        purpose=body.purpose,
        consent_given=body.consent_given,
    )
    return receipt


@router.get("/status")
async def get_consent_status(
    subject_id: str,
    purpose: str,
    store: StoreDep,
) -> ConsentReceipt | ConsentAbsenceResponse:
    """Return latest consent receipt or a structured absence response.

    Always 200 — absence of a receipt is meaningful state, not an error.
    """
    key = _store_key(subject_id, purpose)
    raw = await store.get(key)
    if raw is None:
        return ConsentAbsenceResponse(consent_given=False, reason="no_receipt")
    return ConsentReceipt.model_validate_json(raw)
