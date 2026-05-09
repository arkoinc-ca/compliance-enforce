package complianceenforce_test

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"

	complianceenforce "github.com/arkoinc-ca/compliance-enforce/sdks/go"
)

// TestHealthz_hitsCorrectURL verifies that Healthz issues GET /healthz against
// the configured base URL and correctly unmarshals the response.
func TestHealthz_hitsCorrectURL(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet {
			t.Errorf("expected GET, got %s", r.Method)
		}
		if r.URL.Path != "/healthz" {
			t.Errorf("expected /healthz, got %s", r.URL.Path)
		}
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(complianceenforce.HealthResponse{
			Status:  "ok",
			Version: "0.0.1",
		})
	}))
	defer srv.Close()

	client := complianceenforce.New(srv.URL)
	resp, err := client.Healthz(context.Background())
	if err != nil {
		t.Fatalf("Healthz returned error: %v", err)
	}
	if resp.Status != "ok" {
		t.Errorf("expected status=ok, got %q", resp.Status)
	}
}
