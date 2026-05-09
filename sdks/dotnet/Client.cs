using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
using Arkoinc.ComplianceEnforce.Models;

namespace Arkoinc.ComplianceEnforce;

/// <summary>
/// Thin HTTP client for the compliance-enforce sidecar service.
///
/// The server returns an AGPL §13 <c>Source:</c> response header on every response.
/// Callers SHOULD log or preserve this header to satisfy open-source attribution obligations.
/// </summary>
public sealed class ComplianceEnforceClient : IDisposable
{
    private readonly HttpClient _http;
    private readonly bool _ownsHttp;

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
    };

    /// <summary>
    /// Create a client that manages its own <see cref="HttpClient"/>.
    /// </summary>
    /// <param name="baseUrl">Base URL of the sidecar service. Defaults to http://localhost:8888.</param>
    /// <param name="apiKey">Optional bearer token. If set, attached as <c>Authorization: Bearer &lt;key&gt;</c>.</param>
    /// <param name="timeout">Request timeout. Defaults to 10 seconds.</param>
    public ComplianceEnforceClient(
        string baseUrl = "http://localhost:8888",
        string? apiKey = null,
        TimeSpan? timeout = null)
    {
        var handler = new HttpClientHandler();
        _http = new HttpClient(handler)
        {
            BaseAddress = new Uri(baseUrl.TrimEnd('/') + "/"),
            Timeout = timeout ?? TimeSpan.FromSeconds(10),
        };
        if (apiKey is not null)
            _http.DefaultRequestHeaders.Authorization =
                new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", apiKey);
        _ownsHttp = true;
    }

    /// <summary>
    /// Create a client that wraps a caller-managed <see cref="HttpClient"/>.
    /// The <paramref name="httpClient"/> must already have <see cref="HttpClient.BaseAddress"/> set.
    /// </summary>
    public ComplianceEnforceClient(HttpClient httpClient)
    {
        _http = httpClient;
        _ownsHttp = false;
    }

    // -------------------------------------------------------------------------
    // Implemented endpoints
    // -------------------------------------------------------------------------

    /// <summary>GET /healthz — liveness check.</summary>
    /// <returns>Service status and version.</returns>
    public async Task<HealthResponse> HealthzAsync(CancellationToken ct = default)
    {
        var response = await _http.GetAsync("healthz", ct);
        await EnsureSuccessAsync(response);
        return await response.Content.ReadFromJsonAsync<HealthResponse>(JsonOptions, ct)
               ?? throw new ComplianceEnforceException(0, "Empty response body");
    }

    /// <summary>POST /v1/audit/event — record an audit event.</summary>
    /// <param name="request">Audit event payload.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>Assigned event ID and server receipt timestamp.</returns>
    public async Task<AuditEventResponse> AuditEventAsync(
        AuditEventRequest request,
        CancellationToken ct = default)
    {
        var response = await _http.PostAsJsonAsync("v1/audit/event", request, JsonOptions, ct);
        await EnsureSuccessAsync(response);
        return await response.Content.ReadFromJsonAsync<AuditEventResponse>(JsonOptions, ct)
               ?? throw new ComplianceEnforceException(0, "Empty response body");
    }

    // -------------------------------------------------------------------------
    // TODO(phase-5.5): remaining endpoints — implement alongside endpoint completion
    // -------------------------------------------------------------------------

    // TODO(phase-5.5): POST /v1/scrub-pii
    //   /// <summary>Detect and anonymize PII in the supplied text.</summary>
    //   /// <param name="request">ScrubPiiRequest { Text, Language?, Entities?, Anonymizer? }</param>
    //   /// <returns>ScrubPiiResponse { Scrubbed, Findings }</returns>
    //   /// curl: curl -X POST http://localhost:8888/v1/scrub-pii \
    //   ///        -H 'Content-Type: application/json' \
    //   ///        -d '{"text":"Call John at 555-1234","language":"en"}'
    //   public Task<ScrubPiiResponse> ScrubPiiAsync(ScrubPiiRequest request, CancellationToken ct = default)
    //       => throw new NotImplementedException();

    // TODO(phase-5.5): POST /v1/dsr/intake
    //   /// <summary>Intake a new data subject request.</summary>
    //   /// <param name="request">IntakeInput { SubjectId, RequestType, Jurisdiction, Metadata? }</param>
    //   /// <returns>DSRRequest (status=received)</returns>
    //   /// curl: curl -X POST http://localhost:8888/v1/dsr/intake \
    //   ///        -H 'Content-Type: application/json' \
    //   ///        -d '{"subject_id":"u1","request_type":"deletion","jurisdiction":"GDPR"}'
    //   public Task<DSRRequest> DsrIntakeAsync(IntakeInput request, CancellationToken ct = default)
    //       => throw new NotImplementedException();

    // TODO(phase-5.5): POST /v1/dsr/dispatch
    //   /// <summary>Dispatch a received DSR to downstream systems.</summary>
    //   /// <param name="request">DispatchInput { RequestId, DownstreamSystems }</param>
    //   /// <returns>DSRRequest (status=dispatched)</returns>
    //   /// curl: curl -X POST http://localhost:8888/v1/dsr/dispatch \
    //   ///        -H 'Content-Type: application/json' \
    //   ///        -d '{"request_id":"<id>","downstream_systems":["crm","datalake"]}'
    //   public Task<DSRRequest> DsrDispatchAsync(DispatchInput request, CancellationToken ct = default)
    //       => throw new NotImplementedException();

    // TODO(phase-5.5): POST /v1/dsr/fulfill
    //   /// <summary>Mark a DSR as fulfilled or rejected.</summary>
    //   /// <param name="request">FulfillInput { RequestId, Outcome, Notes? }</param>
    //   /// <returns>DSRRequest (status=fulfilled|rejected)</returns>
    //   /// curl: curl -X POST http://localhost:8888/v1/dsr/fulfill \
    //   ///        -H 'Content-Type: application/json' \
    //   ///        -d '{"request_id":"<id>","outcome":"fulfilled"}'
    //   public Task<DSRRequest> DsrFulfillAsync(FulfillInput request, CancellationToken ct = default)
    //       => throw new NotImplementedException();

    // TODO(phase-5.5): GET /v1/dsr/{request_id}
    //   /// <summary>Retrieve a DSR by ID.</summary>
    //   /// <param name="requestId">DSR request UUID.</param>
    //   /// <returns>DSRRequest</returns>
    //   /// curl: curl http://localhost:8888/v1/dsr/<request_id>
    //   public Task<DSRRequest> GetDsrAsync(string requestId, CancellationToken ct = default)
    //       => throw new NotImplementedException();

    // TODO(phase-5.5): POST /v1/consent/receipt
    //   /// <summary>Record a consent grant or withdrawal.</summary>
    //   /// <param name="request">ConsentReceiptRequest { SubjectId, Purpose, ConsentGiven, ExpiresAt?, ProofText, Jurisdiction }</param>
    //   /// <returns>ConsentReceipt</returns>
    //   /// curl: curl -X POST http://localhost:8888/v1/consent/receipt \
    //   ///        -H 'Content-Type: application/json' \
    //   ///        -d '{"subject_id":"u1","purpose":"marketing","consent_given":true,"proof_text":"...","jurisdiction":"GDPR"}'
    //   public Task<ConsentReceipt> ConsentReceiptAsync(ConsentReceiptRequest request, CancellationToken ct = default)
    //       => throw new NotImplementedException();

    // TODO(phase-5.5): GET /v1/consent/status?subject_id=&purpose=
    //   /// <summary>Return the latest consent receipt or structured absence.</summary>
    //   /// <param name="subjectId">Data subject identifier.</param>
    //   /// <param name="purpose">Consent purpose.</param>
    //   /// <returns>ConsentReceipt or ConsentAbsenceResponse</returns>
    //   /// curl: curl "http://localhost:8888/v1/consent/status?subject_id=u1&purpose=marketing"
    //   public Task<object> ConsentStatusAsync(string subjectId, string purpose, CancellationToken ct = default)
    //       => throw new NotImplementedException();

    // TODO(phase-5.5): POST /v1/retention/check
    //   /// <summary>Determine whether a data record has exceeded its retention period.</summary>
    //   /// <param name="request">RetentionCheckRequest { DataClass, CreatedAt, Jurisdiction, PolicyDays? }</param>
    //   /// <returns>RetentionCheckResponse { Expired, ExpiresAt, PolicyDays, DaysRemaining, Notes }</returns>
    //   /// curl: curl -X POST http://localhost:8888/v1/retention/check \
    //   ///        -H 'Content-Type: application/json' \
    //   ///        -d '{"data_class":"pii","created_at":"2023-01-01T00:00:00Z","jurisdiction":"GDPR"}'
    //   public Task<RetentionCheckResponse> RetentionCheckAsync(RetentionCheckRequest request, CancellationToken ct = default)
    //       => throw new NotImplementedException();

    // TODO(phase-5.5): POST /v1/bias/four-fifths
    //   /// <summary>Compute EEOC four-fifths adverse impact ratio across provided groups.</summary>
    //   /// <param name="request">FourFifthsRequest { Groups: [{ Label, Selected, Total }] }</param>
    //   /// <returns>FourFifthsResponse { Rates, MinRate, MaxRate, Ratio, Passes, ReferenceGroup }</returns>
    //   /// curl: curl -X POST http://localhost:8888/v1/bias/four-fifths \
    //   ///        -H 'Content-Type: application/json' \
    //   ///        -d '{"groups":[{"label":"A","selected":80,"total":100},{"label":"B","selected":40,"total":100}]}'
    //   public Task<FourFifthsResponse> BiasFourFifthsAsync(FourFifthsRequest request, CancellationToken ct = default)
    //       => throw new NotImplementedException();

    // TODO(phase-5.5): POST /v1/policy/evaluate
    //   /// <summary>Evaluate a registered Rego policy via OPA subprocess.</summary>
    //   /// <param name="request">PolicyEvaluateRequest { Policy, Input }</param>
    //   /// <returns>PolicyDecision { Decision, Reasons, Policy }</returns>
    //   /// curl: curl -X POST http://localhost:8888/v1/policy/evaluate \
    //   ///        -H 'Content-Type: application/json' \
    //   ///        -d '{"policy":"data_access","input":{"user":"alice","resource":"pii_table"}}'
    //   public Task<PolicyDecision> PolicyEvaluateAsync(PolicyEvaluateRequest request, CancellationToken ct = default)
    //       => throw new NotImplementedException();

    // -------------------------------------------------------------------------
    // Helpers
    // -------------------------------------------------------------------------

    private static async Task EnsureSuccessAsync(HttpResponseMessage response)
    {
        if (response.IsSuccessStatusCode) return;
        var body = await response.Content.ReadAsStringAsync();
        throw new ComplianceEnforceException((int)response.StatusCode, body);
    }

    /// <inheritdoc/>
    public void Dispose()
    {
        if (_ownsHttp) _http.Dispose();
    }
}

/// <summary>Thrown when the compliance-enforce server returns a non-2xx response.</summary>
public sealed class ComplianceEnforceException(int statusCode, string detail)
    : Exception($"HTTP {statusCode}: {detail}")
{
    /// <summary>HTTP status code returned by the server.</summary>
    public int StatusCode { get; } = statusCode;

    /// <summary>Raw response body from the server.</summary>
    public string Detail { get; } = detail;
}
