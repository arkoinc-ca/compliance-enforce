# SPDX-License-Identifier: AGPL-3.0-or-later
"""API router package."""

from compliance_enforce.api.audit import router as audit_router
from compliance_enforce.api.bias import router as bias_router
from compliance_enforce.api.consent import router as consent_router
from compliance_enforce.api.dsr import router as dsr_router
from compliance_enforce.api.health import router as health_router
from compliance_enforce.api.info import router as info_router
from compliance_enforce.api.policy import router as policy_router
from compliance_enforce.api.retention import router as retention_router
from compliance_enforce.api.scrub_pii import router as scrub_pii_router

__all__ = [
    "audit_router",
    "bias_router",
    "consent_router",
    "dsr_router",
    "health_router",
    "info_router",
    "policy_router",
    "retention_router",
    "scrub_pii_router",
]
