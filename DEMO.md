# compliance-enforce — Public Demo

<!-- written-by: writer-haiku | model: haiku -->

## What this demo shows

A live, stateless instance of **compliance-enforce** — the runtime sidecar for
PII scrubbing, Data Subject Requests (DSR), consent management, retention
checking, and bias evaluation.

Explore the interactive API docs at `/docs` or the raw schema at `/openapi.json`.

## What is disabled and why

| Feature | Status | Reason |
|---|---|---|
| `/v1/policy/evaluate` | Disabled (HTTP 503) | Requires the OPA binary, which is not available in the Vercel serverless runtime. |
| Presidio PII engine | Degraded (regex only) | The `presidio-analyzer` and `presidio-anonymizer` packages are not installed in the demo bundle to stay within Vercel's 250 MB function limit. PII scrubbing still works via regex fallback. |
| Persistent state | Not available | Each cold invocation starts with a fresh in-memory state backend. DSR records, consent receipts, and audit logs created in one request do not survive to the next. |

Check `/demo-info` for a machine-readable summary of active limitations.

## Running the full stack (self-hosted)

The production deployment uses the Helm chart at `helm/compliance-enforce/`.

```bash
helm install compliance-enforce ./helm/compliance-enforce \
  --set image.tag=<version> \
  --set config.stateBackend=redis \
  --set opa.enabled=true
```

Full installation instructions: `docs/deployment.md`.

## AGPL §13 — Source code

This service is licensed under the **GNU Affero General Public License v3.0 or
later (AGPL-3.0-or-later)**.  Network use triggers the source-disclosure
obligation under AGPL §13.

Source code: <https://github.com/arkoinc-ca/compliance-enforce>

Every response from this service includes the header:

```
Source: https://github.com/arkoinc-ca/compliance-enforce
```
