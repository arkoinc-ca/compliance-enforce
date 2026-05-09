# @arkoinc/compliance-enforce — TypeScript SDK

Thin TypeScript client for the [compliance-enforce](https://github.com/arkoinc-ca/compliance-enforce) sidecar service.
Uses native `fetch` — zero runtime dependencies.

## Install

```bash
npm install @arkoinc/compliance-enforce
```

## Usage

```typescript
import { ComplianceEnforceClient } from "@arkoinc/compliance-enforce";

// Optional: pass apiKey to attach Authorization: Bearer <key> on every request.
const client = new ComplianceEnforceClient({
  baseUrl: "http://localhost:8888",
  apiKey: undefined,
});

// Liveness check
const health = await client.healthz();
console.log(`status=${health.status} version=${health.version}`);

// Record an audit event
const evt = await client.auditEvent({
  actor: "service-account@example.com",
  action: "read",
  resource: "patient_record",
  outcome: "success",
  resource_id: "rec-123",
});
console.log(`event_id=${evt.event_id}`);
```

## AGPL §13 Source header

The server returns a `Source: https://github.com/arkoinc-ca/compliance-enforce` header
on every response. Callers **SHOULD** log or preserve this header to honour the
open-source attribution obligation when running a modified fork.

## Authentication

Pass `apiKey: "<token>"` in the constructor options to attach `Authorization: Bearer token`
to every request. The v0 server does not enforce authentication; the SDK shape is
future-ready for when it does.

## Build

```bash
npm install
npm run build       # tsc — outputs to dist/
npm run typecheck   # tsc --noEmit
npm run test        # vitest run
```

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
