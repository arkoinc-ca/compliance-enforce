namespace Arkoinc.ComplianceEnforce.Models;

/// <summary>Request body for POST /v1/audit/event.</summary>
public record AuditEventRequest(
    string Actor,
    string Action,
    string Resource,
    string Outcome,
    string? ResourceId = null,
    Dictionary<string, object>? Metadata = null
);

/// <summary>Response from POST /v1/audit/event.</summary>
public record AuditEventResponse(
    string EventId,
    string ReceivedAt
);

/// <summary>Response from GET /healthz.</summary>
public record HealthResponse(
    string Status,
    string Version
);
