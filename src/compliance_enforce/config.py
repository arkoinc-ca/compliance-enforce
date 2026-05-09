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
HOST: str = os.environ.get("COMPLIANCE_ENFORCE_HOST", "0.0.0.0")
PORT: int = int(os.environ.get("COMPLIANCE_ENFORCE_PORT", "8888"))
