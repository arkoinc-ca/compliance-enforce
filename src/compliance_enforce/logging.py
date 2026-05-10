# SPDX-License-Identifier: AGPL-3.0-or-later
"""Structlog configuration for compliance-enforce.

Call ``configure_logging()`` once at application startup (via the app factory).
Subsequent calls are idempotent — structlog ignores repeated ``configure()`` calls.

Output: newline-delimited JSON to stdout.  Operators ship to their chosen sink
(e.g. fluent-bit, Datadog agent, CloudWatch) via stdout capture.
"""

import logging
import sys

import structlog


def configure_logging() -> None:
    """Wire structlog to emit ISO-8601 timestamped JSON lines on stdout."""
    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=False,
    )
