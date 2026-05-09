"""Pydantic response models mirroring the compliance-enforce server schemas.

These are re-defined here (not imported from the server package) so the SDK
is a standalone, distributable package with no dependency on compliance-enforce.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

# ---------------------------------------------------------------------------
# PII scrubbing
# ---------------------------------------------------------------------------


class Finding(BaseModel):
    entity_type: str
    start: int
    end: int
    score: float


class ScrubResult(BaseModel):
    scrubbed: str
    findings: list[Finding]


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------


class AuditAck(BaseModel):
    event_id: str
    received_at: str


# ---------------------------------------------------------------------------
# DSR (Data Subject Requests)
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Consent
# ---------------------------------------------------------------------------


class ConsentReceipt(BaseModel):
    receipt_id: str
    subject_id: str
    purpose: str
    consent_given: bool
    granted_at: datetime
    expires_at: datetime | None = None
    withdrawn_at: datetime | None = None
    proof_text: str
    jurisdiction: str


class ConsentStatus(BaseModel):
    """Union of ConsentReceipt and ConsentAbsenceResponse.

    When consent_given is False and reason is present, this represents an
    absence response.  When receipt_id is present it represents a full receipt.
    """

    consent_given: bool
    reason: str | None = None
    receipt_id: str | None = None
    subject_id: str | None = None
    purpose: str | None = None
    granted_at: datetime | None = None
    expires_at: datetime | None = None
    withdrawn_at: datetime | None = None
    proof_text: str | None = None
    jurisdiction: str | None = None


# ---------------------------------------------------------------------------
# Retention
# ---------------------------------------------------------------------------


class RetentionResult(BaseModel):
    expired: bool
    expires_at: datetime
    policy_days: int
    days_remaining: int
    notes: str


# ---------------------------------------------------------------------------
# Bias
# ---------------------------------------------------------------------------


class BiasResult(BaseModel):
    rates: dict[str, float]
    min_rate: float
    max_rate: float
    ratio: float
    passes: bool
    reference_group: str


# ---------------------------------------------------------------------------
# Policy
# ---------------------------------------------------------------------------


class PolicyDecision(BaseModel):
    decision: Literal["allow", "deny"]
    reasons: list[str]
    policy: str


# ---------------------------------------------------------------------------
# Internal request helpers (not exported as primary SDK models)
# ---------------------------------------------------------------------------


class _BiasGroup(BaseModel):
    label: str
    selected: int
    total: int


# Re-export for users who want to construct groups
BiasGroup = _BiasGroup


class _ConsentStatusRaw(BaseModel):
    """Raw server response for consent/status — either receipt or absence."""

    # Fields present in ConsentReceipt
    receipt_id: str | None = None
    subject_id: str | None = None
    purpose: str | None = None
    consent_given: bool
    granted_at: datetime | None = None
    expires_at: datetime | None = None
    withdrawn_at: datetime | None = None
    proof_text: str | None = None
    jurisdiction: str | None = None
    # Field present in ConsentAbsenceResponse
    reason: str | None = None

    def to_consent_status(self) -> ConsentStatus:
        return ConsentStatus(**self.model_dump())


# Expose for internal use only
_RawConsentStatus = _ConsentStatusRaw


def _parse_consent_status(data: dict[str, Any]) -> ConsentStatus:
    raw = _ConsentStatusRaw.model_validate(data)
    return raw.to_consent_status()
