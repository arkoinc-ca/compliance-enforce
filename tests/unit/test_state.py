"""MemoryStateStore: set/get/TTL expiry path."""

import asyncio

import pytest

from compliance_enforce.state import MemoryStateStore


@pytest.mark.asyncio
async def test_memory_store_set_get_ttl_expiry() -> None:
    store = MemoryStateStore()

    # Normal set + get
    await store.set("k", "v")
    assert await store.get("k") == "v"

    # TTL expiry: set with 0.05 s TTL, sleep past it, value should be gone.
    await store.set("ttl_key", "will_expire", ttl=0.05)
    await asyncio.sleep(0.1)
    assert await store.get("ttl_key") is None
