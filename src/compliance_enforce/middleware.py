# SPDX-License-Identifier: AGPL-3.0-or-later
"""ASGI middleware adding AGPL §13 Source header on every response."""

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from compliance_enforce import config


class SourceHeaderMiddleware(BaseHTTPMiddleware):
    """Adds ``Source: <url>`` header to every HTTP response.

    Required by AGPL §13 for network-use scenarios. The URL must point
    to the source code of the running service. Operators who fork and
    modify the service must set ``COMPLIANCE_ENFORCE_SOURCE_URL`` to
    their own repository URL.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        response.headers["Source"] = config.SOURCE_URL
        return response
