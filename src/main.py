"""Entry point + orchestrator for TM ticket scraper."""

import argparse
import sys

from src.config import config
from src.monitoring.logger import log
from src.monitoring.metrics import metrics
from src.monitoring.alerter import send_alert
from src.proxy.ip_guard import startup_check
from src.proxy.proxy_manager import ProxyManager
from src.scheduler.job_queue import JobQueue
from src.storage.event_source import load_events


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ticketmaster live ticket scraper"
    )
    parser.add_argument(
        "--events",
        default=config.EVENT_FILE,
        help="Path to events JSON/CSV file (default: %(default)s)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=config.WORKERS,
        help="Number of concurrent workers (default: %(default)s)",
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=config.MAX_RETRIES,
        help="Max retries per event (default: %(default)s)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse and validate but don't upload to S3",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Limit number of events to scrape (0 = all)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    log.info("=== TM Scraper Starting ===")
    log.info(f"Workers: {args.workers}, Max retries: {args.max_retries}")

    # 1. IP safety check
    try:
        startup_check()
    except Exception as e:
        log.error(f"Startup IP check FAILED: {e}")
        send_alert(f"TM Scraper IP check FAILED: {e}")
        return 1

    # 2. Load events
    try:
        events = load_events(args.events)
    except Exception as e:
        log.error(f"Failed to load events: {e}")
        return 1

    if args.limit > 0:
        events = events[: args.limit]
        log.info(f"Limited to {len(events)} events")

    log.info(f"Loaded {len(events)} events to scrape")

    # 3. Initialize proxy manager and job queue
    proxy_manager = ProxyManager()
    queue = JobQueue(
        proxy_manager=proxy_manager,
        max_workers=args.workers,
        max_retries=args.max_retries,
        dry_run=args.dry_run,
    )

    # 4. Run
    summary = queue.process_events(events)

    # 5. Record metrics
    metrics.record_run(summary)

    # 6. Alert on low success rate
    if summary.total > 0 and summary.success_rate < 0.9:
        msg = (
            f"TM Scraper low success rate: {summary.success_rate:.1%} "
            f"({summary.success}/{summary.total})"
        )
        log.warning(msg)
        send_alert(msg)

    log.info("=== TM Scraper Finished ===")
    return 0 if summary.failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
