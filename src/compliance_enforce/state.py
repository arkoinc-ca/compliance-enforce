# SPDX-License-Identifier: AGPL-3.0-or-later
"""In-memory state store with TTL support.

A typed Protocol defines the contract; MemoryStateStore is the v0 implementation.
Future backends (postgres, redis) will implement the same Protocol.

Keys are always namespaced: ``{tenant_id}:{kind}:{key}``.
Call ``tenant_key(tenant_id, kind, key)`` to build canonical keys.
"""

import asyncio
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Protocol, TypeVar, runtime_checkable

from compliance_enforce import config

T = TypeVar("T")


def tenant_key(tenant_id: str, kind: str, key: str) -> str:
    """Build a tenant-namespaced state key.

    Prevents cross-tenant reads/writes in shared MemoryStateStore.
    """
    return f"{tenant_id}:{kind}:{key}"


@runtime_checkable
class StateStore(Protocol):
    """Key/value store with optional TTL (seconds). Thread-safe for asyncio."""

    async def get(self, key: str) -> str | None:
        """Return value for *key*, or ``None`` if absent or expired."""
        ...

    async def set(self, key: str, value: str, ttl: float | None = None) -> None:
        """Store *value* under *key*.  Expires after *ttl* seconds if given."""
        ...

    async def delete(self, key: str) -> None:
        """Remove *key* from the store (no-op if absent)."""
        ...

    async def update_atomic(self, key: str, fn: Callable[[str | None], str]) -> str:
        """Read-modify-write *key* under a per-key lock.

        *fn* receives the current raw value (or ``None``) and returns the new
        value to store.  The entire operation is atomic within the process.
        Returns the new value.
        """
        ...

    async def get_last_audit_hash(self, tenant_id: str) -> str | None:
        """Return the hash of the last audit event for *tenant_id*, or None."""
        ...

    async def set_last_audit_hash(self, tenant_id: str, hash_value: str) -> None:
        """Persist the latest audit hash for *tenant_id*."""
        ...


class MemoryStateStore:
    """Thread-safe in-memory implementation backed by asyncio.Lock per key.

    Entry format: ``(value, expires_at)`` where ``expires_at`` is a monotonic
    timestamp or ``None`` for immortal entries.

    .. warning:: **Single-process only.**
        State is stored in process memory and is NOT shared across OS processes,
        worker threads, or Kubernetes pods.  When running with more than one
        replica or with ``WEB_CONCURRENCY > 1``, DSR and consent state will
        diverge between instances.  Use ``STATE_BACKEND=redis`` or
        ``STATE_BACKEND=postgres`` for multi-replica deployments.
    """

    def __init__(self) -> None:
        self._store: dict[str, tuple[str, float | None]] = {}
        self._lock = asyncio.Lock()
        self._key_locks: dict[str, asyncio.Lock] = {}
        self._audit_hashes: dict[str, str] = {}

    def _get_key_lock(self, key: str) -> asyncio.Lock:
        if key not in self._key_locks:
            self._key_locks[key] = asyncio.Lock()
        return self._key_locks[key]

    async def get(self, key: str) -> str | None:
        async with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            value, expires_at = entry
            if expires_at is not None and time.monotonic() >= expires_at:
                del self._store[key]
                return None
            return value

    async def set(self, key: str, value: str, ttl: float | None = None) -> None:
        expires_at = (time.monotonic() + ttl) if ttl is not None else None
        async with self._lock:
            self._store[key] = (value, expires_at)

    async def delete(self, key: str) -> None:
        async with self._lock:
            self._store.pop(key, None)

    async def update_atomic(self, key: str, fn: Callable[[str | None], str]) -> str:
        """Atomic read-modify-write under a per-key asyncio.Lock."""
        key_lock = self._get_key_lock(key)
        async with key_lock:
            # Read current value (check expiry)
            async with self._lock:
                entry = self._store.get(key)
            current: str | None = None
            if entry is not None:
                value, expires_at = entry
                if expires_at is None or time.monotonic() < expires_at:
                    current = value

            new_value = fn(current)

            async with self._lock:
                self._store[key] = (new_value, None)

            return new_value

    async def get_last_audit_hash(self, tenant_id: str) -> str | None:
        async with self._lock:
            return self._audit_hashes.get(tenant_id)

    async def set_last_audit_hash(self, tenant_id: str, hash_value: str) -> None:
        async with self._lock:
            self._audit_hashes[tenant_id] = hash_value


_memory_store: MemoryStateStore | None = None


def _get_memory_store() -> MemoryStateStore:
    global _memory_store
    if _memory_store is None:
        _memory_store = MemoryStateStore()
    return _memory_store


def validate_state_backend(backend: str) -> None:
    """Raise early during startup if the configured backend is not yet implemented.

    E-M10: ``postgres`` and ``redis`` backends are **stub-only** — they raise
    ``NotImplementedError`` at startup (not silently at request time) so operators
    get a clear failure at deploy time rather than mysterious 500s on first request.
    """
    if backend in ("postgres", "redis"):
        raise NotImplementedError(
            f"State backend '{backend}' is not yet implemented (stub). "
            "Set COMPLIANCE_ENFORCE_STATE_BACKEND=memory for local/single-replica "
            "deployments. Postgres and Redis backends are planned for v0.2."
        )
    if backend != "memory":
        raise ValueError(
            f"Unknown state backend '{backend}'. "
            "Valid values: memory, postgres, redis."
        )


def get_state_store() -> StateStore:
    """FastAPI dependency factory.

    Returns the appropriate StateStore based on ``COMPLIANCE_ENFORCE_STATE_BACKEND``.

    Note: ``postgres`` and ``redis`` backends are **not yet implemented**.
    Configuring them will cause ``validate_state_backend()`` to raise at startup
    (via the lifespan hook) rather than silently failing at request time.
    """
    backend = config.STATE_BACKEND
    if backend == "memory":
        return _get_memory_store()
    # Fallback: re-raise same error with same message for any misconfigured call.
    raise ValueError(
        f"Unexpected backend '{backend}' reached get_state_store — "
        "validate_state_backend() should have caught this at startup."
    )


@asynccontextmanager
async def lifespan_state(_app: object) -> AsyncIterator[None]:
    """Reset the singleton memory store on startup (useful in tests)."""
    global _memory_store
    _memory_store = MemoryStateStore()
    yield
