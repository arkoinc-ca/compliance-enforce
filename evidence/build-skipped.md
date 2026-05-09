# Build Evidence — Skipped Steps

**Date:** 2026-05-09

## Docker build

**Status: COMPLETED**

`docker build -t compliance-enforce:test .` completed successfully on the local machine
(Docker Desktop for Windows). The multi-stage Dockerfile produced a working image.

## Helm lint

**Status: DEFERRED**

`helm` is not on PATH in the current environment. Helm lint was skipped.

**Mitigation:** All Helm YAML files were validated with `yaml.safe_load` in Python.
Template files (containing `{{ }}`) were skipped from YAML validation (expected — they
are Helm template syntax, not plain YAML). Chart.yaml and values.yaml are clean YAML
and passed validation.

Helm lint should be run in CI (GitHub Actions with `helm/kind-action` or `azure/setup-helm`)
before the first cluster deployment.

**Command to run when helm is available:**

```bash
helm lint helm/compliance-enforce
helm template compliance-enforce helm/compliance-enforce | kubectl apply --dry-run=client -f -
```
