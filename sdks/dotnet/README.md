# Arkoinc.ComplianceEnforce — .NET SDK

Thin .NET 8 client for the [compliance-enforce](https://github.com/arkoinc-ca/compliance-enforce) sidecar service.

## Install

```bash
dotnet add package Arkoinc.ComplianceEnforce
```

Or from a local build:

```bash
dotnet pack sdks/dotnet/ComplianceEnforce.csproj -o ./nupkg
dotnet add package Arkoinc.ComplianceEnforce --source ./nupkg
```

## Usage

```csharp
using Arkoinc.ComplianceEnforce;
using Arkoinc.ComplianceEnforce.Models;

// Optional: pass apiKey to attach Authorization: Bearer <key> on every request.
await using var client = new ComplianceEnforceClient(
    baseUrl: "http://localhost:8888",
    apiKey: null
);

// Liveness check
var health = await client.HealthzAsync();
Console.WriteLine($"status={health.Status} version={health.Version}");

// Record an audit event
var evt = await client.AuditEventAsync(new AuditEventRequest(
    Actor: "service-account@example.com",
    Action: "read",
    Resource: "patient_record",
    Outcome: "success",
    ResourceId: "rec-123"
));
Console.WriteLine($"event_id={evt.EventId}");
```

## AGPL §13 Source header

The server returns a `Source: https://github.com/arkoinc-ca/compliance-enforce` header
on every response. Callers **SHOULD** log or preserve this header to honour the
open-source attribution obligation when running a modified fork.

## Authentication

Construct the client with `apiKey: "<token>"` to attach `Authorization: Bearer <token>`
to every request. The v0 server does not enforce authentication; the SDK shape is
future-ready for when it does.

## Building / packing

```bash
dotnet build sdks/dotnet/ComplianceEnforce.csproj
dotnet pack  sdks/dotnet/ComplianceEnforce.csproj -c Release -o ./nupkg
```

## Tests

Tests are added in **Phase 5.5** alongside full endpoint implementation.
Running `dotnet test` before Phase 5.5 will find no test projects — that is expected.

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
