"""Success/failure/captcha counters and latency tracking."""

import threading
from dataclasses import dataclass, field

from src.monitoring.logger import log


@dataclass
class _Metrics:
    success_count: int = 0
    failure_count: int = 0
    captcha_count: int = 0
    listing_counts: list[int] = field(default_factory=list)
    latencies: list[float] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def record_success(self, event_id: str, listing_count: int, latency_s: float) -> None:
        with self._lock:
            self.success_count += 1
            self.listing_counts.append(listing_count)
            self.latencies.append(latency_s)

    def record_failure(self, event_id: str, error: str) -> None:
        with self._lock:
            self.failure_count += 1
        log.warning(f"FAIL {event_id}: {error}")

    def record_captcha(self, event_id: str) -> None:
        with self._lock:
            self.captcha_count += 1

    def record_run(self, summary) -> None:
        """Record final run summary."""
        log.info(
            f"Metrics: {summary.success}/{summary.total} success, "
            f"{summary.failed} failed, "
            f"{summary.total_listings} total listings, "
            f"{summary.duration_s / 60:.1f} min"
        )

    @property
    def success_rate(self) -> float:
        total = self.success_count + self.failure_count
        if total == 0:
            return 0.0
        return self.success_count / total

    @property
    def avg_listings(self) -> float:
        if not self.listing_counts:
            return 0.0
        return sum(self.listing_counts) / len(self.listing_counts)

    @property
    def avg_latency(self) -> float:
        if not self.latencies:
            return 0.0
        return sum(self.latencies) / len(self.latencies)


metrics = _Metrics()
