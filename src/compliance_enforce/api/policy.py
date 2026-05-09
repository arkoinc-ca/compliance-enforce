"""POST /v1/policy/evaluate — evaluate a named Rego policy via OPA subprocess.

Policy registration
-------------------
Policy files live at ``policies/<name>.rego`` relative to the repository root
(i.e. ``repos/compliance-enforce/policies/``).  The evaluated query is:

    data.<policy_name>.decision

The ``decision`` rule must produce an object of the shape::

    {
      "result": "allow" | "deny",
      "reasons": [str, ...]
    }

OPA binary resolution
---------------------
1. ``OPA_BINARY`` env var (absolute path).
2. ``opa`` on PATH (``shutil.which("opa")``).
3. Neither → 503.

Policy files are resolved relative to the directory of THIS module at import
time, then walking up to find the ``policies/`` sibling of the repo root.  The
resolved path is logged at startup so operators can verify it.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
from pathlib import Path
from typing import Any, Literal

import structlog
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

_log = structlog.get_logger("compliance_enforce.policy")

router = APIRouter(prefix="/v1/policy", tags=["policy"])

# ---------------------------------------------------------------------------
# Policy directory resolution
# ---------------------------------------------------------------------------

# Walk up from src/compliance_enforce/api/ → src/compliance_enforce/ → src/ → repo-root
_HERE = Path(__file__).resolve().parent
_REPO_ROOT = _HERE.parents[2]  # api -> compliance_enforce -> src -> compliance-enforce
_POLICIES_DIR = (
    Path("/app/policies")
    if Path("/app/policies").is_dir()
    else _REPO_ROOT / "policies"
)


def _policy_file(policy_name: str) -> Path:
    """Return resolved path to the Rego file for *policy_name*."""
    # Sanitise: only allow alphanumeric + underscore names.
    if not all(c.isalnum() or c == "_" for c in policy_name):
        raise ValueError(f"Invalid policy name: {policy_name!r}")
    return _POLICIES_DIR / f"{policy_name}.rego"


# ---------------------------------------------------------------------------
# OPA binary resolution
# ---------------------------------------------------------------------------


def _opa_binary() -> str | None:
    env_path = os.environ.get("OPA_BINARY")
    if env_path:
        return env_path
    return shutil.which("opa")


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class PolicyEvaluateRequest(BaseModel):
    policy: str
    input: dict[str, Any]


class PolicyDecision(BaseModel):
    decision: Literal["allow", "deny"]
    reasons: list[str]
    policy: str


# ---------------------------------------------------------------------------
# OPA invocation
# ---------------------------------------------------------------------------

_OPA_TIMEOUT = 5.0


async def _run_opa(policy_name: str, input_data: dict[str, Any]) -> PolicyDecision:
    """Run OPA as a subprocess and parse its output."""
    opa = _opa_binary()
    if not opa:
        raise HTTPException(
            status_code=503,
            detail="OPA binary not available; install opa or set OPA_BINARY env var",
        )

    policy_path = _policy_file(policy_name)
    if not policy_path.exists():
        raise HTTPException(
            status_code=422,
            detail=f"Policy '{policy_name}' not found at {policy_path}",
        )

    query = f"data.{policy_name}.decision"
    input_bytes = json.dumps(input_data).encode()
    try:
        proc = await asyncio.create_subprocess_exec(
            opa,
            "eval",
            "--data", str(policy_path),
            "--stdin-input",
            "--format=json",
            query,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail="OPA binary not available; install opa or set OPA_BINARY env var",
        ) from exc
    try:
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(input=input_bytes), timeout=_OPA_TIMEOUT
        )
    except TimeoutError as exc:
        proc.kill()
        _log.warning("opa_timeout", policy=policy_name)
        raise HTTPException(
            status_code=502, detail="OPA evaluation timed out"
        ) from exc

    if proc.returncode != 0:
        # Decode stderr (first 1 KB) so operators can diagnose policy errors.
        stderr_snippet = stderr[:1024].decode("utf-8", errors="replace")
        _log.warning(
            "opa_nonzero_exit",
            policy=policy_name,
            exit_code=proc.returncode,
            stderr=stderr_snippet,
        )
        raise HTTPException(status_code=502, detail="OPA evaluation failed; check server logs")

    try:
        result = json.loads(stdout)
        # OPA --format=json wraps the result in {"result": [{"expressions": [{"value": ...}]}]}
        value = result["result"][0]["expressions"][0]["value"]
        decision_str: str = value.get("result", "deny")
        reasons: list[str] = value.get("reasons", [])
    except (KeyError, IndexError, json.JSONDecodeError, TypeError) as exc:
        _log.warning("opa_parse_error", policy=policy_name, error=str(exc))
        raise HTTPException(
            status_code=502, detail="OPA response could not be parsed"
        ) from exc

    decision: Literal["allow", "deny"] = "allow" if decision_str == "allow" else "deny"
    return PolicyDecision(decision=decision, reasons=reasons, policy=policy_name)


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


@router.post("/evaluate", response_model=PolicyDecision)
async def evaluate_policy(body: PolicyEvaluateRequest) -> PolicyDecision:
    """Evaluate a registered Rego policy via OPA subprocess."""
    if os.environ.get("DEMO_MODE") == "1":
        raise HTTPException(
            status_code=503,
            detail={
                "detail": "OPA-dependent endpoints disabled in demo mode",
                "mode": "demo",
            },
        )
    try:
        return await _run_opa(body.policy, body.input)
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
