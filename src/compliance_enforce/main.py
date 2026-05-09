"""Application factory and uvicorn entrypoint."""

import time
from collections.abc import AsyncIterator, MutableMapping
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

# Maximum allowed Content-Length (bytes) — reject oversized bodies early.
_MAX_BODY_BYTES = 1_000_000


class _BodySizeLimitMiddleware(BaseHTTPMiddleware):
    """Reject requests whose body exceeds _MAX_BODY_BYTES with 413.

    Fast-path: if Content-Length is present and already over the limit, reject
    immediately without reading any bytes.

    Streaming path: for chunked or header-less requests, wrap the ASGI receive
    channel and count bytes as they arrive; reject as soon as the running total
    exceeds the cap.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > _MAX_BODY_BYTES:
                    return StarletteResponse(
                        content="Request body too large",
                        status_code=413,
                    )
            except ValueError:
                pass
            # Content-Length is within limit — skip the streaming counter.
            return await call_next(request)

        # No Content-Length: count bytes via a receive wrapper.
        received: list[int] = [0]
        original_receive = request.receive

        async def counting_receive() -> MutableMapping[str, Any]:
            message = await original_receive()
            if message.get("type") == "http.request":
                received[0] += len(message.get("body", b""))
                if received[0] > _MAX_BODY_BYTES:
                    return {"type": "http.disconnect"}
            return message

        request._receive = counting_receive

        response = await call_next(request)
        if received[0] > _MAX_BODY_BYTES:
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
    """Startup: eagerly initialise Presidio engines if the [pii] extra is installed."""
    try:
        import asyncio

        from presidio_analyzer import AnalyzerEngine  # type: ignore[import-not-found]
        from presidio_anonymizer import AnonymizerEngine  # type: ignore[import-not-found]

        analyzer = await asyncio.to_thread(AnalyzerEngine)
        anonymizer = AnonymizerEngine()
        app.state.scrub_pii_engines = (analyzer, anonymizer)
        _log.info("presidio_engines_initialized_at_startup")
    except ImportError:
        app.state.scrub_pii_engines = None
        _log.info("presidio_not_installed_skipping_engine_init")
    yield


def create_app() -> FastAPI:
    """Create and return the FastAPI application.

    Separate from the module-level ``app`` so tests can call this fresh.
    """
    configure_logging()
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
    )

    # Middleware — order matters: body size limit first, then metrics, then source header.
    application.add_middleware(_BodySizeLimitMiddleware)
    application.add_middleware(_MetricsMiddleware)
    application.add_middleware(SourceHeaderMiddleware)

    # Prometheus /metrics endpoint (mounted as ASGI sub-app).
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
