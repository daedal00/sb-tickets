"""Concurrent worker pool with retry for scraping events."""

import time
import random
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field

from src.config import config
from src.data.compact_converter import to_compact_list
from src.data.tm_parser import parse_tm_listings
from src.data.validators import validate_compact_listings
from src.monitoring.logger import log
from src.proxy.proxy_manager import ProxyManager
from src.scheduler.rate_limiter import RateLimiter
from src.scraper.page_scraper import scrape_event, ScrapeResult
from src.storage.event_source import EventToScrape
from src.storage.s3_uploader import upload_listings
from src.utils.timing import inter_event_delay


@dataclass
class RunSummary:
    total: int = 0
    success: int = 0
    failed: int = 0
    skipped: int = 0
    total_listings: int = 0
    duration_s: float = 0.0

    @property
    def success_rate(self) -> float:
        if self.total == 0:
            return 0.0
        return self.success / self.total


class JobQueue:
    """Manages concurrent scraping of events with retry logic."""

    def __init__(
        self,
        proxy_manager: ProxyManager,
        max_workers: int | None = None,
        max_retries: int | None = None,
        dry_run: bool = False,
    ):
        self.proxy_manager = proxy_manager
        self.max_workers = max_workers or config.WORKERS
        self.max_retries = max_retries or config.MAX_RETRIES
        self.dry_run = dry_run
        self.rate_limiter = RateLimiter(max_per_minute=3.0)
        self._summary = RunSummary()
        self._lock = threading.Lock()
        self._processed_count = 0

    def process_events(self, events: list[EventToScrape]) -> RunSummary:
        """Process all events with concurrent workers.

        Each worker:
        1. Gets a fresh proxy session
        2. Scrapes one event
        3. Parses + converts + validates data
        4. Uploads to S3
        5. Delays before next event
        """
        self._summary = RunSummary(total=len(events))
        self._processed_count = 0
        start = time.time()

        log.info(
            f"Starting scrape run: {len(events)} events, "
            f"{self.max_workers} workers, "
            f"max {self.max_retries} retries"
        )

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(self._process_single, event): event
                for event in events
            }

            for future in as_completed(futures):
                event = futures[future]
                try:
                    future.result()
                except Exception as e:
                    log.error(f"Unhandled error for {event.event_id}: {e}")
                    with self._lock:
                        self._summary.failed += 1

        self._summary.duration_s = time.time() - start
        self._log_final_summary()
        return self._summary

    def _process_single(self, event: EventToScrape) -> None:
        """Process a single event with retries."""
        self.rate_limiter.wait()

        for attempt in range(1, self.max_retries + 1):
            proxy_session = self.proxy_manager.get_session(event.event_id)

            try:
                # Only verify IP on first attempt to save time
                result = scrape_event(
                    event_id=event.event_id,
                    proxy_session=proxy_session,
                    verify_ip=(attempt == 1),
                )

                if result.success and result.listings:
                    self._handle_success(event, result)
                    return
                elif not result.success and attempt < self.max_retries:
                    log.warning(
                        f"Event {event.event_id}: attempt {attempt}/{self.max_retries} "
                        f"failed: {result.error}. Retrying with fresh proxy..."
                    )
                    inter_event_delay()
                    continue
                else:
                    # Final attempt failed or no listings
                    with self._lock:
                        self._summary.failed += 1
                    if not result.success:
                        log.error(
                            f"Event {event.event_id}: all {self.max_retries} attempts failed"
                        )
                    else:
                        log.warning(
                            f"Event {event.event_id}: 0 listings captured"
                        )
                    return

            except Exception as e:
                log.error(f"Event {event.event_id} attempt {attempt}: {e}")
                if attempt == self.max_retries:
                    with self._lock:
                        self._summary.failed += 1
                    return
            finally:
                self.proxy_manager.release_session(event.event_id)
                inter_event_delay()

    def _handle_success(self, event: EventToScrape, result: ScrapeResult) -> None:
        """Parse, convert, validate, and upload successful scrape results."""
        # Parse raw TM listings
        parsed = parse_tm_listings(result.listings)
        if not parsed:
            log.warning(f"Event {event.event_id}: no parseable listings")
            with self._lock:
                self._summary.failed += 1
            return

        # Convert to compact format
        compact = to_compact_list(parsed)

        # Validate
        valid = validate_compact_listings(compact, event.event_id)
        if not valid:
            log.warning(f"Event {event.event_id}: no valid listings after validation")
            with self._lock:
                self._summary.failed += 1
            return

        # Upload to S3
        if not self.dry_run:
            try:
                upload_listings(event.event_id, valid)
            except Exception as e:
                log.error(f"Event {event.event_id}: S3 upload failed: {e}")
                with self._lock:
                    self._summary.failed += 1
                return
        else:
            log.info(f"[DRY RUN] Would upload {len(valid)} listings for {event.event_id}")

        with self._lock:
            self._summary.success += 1
            self._summary.total_listings += len(valid)
            self._processed_count += 1

        # Progress logging
        if self._processed_count % 50 == 0:
            self._log_progress()

    def _log_progress(self) -> None:
        log.info(
            f"Progress: {self._processed_count}/{self._summary.total} events "
            f"({self._summary.success} ok, {self._summary.failed} failed)"
        )

    def _log_final_summary(self) -> None:
        s = self._summary
        mins = s.duration_s / 60
        log.info(
            f"=== Run Complete ===\n"
            f"  Total events: {s.total}\n"
            f"  Success: {s.success} ({s.success_rate:.1%})\n"
            f"  Failed: {s.failed}\n"
            f"  Total listings: {s.total_listings}\n"
            f"  Duration: {mins:.1f} min"
        )
