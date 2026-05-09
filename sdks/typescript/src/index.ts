/**
 * @arkoinc/compliance-enforce
 *
 * Thin TypeScript client for the compliance-enforce sidecar service.
 *
 * The server returns an AGPL §13 `Source:` header on every response.
 * Callers SHOULD log or preserve this header to honour the open-source
 * attribution obligation when running a modified fork.
 */

export type {
  AuditEventRequest,
  AuditEventResponse,
  BiasGroup,
  ClientOptions,
  ConsentAbsenceResponse,
  ConsentReceipt,
  ConsentReceiptRequest,
  DispatchInput,
  DSRRequest,
  Finding,
  FourFifthsRequest,
  FourFifthsResponse,
  FulfillInput,
  HealthResponse,
  IntakeInput,
  PolicyDecision,
  PolicyEvaluateRequest,
  RetentionCheckRequest,
  RetentionCheckResponse,
  ScrubPiiRequest,
  ScrubPiiResponse,
} from "./models.js";

import type {
  AuditEventRequest,
  AuditEventResponse,
  ClientOptions,
  ConsentAbsenceResponse,
  ConsentReceipt,
  ConsentReceiptRequest,
  DispatchInput,
  DSRRequest,
  FourFifthsRequest,
  FourFifthsResponse,
  FulfillInput,
  HealthResponse,
  IntakeInput,
  PolicyDecision,
  PolicyEvaluateRequest,
  RetentionCheckRequest,
  RetentionCheckResponse,
  ScrubPiiRequest,
  ScrubPiiResponse,
} from "./models.js";

const DEFAULT_BASE_URL = "http://localhost:8888";
const DEFAULT_TIMEOUT_MS = 10_000;

/** Thrown when the compliance-enforce server returns a non-2xx response. */
export class ComplianceEnforceError extends Error {
  constructor(
    public readonly statusCode: number,
    public readonly detail: string,
  ) {
    super(`HTTP ${statusCode}: ${detail}`);
    this.name = "ComplianceEnforceError";
  }
}

/**
 * Thin HTTP client for the compliance-enforce sidecar service.
 *
 * Uses the native `fetch` API — no extra runtime dependencies.
 */
export class ComplianceEnforceClient {
  private readonly baseUrl: string;
  private readonly apiKey: string | undefined;
  private readonly timeoutMs: number;

  constructor(options: ClientOptions = {}) {
    this.baseUrl = (options.baseUrl ?? DEFAULT_BASE_URL).replace(/\/$/, "");
    this.apiKey = options.apiKey;
    this.timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  }

  // ---------------------------------------------------------------------------
  // Implemented endpoints
  // ---------------------------------------------------------------------------

  /** GET /healthz — liveness check. */
  async healthz(): Promise<HealthResponse> {
    return this.get<HealthResponse>("/healthz");
  }

  /** POST /v1/audit/event — record an audit event. */
  async auditEvent(request: AuditEventRequest): Promise<AuditEventResponse> {
    return this.post<AuditEventResponse>("/v1/audit/event", request);
  }

  // ---------------------------------------------------------------------------
  // TODO(phase-5.5): remaining endpoints — implement alongside endpoint completion
  // ---------------------------------------------------------------------------

  /**
   * POST /v1/scrub-pii — detect and anonymize PII in text.
   * curl: curl -X POST http://localhost:8888/v1/scrub-pii \
   *        -H 'Content-Type: application/json' \
   *        -d '{"text":"Call John at 555-1234","language":"en"}'
   */
  async scrubPii(_request: ScrubPiiRequest): Promise<ScrubPiiResponse> {
    throw new Error("not implemented: scrubPii will be completed in phase-5.5");
  }

  /**
   * POST /v1/dsr/intake — intake a new data subject request.
   * curl: curl -X POST http://localhost:8888/v1/dsr/intake \
   *        -H 'Content-Type: application/json' \
   *        -d '{"subject_id":"u1","request_type":"deletion","jurisdiction":"GDPR"}'
   */
  async dsrIntake(_request: IntakeInput): Promise<DSRRequest> {
    throw new Error("not implemented: dsrIntake will be completed in phase-5.5");
  }

  /**
   * POST /v1/dsr/dispatch — dispatch a DSR to downstream systems.
   * curl: curl -X POST http://localhost:8888/v1/dsr/dispatch \
   *        -H 'Content-Type: application/json' \
   *        -d '{"request_id":"<id>","downstream_systems":["crm","datalake"]}'
   */
  async dsrDispatch(_request: DispatchInput): Promise<DSRRequest> {
    throw new Error("not implemented: dsrDispatch will be completed in phase-5.5");
  }

  /**
   * POST /v1/dsr/fulfill — mark a DSR as fulfilled or rejected.
   * curl: curl -X POST http://localhost:8888/v1/dsr/fulfill \
   *        -H 'Content-Type: application/json' \
   *        -d '{"request_id":"<id>","outcome":"fulfilled"}'
   */
  async dsrFulfill(_request: FulfillInput): Promise<DSRRequest> {
    throw new Error("not implemented: dsrFulfill will be completed in phase-5.5");
  }

  /**
   * GET /v1/dsr/{request_id} — retrieve a DSR by ID.
   * curl: curl http://localhost:8888/v1/dsr/<request_id>
   */
  async getDsr(_requestId: string): Promise<DSRRequest> {
    throw new Error("not implemented: getDsr will be completed in phase-5.5");
  }

  /**
   * POST /v1/consent/receipt — record a consent grant or withdrawal.
   * curl: curl -X POST http://localhost:8888/v1/consent/receipt \
   *        -H 'Content-Type: application/json' \
   *        -d '{"subject_id":"u1","purpose":"marketing","consent_given":true,"proof_text":"...","jurisdiction":"GDPR"}'
   */
  async consentReceipt(_request: ConsentReceiptRequest): Promise<ConsentReceipt> {
    throw new Error("not implemented: consentReceipt will be completed in phase-5.5");
  }

  /**
   * GET /v1/consent/status — return latest consent receipt or structured absence.
   * curl: curl "http://localhost:8888/v1/consent/status?subject_id=u1&purpose=marketing"
   */
  async consentStatus(
    _subjectId: string,
    _purpose: string,
  ): Promise<ConsentReceipt | ConsentAbsenceResponse> {
    throw new Error("not implemented: consentStatus will be completed in phase-5.5");
  }

  /**
   * POST /v1/retention/check — determine if a data record has exceeded retention.
   * curl: curl -X POST http://localhost:8888/v1/retention/check \
   *        -H 'Content-Type: application/json' \
   *        -d '{"data_class":"pii","created_at":"2023-01-01T00:00:00Z","jurisdiction":"GDPR"}'
   */
  async retentionCheck(_request: RetentionCheckRequest): Promise<RetentionCheckResponse> {
    throw new Error("not implemented: retentionCheck will be completed in phase-5.5");
  }

  /**
   * POST /v1/bias/four-fifths — compute EEOC four-fifths adverse impact ratio.
   * curl: curl -X POST http://localhost:8888/v1/bias/four-fifths \
   *        -H 'Content-Type: application/json' \
   *        -d '{"groups":[{"label":"A","selected":80,"total":100},{"label":"B","selected":40,"total":100}]}'
   */
  async biasFourFifths(_request: FourFifthsRequest): Promise<FourFifthsResponse> {
    throw new Error("not implemented: biasFourFifths will be completed in phase-5.5");
  }

  /**
   * POST /v1/policy/evaluate — evaluate a Rego policy via OPA.
   * curl: curl -X POST http://localhost:8888/v1/policy/evaluate \
   *        -H 'Content-Type: application/json' \
   *        -d '{"policy":"data_access","input":{"user":"alice","resource":"pii_table"}}'
   */
  async policyEvaluate(_request: PolicyEvaluateRequest): Promise<PolicyDecision> {
    throw new Error("not implemented: policyEvaluate will be completed in phase-5.5");
  }

  // ---------------------------------------------------------------------------
  // Internal HTTP helpers
  // ---------------------------------------------------------------------------

  private async get<T>(path: string): Promise<T> {
    const response = await this.fetchWithTimeout(path, {
      method: "GET",
    });
    return this.handleResponse<T>(response);
  }

  private async post<T>(path: string, body: unknown): Promise<T> {
    const response = await this.fetchWithTimeout(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    return this.handleResponse<T>(response);
  }

  private async fetchWithTimeout(path: string, init: RequestInit): Promise<Response> {
    const headers: Record<string, string> = {
      Accept: "application/json",
      ...(init.headers as Record<string, string> | undefined),
    };
    if (this.apiKey !== undefined) {
      headers["Authorization"] = `Bearer ${this.apiKey}`;
    }

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.timeoutMs);
    try {
      return await globalThis.fetch(`${this.baseUrl}${path}`, {
        ...init,
        headers,
        signal: controller.signal,
      });
    } finally {
      clearTimeout(timer);
    }
  }

  private async handleResponse<T>(response: Response): Promise<T> {
    // Source header is informational; clients SHOULD log it from raw responses if needed.
    if (!response.ok) {
      const detail = await response.text();
      throw new ComplianceEnforceError(response.status, detail);
    }
    return response.json() as Promise<T>;
  }
}
