"""Async HTTP client for the compliance-enforce sidecar service."""

from __future__ import annotations

from types import TracebackType
from typing import Any

import httpx

from compliance_enforce_sdk.errors import ComplianceEnforceError
from compliance_enforce_sdk.models import (
    AuditAck,
    BiasGroup,
    BiasResult,
    ConsentReceipt,
    ConsentStatus,
    DSRRequest,
    PolicyDecision,
    RetentionResult,
    ScrubResult,
    _parse_consent_status,
)


class Client:
    """Async client for the compliance-enforce sidecar.

    Usage::

        async with Client("http://localhost:8888") as client:
            result = await client.scrub_pii("My name is Alice")
    """

    def __init__(
        self,
        base_url: str = "http://localhost:8888",
        *,
        timeout: float = 10.0,
        api_key: str | None = None,
    ) -> None:
        headers: dict[str, str] = {}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        self._http = httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout,
            headers=headers,
        )

    # ------------------------------------------------------------------
    # Context manager support
    # ------------------------------------------------------------------

    async def __aenter__(self) -> Client:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._http.aclose()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        response = await self._http.post(path, json=body)
        return self._unwrap(response)

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        response = await self._http.get(path, params=params)
        return self._unwrap(response)

    @staticmethod
    def _unwrap(response: httpx.Response) -> dict[str, Any]:
        if response.is_success:
            result = response.json()
            assert isinstance(result, dict)  # all endpoints return objects
            return result
        try:
            detail = response.json().get("detail", response.text)
        except Exception:
            detail = response.text
        raise ComplianceEnforceError(response.status_code, str(detail))

    # ------------------------------------------------------------------
    # Endpoints
    # ------------------------------------------------------------------

    async def scrub_pii(
        self,
        text: str,
        *,
        language: str = "en",
        entities: list[str] | None = None,
        anonymizer: str = "redact",
    ) -> ScrubResult:
        """Detect and anonymize PII in *text*."""
        body: dict[str, Any] = {
            "text": text,
            "language": language,
            "anonymizer": anonymizer,
        }
        if entities is not None:
            body["entities"] = entities
        data = await self._post("/v1/scrub-pii", body)
        return ScrubResult.model_validate(data)

    async def audit_event(
        self,
        actor: str,
        action: str,
        resource: str,
        *,
        resource_id: str | None = None,
        outcome: str = "success",
        metadata: dict[str, Any] | None = None,
    ) -> AuditAck:
        """Record an audit event."""
        body: dict[str, Any] = {
            "actor": actor,
            "action": action,
            "resource": resource,
            "outcome": outcome,
            "metadata": metadata or {},
        }
        if resource_id is not None:
            body["resource_id"] = resource_id
        data = await self._post("/v1/audit/event", body)
        return AuditAck.model_validate(data)

    async def dsr_intake(
        self,
        subject_id: str,
        request_type: str,
        jurisdiction: str,
        *,
        metadata: dict[str, Any] | None = None,
    ) -> DSRRequest:
        """Submit a new Data Subject Request."""
        body: dict[str, Any] = {
            "subject_id": subject_id,
            "request_type": request_type,
            "jurisdiction": jurisdiction,
            "metadata": metadata or {},
        }
        data = await self._post("/v1/dsr/intake", body)
        return DSRRequest.model_validate(data)

    async def dsr_dispatch(
        self,
        request_id: str,
        downstream_systems: list[str],
    ) -> DSRRequest:
        """Dispatch a DSR to downstream systems."""
        data = await self._post(
            "/v1/dsr/dispatch",
            {"request_id": request_id, "downstream_systems": downstream_systems},
        )
        return DSRRequest.model_validate(data)

    async def dsr_fulfill(
        self,
        request_id: str,
        outcome: str,
        *,
        notes: str | None = None,
    ) -> DSRRequest:
        """Mark a DSR as fulfilled or rejected."""
        body: dict[str, Any] = {"request_id": request_id, "outcome": outcome}
        if notes is not None:
            body["notes"] = notes
        data = await self._post("/v1/dsr/fulfill", body)
        return DSRRequest.model_validate(data)

    async def dsr_get(self, request_id: str) -> DSRRequest:
        """Retrieve a DSR by ID."""
        data = await self._get(f"/v1/dsr/{request_id}")
        return DSRRequest.model_validate(data)

    async def consent_receipt(
        self,
        subject_id: str,
        purpose: str,
        consent_given: bool,
        proof_text: str,
        jurisdiction: str,
        *,
        expires_at: str | None = None,
    ) -> ConsentReceipt:
        """Record a consent decision (grant or withdrawal)."""
        body: dict[str, Any] = {
            "subject_id": subject_id,
            "purpose": purpose,
            "consent_given": consent_given,
            "proof_text": proof_text,
            "jurisdiction": jurisdiction,
        }
        if expires_at is not None:
            body["expires_at"] = expires_at
        data = await self._post("/v1/consent/receipt", body)
        return ConsentReceipt.model_validate(data)

    async def consent_status(self, subject_id: str, purpose: str) -> ConsentStatus:
        """Return latest consent state for subject+purpose."""
        data = await self._get("/v1/consent/status", {"subject_id": subject_id, "purpose": purpose})
        return _parse_consent_status(data)

    async def retention_check(
        self,
        data_class: str,
        created_at: str,
        jurisdiction: str,
        *,
        policy_days: int | None = None,
    ) -> RetentionResult:
        """Determine whether a data record has exceeded its retention period."""
        body: dict[str, Any] = {
            "data_class": data_class,
            "created_at": created_at,
            "jurisdiction": jurisdiction,
        }
        if policy_days is not None:
            body["policy_days"] = policy_days
        data = await self._post("/v1/retention/check", body)
        return RetentionResult.model_validate(data)

    async def bias_four_fifths(self, groups: list[BiasGroup]) -> BiasResult:
        """Compute EEOC four-fifths adverse impact ratio."""
        body = {"groups": [g.model_dump() for g in groups]}
        data = await self._post("/v1/bias/four-fifths", body)
        return BiasResult.model_validate(data)

    async def policy_evaluate(
        self, policy: str, input: dict[str, Any]
    ) -> PolicyDecision:
        """Evaluate a registered Rego policy via OPA."""
        data = await self._post("/v1/policy/evaluate", {"policy": policy, "input": input})
        return PolicyDecision.model_validate(data)

    async def healthz(self) -> dict[str, Any]:
        """Health check."""
        return await self._get("/healthz")
