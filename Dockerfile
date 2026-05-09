# Multi-stage build for compliance-enforce.
# Stage 1: builder — resolves dependencies and produces a wheel.
# Stage 2: runtime — slim image with the wheel installed; entrypoint = compliance-enforce.
#
# Build args:
#   INCLUDE_PII=false  (default)  — set to "true" to install [pii] extra (spaCy models, large image)

ARG INCLUDE_PII=false

FROM python:3.11-slim-bookworm AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md LICENSE ./
COPY src/ ./src/

RUN pip install --upgrade pip build \
    && python -m build --wheel --outdir /dist


FROM python:3.11-slim-bookworm AS runtime

ARG INCLUDE_PII=false

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PATH="/opt/venv/bin:${PATH}" \
    COMPLIANCE_ENFORCE_HOST=0.0.0.0 \
    COMPLIANCE_ENFORCE_PORT=8888

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && python -m venv /opt/venv

COPY --from=builder /dist/*.whl /tmp/

# Install wheel + optional PII extra.
# When INCLUDE_PII=true the image pulls spaCy models (~500 MB extra).
RUN /opt/venv/bin/pip install --upgrade pip \
    && if [ "$INCLUDE_PII" = "true" ]; then \
         /opt/venv/bin/pip install "/tmp/$(ls /tmp/*.whl | xargs -n1 basename)[pii]"; \
       else \
         /opt/venv/bin/pip install /tmp/*.whl; \
       fi \
    && rm /tmp/*.whl

# Non-root user: uid 10001 matches Kubernetes runAsUser in Helm chart.
RUN useradd --create-home --shell /bin/bash --uid 10001 appuser
USER appuser
WORKDIR /app

COPY --chown=appuser:appuser policies/ /app/policies/

LABEL org.opencontainers.image.title="compliance-enforce" \
      org.opencontainers.image.description="Runtime sidecar for PII scrubbing, DSR, consent, retention, and bias enforcement" \
      org.opencontainers.image.source="https://github.com/arkoinc-ca/compliance-enforce" \
      org.opencontainers.image.licenses="AGPL-3.0-only" \
      org.opencontainers.image.vendor="Arkoinc Inc." \
      org.opencontainers.image.version="0.0.1"

EXPOSE 8888

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8888/healthz || exit 1

ENTRYPOINT ["compliance-enforce"]
