"""Locust load-test harness for compliance-enforce.

Covers all 9 functional endpoints plus /healthz and /metrics.

Run instructions — see tests/load/README.md.

Task weights:
  - Endpoints without heavy dependencies (no Presidio/OPA): weight=10
  - scrub-pii (Presidio): weight=2  — may 503 in CI without [pii]
  - policy/evaluate (OPA): weight=2 — may 503 without OPA binary
"""

from __future__ import annotations

from locust import HttpUser, between, task


class EnforceUser(HttpUser):
    """Simulates a single concurrent client hitting compliance-enforce."""

    wait_time = between(0.05, 0.2)  # 50–200 ms between requests

    # ------------------------------------------------------------------
    # Lightweight endpoints (no optional deps)
    # ------------------------------------------------------------------

    @task(10)
    def health(self) -> None:
        self.client.get("/healthz", name="/healthz")

    @task(5)
    def metrics(self) -> None:
        self.client.get("/metrics", name="/metrics")

    @task(10)
    def audit_event(self) -> None:
        self.client.post(
            "/v1/audit/event",
            json={
                "actor": "load-test-user",
                "action": "data.read",
                "resource": "customer_record",
                "resource_id": "cust-001",
                "outcome": "success",
                "metadata": {"test": True},
            },
            name="/v1/audit/event",
        )

    @task(10)
    def dsr_intake(self) -> None:
        self.client.post(
            "/v1/dsr/intake",
            json={
                "subject_id": "subj-load-test",
                "request_type": "access",
                "jurisdiction": "CA-QC",
                "metadata": {},
            },
            name="/v1/dsr/intake",
        )

    @task(8)
    def consent_receipt(self) -> None:
        self.client.post(
            "/v1/consent/receipt",
            json={
                "subject_id": "subj-load-test",
                "purpose": "marketing",
                "consent_given": True,
                "proof_text": "User clicked Accept on cookie banner v3",
                "jurisdiction": "CA-QC",
                "expires_at": None,
            },
            name="/v1/consent/receipt",
        )

    @task(8)
    def consent_status(self) -> None:
        self.client.get(
            "/v1/consent/status?subject_id=subj-load-test&purpose=marketing",
            name="/v1/consent/status",
        )

    @task(10)
    def retention_check(self) -> None:
        self.client.post(
            "/v1/retention/check",
            json={
                "data_class": "pii",
                "created_at": "2020-01-01T00:00:00Z",
                "jurisdiction": "CA-QC",
            },
            name="/v1/retention/check",
        )

    @task(10)
    def bias_four_fifths(self) -> None:
        self.client.post(
            "/v1/bias/four-fifths",
            json={
                "groups": [
                    {"label": "group_a", "selected": 40, "total": 50},
                    {"label": "group_b", "selected": 30, "total": 50},
                ]
            },
            name="/v1/bias/four-fifths",
        )

    # ------------------------------------------------------------------
    # Heavy / optional-dep endpoints — lower weight; may 503 in dev
    # ------------------------------------------------------------------

    @task(2)
    def scrub_pii(self) -> None:
        """Requires [pii] extra (Presidio). Returns 503 if not installed."""
        self.client.post(
            "/v1/scrub-pii",
            json={
                "text": "Contact john.doe@example.com or call 416-555-0100.",
                "language": "en",
                "anonymizer": "redact",
            },
            name="/v1/scrub-pii",
        )

    @task(2)
    def policy_evaluate(self) -> None:
        """Requires OPA binary on PATH or OPA_BINARY env. Returns 503 if absent."""
        self.client.post(
            "/v1/policy/evaluate",
            json={
                "policy": "sample_allow",
                "input": {"user": "load-test", "action": "read"},
            },
            name="/v1/policy/evaluate",
        )

    # ------------------------------------------------------------------
    # DSR lifecycle (dispatch + fulfill, chained via on_start seed)
    # ------------------------------------------------------------------

    @task(4)
    def dsr_dispatch(self) -> None:
        """Dispatch requires an existing DSR id — use a stable seed id."""
        self.client.post(
            "/v1/dsr/dispatch",
            json={"request_id": "00000000-0000-0000-0000-000000000001"},
            name="/v1/dsr/dispatch",
        )

    @task(4)
    def dsr_fulfill(self) -> None:
        self.client.post(
            "/v1/dsr/fulfill",
            json={
                "request_id": "00000000-0000-0000-0000-000000000001",
                "outcome": "fulfilled",
                "notes": "Load test fulfillment",
            },
            name="/v1/dsr/fulfill",
        )
