"""Thread-safe, in-memory TTL cache with a bounded entry count."""

from __future__ import annotations

import time
from dataclasses import dataclass
from threading import RLock
from typing import Any


@dataclass
class CacheEntry:
    """A single cached value with an expiration timestamp and optional ETag."""

    value: Any
    expires_at: float
    etag: str | None = None


class MemoryTTLCache:
    """Bounded in-memory cache where entries expire after a configurable TTL.

    Eviction uses a simple oldest-expiry strategy when the maximum number of
    entries is reached.  All public methods are protected by a reentrant lock
    so the cache is safe to use from multiple threads.

    Args:
        max_entries: Upper limit on the number of stored entries.
    """

    def __init__(self, max_entries: int = 4000) -> None:
        self._max_entries = max_entries
        self._store: dict[str, CacheEntry] = {}
        self._lock = RLock()

    def get(self, key: str, allow_stale: bool = False) -> CacheEntry | None:
        """Retrieve an entry by *key*.

        Args:
            key: The cache key to look up.
            allow_stale: If ``True``, return the entry even when it has expired.

        Returns:
            The matching ``CacheEntry``, or ``None`` if not found or expired
            (unless *allow_stale* is set).
        """
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if not entry:
                return None
            if allow_stale or entry.expires_at > now:
                return entry
            self._store.pop(key, None)
            return None

    def set(self, key: str, value: Any, ttl_seconds: int, etag: str | None = None) -> None:
        """Store a value under *key* with the given TTL.

        If the cache is at capacity, the entry with the earliest expiration is
        evicted before the new entry is inserted.

        Args:
            key: The cache key.
            value: The value to store.
            ttl_seconds: Time-to-live in seconds from now.
            etag: Optional HTTP ETag for conditional requests.
        """
        with self._lock:
            if len(self._store) >= self._max_entries:
                self._evict_one()
            self._store[key] = CacheEntry(
                value=value,
                expires_at=time.monotonic() + ttl_seconds,
                etag=etag,
            )

    def delete(self, key: str) -> None:
        """Remove the entry for *key*, if it exists.

        Args:
            key: The cache key to delete.
        """
        with self._lock:
            self._store.pop(key, None)

    def _evict_one(self) -> None:
        """Remove the entry with the earliest expiration time."""
        oldest_key = None
        oldest_expiry = float("inf")
        for key, entry in self._store.items():
            if entry.expires_at < oldest_expiry:
                oldest_expiry = entry.expires_at
                oldest_key = key
        if oldest_key:
            self._store.pop(oldest_key, None)
