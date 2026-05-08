# compliance-enforce — Dev Instructions

> **Language is TBD.** Check `decisions/0005-enforcer-language.md` (in the meta `compliance-toolkit` repo at the project root, not in this repo) before beginning any implementation work. That decision record is authored in Phase 5, Week 1. Do not write application code in this repo until it exists.

For general Python stack standards (uv, ruff, mypy strict, pytest, async patterns), see the parent meta-repo at `compliance-toolkit/.claude/CLAUDE.md`. If Go wins, Go standards will be documented in a separate `decisions/0005-*.md` appendix.

---

## AGPL §13 — source link requirement

Every HTTP and gRPC endpoint exposed by this service must return a response header:

```
Source: https://github.com/arkoinc-ca/compliance-enforce
```

This satisfies the AGPL §13 "corresponding source" disclosure obligation for network-use scenarios. Any PR that removes, comments out, or conditionally suppresses this header must be rejected. Operators who fork and modify the service must update this URL to point to their own source.

Implement the header as middleware applied to all routes, not per-endpoint.

---

## Testing — no mocked policy decisions

Integration tests must exercise real collaborators:

- **OPA/Rego:** Run actual OPA binary against real Rego policy files. Do not mock policy evaluation results.
- **Presidio:** Use the real Presidio analyzer and anonymizer against fixture strings. Tiny fixtures are fine; real execution is required.
- **Fairlearn:** Run actual Fairlearn metrics on small synthetic datasets.

Rationale: the correctness of policy evaluation and PII detection is the product. If these are mocked, the tests verify nothing meaningful.

---

## Logging

Use `structlog` for all log output (Python) or `zerolog` / `zap` (Go). Audit events are load-bearing — treat them as data, not debug output:

- Log at the event level, not the implementation level.
- Never log raw request bodies — they may contain PII.
- Emit structured JSON to stdout; let the operator configure the sink.

---

## Commands (Python path — confirm after language decision)

```bash
uv sync
uv run pytest
uv run ruff check .
uv run mypy .
```

<!-- written-by: builder-sonnet | model: sonnet -->
