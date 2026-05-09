package ca.arkoinc.compliance_enforce.models;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

/** Response from {@code GET /healthz}. */
@JsonIgnoreProperties(ignoreUnknown = true)
public record HealthResponse(
    String status,
    String version
) {}
