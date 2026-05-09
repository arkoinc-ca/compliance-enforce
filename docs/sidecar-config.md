<!-- written-by: writer-haiku | model: haiku -->

# Sidecar Configuration Reference

## Environment Variables

Set these variables when running the container or pod. All are optional; defaults are production-safe.

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `COMPLIANCE_ENFORCE_HOST` | string | `0.0.0.0` | Server bind address. Set to `127.0.0.1` if running only on localhost (e.g., sidecar in same pod). |
| `COMPLIANCE_ENFORCE_PORT` | int | `8888` | Server listen port. Must be unique per host or pod. |
| `COMPLIANCE_ENFORCE_SOURCE_URL` | string | `https://github.com/arkoinc-ca/compliance-enforce` | AGPL §13 source disclosure URL. Returned in the `Source` response header on all endpoints. **Never remove or suppress this header.** If you fork and modify the code, update to your own repository URL. |
| `COMPLIANCE_ENFORCE_STATE_BACKEND` | string | `memory` | State storage backend. Options: `memory` (v0.1 only; in-memory, lost on restart), `postgres` (Phase 5.11; not yet implemented), `redis` (Phase 5.11; not yet implemented). Raises `NotImplementedError` if set to unimplemented backend. |
| `COMPLIANCE_ENFORCE_LOG` | string | `text` | Log format. Options: `text` (human-readable stdout), `json` (structured JSON to stdout). Use `json` with log aggregation systems (e.g., ELK, Splunk). |

### Example configurations

**Sidecar with JSON logging:**

```bash
docker run -p 8888:8888 \
  -e COMPLIANCE_ENFORCE_LOG=json \
  compliance-enforce:0.0.1
```

**Localhost-only binding:**

```bash
docker run -p 8888:8888 \
  -e COMPLIANCE_ENFORCE_HOST=127.0.0.1 \
  compliance-enforce:0.0.1
```

**Custom port:**

```bash
docker run -p 9000:9000 \
  -e COMPLIANCE_ENFORCE_PORT=9000 \
  compliance-enforce:0.0.1
```

**Kubernetes environment (from secrets):**

```yaml
env:
  - name: COMPLIANCE_ENFORCE_LOG
    value: "json"
  - name: COMPLIANCE_ENFORCE_STATE_BACKEND
    value: "memory"
  - name: COMPLIANCE_ENFORCE_SOURCE_URL
    valueFrom:
      configMapKeyRef:
        name: compliance-enforce-config
        key: source_url
```

## Optional Pip Extras

The `compliance-enforce` package supports optional features via pip extras. The Docker image accepts them via `--build-arg INCLUDE_PII`.

| Extra | Dependencies | Size Impact | Use Case |
|-------|--------------|-------------|----------|
| `[pii]` | `presidio-analyzer`, `presidio-anonymizer`, `spacy` + en_core_web_md model | +600 MB (mostly NLP models) | Enable `/v1/scrub-pii` endpoint. Without it, the endpoint returns 503 (Service Unavailable) with message "PII extra not installed". |
| `[bias]` | `fairlearn` | +50 MB | Enable `/v1/bias/four-fifths` endpoint. Without it, returns 503. (Default: installed in v0.1) |

### Building with extras

```bash
# Include PII detection
docker build -t compliance-enforce:0.0.1 --build-arg INCLUDE_PII=true .

# Install from PyPI with extras
pip install compliance-enforce[pii,bias]

# Using uv
uv add compliance-enforce[pii,bias]
```

### Runtime behavior

If an endpoint's extra is not installed:

- **POST** / **GET** request → **503 Service Unavailable**
- Response body: `{"detail": "PII extra not installed"}`

Check `/v1/info` to see which extras are available at runtime:

```bash
curl http://localhost:8888/v1/info
{
  "name": "compliance-enforce",
  "version": "0.0.1",
  "description": "...",
  "source_url": "https://github.com/arkoinc-ca/compliance-enforce",
  "license": "AGPL-3.0-or-later",
  "extras_installed": ["bias"]  # [pii] not present if not built with --build-arg
}
```

## AGPL §13: Source Link Obligation

Every HTTP response includes the header:

```
Source: <value of COMPLIANCE_ENFORCE_SOURCE_URL>
```

This is **mandatory** and **non-negotiable**. It satisfies the AGPL §13 requirement to disclose the corresponding source code URL for network-use scenarios.

### Rules

- **Never remove the header.** Code that comments out or conditionally suppresses `Source` violates the license and will be rejected in PR review.
- **If you fork:** Change `COMPLIANCE_ENFORCE_SOURCE_URL` to point to your modified source repository.
- **If you contribute back:** Leave the default URL.

Example with custom fork:

```bash
docker run -p 8888:8888 \
  -e COMPLIANCE_ENFORCE_SOURCE_URL=https://github.com/myorg/compliance-enforce-fork \
  compliance-enforce:0.0.1
```

## Operational Patterns

### Development

```bash
# Default settings; text logs
compliance-enforce

# or with uv
uv run compliance-enforce
```

### Docker local testing

```bash
docker build -t compliance-enforce:dev .
docker run -it -p 8888:8888 \
  -e COMPLIANCE_ENFORCE_LOG=json \
  compliance-enforce:dev
```

### Kubernetes sidecar

```yaml
env:
  - name: COMPLIANCE_ENFORCE_HOST
    value: "127.0.0.1"
  - name: COMPLIANCE_ENFORCE_PORT
    value: "8888"
  - name: COMPLIANCE_ENFORCE_LOG
    value: "json"
  - name: COMPLIANCE_ENFORCE_STATE_BACKEND
    value: "memory"
```

### Production Kubernetes (Phase 5.11+)

When PostgreSQL state backend is implemented:

```yaml
env:
  - name: COMPLIANCE_ENFORCE_STATE_BACKEND
    value: "postgres"
  - name: DATABASE_URL
    valueFrom:
      secretKeyRef:
        name: compliance-enforce-secrets
        key: database_url
```

## Monitoring and Observability

### Metrics endpoint

Prometheus metrics available at `GET /metrics`:

```
compliance_enforce_requests_total{method,path,status}
compliance_enforce_request_duration_seconds{path}
```

### Logging

- **Text format** (default): Human-readable lines to stdout
- **JSON format** (recommended for production): Structured events with context

Example JSON log line:

```json
{
  "event": "audit_event_recorded",
  "event_id": "evt_123abc",
  "actor": "user_456",
  "action": "data_access",
  "status": "success",
  "timestamp": "2026-05-09T12:34:56.789Z"
}
```

Set `COMPLIANCE_ENFORCE_LOG=json` to enable. Pipe to log aggregator (ELK, Splunk, Datadog, etc.).

### Health checks

```bash
# Liveness
curl -f http://localhost:8888/healthz

# Info
curl -f http://localhost:8888/v1/info
```

## Next Steps

- See **sidecar-deployment.md** for Docker/Kubernetes deployment patterns
- See **integration-guide.md** for calling endpoints from your application
- Check the OpenAPI spec at `openapi.json` for request/response schemas
