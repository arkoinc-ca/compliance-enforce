# compliance-enforce — Reference FastAPI Integration

This example shows the **sidecar pattern**: a FastAPI application calls the
compliance-enforce service for PII scrubbing, consent recording, and audit
logging before returning a response to its caller.

## Architecture

```
┌─────────────────────────────────────┐       ┌─────────────────────────────┐
│  Your FastAPI app  (port 8000)      │──────▶│  compliance-enforce sidecar │
│  POST /api/users                    │       │  (port 8888)                │
│    1. scrub_pii(bio)                │       │  /v1/scrub-pii              │
│    2. consent_receipt(...)          │       │  /v1/consent/receipt        │
│    3. audit_event(user.create)      │       │  /v1/audit/event            │
└─────────────────────────────────────┘       └─────────────────────────────┘
```

The SDK (`compliance-enforce-sdk`) manages the HTTP connection pool as a
single shared `Client` instance created in the FastAPI lifespan.

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `COMPLIANCE_ENFORCE_URL` | `http://localhost:8888` | URL of the sidecar |

## Run with Docker Compose

```bash
# From this directory
docker compose up --build
```

This starts:
- `enforce` — the compliance-enforce sidecar on port 8888
- `app` — this reference FastAPI app on port 8000

## Run without Docker (two terminals)

**Terminal 1 — sidecar:**
```bash
cd repos/compliance-enforce
uv run compliance-enforce
# listening on http://localhost:8888
```

**Terminal 2 — example app:**
```bash
cd repos/compliance-enforce/examples/python-fastapi
pip install -e ../../sdks/python
pip install fastapi uvicorn httpx
uvicorn app:app --port 8000 --reload
```

## Try it

```bash
curl -s -X POST http://localhost:8000/api/users \
  -H "Content-Type: application/json" \
  -H "X-Actor: demo-user" \
  -d '{
    "name": "Alice Smith",
    "email": "alice@example.com",
    "bio": "My name is Alice and I live in Montreal.",
    "jurisdiction": "CA-QC"
  }' | python -m json.tool
```

Expected response shape:

```json
{
  "user_id": "<uuid>",
  "name": "Alice Smith",
  "email": "alice@example.com",
  "scrubbed_bio": "My name is <PERSON> and I live in <LOCATION>.",
  "consent_receipt_id": "<uuid>",
  "audit_event_id": "<uuid>"
}
```

> **Note:** If Presidio is not installed on the sidecar, `scrubbed_bio` will
> contain the original text and a warning is logged. This is an intentional
> graceful-degradation behaviour so the example runs without the optional
> `[pii]` extra.
