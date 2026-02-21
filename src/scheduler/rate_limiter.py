"""Per-proxy request pacing to stay under detection thresholds."""

import threading
import time


class RateLimiter:
    """Token-bucket rate limiter. Enforces max N requests per minute."""

    def __init__(self, max_per_minute: float = 3.0):
        self._interval = 60.0 / max_per_minute
        self._last_call = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        """Block until it's safe to make the next request."""
        with self._lock:
            now = time.time()
            elapsed = now - self._last_call
            if elapsed < self._interval:
                time.sleep(self._interval - elapsed)
            self._last_call = time.time()
