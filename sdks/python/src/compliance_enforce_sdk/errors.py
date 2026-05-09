"""Exceptions raised by the compliance-enforce SDK client."""

from __future__ import annotations


class ComplianceEnforceError(Exception):
    """Raised when the server returns a non-2xx response."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(f"HTTP {status_code}: {detail}")
        self.status_code = status_code
        self.detail = detail
