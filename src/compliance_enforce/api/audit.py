# SPDX-License-Identifier: AGPL-3.0-or-later
"""POST /v1/audit/event — structured audit logging.

Architecture note
-----------------
Audit events are emitted as structured JSON log lines to stdout via structlog.
Operators ship these to a durable sink (e.g. Elasticsearch, S3, BigQuery) via
a log-shipping agent such as fluent-bit or the CloudWatch agent.  This service
does NOT own persistence — the log pipeline does.

In addition, the last 1000 events are held in an in-memory ring buffer
(``audit_buffer``) to allow integration tests to assert event delivery without
coupling to the log pipeline.  This buffer is NOT a substitute for a durable
store and should not be relied on in production.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections import deque
from datetime import UTC, datetime
from typing import Annotated, Any

import structlog
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from compliance_enforce.auth import verify_token
from compliance_enforce.state import StateStore, get_state_store

_log = structlog.get_logger("compliance_enforce.audit")

router = APIRouter(prefix="/v1/audit", tags=["audit"])

# In-memory ring buffer — last 1000 events (for tests / local debugging).
audit_buffer: deque[dict[str, Any]] = deque(maxlen=1000)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_RESERVED_METADATA_KEYS = frozenset(
    {"event", "level", "timestamp", "logger", "actor", "received_at"}
)
_METADATA_MAX_SERIALIZED_BYTES = 8 * 1024  # 8 KiB
_METADATA_MAX_DEPTH = 3

MetadataValueType = str | int | float | bool


def _check_metadata_depth(value: Any, depth: int = 0) -> None:  # noqa: ANN401
    """Recursively verify dict nesting depth does not exceed _METADATA_MAX_DEPTH."""
    if depth > _METADATA_MAX_DEPTH:
        raise ValueError(f"Metadata nesting depth exceeds {_METADATA_MAX_DEPTH}")
    if isinstance(value, dict):
        for v in value.values():
            _check_metadata_depth(v, depth + 1)


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------


class AuditEventRequest(BaseModel):
    actor: str = Field(max_length=256)
    action: str = Field(max_length=256)
    resource: str = Field(max_length=256)
    resource_id: str | None = Field(default=None, max_length=256)
    outcome: str = Field(max_length=64)  # "success" | "failure" | "denied"
    metadata: dict[str, MetadataValueType] = Field(default_factory=dict)

    @field_validator("metadata")
    @classmethod
    def validate_metadata(
        cls, v: dict[str, MetadataValueType]
    ) -> dict[str, MetadataValueType]:
        # Reject reserved keys
        bad_keys = _RESERVED_METADATA_KEYS & v.keys()
        if bad_keys:
            raise ValueError(f"Metadata contains reserved keys: {sorted(bad_keys)}")

        # Validate key/value lengths
        for key, value in v.items():
            if len(key) > 256:
                raise ValueError(f"Metadata key too long: {key[:64]!r}")
            if isinstance(value, str) and len(value) > 256:
                raise ValueError(f"Metadata value too long for key {key!r}")

        # Check serialized size
        serialized = json.dumps(v, default=str)
        if len(serialized.encode()) > _METADATA_MAX_SERIALIZED_BYTES:
            raise ValueError("Metadata exceeds 8 KiB serialized size limit")

        return v


class AuditEventResponse(BaseModel):
    event_id: str
    received_at: datetime
    prev_hash: str | None = None


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------

StoreDep = Annotated[StateStore, Depends(get_state_store)]
PrincipalDep = Annotated[str, Depends(verify_token)]


@router.post("/event", response_model=AuditEventResponse)
async def create_audit_event(
    body: AuditEventRequest,
    store: StoreDep,
    principal: PrincipalDep,
) -> AuditEventResponse:
    """Record an audit event.

    - actor is bound to the authenticated principal; mismatch → 400.
    - metadata is nested under a sub-key, never splatted.
    - hash-chain via prev_hash for tamper-evidence.
    """
    # Bind actor to authenticated principal (P0-04)
    if body.actor != principal:
        raise HTTPException(
            status_code=400,
            detail="actor field must match the authenticated principal.",
        )

    event_id = str(uuid.uuid4())
    received_at = datetime.now(UTC)
    tenant_id = principal

    # Retrieve previous hash for chain (P0-04)
    prev_hash = await store.get_last_audit_hash(tenant_id)

    # E-M8: record stores received_at as datetime (not str) for type correctness.
    # The hash computation uses isoformat() explicitly via json.dumps default=str.
    record: dict[str, Any] = {
        "event_id": event_id,
        "received_at": received_at,  # datetime — not str
        "tenant_id": tenant_id,
        "actor": body.actor,
        "action": body.action,
        "resource": body.resource,
        "resource_id": body.resource_id,
        "outcome": body.outcome,
        "prev_hash": prev_hash,
        "metadata": body.metadata,
    }

    # Compute hash of this event for the chain.
    # json.dumps default=str converts datetime to isoformat string deterministically.
    event_hash = hashlib.sha256(
        json.dumps(record, sort_keys=True, default=str).encode()
    ).hexdigest()

    await store.set_last_audit_hash(tenant_id, event_hash)

    # Log safely: metadata nested under its own key, never splatted (P0-04)
    _log.info(
        "audit_event",
        event_id=event_id,
        actor=body.actor,
        action=body.action,
        resource=body.resource,
        resource_id=body.resource_id,
        outcome=body.outcome,
        prev_hash=prev_hash,
        metadata=body.metadata,
    )
    audit_buffer.append(record)

    return AuditEventResponse(event_id=event_id, received_at=received_at, prev_hash=prev_hash)
