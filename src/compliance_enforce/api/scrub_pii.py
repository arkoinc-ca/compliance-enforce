# SPDX-License-Identifier: AGPL-3.0-or-later
"""POST /v1/scrub-pii — PII detection and anonymization via Presidio.

If presidio_analyzer / presidio_anonymizer are not installed the endpoint
returns 503 with an actionable install message so operators know exactly what
extra to add.

Engines are initialised at application startup via FastAPI lifespan and stored
on ``app.state.scrub_pii_engines``.  The endpoint reads from that state; no
lazy init or lock is required at request time.
"""

from __future__ import annotations

import asyncio
import hashlib
from typing import Annotated, Any

import structlog
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from compliance_enforce.auth import verify_token

_log = structlog.get_logger(__name__)

router = APIRouter(prefix="/v1", tags=["pii"])

PrincipalDep = Annotated[str, Depends(verify_token)]


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------


class ScrubPiiRequest(BaseModel):
    text: str = Field(max_length=200_000)
    language: str = "en"
    entities: list[str] | None = None
    anonymizer: str = "redact"  # "redact" | "mask" | "hash"
    # E-M1: caller-configurable mask width; capped at len(text) defensively.
    chars_to_mask: int = Field(default=200, ge=1, le=200_000)


class Finding(BaseModel):
    entity_type: str
    start: int
    end: int
    score: float


class ScrubPiiResponse(BaseModel):
    scrubbed: str
    findings: list[Finding]


# ---------------------------------------------------------------------------
# Anonymizer operator builders
# ---------------------------------------------------------------------------


def _build_operators(
    anonymizer_type: str, text: str, body_chars_to_mask: int = 200
) -> dict[str, Any]:
    """Return a presidio operator config dict for the chosen anonymizer.

    E-M1: ``body_chars_to_mask`` is the caller-supplied mask width (default 200).
    It is capped at ``len(text)`` to prevent Presidio from masking beyond the span.

    E-M2: The hash anonymizer uses SHA-256 truncated to 16 hex characters (64 bits)
    which is sufficient for non-cryptographic dedup keys while being clearly distinct
    from content.  Full SHA-256 is overkill for a deterministic replacement label;
    8 hex chars (32 bits) was too narrow for collision resistance.
    """
    from presidio_anonymizer.entities import OperatorConfig  # type: ignore[import-not-found]

    if anonymizer_type == "mask":
        # Cap at actual text length so the operator never exceeds the span.
        effective_mask = min(body_chars_to_mask, max(1, len(text)))
        cfg = {"masking_char": "*", "chars_to_mask": effective_mask, "from_end": False}
        return {"DEFAULT": OperatorConfig("mask", cfg)}
    if anonymizer_type == "hash":
        # E-M2: 16 hex chars = 64 bits — adequate for non-cryptographic dedup keys.
        def _hash_fn(x: str) -> str:  # noqa: ANN001
            return hashlib.sha256(x.encode()).hexdigest()[:16]

        return {"DEFAULT": OperatorConfig("custom", {"lambda": _hash_fn})}
    # default: redact → replace with <ENTITY_TYPE>
    return {"DEFAULT": OperatorConfig("replace", {"new_value": None})}  # None → uses entity label


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


@router.post("/scrub-pii", response_model=ScrubPiiResponse)
async def scrub_pii(
    request: Request, body: ScrubPiiRequest, principal: PrincipalDep
) -> ScrubPiiResponse | JSONResponse:
    """Detect and anonymize PII in ``text``.

    Never logs the raw ``text`` value.  Only entity counts, language, and
    anonymizer type are emitted to the log.

    Engines are read from ``app.state.scrub_pii_engines`` set during lifespan
    startup.  Returns 503 if presidio is not installed (state is None).
    """
    engines: tuple[Any, Any] | None = getattr(request.app.state, "scrub_pii_engines", None)
    if engines is None:
        return JSONResponse(
            status_code=503,
            content={"detail": "PII extra not installed; pip install compliance-enforce[pii]"},
        )

    analyzer, anonymizer = engines

    # Run blocking NLP analysis in a thread pool
    results = await asyncio.to_thread(
        analyzer.analyze,
        text=body.text,
        language=body.language,
        entities=body.entities,
    )

    _log.info(
        "scrub_pii_analyzed",
        entity_count=len(results),
        language=body.language,
        anonymizer=body.anonymizer,
    )

    # Build operator config
    if body.anonymizer in ("mask", "hash"):
        operators = _build_operators(body.anonymizer, body.text, body.chars_to_mask)
    else:
        operators = _build_operators("redact", body.text)

    anonymized = anonymizer.anonymize(
        text=body.text,
        analyzer_results=results,
        operators=operators,
    )

    findings = [
        Finding(
            entity_type=r.entity_type,
            start=r.start,
            end=r.end,
            score=r.score,
        )
        for r in results
    ]

    return ScrubPiiResponse(scrubbed=anonymized.text, findings=findings)
