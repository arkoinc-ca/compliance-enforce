import { describe, it, expect, vi, afterEach } from "vitest";
import { ComplianceEnforceClient } from "../src/index.js";

describe("ComplianceEnforceClient.healthz", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("calls GET /healthz and returns parsed response", async () => {
    const mockResponse = { status: "ok", version: "0.0.1" };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init?: RequestInit) => {
        expect(url).toBe("http://localhost:8888/healthz");
        expect(init?.method).toBe("GET");
        return new Response(JSON.stringify(mockResponse), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }),
    );

    const client = new ComplianceEnforceClient();
    const result = await client.healthz();

    expect(result.status).toBe("ok");
    expect(result.version).toBe("0.0.1");
  });
});
