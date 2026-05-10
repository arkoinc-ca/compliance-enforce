# SPDX-License-Identifier: AGPL-3.0-or-later
"""Shared Pydantic response models."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Consent
# ---------------------------------------------------------------------------


class ConsentReceipt(BaseModel):
    receipt_id: str  # uuid4
    tenant_id: str
    subject_id: str
    purpose: str = Field(max_length=256)
    consent_given: bool
    granted_at: datetime
    expires_at: datetime | None = None
    withdrawn_at: datetime | None = None
    proof_text: str = Field(max_length=4096)  # the consent statement shown to user
    jurisdiction: str = Field(max_length=64)


class HealthResponse(BaseModel):
    status: str
    version: str
    presidio_unavailable: bool = False


class InfoResponse(BaseModel):
    name: str
    version: str
    description: str
    source_url: str
    license: str
    presidio_unavailable: bool = False


RequestType = Literal["access", "deletion", "portability", "rectification"]
DSRStatus = Literal["received", "dispatched", "fulfilled", "rejected"]


class DSRRequest(BaseModel):
    request_id: str
    tenant_id: str
    subject_id: str
    request_type: RequestType
    received_at: datetime
    status: DSRStatus
    jurisdiction: str = Field(max_length=64)
    deadline_at: datetime
    dispatched_at: datetime | None = None
    fulfilled_at: datetime | None = None
    rejected_at: datetime | None = None
    fulfillment_notes: str | None = Field(default=None, max_length=2048)
