"""Shared Pydantic response models."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

# ---------------------------------------------------------------------------
# Consent
# ---------------------------------------------------------------------------


class ConsentReceipt(BaseModel):
    receipt_id: str  # uuid4
    subject_id: str
    purpose: str
    consent_given: bool
    granted_at: datetime
    expires_at: datetime | None = None
    withdrawn_at: datetime | None = None
    proof_text: str  # the consent statement shown to user
    jurisdiction: str  # e.g. "CA-QC"


class HealthResponse(BaseModel):
    status: str
    version: str


class InfoResponse(BaseModel):
    name: str
    version: str
    description: str
    source_url: str
    license: str


RequestType = Literal["access", "deletion", "portability", "rectification"]
DSRStatus = Literal["received", "dispatched", "fulfilled", "rejected"]


class DSRRequest(BaseModel):
    request_id: str
    subject_id: str
    request_type: RequestType
    received_at: datetime
    status: DSRStatus
    jurisdiction: str
    deadline_at: datetime
    dispatched_at: datetime | None = None
    fulfilled_at: datetime | None = None
    fulfillment_notes: str | None = None
