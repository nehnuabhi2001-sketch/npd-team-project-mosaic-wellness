from __future__ import annotations

import time
from threading import Lock
from typing import Dict, Generic, Optional, Tuple, TypeVar

T = TypeVar("T")


class TTLCache(Generic[T]):
    """Minimal in-memory TTL cache for query-level response reuse."""

    def __init__(self, ttl_seconds: int) -> None:
        self.ttl_seconds = ttl_seconds
        self._store: Dict[str, Tuple[float, T]] = {}
        self._lock = Lock()

    def get(self, key: str) -> Optional[T]:
        now = time.time()
        with self._lock:
            value = self._store.get(key)
            if value is None:
                return None

            expires_at, payload = value
            if expires_at < now:
                self._store.pop(key, None)
                return None
            return payload

    def set(self, key: str, payload: T) -> None:
        expires_at = time.time() + self.ttl_seconds
        with self._lock:
            self._store[key] = (expires_at, payload)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()
