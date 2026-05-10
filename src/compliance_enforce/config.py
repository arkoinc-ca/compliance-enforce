# SPDX-License-Identifier: AGPL-3.0-or-later
"""Runtime configuration loaded from environment variables."""

import os

# AGPL §13: source URL disclosed on every response.
SOURCE_URL: str = os.environ.get(
    "COMPLIANCE_ENFORCE_SOURCE_URL",
    "https://github.com/arkoinc-ca/compliance-enforce",
)

# State backend: "memory" | "postgres" | "redis"
STATE_BACKEND: str = os.environ.get("COMPLIANCE_ENFORCE_STATE_BACKEND", "memory")

# Server bind address and port
# Default to loopback — operators must explicitly set 0.0.0.0 for cluster-wide exposure.
HOST: str = os.environ.get("COMPLIANCE_ENFORCE_HOST", "127.0.0.1")
PORT: int = int(os.environ.get("COMPLIANCE_ENFORCE_PORT", "8888"))

# Runtime environment: "development" | "production"
ENV: str = os.environ.get("COMPLIANCE_ENFORCE_ENV", "development")
