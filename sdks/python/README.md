# compliance-enforce-sdk

Async Python client for the [compliance-enforce](https://github.com/arkoinc-ca/compliance-enforce) sidecar service.

## Install

```bash
pip install compliance-enforce-sdk
```

Requires Python 3.11+.

## Quick start

```python
import asyncio
from compliance_enforce_sdk import Client, BiasGroup

async def main() -> None:
    async with Client("http://localhost:8888") as client:
        # PII scrubbing
        result = await client.scrub_pii("My name is Alice and my email is alice@example.com")
        print(result.scrubbed)   # "My name is <PERSON> and my email is <EMAIL_ADDRESS>"

        # Audit logging
        ack = await client.audit_event(
            actor="service/my-app",
            action="user.login",
            resource="users",
            resource_id="usr_123",
            outcome="success",
        )
        print(ack.event_id)

        # Data Subject Request intake
        dsr = await client.dsr_intake(
            subject_id="usr_123",
            request_type="deletion",
            jurisdiction="CA-QC",
        )
        print(dsr.request_id, dsr.deadline_at)

        # Consent
        receipt = await client.consent_receipt(
            subject_id="usr_123",
            purpose="marketing",
            consent_given=True,
            proof_text="I agree to receive marketing emails.",
            jurisdiction="CA-QC",
        )
        print(receipt.receipt_id)

        # Retention check
        retention = await client.retention_check(
            data_class="pii",
            created_at="2020-01-01T00:00:00Z",
            jurisdiction="CA-QC",
        )
        print(retention.expired, retention.days_remaining)

        # Bias — EEOC four-fifths check
        bias = await client.bias_four_fifths([
            BiasGroup(label="GroupA", selected=80, total=100),
            BiasGroup(label="GroupB", selected=60, total=100),
        ])
        print(bias.passes, bias.ratio)

asyncio.run(main())
```

## Error handling

```python
from compliance_enforce_sdk import Client, ComplianceEnforceError

async with Client("http://localhost:8888") as client:
    try:
        decision = await client.policy_evaluate("my_policy", {"user": "alice"})
    except ComplianceEnforceError as exc:
        print(exc.status_code, exc.detail)
```

## Environment variables

| Variable | Default | Description |
|---|---|---|
| — | `http://localhost:8888` | Pass `base_url` to `Client(...)` |

## License

AGPL-3.0-or-later
