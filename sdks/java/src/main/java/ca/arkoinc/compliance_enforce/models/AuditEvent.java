package ca.arkoinc.compliance_enforce.models;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

import java.util.Map;

/**
 * Request body for {@code POST /v1/audit/event}.
 */
@JsonIgnoreProperties(ignoreUnknown = true)
public record AuditEventRequest(
    String actor,
    String action,
    String resource,
    String outcome,
    @JsonProperty("resource_id") String resourceId,
    Map<String, Object> metadata
) {
    /** Minimal constructor for required fields. */
    public AuditEventRequest(String actor, String action, String resource, String outcome) {
        this(actor, action, resource, outcome, null, Map.of());
    }
}
