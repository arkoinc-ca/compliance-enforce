# compliance-enforce Go SDK

Thin Go client for the [compliance-enforce](https://github.com/arkoinc-ca/compliance-enforce) sidecar service.

## Install

```bash
go get github.com/arkoinc-ca/compliance-enforce/sdks/go@v0.0.1
```

## Usage

```go
import (
    "context"
    "log"

    ce "github.com/arkoinc-ca/compliance-enforce/sdks/go"
)

func main() {
    // Optional: pass WithAPIKey to attach Authorization: Bearer <key>.
    client := ce.New("http://localhost:8888")

    ctx := context.Background()

    // Liveness check
    health, err := client.Healthz(ctx)
    if err != nil {
        log.Fatal(err)
    }
    log.Printf("status=%s version=%s", health.Status, health.Version)

    // Record an audit event
    resourceID := "rec-123"
    resp, err := client.AuditEvent(ctx, ce.AuditEventRequest{
        Actor:      "service-account@example.com",
        Action:     "read",
        Resource:   "patient_record",
        Outcome:    "success",
        ResourceID: &resourceID,
    })
    if err != nil {
        log.Fatal(err)
    }
    log.Printf("event_id=%s", resp.EventID)
}
```

## AGPL §13 Source header

The server returns a `Source: https://github.com/arkoinc-ca/compliance-enforce` header
on every response. Callers **SHOULD** log or preserve this header to honour the
open-source attribution obligation when running a modified fork.

## Authentication

Pass `ce.WithAPIKey("token")` to `ce.New(...)` to attach `Authorization: Bearer token`
to every request. The v0 server does not enforce authentication; the SDK shape is
future-ready for when it does.

## Running tests

```bash
go test ./...
```

The test uses `net/http/httptest` — no live server required.

## Tests

Tests are added in **Phase 5.5** alongside full endpoint implementation.
The `client_test.go` contains one load-bearing healthz test for the scaffold.

## Status

| Endpoint | Status |
|---|---|
| `GET /healthz` | Implemented |
| `POST /v1/audit/event` | Implemented |
| `POST /v1/scrub-pii` | TODO(phase-5.5) |
| `POST /v1/dsr/intake` | TODO(phase-5.5) |
| `POST /v1/dsr/dispatch` | TODO(phase-5.5) |
| `POST /v1/dsr/fulfill` | TODO(phase-5.5) |
| `GET /v1/dsr/{id}` | TODO(phase-5.5) |
| `POST /v1/consent/receipt` | TODO(phase-5.5) |
| `GET /v1/consent/status` | TODO(phase-5.5) |
| `POST /v1/retention/check` | TODO(phase-5.5) |
| `POST /v1/bias/four-fifths` | TODO(phase-5.5) |
| `POST /v1/policy/evaluate` | TODO(phase-5.5) |
