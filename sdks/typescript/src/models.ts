/** Response from GET /healthz. */
export interface HealthResponse {
  status: string;
  version: string;
}

/** Request body for POST /v1/audit/event. */
export interface AuditEventRequest {
  actor: string;
  action: string;
  resource: string;
  outcome: string;
  resource_id?: string | null;
  metadata?: Record<string, unknown>;
}

/** Response from POST /v1/audit/event. */
export interface AuditEventResponse {
  event_id: string;
  received_at: string;
}

/** Request body for POST /v1/scrub-pii. */
export interface ScrubPiiRequest {
  text: string;
  language?: string;
  entities?: string[] | null;
  anonymizer?: string;
}

/** A single PII detection result inside ScrubPiiResponse. */
export interface Finding {
  entity_type: string;
  start: number;
  end: number;
  score: number;
}

/** Response from POST /v1/scrub-pii. */
export interface ScrubPiiResponse {
  scrubbed: string;
  findings: Finding[];
}

/** Request body for POST /v1/dsr/intake. */
export interface IntakeInput {
  subject_id: string;
  request_type: "access" | "deletion" | "portability" | "rectification";
  jurisdiction: string;
  metadata?: Record<string, unknown>;
}

/** Request body for POST /v1/dsr/dispatch. */
export interface DispatchInput {
  request_id: string;
  downstream_systems: string[];
}

/** Request body for POST /v1/dsr/fulfill. */
export interface FulfillInput {
  request_id: string;
  outcome: "fulfilled" | "rejected";
  notes?: string | null;
}

/** A data subject request record. */
export interface DSRRequest {
  request_id: string;
  subject_id: string;
  request_type: "access" | "deletion" | "portability" | "rectification";
  received_at: string;
  status: "received" | "dispatched" | "fulfilled" | "rejected";
  jurisdiction: string;
  deadline_at: string;
  dispatched_at?: string | null;
  fulfilled_at?: string | null;
  fulfillment_notes?: string | null;
}

/** Request body for POST /v1/consent/receipt. */
export interface ConsentReceiptRequest {
  subject_id: string;
  purpose: string;
  consent_given: boolean;
  expires_at?: string | null;
  proof_text: string;
  jurisdiction: string;
}

/** A consent receipt record. */
export interface ConsentReceipt {
  receipt_id: string;
  subject_id: string;
  purpose: string;
  consent_given: boolean;
  granted_at: string;
  expires_at?: string | null;
  withdrawn_at?: string | null;
  proof_text: string;
  jurisdiction: string;
}

/** Returned by GET /v1/consent/status when no receipt exists. */
export interface ConsentAbsenceResponse {
  consent_given: boolean;
  reason: string;
}

/** Request body for POST /v1/retention/check. */
export interface RetentionCheckRequest {
  data_class: string;
  created_at: string;
  jurisdiction: string;
  policy_days?: number | null;
}

/** Response from POST /v1/retention/check. */
export interface RetentionCheckResponse {
  expired: boolean;
  expires_at: string;
  policy_days: number;
  days_remaining: number;
  notes: string;
}

/** A single group entry for the four-fifths check. */
export interface BiasGroup {
  label: string;
  selected: number;
  total: number;
}

/** Request body for POST /v1/bias/four-fifths. */
export interface FourFifthsRequest {
  groups: BiasGroup[];
}

/** Response from POST /v1/bias/four-fifths. */
export interface FourFifthsResponse {
  rates: Record<string, number>;
  min_rate: number;
  max_rate: number;
  ratio: number;
  passes: boolean;
  reference_group: string;
}

/** Request body for POST /v1/policy/evaluate. */
export interface PolicyEvaluateRequest {
  policy: string;
  input: Record<string, unknown>;
}

/** Response from POST /v1/policy/evaluate. */
export interface PolicyDecision {
  decision: "allow" | "deny";
  reasons: string[];
  policy: string;
}

/** Options for constructing ComplianceEnforceClient. */
export interface ClientOptions {
  /** Base URL of the sidecar. Defaults to http://localhost:8888. */
  baseUrl?: string;
  /** Optional bearer token. Attached as Authorization: Bearer <apiKey>. */
  apiKey?: string;
  /** Request timeout in milliseconds. Defaults to 10000. */
  timeoutMs?: number;
}
