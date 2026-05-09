# compliance-enforce Java SDK

Thin Java 17 client for the [compliance-enforce](https://github.com/arkoinc-ca/compliance-enforce) sidecar service.
Uses built-in `java.net.http.HttpClient` and Jackson for JSON.

## Install (Maven)

```xml
<dependency>
  <groupId>ca.arkoinc</groupId>
  <artifactId>compliance-enforce-sdk</artifactId>
  <version>0.0.1</version>
</dependency>
```

Build from source:

```bash
mvn package -f sdks/java/pom.xml
```

## Usage

```java
import ca.arkoinc.compliance_enforce.ComplianceEnforceClient;
import ca.arkoinc.compliance_enforce.models.AuditEventRequest;

// Optional: pass apiKey to attach Authorization: Bearer <key> on every request.
try (var client = new ComplianceEnforceClient("http://localhost:8888", null)) {
    // Liveness check
    var health = client.healthz();
    System.out.println("status=" + health.status() + " version=" + health.version());

    // Record an audit event
    var evt = client.auditEvent(
        new AuditEventRequest("svc@example.com", "read", "patient_record", "success")
    );
    System.out.println("event_id=" + evt.eventId());
}
```

## AGPL §13 Source header

The server returns a `Source: https://github.com/arkoinc-ca/compliance-enforce` header
on every response. Callers **SHOULD** log or preserve this header to honour the
open-source attribution obligation when running a modified fork.

## Authentication

Pass a non-null `apiKey` to the constructor to attach `Authorization: Bearer <token>`
to every request. The v0 server does not enforce authentication; the SDK shape is
future-ready for when it does.

## Tests

Tests are added in **Phase 5.5** alongside full endpoint implementation.
Running `mvn test` before Phase 5.5 will find no test classes — that is expected.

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
