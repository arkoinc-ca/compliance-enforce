# SPDX-License-Identifier: AGPL-3.0-or-later
"""POST /v1/bias/four-fifths — EEOC four-fifths (80%) adverse impact rule.

Pure-Python computation; no Fairlearn dependency for this v0 endpoint.
Fairlearn is reserved for full disparity dashboards in Phase 6.

Rule: ratio = min_selection_rate / max_selection_rate. passes if ratio >= 0.8.
reference_group = group with the highest selection rate.
"""

from __future__ import annotations

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, model_validator

from compliance_enforce.auth import verify_token

_log = structlog.get_logger("compliance_enforce.bias")

router = APIRouter(prefix="/v1/bias", tags=["bias"])


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class BiasGroup(BaseModel):
    label: str = Field(max_length=128)
    selected: int = Field(ge=0, le=10**9)
    total: int = Field(ge=1, le=10**9)

    @model_validator(mode="after")
    def selected_le_total(self) -> BiasGroup:
        if self.selected > self.total:
            msg = (
                f"selected ({self.selected}) > total ({self.total})"
                f" for group '{self.label}'"
            )
            raise ValueError(msg)
        return self


class FourFifthsRequest(BaseModel):
    groups: list[BiasGroup] = Field(min_length=2, max_length=1000)


class FourFifthsResponse(BaseModel):
    rates: dict[str, float]
    min_rate: float
    max_rate: float
    ratio: float
    passes: bool
    reference_group: str


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------

PrincipalDep = Annotated[str, Depends(verify_token)]


@router.post("/four-fifths", response_model=FourFifthsResponse)
async def four_fifths_check(
    body: FourFifthsRequest, principal: PrincipalDep
) -> FourFifthsResponse:
    """Compute EEOC four-fifths adverse impact ratio across provided groups."""
    rates = {g.label: g.selected / g.total for g in body.groups}

    min_rate = min(rates.values())
    max_rate = max(rates.values())
    ratio = min_rate / max_rate if max_rate > 0 else 1.0
    passes = ratio >= 0.8
    reference_group = max(rates, key=lambda k: rates[k])

    _log.info(
        "four_fifths_check",
        group_count=len(body.groups),
        ratio=ratio,
        passes=passes,
    )

    return FourFifthsResponse(
        rates=rates,
        min_rate=min_rate,
        max_rate=max_rate,
        ratio=ratio,
        passes=passes,
        reference_group=reference_group,
    )
