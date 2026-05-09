package ca.arkoinc.compliance_enforce.models;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

/** Response from {@code POST /v1/audit/event}. */
@JsonIgnoreProperties(ignoreUnknown = true)
public record AuditEventResponse(
    @JsonProperty("event_id") String eventId,
    @JsonProperty("received_at") String receivedAt
) {}
