# SPDX-License-Identifier: AGPL-3.0-or-later
"""POST /v1/policy/evaluate — evaluate a named Rego policy via OPA subprocess.

Policy registration
-------------------
Policy files live inside the ``compliance_enforce.policies`` package resource
directory.  Access via ``importlib.resources.files("compliance_enforce.policies")``.

The evaluated query is:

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
"""

from __future__ import annotations

import asyncio
import hashlib
import importlib.resources
import json
import os
import re
import shutil
import stat
from pathlib import Path
from typing import Annotated, Any, Literal

import structlog
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from compliance_enforce.auth import verify_token

_log = structlog.get_logger("compliance_enforce.policy")

router = APIRouter(prefix="/v1/policy", tags=["policy"])

# ---------------------------------------------------------------------------
# Policy directory resolution via importlib.resources
# ---------------------------------------------------------------------------

_POLICY_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_INPUT_JSON_MAX_BYTES = 64 * 1024  # 64 KiB


def _running_as_root() -> bool:
    """Return True if the current process is running as root (UID 0).

    Returns False on Windows where os.getuid is not available.
    """
    getuid = getattr(os, "getuid", None)
    if getuid is None:
        return False
    return bool(getuid() == 0)


def _get_policies_dir() -> Path:
    """Resolve the policies directory from package resources.

    Raises RuntimeError if the directory is missing or world-writable.
    """
    try:
        pkg_ref = importlib.resources.files("compliance_enforce.policies")
        policies_dir = Path(str(pkg_ref))
    except (ModuleNotFoundError, TypeError):
        policies_dir = None

    # Fall back to repo-relative path for dev / Docker environments
    if policies_dir is None or not policies_dir.is_dir():
        _here = Path(__file__).resolve().parent
        policies_dir = _here.parents[2] / "policies"

    if not policies_dir.is_dir():
        raise RuntimeError(
            f"Policies directory not found: {policies_dir}. "
            "Ensure compliance_enforce.policies package resource exists."
        )

    # Warn if world-writable (stat-based: checks other-write bit, not current-user access).
    # Skipped when running as root since root can write anywhere regardless of the bit.
    if not _running_as_root():
        mode = policies_dir.stat().st_mode
        if mode & stat.S_IWOTH:
            _log.warning(
                "policies_dir_is_world_writable",
                path=str(policies_dir),
                mode=oct(mode),
            )

    return policies_dir


def _policy_file(policy_name: str) -> Path:
    """Return resolved path to the Rego file for *policy_name*."""
    if not _POLICY_NAME_RE.match(policy_name):
        raise ValueError(
            f"Invalid policy name {policy_name!r}. "
            "Must match ^[a-z][a-z0-9_]{{0,63}}$"
        )
    policies_dir = _get_policies_dir()
    return policies_dir / f"{policy_name}.rego"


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
    policy: str = Field(max_length=64)
    input: dict[str, Any]

    @field_validator("input", mode="before")
    @classmethod
    def cap_input_size(cls, v: Any) -> Any:  # noqa: ANN401
        serialized = json.dumps(v, default=str)
        if len(serialized.encode()) > _INPUT_JSON_MAX_BYTES:
            raise ValueError("input JSON exceeds 64 KiB limit")
        return v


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
            detail=f"Policy '{policy_name}' not found",
        )

    query = f"data.{policy_name}.decision"
    input_bytes = json.dumps(input_data).encode()

    # Hash input for diagnostic correlation (no PII echoed)
    input_sha = hashlib.sha256(input_bytes).hexdigest()[:8]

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
        stdout, _stderr = await asyncio.wait_for(
            proc.communicate(input=input_bytes), timeout=_OPA_TIMEOUT
        )
    except TimeoutError as exc:
        proc.kill()
        _log.warning("opa_timeout", policy=policy_name)
        raise HTTPException(
            status_code=502, detail="OPA evaluation timed out"
        ) from exc

    if proc.returncode != 0:
        # Never log OPA stderr — it may echo input fragments containing PII.
        # Log only static diagnostic info + input hash prefix.
        _log.warning(
            "opa_nonzero_exit",
            policy=policy_name,
            opa_rc=proc.returncode,
            input_sha256_prefix=input_sha,
            error_code="OPA_EVAL_FAILED",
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

PrincipalDep = Annotated[str, Depends(verify_token)]


@router.post("/evaluate", response_model=PolicyDecision)
async def evaluate_policy(
    body: PolicyEvaluateRequest, principal: PrincipalDep
) -> PolicyDecision:
    """Evaluate a registered Rego policy via OPA subprocess."""
    if os.environ.get("DEMO_MODE") == "1":
        # 503 shape: {"detail": str} — matches all other 503 emitters (see auth.py).
        raise HTTPException(
            status_code=503,
            detail="OPA-dependent endpoints disabled in demo mode",
        )
    try:
        return await _run_opa(body.policy, body.input)
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
