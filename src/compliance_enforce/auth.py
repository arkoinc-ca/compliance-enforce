# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bearer-token authentication dependency (P0-02).

Token is read from COMPLIANCE_ENFORCE_API_KEY at startup.
If unset → deny-all (503) rather than silently allowing.

Loopback-only mode: when AUTH_REQUIRE_LOOPBACK_ONLY=true, auth is
skipped for clients connecting from 127.0.0.1 or ::1.  This supports
the documented sidecar topology where only the localhost app pod
can reach the service.
"""

import hmac
import os

import structlog
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

_log = structlog.get_logger(__name__)

_bearer_scheme = HTTPBearer(auto_error=False)

# request.client.host is always an IP, never the literal string "localhost"
_LOOPBACK_ADDRS = frozenset({"127.0.0.1", "::1"})


def _is_loopback(request: Request) -> bool:
    client = request.client
    if client is None:
        return False
    return client.host in _LOOPBACK_ADDRS


def verify_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),  # noqa: B008
) -> str:
    """FastAPI dependency that enforces bearer-token authentication.

    Returns the principal string (token value) on success.
    Raises HTTPException on failure.
    """
    # Re-read at call time so tests can patch via environment (monkeypatch).
    api_key = os.environ.get("COMPLIANCE_ENFORCE_API_KEY")
    loopback_only = os.environ.get("AUTH_REQUIRE_LOOPBACK_ONLY", "").lower() == "true"

    # Loopback exemption: skip token check for localhost callers in sidecar mode.
    if loopback_only and _is_loopback(request):
        return "loopback"

    if api_key is None:
        _log.warning("auth_not_configured_denying_request")
        # 503 shape: {"detail": str} — FastAPI HTTPException default.
        # All 503 emitters in this codebase use this shape for consistency.
        raise HTTPException(
            status_code=503,
            detail="Authentication not configured. Set COMPLIANCE_ENFORCE_API_KEY.",
        )

    if credentials is None or not hmac.compare_digest(credentials.credentials, api_key):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return credentials.credentials
