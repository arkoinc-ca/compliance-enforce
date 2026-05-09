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

import uuid
from collections import deque
from datetime import UTC, datetime
from typing import Any

import structlog
from fastapi import APIRouter
from pydantic import BaseModel

_log = structlog.get_logger("compliance_enforce.audit")

router = APIRouter(prefix="/v1/audit", tags=["audit"])

# In-memory ring buffer — last 1000 events (for tests / local debugging).
audit_buffer: deque[dict[str, Any]] = deque(maxlen=1000)

# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------


class AuditEventRequest(BaseModel):
    actor: str
    action: str
    resource: str
    resource_id: str | None = None
    outcome: str  # "success" | "failure" | "denied"
    metadata: dict[str, Any] = {}


class AuditEventResponse(BaseModel):
    event_id: str
    received_at: str  # ISO 8601


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


@router.post("/event", response_model=AuditEventResponse)
async def create_audit_event(body: AuditEventRequest) -> AuditEventResponse:
    """Record an audit event.

    Emits a single structlog JSON line at INFO level.  Never logs raw request
    bodies that may contain PII — only the structured fields defined in the
    request schema are forwarded to the log.
    """
    event_id = str(uuid.uuid4())
    received_at = datetime.now(UTC).isoformat()

    record: dict[str, Any] = {
        "event_id": event_id,
        "received_at": received_at,
        "actor": body.actor,
        "action": body.action,
        "resource": body.resource,
        "resource_id": body.resource_id,
        "outcome": body.outcome,
        "metadata": body.metadata,
    }

    _log.info("audit_event", **record)
    audit_buffer.append(record)

    return AuditEventResponse(event_id=event_id, received_at=received_at)
