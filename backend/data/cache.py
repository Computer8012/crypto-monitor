"""In-memory cache (ТП 3.3).

Each key stores (time received, data). Entries older than the TTL are not
deleted: they stay as backup data for when the API is unavailable (ТЗ 3.1.1).
"""
import time
from typing import Any


class Cache:
    def __init__(self, ttl: int):
        self.ttl = ttl
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> tuple[float, Any] | None:
        """Fresh entry only (younger than TTL), else None."""
        entry = self._store.get(key)
        if entry and time.time() - entry[0] < self.ttl:
            return entry
        return None

    def get_stale(self, key: str) -> tuple[float, Any] | None:
        """Any saved entry, however old."""
        return self._store.get(key)

    def set(self, key: str, value: Any) -> float:
        ts = time.time()
        self._store[key] = (ts, value)
        return ts
