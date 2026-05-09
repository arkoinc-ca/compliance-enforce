<!-- written-by: writer-haiku | model: haiku -->

# Integration Guide

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│ Your Application (FastAPI, Django, Express, gRPC, etc.)     │
│                                                              │
│  - User signup/login → consent-receipt                       │
│  - Data access → scrub-pii, audit-event                     │
│  - Daily cron → retention-check                             │
│  - Subject request → dsr/intake → dsr/dispatch → dsr/fulfill│
│                                                              │
│ ┌──────────────────────────────────────────────────────────┐│
│ │ compliance-enforce sidecar (port 8888)                   ││
│ │                                                           ││
│ │ POST /v1/scrub-pii           → Presidio + anonymizer    ││
│ │ POST /v1/audit/event         → structlog                ││
│ │ POST /v1/consent/receipt      → in-memory state         ││
│ │ GET  /v1/consent/status       → lookup receipt          ││
│ │ POST /v1/dsr/intake           → create DSR request      ││
│ │ POST /v1/dsr/dispatch         → notify downstream       ││
│ │ POST /v1/dsr/fulfill          → complete DSR            ││
│ │ GET  /v1/dsr/{request_id}     → query DSR status        ││
│ │ POST /v1/retention/check      → check data expiry       ││
│ │ POST /v1/bias/four-fifths      → EEOC adverse impact    ││
│ │ POST /v1/policy/evaluate      → OPA/Rego evaluation     ││
│ │                                                           ││
│ │ GET  /healthz                → liveness/readiness       ││
│ │ GET  /v1/info                → version, extras, config  ││
│ │ GET  /metrics                → Prometheus metrics        ││
│ └──────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────┘
```

## Choosing an SDK

| Language | Package | Delivery | Notes |
|----------|---------|----------|-------|
| Python | `compliance-enforce` | PyPI | Async HTTP client; Pydantic models; type stubs |
| .NET | `ComplianceEnforce` | NuGet | Sync/async; Newtonsoft.Json; .NET Standard 2.0+ |
| Go | `github.com/arkoinc-ca/compliance-enforce-go` | go.mod | Idiomatic http.Client; structs with `json` tags |
| Java | `ca.arkoinc:compliance-enforce` | Maven Central | Retrofit2; Jackson; Java 11+ |
| TypeScript | `@arkoinc/compliance-enforce` | npm | Fetch API; TypeScript 4.5+; ESM and CJS |
| Raw HTTP | — | — | Use `curl`, `httpx`, `requests`, etc. directly |

If your language is not listed, use raw HTTP with `curl` or your HTTP client. The API is standard JSON/REST.

## The 9 Endpoints

| Method | Path | Latency Target | When to Call | v0.1 State |
|--------|------|-----------------|--------------|-----------|
| POST | `/v1/scrub-pii` | <50 ms | User input validation, sensitive field scrubbing | Ready (requires `[pii]` extra) |
| POST | `/v1/audit/event` | <10 ms | After every state change (login, update, delete) | Ready |
| POST | `/v1/dsr/intake` | <20 ms | Begin DSR (GDPR right-to-access, right-to-delete, etc.) | Ready |
| POST | `/v1/dsr/dispatch` | <20 ms | Notify downstream systems about DSR | Ready |
| POST | `/v1/dsr/fulfill` | <20 ms | Mark DSR complete (fulfilled or rejected) | Ready |
| GET | `/v1/dsr/{request_id}` | <10 ms | Query DSR status (polling or webhook callback) | Ready |
| POST | `/v1/consent/receipt` | <10 ms | Record user consent decision (e.g., on signup) | Ready |
| GET | `/v1/consent/status` | <10 ms | Check if user consented to a purpose | Ready |
| POST | `/v1/retention/check` | <10 ms | Daily cron: purge records past retention window | Ready |
| POST | `/v1/bias/four-fifths` | <20 ms | Hiring/admissions pipeline: EEOC adverse impact | Ready (default) |
| POST | `/v1/policy/evaluate` | <100 ms | Custom policy checks (requires OPA binary on PATH) | Ready (503 if no OPA) |

## Common Integration Flows

### 1. Scrub PII on user input

```python
import httpx
from compliance_enforce import Client

# Initialization
client = Client(base_url="http://localhost:8888")

# In your request handler
async def create_comment(user_id: str, text: str):
    # Detect and redact PII
    response = await client.scrub_pii(
        text=text,
        language="en",
        entities=["PERSON", "PHONE_NUMBER", "EMAIL"],
        anonymizer="redact"
    )
    
    # Store scrubbed text
    safe_text = response.scrubbed
    findings = response.findings  # [{"entity_type": "EMAIL", "start": 5, "end": 20, ...}]
    
    await db.comments.create(user_id=user_id, text=safe_text)
    
    # Log the scrubbing
    await client.audit_event(
        actor=user_id,
        action="comment_created",
        resource="comment",
        outcome="success",
        metadata={"pii_entities_found": len(findings)}
    )
```

### 2. Audit every state change

```python
async def update_user_email(user_id: str, new_email: str):
    old_email = await db.users.get_field(user_id, "email")
    await db.users.update(user_id, email=new_email)
    
    # Audit the change
    await client.audit_event(
        actor="admin_123",
        action="user_email_updated",
        resource="user",
        resource_id=user_id,
        outcome="success",
        metadata={
            "old_email": old_email,
            "new_email": new_email
        }
    )
```

### 3. Consent receipt on signup

```python
async def signup(email: str, password: str, marketing_opt_in: bool):
    user_id = await db.users.create(email=email, hashed_password=hash(password))
    
    # Record consent decision
    if marketing_opt_in:
        receipt = await client.consent_receipt(
            subject_id=user_id,
            purpose="marketing_communications",
            consent_given=True,
            proof_text="Explicit checkbox checked at signup",
            jurisdiction="US"
        )
        print(f"Consent receipt: {receipt.receipt_id}")
    
    return {"user_id": user_id}
```

### 4. DSR intake → dispatch → fulfill lifecycle

```python
# User submits a right-to-delete request
async def submit_deletion_request(user_id: str, jurisdiction: str):
    # Intake: create the request
    dsr = await client.dsr_intake(
        subject_id=user_id,
        request_type="deletion",
        jurisdiction=jurisdiction
    )
    request_id = dsr.request_id
    print(f"DSR {request_id} received, deadline: {dsr.deadline_at}")
    
    # Save to background job queue
    await queue.enqueue("process_deletion_dsr", request_id)
    return request_id


# In background worker
async def process_deletion_dsr(request_id: str):
    # Get current status
    dsr = await client.get_dsr(request_id)
    print(f"Status: {dsr.status}")
    
    if dsr.status != "received":
        return  # Already processed
    
    # Dispatch: notify downstream systems
    await client.dsr_dispatch(
        request_id=request_id,
        downstream_systems=["analytics", "email_service", "backup_vault"]
    )
    print(f"Dispatched to {len(dsr.downstream_systems)} systems")
    
    # Wait for completion (in real system: wait for callbacks)
    await asyncio.sleep(5)
    
    # Fulfill: mark complete
    dsr = await client.dsr_fulfill(
        request_id=request_id,
        outcome="fulfilled",
        notes="User data deleted from all systems"
    )
    print(f"DSR fulfilled at {dsr.fulfilled_at}")
```

### 5. Daily retention check

```python
# Scheduled cron job (e.g., Celery beat)
@periodic_task(run_every=timedelta(days=1))
async def purge_expired_records():
    records = await db.events.get_all()
    
    for record in records:
        # Check if record should be deleted
        check_result = await client.retention_check(
            data_class=record.category,
            created_at=record.created_at,
            jurisdiction=record.jurisdiction,
            policy_days=None  # Use default policy for jurisdiction
        )
        
        if check_result.expired:
            await db.events.delete(record.id)
            await client.audit_event(
                actor="system",
                action="record_purged",
                resource="event",
                resource_id=record.id,
                outcome="success",
                metadata={
                    "days_retained": check_result.policy_days,
                    "expires_at": str(check_result.expires_at)
                }
            )
```

### 6. EEOC four-fifths check (hiring flow)

```python
async def evaluate_hiring_bias(candidates: List[Dict]):
    """Check if selection rates pass EEOC adverse impact test."""
    groups = []
    for group_name in ["underrepresented", "majority"]:
        candidates_in_group = [c for c in candidates if c.group == group_name]
        selected = sum(1 for c in candidates_in_group if c.selected)
        
        groups.append({
            "label": group_name,
            "selected": selected,
            "total": len(candidates_in_group)
        })
    
    result = await client.four_fifths_check(groups=groups)
    
    if result.passes:
        print(f"✓ Selection passes four-fifths test (ratio: {result.ratio:.2f})")
    else:
        print(f"✗ Possible adverse impact detected (ratio: {result.ratio:.2f})")
        print(f"  Reference group: {result.reference_group}")
        print(f"  Rates: {result.rates}")
```

## Error Handling

All endpoints return standard HTTP status codes:

| Code | Meaning | Action |
|------|---------|--------|
| 200 | Success | Proceed normally |
| 201 | Created | Resource created; check response body |
| 400 | Bad request | Validation error; check `detail` field for issue |
| 422 | Unprocessable entity | Invalid request schema; re-read docs and OpenAPI spec |
| 503 | Service unavailable | Required extra not installed (e.g., `[pii]`), or OPA not found |
| 502 | Bad gateway | Downstream service failed (e.g., OPA subprocess crashed) |

### Typical response body

```json
{
  "detail": "PII extra not installed. Install with: pip install compliance-enforce[pii]"
}
```

Or validation error:

```json
{
  "detail": [
    {
      "loc": ["body", "text"],
      "msg": "field required",
      "type": "value_error.missing"
    }
  ]
}
```

## Failure Modes and Mitigation

### Sidecar is down

**Options:**

- **Fail-closed** (safer): Block the operation; return error to user
  ```python
  except httpx.ConnectError:
      return {"error": "Service unavailable; please retry"}
  ```

- **Fail-open** (user-friendly): Log the failure and proceed without compliance check
  ```python
  try:
      response = await client.scrub_pii(text=text)
  except httpx.ConnectError:
      logger.error("Compliance sidecar unavailable", exc_info=True)
      response = ScrubPiiResponse(scrubbed=text, findings=[])  # Pass through
  ```

**Recommendation**: Fail-closed for `/v1/policy/evaluate` (security-critical); fail-open + log for `/v1/audit/event` (audit trails).

### OPA binary not found

**Symptom:** POST to `/v1/policy/evaluate` returns 503

**Cause:** `OPA_BINARY` environment variable not set, or binary not on PATH

**Fix:** Install OPA and set `OPA_BINARY=/path/to/opa` before running the sidecar

```bash
# macOS
brew install opa

# Linux
curl -L https://openpolicyagent.org/downloads/v0.56.0/opa_linux_amd64 -o /usr/local/bin/opa
chmod +x /usr/local/bin/opa

# Set env var
export OPA_BINARY=/usr/local/bin/opa
docker run -e OPA_BINARY=/usr/local/bin/opa compliance-enforce:0.0.1
```

### PII extra not installed

**Symptom:** POST to `/v1/scrub-pii` returns 503 with message "PII extra not installed"

**Cause:** Docker image built without `--build-arg INCLUDE_PII=true`

**Fix:** Rebuild or use a different image tag

```bash
docker build -t compliance-enforce:with-pii --build-arg INCLUDE_PII=true .
docker run compliance-enforce:with-pii
```

Or install via pip:

```bash
pip install compliance-enforce[pii]
```

### State loss on restart

**Symptom:** DSR requests and consent receipts disappear after pod restarts

**Cause:** Default backend is `memory` (v0.1); state not persisted

**Workaround (v0.1)**: Use sidecar only for stateless operations (scrubbing, auditing, policy checks). Store DSRs and consents in your own database and sync with the sidecar state via `/v1/dsr/intake` and `/v1/consent/receipt`.

**Fix (Phase 5.11+)**: Use PostgreSQL or Redis backend:

```bash
export COMPLIANCE_ENFORCE_STATE_BACKEND=postgres
export DATABASE_URL=postgresql://user:pass@db:5432/enforce
docker run ... compliance-enforce:0.0.1
```

## SDKs: Basic Usage

### Python

```python
from compliance_enforce import Client

async with Client(base_url="http://localhost:8888") as client:
    response = await client.scrub_pii(
        text="Call me at (555) 123-4567",
        anonymizer="redact"
    )
    print(response.scrubbed)  # "Call me at [PHONE_NUMBER]"
```

### Go

```go
import "github.com/arkoinc-ca/compliance-enforce-go"

client := enforce.NewClient("http://localhost:8888")
resp, err := client.ScrubPII(ctx, &enforce.ScrubPIIRequest{
    Text: "Call me at (555) 123-4567",
})
```

### TypeScript

```typescript
import { Client } from "@arkoinc/compliance-enforce";

const client = new Client({ baseUrl: "http://localhost:8888" });
const response = await client.scrubPii({
  text: "Call me at (555) 123-4567",
});
console.log(response.scrubbed);
```

### Raw HTTP

```bash
curl -X POST http://localhost:8888/v1/scrub-pii \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Call me at (555) 123-4567",
    "anonymizer": "redact"
  }'
```

## Testing

### Unit test with mock

```python
import pytest
from unittest.mock import AsyncMock

@pytest.fixture
def mock_enforce_client():
    return AsyncMock()

@pytest.mark.asyncio
async def test_create_comment_scrubs_pii(mock_enforce_client):
    mock_enforce_client.scrub_pii.return_value = ScrubPiiResponse(
        scrubbed="Comment about [PERSON]",
        findings=[...]
    )
    
    # Test your code
    await create_comment(user_id="123", text="Comment about Alice")
    
    # Verify
    mock_enforce_client.scrub_pii.assert_called_once()
```

### Integration test with live sidecar

```python
import pytest
import docker

@pytest.fixture(scope="session")
def enforce_container():
    """Start compliance-enforce container for integration tests."""
    client = docker.from_env()
    container = client.containers.run(
        "compliance-enforce:0.0.1",
        ports={"8888/tcp": 8888},
        detach=True,
        remove=True
    )
    yield container
    container.stop()

@pytest.mark.asyncio
async def test_scrub_pii_integration(enforce_container):
    enforce_client = Client(base_url="http://localhost:8888")
    response = await enforce_client.scrub_pii(text="My number is 555-123-4567")
    assert "[PHONE_NUMBER]" in response.scrubbed
```

## Next Steps

- See **sidecar-deployment.md** for Docker/Kubernetes setup
- See **sidecar-config.md** for environment variables
- Read the OpenAPI spec (`openapi.json`) for full endpoint schemas
- Check the reference example in `examples/python-fastapi/` (Phase 5.19)
