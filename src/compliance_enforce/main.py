# SPDX-License-Identifier: AGPL-3.0-or-later
"""Application factory and uvicorn entrypoint."""

import os
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import prometheus_client
import structlog
from fastapi import FastAPI, Request, Response
from prometheus_client import Counter, Histogram
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response as StarletteResponse

from compliance_enforce import __version__
from compliance_enforce.api import (
    audit_router,
    bias_router,
    consent_router,
    dsr_router,
    health_router,
    info_router,
    policy_router,
    retention_router,
    scrub_pii_router,
)
from compliance_enforce.logging import configure_logging
from compliance_enforce.middleware import SourceHeaderMiddleware
from compliance_enforce.state import validate_state_backend

_log = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# Prometheus metrics
# ---------------------------------------------------------------------------

_REQUEST_COUNT = Counter(
    "compliance_enforce_requests_total",
    "Total HTTP requests",
    ["path", "method", "status"],
)

_REQUEST_DURATION = Histogram(
    "compliance_enforce_request_duration_seconds",
    "HTTP request duration in seconds",
    ["path"],
)

# Maximum allowed body bytes — strict ASGI iterator cap (P0-05).
_MAX_BODY_BYTES = 1_000_000


class _BodySizeLimitMiddleware(BaseHTTPMiddleware):
    """Strict ASGI body-iterator that aborts as soon as the running total
    exceeds _MAX_BODY_BYTES.

    Fast-path: if Content-Length is present and already over the limit, reject
    immediately without reading any bytes.

    Strict chunked path: count bytes as they arrive; return 413 immediately
    when the running total exceeds the cap. Mismatched Content-Length vs
    chunked body is handled by always counting actual bytes delivered.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        content_length_raw = request.headers.get("content-length")
        if content_length_raw is not None:
            try:
                declared = int(content_length_raw)
            except ValueError:
                declared = None
            if declared is not None and declared > _MAX_BODY_BYTES:
                return StarletteResponse(
                    content="Request body too large",
                    status_code=413,
                )

        # Always count bytes regardless of Content-Length to catch mismatches.
        received: list[int] = [0]
        original_receive = request.receive
        _too_large: list[bool] = [False]

        async def counting_receive() -> dict[str, Any]:
            message = await original_receive()
            if message.get("type") == "http.request":
                received[0] += len(message.get("body", b""))
                if received[0] > _MAX_BODY_BYTES:
                    _too_large[0] = True
                    # Abort the ASGI stream immediately
                    return {"type": "http.disconnect"}
            return message  # type: ignore[return-value]

        request._receive = counting_receive

        response = await call_next(request)
        if _too_large[0]:
            return StarletteResponse(
                content="Request body too large",
                status_code=413,
            )
        return response


class _MetricsMiddleware(BaseHTTPMiddleware):
    """Increments request counter and observes request duration.

    Uses the matched route template (e.g. ``/v1/dsr/{request_id}``) as the
    ``path`` label to avoid high-cardinality time-series from UUID path params.
    Unmatched routes (404s) are labelled ``unmatched``.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        duration = time.perf_counter() - start

        # Prefer the route template; fall back to "unmatched" for 404s.
        route = request.scope.get("route")
        if route is not None and hasattr(route, "path"):
            path = route.path
        else:
            path = "unmatched"

        _REQUEST_COUNT.labels(
            path=path,
            method=request.method,
            status=str(response.status_code),
        ).inc()
        _REQUEST_DURATION.labels(path=path).observe(duration)
        return response


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup: validate config, then eagerly initialise Presidio engines if installed.

    E-M10: validate_state_backend() is called at startup so that a misconfigured
    backend (e.g. redis/postgres stub) fails fast instead of causing 500s at request time.
    """
    # Fail fast if the configured state backend is not yet implemented.
    from compliance_enforce import config as _config

    validate_state_backend(_config.STATE_BACKEND)

    app.state.presidio_unavailable = False
    try:
        import asyncio as _asyncio

        from presidio_analyzer import AnalyzerEngine  # type: ignore[import-not-found]
        from presidio_anonymizer import AnonymizerEngine  # type: ignore[import-not-found]

        analyzer = await _asyncio.to_thread(AnalyzerEngine)
        anonymizer = AnonymizerEngine()
        app.state.scrub_pii_engines = (analyzer, anonymizer)
        _log.info("presidio_engines_initialized_at_startup")
    except ImportError:
        app.state.scrub_pii_engines = None
        _log.info("presidio_not_installed_skipping_engine_init")
    except Exception:
        # Broader catch: model download fail, spaCy mismatch, etc. (E-H3)
        app.state.scrub_pii_engines = None
        app.state.presidio_unavailable = True
        _log.exception("presidio_init_failed_marking_unavailable")
    yield


def create_app() -> FastAPI:
    """Create and return the FastAPI application.

    Separate from the module-level ``app`` so tests can call this fresh.

    In production (COMPLIANCE_ENFORCE_ENV=production), docs endpoints are
    suppressed to prevent reconnaissance.
    """
    configure_logging()

    env = os.environ.get("COMPLIANCE_ENFORCE_ENV", "development")
    is_production = env == "production"

    docs_kwargs: dict[str, Any] = {}
    if is_production:
        docs_kwargs = {"docs_url": None, "redoc_url": None, "openapi_url": None}

    application = FastAPI(
        title="compliance-enforce",
        version=__version__,
        description=(
            "Runtime sidecar for PII scrubbing, data subject requests, "
            "consent management, retention checking, and bias evaluation."
        ),
        license_info={
            "name": "AGPL-3.0-or-later",
            "url": "https://www.gnu.org/licenses/agpl-3.0.html",
        },
        lifespan=_lifespan,
        **docs_kwargs,
    )

    # Middleware — order matters: body size limit first, then metrics, then source header.
    application.add_middleware(_BodySizeLimitMiddleware)
    application.add_middleware(_MetricsMiddleware)
    application.add_middleware(SourceHeaderMiddleware)

    # Prometheus /metrics endpoint (E-H1): mount only when enabled.
    # Recommended: also gate via NetworkPolicy in Kubernetes.
    # Token auth on /metrics is enforced by the main auth middleware unless
    # METRICS_LOOPBACK_ONLY=true is set (sidecar mode).
    metrics_enabled = os.environ.get("METRICS_ENABLE", "true").lower() != "false"
    if metrics_enabled:
        application.mount("/metrics", prometheus_client.make_asgi_app())

    # Routers
    application.include_router(health_router)
    application.include_router(info_router)
    application.include_router(scrub_pii_router)
    application.include_router(audit_router)
    application.include_router(dsr_router)
    application.include_router(consent_router)
    application.include_router(retention_router)
    application.include_router(bias_router)
    application.include_router(policy_router)

    return application


def run() -> None:
    """CLI entrypoint: ``compliance-enforce`` script."""
    import uvicorn

    from compliance_enforce import config

    uvicorn.run(
        "compliance_enforce.main:create_app",
        factory=True,
        host=config.HOST,
        port=config.PORT,
        log_level="info",
    )


# NOTE: No module-level app singleton — avoids cross-test counter-registration
# pollution and Prometheus duplicate-registration errors. uvicorn uses factory=True.
