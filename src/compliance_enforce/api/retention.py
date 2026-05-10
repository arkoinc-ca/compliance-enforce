# SPDX-License-Identifier: AGPL-3.0-or-later
"""POST /v1/retention/check — evaluate whether a data record has exceeded its retention period.

Default policy_days by data_class
----------------------------------
phi        7300  (20yr — most-restrictive of HIPAA 6yr vs Quebec Law 25 health 20yr)
pii        2555  (~7yr)
logs        365
marketing   730  (CASL 2yr after last interaction)
<default>  1095  (3yr)

Caller-supplied policy_days always overrides the lookup table.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from compliance_enforce.auth import verify_token

_log = structlog.get_logger("compliance_enforce.retention")

router = APIRouter(prefix="/v1/retention", tags=["retention"])

# ---------------------------------------------------------------------------
# Policy defaults (days)
# ---------------------------------------------------------------------------

_DEFAULT_POLICY_DAYS: dict[str, int] = {
    "phi": 7300,
    "pii": 2555,
    "logs": 365,
    "marketing": 730,
}
_FALLBACK_POLICY_DAYS = 1095


def _lookup_policy_days(data_class: str) -> int:
    return _DEFAULT_POLICY_DAYS.get(data_class.lower(), _FALLBACK_POLICY_DAYS)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class RetentionCheckRequest(BaseModel):
    data_class: str = Field(max_length=64)
    created_at: datetime
    jurisdiction: str = Field(max_length=64)
    policy_days: int | None = Field(default=None, ge=1, le=36500)


class RetentionCheckResponse(BaseModel):
    expired: bool
    expires_at: datetime
    policy_days: int
    days_remaining: int
    notes: str


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------

PrincipalDep = Annotated[str, Depends(verify_token)]


@router.post("/check", response_model=RetentionCheckResponse)
async def check_retention(
    body: RetentionCheckRequest, principal: PrincipalDep
) -> RetentionCheckResponse:
    """Determine whether a data record has exceeded its retention period."""
    if body.policy_days is not None:
        policy_days = body.policy_days
        default_days = _lookup_policy_days(body.data_class)
        notes = (
            f"policy_days supplied by caller ({policy_days}d); "
            f"default for '{body.data_class}' is {default_days}d"
        )
    else:
        policy_days = _lookup_policy_days(body.data_class)
        notes = (
            f"policy_days from default table for data_class='{body.data_class}'"
            f" ({policy_days}d)"
        )

    now = datetime.now(UTC)

    # Normalise created_at to UTC-aware for comparison.
    created_at_utc = body.created_at
    if created_at_utc.tzinfo is None:
        created_at_utc = created_at_utc.replace(tzinfo=UTC)

    expires_at_utc = created_at_utc + timedelta(days=policy_days)
    days_remaining = max(0, (expires_at_utc - now).days)
    expired = now >= expires_at_utc

    _log.info(
        "retention_check",
        data_class=body.data_class,
        jurisdiction=body.jurisdiction,
        policy_days=policy_days,
        expired=expired,
    )

    return RetentionCheckResponse(
        expired=expired,
        expires_at=expires_at_utc,
        policy_days=policy_days,
        days_remaining=days_remaining,
        notes=notes,
    )
