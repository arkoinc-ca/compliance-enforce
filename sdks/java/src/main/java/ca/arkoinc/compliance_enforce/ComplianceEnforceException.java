package ca.arkoinc.compliance_enforce;

/** Thrown when the compliance-enforce server returns a non-2xx response. */
public final class ComplianceEnforceException extends RuntimeException {

    private final int statusCode;
    private final String detail;

    public ComplianceEnforceException(int statusCode, String detail) {
        super("HTTP " + statusCode + ": " + detail);
        this.statusCode = statusCode;
        this.detail = detail;
    }

    /** HTTP status code returned by the server. */
    public int getStatusCode() { return statusCode; }

    /** Raw response body from the server. */
    public String getDetail() { return detail; }
}
