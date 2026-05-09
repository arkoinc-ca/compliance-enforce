<!-- written-by: writer-haiku | model: haiku -->

# Sidecar Deployment Guide

## Overview

`compliance-enforce` v0.1 ships as a runtime sidecar service. It runs independently (usually on port 8888) and exposes HTTP endpoints for PII scrubbing, data subject requests, consent management, retention checking, and policy evaluation. Integrating applications call it via HTTP or SDK.

This guide covers Docker, docker-compose, and Kubernetes deployment patterns.

## Docker

### Building the image

```bash
docker build -t compliance-enforce:0.0.1 .
```

The Dockerfile uses a multi-stage build. By default, the `[pii]` extra (Presidio + spaCy NER models) is **not** included.

To include PII detection models (~600 MB additional size):

```bash
docker build -t compliance-enforce:0.0.1 --build-arg INCLUDE_PII=true .
```

### Running the container

```bash
docker run -p 8888:8888 compliance-enforce:0.0.1
```

The healthcheck endpoint is `/healthz`. Verify:

```bash
curl http://localhost:8888/healthz
# {"status": "ok", "version": "0.0.1"}
```

### Configuration via environment variables

- `COMPLIANCE_ENFORCE_HOST` (default: `0.0.0.0`) — bind address
- `COMPLIANCE_ENFORCE_PORT` (default: `8888`) — listen port
- `COMPLIANCE_ENFORCE_SOURCE_URL` (default: `https://github.com/arkoinc-ca/compliance-enforce`) — AGPL §13 source link
- `COMPLIANCE_ENFORCE_STATE_BACKEND` (default: `memory`) — state storage; see **State Persistence**
- `COMPLIANCE_ENFORCE_LOG` (default: `text`) — log format; set to `json` for structured logging

Example with custom port:

```bash
docker run -p 9000:9000 \
  -e COMPLIANCE_ENFORCE_PORT=9000 \
  compliance-enforce:0.0.1
```

## Docker Compose

### Reference: application + sidecar

```yaml
version: "3.8"

services:
  # Primary application
  app:
    image: myapp:latest
    ports:
      - "3000:3000"
    environment:
      COMPLIANCE_ENFORCE_URL: http://enforce:8888
    depends_on:
      - enforce
    networks:
      - app-net

  # Compliance sidecar
  enforce:
    image: compliance-enforce:0.0.1
    ports:
      - "8888:8888"
    environment:
      COMPLIANCE_ENFORCE_LOG: json
      COMPLIANCE_ENFORCE_STATE_BACKEND: memory
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8888/healthz"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 10s
    networks:
      - app-net

networks:
  app-net:
    driver: bridge
```

The app reaches the sidecar at `http://enforce:8888`.

## Kubernetes Deployment

### Helm Chart (Planned)

Kubernetes deployment via Helm is deferred to Phase 5 Week 9. For now, use raw YAML manifests or the example below.

### Manual manifest: sidecar pattern

Deploy the sidecar in the **same pod** as the primary application (sidecar pattern):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: myapp-with-enforce
  labels:
    app: myapp
spec:
  replicas: 2
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      containers:
        # Primary app
        - name: app
          image: myapp:latest
          ports:
            - containerPort: 3000
              name: http
          env:
            - name: COMPLIANCE_ENFORCE_URL
              value: "http://localhost:8888"
        
        # Compliance sidecar
        - name: enforce
          image: compliance-enforce:0.0.1
          ports:
            - containerPort: 8888
              name: enforce-http
          resources:
            requests:
              memory: "256Mi"
              cpu: "100m"
            limits:
              memory: "512Mi"
              cpu: "500m"
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8888
            initialDelaySeconds: 10
            periodSeconds: 30
            timeoutSeconds: 5
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /healthz
              port: 8888
            initialDelaySeconds: 5
            periodSeconds: 10
            timeoutSeconds: 3
          securityContext:
            runAsUser: 10001
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

### Pattern: standalone + ClusterIP service

For shared enforcement across multiple applications, run the sidecar as a standalone deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: compliance-enforce
  labels:
    app: compliance-enforce
spec:
  replicas: 2
  selector:
    matchLabels:
      app: compliance-enforce
  template:
    metadata:
      labels:
        app: compliance-enforce
    spec:
      containers:
        - name: enforce
          image: compliance-enforce:0.0.1
          ports:
            - containerPort: 8888
              name: http
          env:
            - name: COMPLIANCE_ENFORCE_HOST
              value: "0.0.0.0"
            - name: COMPLIANCE_ENFORCE_PORT
              value: "8888"
          resources:
            requests:
              memory: "256Mi"
              cpu: "100m"
            limits:
              memory: "512Mi"
              cpu: "500m"
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8888
            initialDelaySeconds: 10
            periodSeconds: 30

---
apiVersion: v1
kind: Service
metadata:
  name: compliance-enforce
  labels:
    app: compliance-enforce
spec:
  type: ClusterIP
  ports:
    - port: 8888
      targetPort: 8888
      protocol: TCP
      name: http
  selector:
    app: compliance-enforce
```

Applications reach it at `http://compliance-enforce.default.svc.cluster.local:8888` (or `http://compliance-enforce:8888` within the cluster).

## Sidecar vs. Shared Deployment

| Pattern | Pros | Cons |
|---------|------|------|
| **Sidecar (same pod)** | No network hops; tightly coupled lifecycle; resource isolation per app; fault containment | Resource overhead; duplicate processes; harder to scale independently |
| **Shared (standalone service)** | Single instance for all apps; easier scaling; lower total resource cost | Network latency; shared fault domain; cross-app contention; requires service discovery |

**Recommendation**: Use sidecar for monoliths or tightly integrated microservices. Use shared for high-volume multi-tenant platforms where latency is acceptable and cost matters.

## Resource Sizing

### Without `[pii]` extra

- Memory: 256 MB request, 512 MB limit
- CPU: 100m request, 500m limit
- Startup time: <2 seconds

### With `[pii]` extra (Presidio + spaCy)

Add to the above:

- Memory: +600 MB additional (NER models + tagger state)
  - Request: 512 MB, Limit: 1.5 GB
- CPU: Same
- Startup time: 5–10 seconds (model download/cache on first run)

If using Kubernetes, mount a shared emptyDir for the spaCy model cache across pod restarts:

```yaml
volumes:
  - name: spacy-cache
    emptyDir: {}
containers:
  - name: enforce
    volumeMounts:
      - name: spacy-cache
        mountPath: /home/appuser/.cache/spacy
```

## State Persistence

In v0.1, state (DSR requests, consent receipts) is held **in-memory**. A pod restart loses all state.

Supported backends:

- `memory` (v0.1 only) — no persistence
- `postgres` (Phase 5.11) — durable state; NOT YET IMPLEMENTED
- `redis` (Phase 5.11) — cache-backed state; NOT YET IMPLEMENTED

For now, use sidecar patterns where state loss is acceptable (e.g., audit-only pipelines; short-lived requests with external persistence).

## Networking

### Port 8888

The sidecar listens on `COMPLIANCE_ENFORCE_PORT` (default 8888). The port is not publicly routable; firewall it to internal traffic only:

```yaml
# Kubernetes NetworkPolicy example
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: enforce-ingress
spec:
  podSelector:
    matchLabels:
      app: compliance-enforce
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: myapp
      ports:
        - protocol: TCP
          port: 8888
```

### Metrics

Prometheus metrics are exposed on the same server at `/metrics`. Scrape it for latency, throughput, and error rates:

```bash
curl http://localhost:8888/metrics | grep compliance_enforce
# compliance_enforce_requests_total{method="POST",path="/v1/scrub-pii",status="200"} 42.0
# compliance_enforce_request_duration_seconds_bucket{path="/v1/scrub-pii",le="0.1"} 40.0
```

## Health Checks

The `/healthz` endpoint (GET) returns 200 when ready:

```json
{
  "status": "ok",
  "version": "0.0.1"
}
```

Use this for:

- **Liveness probes** — restart if unhealthy
- **Readiness probes** — remove from load balancer until healthy
- **Manual inspection** — `curl http://localhost:8888/healthz`

## Next Steps

- See **sidecar-config.md** for all environment variables
- See **integration-guide.md** for calling the 9 endpoints
- See `examples/python-fastapi/` for a reference integration
