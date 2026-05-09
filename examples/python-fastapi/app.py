"""Reference FastAPI app demonstrating the compliance-enforce sidecar pattern.

Architecture
------------
This app exposes POST /api/users.  Before creating a user it:

1. Scrubs PII from the bio field via the compliance-enforce sidecar.
   If Presidio is not installed on the sidecar the endpoint returns a 503 and
   we fall back to the original text so the example remains runnable.
2. Records a consent receipt for purpose="account_creation".
3. Emits an audit event with action="user.create".

The sidecar URL is read from the COMPLIANCE_ENFORCE_URL environment variable
(default: http://localhost:8888).
"""

from __future__ import annotations

import os
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import structlog
from compliance_enforce_sdk import Client, ComplianceEnforceError
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

_log = structlog.stdlib.get_logger(__name__)

ENFORCE_URL = os.environ.get("COMPLIANCE_ENFORCE_URL", "http://localhost:8888")

# ---------------------------------------------------------------------------
# Application lifespan — single shared SDK client
# ---------------------------------------------------------------------------

_client: Client | None = None


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    global _client  # noqa: PLW0603
    _client = Client(ENFORCE_URL)
    _log.info("compliance_enforce_client_created", base_url=ENFORCE_URL)
    yield
    await _client.aclose()
    _log.info("compliance_enforce_client_closed")


app = FastAPI(title="compliance-enforce reference integration", lifespan=_lifespan)


def _enforce() -> Client:
    if _client is None:
        raise RuntimeError("Client not initialised — app not started via lifespan")
    return _client


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------


class CreateUserRequest(BaseModel):
    name: str
    email: str
    bio: str = ""
    jurisdiction: str = "CA-QC"


class UserResponse(BaseModel):
    user_id: str
    name: str
    email: str
    scrubbed_bio: str
    consent_receipt_id: str
    audit_event_id: str


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


@app.post("/api/users", response_model=UserResponse, status_code=201)
async def create_user(
    body: CreateUserRequest,
    x_actor: str = Header(default="anonymous"),
) -> UserResponse:
    """Create a user with PII scrubbing, consent recording, and audit logging."""
    client = _enforce()
    user_id = str(uuid.uuid4())

    # 1. Scrub PII from bio — gracefully degrade on 503 (Presidio not installed)
    scrubbed_bio = body.bio
    if body.bio:
        try:
            scrub = await client.scrub_pii(body.bio)
            scrubbed_bio = scrub.scrubbed
        except ComplianceEnforceError as exc:
            if exc.status_code == 503:
                _log.warning("presidio_unavailable_falling_back", detail=exc.detail)
            else:
                raise HTTPException(status_code=502, detail="PII scrubbing failed") from exc

    # 2. Consent receipt
    try:
        receipt = await client.consent_receipt(
            subject_id=user_id,
            purpose="account_creation",
            consent_given=True,
            proof_text="User completed registration flow and accepted Terms of Service.",
            jurisdiction=body.jurisdiction,
        )
    except ComplianceEnforceError as exc:
        raise HTTPException(status_code=502, detail="Consent service error") from exc

    # 3. Audit event
    try:
        ack = await client.audit_event(
            actor=x_actor,
            action="user.create",
            resource="users",
            resource_id=user_id,
            outcome="success",
            metadata={"jurisdiction": body.jurisdiction},
        )
    except ComplianceEnforceError as exc:
        raise HTTPException(status_code=502, detail="Audit service error") from exc

    return UserResponse(
        user_id=user_id,
        name=body.name,
        email=body.email,
        scrubbed_bio=scrubbed_bio,
        consent_receipt_id=receipt.receipt_id,
        audit_event_id=ack.event_id,
    )


# ---------------------------------------------------------------------------
# Health passthrough (optional convenience)
# ---------------------------------------------------------------------------


@app.get("/healthz")
async def healthz() -> dict[str, Any]:
    try:
        return await _enforce().healthz()
    except ComplianceEnforceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
