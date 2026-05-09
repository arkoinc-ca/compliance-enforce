# Load Test — compliance-enforce

<!-- written-by: writer-haiku | model: haiku -->

## Prerequisites

Install dev dependencies (includes `locust`):

```bash
uv sync --extra dev
```

The target service must be running:

```bash
compliance-enforce          # uses COMPLIANCE_ENFORCE_HOST / PORT env vars
# or
uvicorn compliance_enforce.main:app --host 0.0.0.0 --port 8888
```

## Running the load test

### Headless (CI / scripted)

```bash
locust \
  -f tests/load/locustfile.py \
  --host http://localhost:8888 \
  --users 50 \
  --spawn-rate 5 \
  --run-time 60s \
  --headless \
  --csv=results
```

This writes three CSV files: `results_stats.csv`, `results_stats_history.csv`, `results_failures.csv`.

### Interactive (web UI)

```bash
locust -f tests/load/locustfile.py --host http://localhost:8888
```

Open http://localhost:8089 to configure users and spawn rate interactively.

## Interpreting results

The key column is **99%ile (ms)** in `results_stats.csv` (or the "p99" column in the Locust web UI).

| Column | Meaning |
|--------|---------|
| `Name` | Endpoint path |
| `50%ile` | Median response time (ms) |
| `95%ile` | 95th percentile response time (ms) |
| `99%ile` | **P99 — use this for G01 gate** |
| `Failures` | Non-2xx or connection errors |

## Acceptance gate G01

> All 9 endpoints return <100ms p99 latency under 50 concurrent users.

A run **passes G01** if every row in `results_stats.csv` (excluding `/metrics`, `/healthz`, and any 503 rows for `scrub-pii`/`policy/evaluate` where the optional dep is absent) shows `99%ile < 100`.

Capture the CSV as evidence: `evidence/load-test-YYYY-MM.csv`.

### Notes on optional endpoints

- `/v1/scrub-pii` — returns 503 if the `[pii]` extra is not installed. Exclude from latency gate if 503; include if installed.
- `/v1/policy/evaluate` — returns 503 if the OPA binary is absent. Exclude from latency gate if 503.

## Recommended staging configuration

- **Users:** 50 concurrent
- **Spawn rate:** 5 users/second (ramp over 10 s)
- **Run time:** 300 s (5 min) for steady-state p99 measurement
- **Host:** staging URL (not production)

For G01 evidence, run at least 5 minutes at steady state (all 50 users active).
