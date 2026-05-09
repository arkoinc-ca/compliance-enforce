// Package complianceenforce provides a thin HTTP client for the
// compliance-enforce sidecar service.
package complianceenforce

// HealthResponse is returned by GET /healthz.
type HealthResponse struct {
	Status  string `json:"status"`
	Version string `json:"version"`
}

// AuditEventRequest is the request body for POST /v1/audit/event.
type AuditEventRequest struct {
	Actor      string                 `json:"actor"`
	Action     string                 `json:"action"`
	Resource   string                 `json:"resource"`
	Outcome    string                 `json:"outcome"`
	ResourceID *string                `json:"resource_id,omitempty"`
	Metadata   map[string]interface{} `json:"metadata,omitempty"`
}

// AuditEventResponse is returned by POST /v1/audit/event.
type AuditEventResponse struct {
	EventID    string `json:"event_id"`
	ReceivedAt string `json:"received_at"`
}

// ScrubPiiRequest is the request body for POST /v1/scrub-pii.
type ScrubPiiRequest struct {
	Text       string   `json:"text"`
	Language   string   `json:"language,omitempty"`
	Entities   []string `json:"entities,omitempty"`
	Anonymizer string   `json:"anonymizer,omitempty"`
}

// Finding is a single PII detection result inside ScrubPiiResponse.
type Finding struct {
	EntityType string  `json:"entity_type"`
	Start      int     `json:"start"`
	End        int     `json:"end"`
	Score      float64 `json:"score"`
}

// ScrubPiiResponse is returned by POST /v1/scrub-pii.
type ScrubPiiResponse struct {
	Scrubbed string    `json:"scrubbed"`
	Findings []Finding `json:"findings"`
}

// IntakeInput is the request body for POST /v1/dsr/intake.
type IntakeInput struct {
	SubjectID   string                 `json:"subject_id"`
	RequestType string                 `json:"request_type"`
	Jurisdiction string               `json:"jurisdiction"`
	Metadata    map[string]interface{} `json:"metadata,omitempty"`
}

// DispatchInput is the request body for POST /v1/dsr/dispatch.
type DispatchInput struct {
	RequestID         string   `json:"request_id"`
	DownstreamSystems []string `json:"downstream_systems"`
}

// FulfillInput is the request body for POST /v1/dsr/fulfill.
type FulfillInput struct {
	RequestID string  `json:"request_id"`
	Outcome   string  `json:"outcome"`
	Notes     *string `json:"notes,omitempty"`
}

// DSRRequest represents a data subject request record.
type DSRRequest struct {
	RequestID        string  `json:"request_id"`
	SubjectID        string  `json:"subject_id"`
	RequestType      string  `json:"request_type"`
	ReceivedAt       string  `json:"received_at"`
	Status           string  `json:"status"`
	Jurisdiction     string  `json:"jurisdiction"`
	DeadlineAt       string  `json:"deadline_at"`
	DispatchedAt     *string `json:"dispatched_at,omitempty"`
	FulfilledAt      *string `json:"fulfilled_at,omitempty"`
	FulfillmentNotes *string `json:"fulfillment_notes,omitempty"`
}

// ConsentReceiptRequest is the request body for POST /v1/consent/receipt.
type ConsentReceiptRequest struct {
	SubjectID    string  `json:"subject_id"`
	Purpose      string  `json:"purpose"`
	ConsentGiven bool    `json:"consent_given"`
	ExpiresAt    *string `json:"expires_at,omitempty"`
	ProofText    string  `json:"proof_text"`
	Jurisdiction string  `json:"jurisdiction"`
}

// ConsentReceipt is returned by POST /v1/consent/receipt and GET /v1/consent/status.
type ConsentReceipt struct {
	ReceiptID    string  `json:"receipt_id"`
	SubjectID    string  `json:"subject_id"`
	Purpose      string  `json:"purpose"`
	ConsentGiven bool    `json:"consent_given"`
	GrantedAt    string  `json:"granted_at"`
	ExpiresAt    *string `json:"expires_at,omitempty"`
	WithdrawnAt  *string `json:"withdrawn_at,omitempty"`
	ProofText    string  `json:"proof_text"`
	Jurisdiction string  `json:"jurisdiction"`
}

// ConsentAbsenceResponse is returned by GET /v1/consent/status when no receipt exists.
type ConsentAbsenceResponse struct {
	ConsentGiven bool   `json:"consent_given"`
	Reason       string `json:"reason"`
}

// RetentionCheckRequest is the request body for POST /v1/retention/check.
type RetentionCheckRequest struct {
	DataClass    string `json:"data_class"`
	CreatedAt    string `json:"created_at"`
	Jurisdiction string `json:"jurisdiction"`
	PolicyDays   *int   `json:"policy_days,omitempty"`
}

// RetentionCheckResponse is returned by POST /v1/retention/check.
type RetentionCheckResponse struct {
	Expired       bool   `json:"expired"`
	ExpiresAt     string `json:"expires_at"`
	PolicyDays    int    `json:"policy_days"`
	DaysRemaining int    `json:"days_remaining"`
	Notes         string `json:"notes"`
}

// BiasGroup is a single group entry for the four-fifths check.
type BiasGroup struct {
	Label    string `json:"label"`
	Selected int    `json:"selected"`
	Total    int    `json:"total"`
}

// FourFifthsRequest is the request body for POST /v1/bias/four-fifths.
type FourFifthsRequest struct {
	Groups []BiasGroup `json:"groups"`
}

// FourFifthsResponse is returned by POST /v1/bias/four-fifths.
type FourFifthsResponse struct {
	Rates          map[string]float64 `json:"rates"`
	MinRate        float64            `json:"min_rate"`
	MaxRate        float64            `json:"max_rate"`
	Ratio          float64            `json:"ratio"`
	Passes         bool               `json:"passes"`
	ReferenceGroup string             `json:"reference_group"`
}

// PolicyEvaluateRequest is the request body for POST /v1/policy/evaluate.
type PolicyEvaluateRequest struct {
	Policy string                 `json:"policy"`
	Input  map[string]interface{} `json:"input"`
}

// PolicyDecision is returned by POST /v1/policy/evaluate.
type PolicyDecision struct {
	Decision string   `json:"decision"`
	Reasons  []string `json:"reasons"`
	Policy   string   `json:"policy"`
}
