// Package complianceenforce provides a thin HTTP client for the
// compliance-enforce sidecar service.
//
// The server returns an AGPL §13 "Source:" header on every response.
// Callers SHOULD log or preserve this header to honour open-source
// attribution obligations when running a modified fork.
package complianceenforce

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"time"
)

const (
	defaultBaseURL = "http://localhost:8888"
	defaultTimeout = 10 * time.Second
)

// Client is a thin HTTP client for the compliance-enforce sidecar.
type Client struct {
	baseURL    string
	httpClient *http.Client
	apiKey     string
}

// Option configures a Client.
type Option func(*Client)

// WithAPIKey attaches Authorization: Bearer <key> to every request.
// The v0 server does not enforce authentication; the SDK shape is future-ready.
func WithAPIKey(key string) Option {
	return func(c *Client) { c.apiKey = key }
}

// WithHTTPClient replaces the default HTTP client.
func WithHTTPClient(hc *http.Client) Option {
	return func(c *Client) { c.httpClient = hc }
}

// New constructs a Client.
//
//	client := complianceenforce.New("http://localhost:8888")
//	client := complianceenforce.New("", complianceenforce.WithAPIKey("tok"))
func New(baseURL string, opts ...Option) *Client {
	if baseURL == "" {
		baseURL = defaultBaseURL
	}
	c := &Client{
		baseURL: baseURL,
		httpClient: &http.Client{
			Timeout: defaultTimeout,
		},
	}
	for _, o := range opts {
		o(c)
	}
	return c
}

// ---------------------------------------------------------------------------
// Implemented endpoints
// ---------------------------------------------------------------------------

// Healthz calls GET /healthz and returns the service status and version.
func (c *Client) Healthz(ctx context.Context) (*HealthResponse, error) {
	var out HealthResponse
	if err := c.get(ctx, "/healthz", &out); err != nil {
		return nil, err
	}
	return &out, nil
}

// AuditEvent calls POST /v1/audit/event to record an audit event.
func (c *Client) AuditEvent(ctx context.Context, req AuditEventRequest) (*AuditEventResponse, error) {
	var out AuditEventResponse
	if err := c.post(ctx, "/v1/audit/event", req, &out); err != nil {
		return nil, err
	}
	return &out, nil
}

// ---------------------------------------------------------------------------
// TODO(phase-5.5): remaining endpoints — implement alongside endpoint completion
// ---------------------------------------------------------------------------

// ScrubPii calls POST /v1/scrub-pii to detect and anonymize PII in text.
//
// curl: curl -X POST http://localhost:8888/v1/scrub-pii \
//
//	-H 'Content-Type: application/json' \
//	-d '{"text":"Call John at 555-1234","language":"en"}'
func (c *Client) ScrubPii(_ context.Context, _ ScrubPiiRequest) (*ScrubPiiResponse, error) {
	return nil, errors.New("not implemented: ScrubPii will be completed in phase-5.5")
}

// DsrIntake calls POST /v1/dsr/intake to create a new data subject request.
//
// curl: curl -X POST http://localhost:8888/v1/dsr/intake \
//
//	-H 'Content-Type: application/json' \
//	-d '{"subject_id":"u1","request_type":"deletion","jurisdiction":"GDPR"}'
func (c *Client) DsrIntake(_ context.Context, _ IntakeInput) (*DSRRequest, error) {
	return nil, errors.New("not implemented: DsrIntake will be completed in phase-5.5")
}

// DsrDispatch calls POST /v1/dsr/dispatch to dispatch a DSR to downstream systems.
//
// curl: curl -X POST http://localhost:8888/v1/dsr/dispatch \
//
//	-H 'Content-Type: application/json' \
//	-d '{"request_id":"<id>","downstream_systems":["crm","datalake"]}'
func (c *Client) DsrDispatch(_ context.Context, _ DispatchInput) (*DSRRequest, error) {
	return nil, errors.New("not implemented: DsrDispatch will be completed in phase-5.5")
}

// DsrFulfill calls POST /v1/dsr/fulfill to mark a DSR as fulfilled or rejected.
//
// curl: curl -X POST http://localhost:8888/v1/dsr/fulfill \
//
//	-H 'Content-Type: application/json' \
//	-d '{"request_id":"<id>","outcome":"fulfilled"}'
func (c *Client) DsrFulfill(_ context.Context, _ FulfillInput) (*DSRRequest, error) {
	return nil, errors.New("not implemented: DsrFulfill will be completed in phase-5.5")
}

// GetDsr calls GET /v1/dsr/{request_id} to retrieve a DSR by ID.
//
// curl: curl http://localhost:8888/v1/dsr/<request_id>
func (c *Client) GetDsr(_ context.Context, _ string) (*DSRRequest, error) {
	return nil, errors.New("not implemented: GetDsr will be completed in phase-5.5")
}

// ConsentReceipt calls POST /v1/consent/receipt to record a consent decision.
//
// curl: curl -X POST http://localhost:8888/v1/consent/receipt \
//
//	-H 'Content-Type: application/json' \
//	-d '{"subject_id":"u1","purpose":"marketing","consent_given":true,"proof_text":"...","jurisdiction":"GDPR"}'
func (c *Client) ConsentReceipt(_ context.Context, _ ConsentReceiptRequest) (*ConsentReceipt, error) {
	return nil, errors.New("not implemented: ConsentReceipt will be completed in phase-5.5")
}

// ConsentStatus calls GET /v1/consent/status to return the latest consent receipt.
// The raw JSON is returned as map[string]interface{} because the server may return
// either ConsentReceipt or ConsentAbsenceResponse.
//
// curl: curl "http://localhost:8888/v1/consent/status?subject_id=u1&purpose=marketing"
func (c *Client) ConsentStatus(_ context.Context, _, _ string) (map[string]interface{}, error) {
	return nil, errors.New("not implemented: ConsentStatus will be completed in phase-5.5")
}

// RetentionCheck calls POST /v1/retention/check.
//
// curl: curl -X POST http://localhost:8888/v1/retention/check \
//
//	-H 'Content-Type: application/json' \
//	-d '{"data_class":"pii","created_at":"2023-01-01T00:00:00Z","jurisdiction":"GDPR"}'
func (c *Client) RetentionCheck(_ context.Context, _ RetentionCheckRequest) (*RetentionCheckResponse, error) {
	return nil, errors.New("not implemented: RetentionCheck will be completed in phase-5.5")
}

// BiasFourFifths calls POST /v1/bias/four-fifths.
//
// curl: curl -X POST http://localhost:8888/v1/bias/four-fifths \
//
//	-H 'Content-Type: application/json' \
//	-d '{"groups":[{"label":"A","selected":80,"total":100},{"label":"B","selected":40,"total":100}]}'
func (c *Client) BiasFourFifths(_ context.Context, _ FourFifthsRequest) (*FourFifthsResponse, error) {
	return nil, errors.New("not implemented: BiasFourFifths will be completed in phase-5.5")
}

// PolicyEvaluate calls POST /v1/policy/evaluate.
//
// curl: curl -X POST http://localhost:8888/v1/policy/evaluate \
//
//	-H 'Content-Type: application/json' \
//	-d '{"policy":"data_access","input":{"user":"alice","resource":"pii_table"}}'
func (c *Client) PolicyEvaluate(_ context.Context, _ PolicyEvaluateRequest) (*PolicyDecision, error) {
	return nil, errors.New("not implemented: PolicyEvaluate will be completed in phase-5.5")
}

// ---------------------------------------------------------------------------
// Internal HTTP helpers
// ---------------------------------------------------------------------------

func (c *Client) get(ctx context.Context, path string, out interface{}) error {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, c.baseURL+path, nil)
	if err != nil {
		return fmt.Errorf("compliance-enforce: build request: %w", err)
	}
	return c.do(req, out)
}

func (c *Client) post(ctx context.Context, path string, body interface{}, out interface{}) error {
	b, err := json.Marshal(body)
	if err != nil {
		return fmt.Errorf("compliance-enforce: marshal request: %w", err)
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, c.baseURL+path, bytes.NewReader(b))
	if err != nil {
		return fmt.Errorf("compliance-enforce: build request: %w", err)
	}
	req.Header.Set("Content-Type", "application/json")
	return c.do(req, out)
}

func (c *Client) do(req *http.Request, out interface{}) error {
	if c.apiKey != "" {
		req.Header.Set("Authorization", "Bearer "+c.apiKey)
	}
	resp, err := c.httpClient.Do(req)
	if err != nil {
		return fmt.Errorf("compliance-enforce: http: %w", err)
	}
	defer resp.Body.Close()

	// Source header is informational; clients SHOULD log it from raw responses if needed.
	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		b, _ := io.ReadAll(resp.Body)
		return fmt.Errorf("compliance-enforce: HTTP %d: %s", resp.StatusCode, string(b))
	}
	if err := json.NewDecoder(resp.Body).Decode(out); err != nil {
		return fmt.Errorf("compliance-enforce: decode response: %w", err)
	}
	return nil
}
