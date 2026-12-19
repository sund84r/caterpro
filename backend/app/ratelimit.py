"""In-process sliding window for authentication attempts."""

import threading
import time
from collections import deque


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window_seconds: float) -> tuple[bool, int]:
        """Record an attempt. Return (allowed, retry_after_seconds)."""
        if limit < 1 or window_seconds <= 0:
            return True, 0
        moment = time.monotonic()
        with self._lock:
            bucket = self._hits.setdefault(key, deque())
            cutoff = moment - window_seconds
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry = int(bucket[0] + window_seconds - moment) + 1
                return False, max(retry, 1)
            bucket.append(moment)
            return True, 0
