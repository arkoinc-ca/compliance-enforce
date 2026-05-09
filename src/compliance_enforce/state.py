"""In-memory state store with TTL support.

A typed Protocol defines the contract; MemoryStateStore is the v0 implementation.
Future backends (postgres, redis) will implement the same Protocol.
"""

import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Protocol, runtime_checkable

from compliance_enforce import config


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


class MemoryStateStore:
    """Thread-safe in-memory implementation backed by an asyncio.Lock.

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


_memory_store: MemoryStateStore | None = None


def _get_memory_store() -> MemoryStateStore:
    global _memory_store
    if _memory_store is None:
        _memory_store = MemoryStateStore()
    return _memory_store


def get_state_store() -> StateStore:
    """FastAPI dependency factory.

    Returns the appropriate StateStore based on ``COMPLIANCE_ENFORCE_STATE_BACKEND``.
    Raises ``NotImplementedError`` for backends not yet implemented.
    """
    backend = config.STATE_BACKEND
    if backend == "memory":
        return _get_memory_store()
    if backend in ("postgres", "redis"):
        raise NotImplementedError(
            f"State backend '{backend}' is not yet implemented. "
            "Set COMPLIANCE_ENFORCE_STATE_BACKEND=memory for local development."
        )
    raise ValueError(
        f"Unknown state backend '{backend}'. "
        "Valid values: memory, postgres, redis."
    )


@asynccontextmanager
async def lifespan_state(_app: object) -> AsyncIterator[None]:
    """Reset the singleton memory store on startup (useful in tests)."""
    global _memory_store
    _memory_store = MemoryStateStore()
    yield
