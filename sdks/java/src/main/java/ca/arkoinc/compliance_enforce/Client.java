package ca.arkoinc.compliance_enforce;

import ca.arkoinc.compliance_enforce.models.AuditEventRequest;
import ca.arkoinc.compliance_enforce.models.AuditEventResponse;
import ca.arkoinc.compliance_enforce.models.HealthResponse;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

/**
 * Thin HTTP client for the compliance-enforce sidecar service.
 *
 * <p>The server returns an AGPL §13 {@code Source:} header on every response.
 * Callers <strong>SHOULD</strong> log or preserve this header to honour the
 * open-source attribution obligation when running a modified fork.
 *
 * <p>Usage:
 * <pre>{@code
 * var client = new ComplianceEnforceClient("http://localhost:8888", null);
 * var health = client.healthz();
 * System.out.println(health.status());
 * }</pre>
 */
public final class ComplianceEnforceClient implements AutoCloseable {

    private static final String DEFAULT_BASE_URL = "http://localhost:8888";
    private static final Duration DEFAULT_TIMEOUT = Duration.ofSeconds(10);

    private final String baseUrl;
    private final String apiKey;
    private final HttpClient http;
    private final ObjectMapper mapper;

    /**
     * @param baseUrl Base URL of the sidecar. {@code null} defaults to {@code http://localhost:8888}.
     * @param apiKey  Optional bearer token. If non-null, attached as {@code Authorization: Bearer <key>}.
     */
    public ComplianceEnforceClient(String baseUrl, String apiKey) {
        this.baseUrl = (baseUrl != null) ? baseUrl.stripTrailing() : DEFAULT_BASE_URL;
        this.apiKey = apiKey;
        this.http = HttpClient.newBuilder()
            .connectTimeout(DEFAULT_TIMEOUT)
            .build();
        this.mapper = new ObjectMapper()
            .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false)
            .setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
    }

    // -------------------------------------------------------------------------
    // Implemented endpoints
    // -------------------------------------------------------------------------

    /**
     * GET /healthz — liveness check.
     *
     * @return service status and version.
     * @throws ComplianceEnforceException on non-2xx response.
     * @throws IOException on serialization error.
     * @throws InterruptedException if the thread is interrupted.
     */
    public HealthResponse healthz() throws IOException, InterruptedException {
        var req = requestBuilder("/healthz").GET().build();
        return execute(req, HealthResponse.class);
    }

    /**
     * POST /v1/audit/event — record an audit event.
     *
     * @param request audit event payload.
     * @return assigned event ID and server receipt timestamp.
     * @throws ComplianceEnforceException on non-2xx response.
     * @throws IOException on serialization error.
     * @throws InterruptedException if the thread is interrupted.
     */
    public AuditEventResponse auditEvent(AuditEventRequest request)
        throws IOException, InterruptedException {
        var body = mapper.writeValueAsString(request);
        var req = requestBuilder("/v1/audit/event")
            .POST(HttpRequest.BodyPublishers.ofString(body))
            .header("Content-Type", "application/json")
            .build();
        return execute(req, AuditEventResponse.class);
    }

    // -------------------------------------------------------------------------
    // TODO(phase-5.5): remaining endpoints — implement alongside endpoint completion
    // -------------------------------------------------------------------------

    // TODO(phase-5.5): POST /v1/scrub-pii
    //   /** Detect and anonymize PII in the supplied text.
    //    *  curl: curl -X POST http://localhost:8888/v1/scrub-pii
    //    *         -H 'Content-Type: application/json'
    //    *         -d '{"text":"Call John at 555-1234","language":"en"}'
    //    */
    //   public ScrubPiiResponse scrubPii(ScrubPiiRequest request) { throw new UnsupportedOperationException(); }

    // TODO(phase-5.5): POST /v1/dsr/intake
    //   /** Intake a new data subject request.
    //    *  curl: curl -X POST http://localhost:8888/v1/dsr/intake
    //    *         -H 'Content-Type: application/json'
    //    *         -d '{"subject_id":"u1","request_type":"deletion","jurisdiction":"GDPR"}'
    //    */
    //   public DSRRequest dsrIntake(IntakeInput request) { throw new UnsupportedOperationException(); }

    // TODO(phase-5.5): POST /v1/dsr/dispatch
    //   /** Dispatch a received DSR to downstream systems.
    //    *  curl: curl -X POST http://localhost:8888/v1/dsr/dispatch
    //    *         -H 'Content-Type: application/json'
    //    *         -d '{"request_id":"<id>","downstream_systems":["crm","datalake"]}'
    //    */
    //   public DSRRequest dsrDispatch(DispatchInput request) { throw new UnsupportedOperationException(); }

    // TODO(phase-5.5): POST /v1/dsr/fulfill
    //   /** Mark a DSR as fulfilled or rejected.
    //    *  curl: curl -X POST http://localhost:8888/v1/dsr/fulfill
    //    *         -H 'Content-Type: application/json'
    //    *         -d '{"request_id":"<id>","outcome":"fulfilled"}'
    //    */
    //   public DSRRequest dsrFulfill(FulfillInput request) { throw new UnsupportedOperationException(); }

    // TODO(phase-5.5): GET /v1/dsr/{request_id}
    //   /** Retrieve a DSR by ID.
    //    *  curl: curl http://localhost:8888/v1/dsr/<request_id>
    //    */
    //   public DSRRequest getDsr(String requestId) { throw new UnsupportedOperationException(); }

    // TODO(phase-5.5): POST /v1/consent/receipt
    //   /** Record a consent grant or withdrawal.
    //    *  curl: curl -X POST http://localhost:8888/v1/consent/receipt
    //    *         -H 'Content-Type: application/json'
    //    *         -d '{"subject_id":"u1","purpose":"marketing","consent_given":true,"proof_text":"...","jurisdiction":"GDPR"}'
    //    */
    //   public ConsentReceipt consentReceipt(ConsentReceiptRequest request) { throw new UnsupportedOperationException(); }

    // TODO(phase-5.5): GET /v1/consent/status?subject_id=&purpose=
    //   /** Return the latest consent receipt or structured absence.
    //    *  curl: curl "http://localhost:8888/v1/consent/status?subject_id=u1&purpose=marketing"
    //    */
    //   public Object consentStatus(String subjectId, String purpose) { throw new UnsupportedOperationException(); }

    // TODO(phase-5.5): POST /v1/retention/check
    //   /** Determine whether a data record has exceeded its retention period.
    //    *  curl: curl -X POST http://localhost:8888/v1/retention/check
    //    *         -H 'Content-Type: application/json'
    //    *         -d '{"data_class":"pii","created_at":"2023-01-01T00:00:00Z","jurisdiction":"GDPR"}'
    //    */
    //   public RetentionCheckResponse retentionCheck(RetentionCheckRequest request) { throw new UnsupportedOperationException(); }

    // TODO(phase-5.5): POST /v1/bias/four-fifths
    //   /** Compute EEOC four-fifths adverse impact ratio across provided groups.
    //    *  curl: curl -X POST http://localhost:8888/v1/bias/four-fifths
    //    *         -H 'Content-Type: application/json'
    //    *         -d '{"groups":[{"label":"A","selected":80,"total":100},{"label":"B","selected":40,"total":100}]}'
    //    */
    //   public FourFifthsResponse biasFourFifths(FourFifthsRequest request) { throw new UnsupportedOperationException(); }

    // TODO(phase-5.5): POST /v1/policy/evaluate
    //   /** Evaluate a registered Rego policy via OPA subprocess.
    //    *  curl: curl -X POST http://localhost:8888/v1/policy/evaluate
    //    *         -H 'Content-Type: application/json'
    //    *         -d '{"policy":"data_access","input":{"user":"alice","resource":"pii_table"}}'
    //    */
    //   public PolicyDecision policyEvaluate(PolicyEvaluateRequest request) { throw new UnsupportedOperationException(); }

    // -------------------------------------------------------------------------
    // Internal helpers
    // -------------------------------------------------------------------------

    private HttpRequest.Builder requestBuilder(String path) {
        var builder = HttpRequest.newBuilder()
            .uri(URI.create(baseUrl + path))
            .timeout(DEFAULT_TIMEOUT)
            .header("Accept", "application/json");
        if (apiKey != null) {
            builder.header("Authorization", "Bearer " + apiKey);
        }
        return builder;
    }

    private <T> T execute(HttpRequest req, Class<T> responseType)
        throws IOException, InterruptedException {
        var response = http.send(req, HttpResponse.BodyHandlers.ofString());
        // Callers SHOULD log the Source header to preserve AGPL §13 attribution:
        // var source = response.headers().firstValue("Source");
        if (response.statusCode() < 200 || response.statusCode() >= 300) {
            throw new ComplianceEnforceException(response.statusCode(), response.body());
        }
        return mapper.readValue(response.body(), responseType);
    }

    @Override
    public void close() {
        // HttpClient is managed by the JVM; nothing to release in Java 17.
    }
}
