"""Save compact listings to a local CSV file for testing.

Temporarily replaces S3 upload functionality for local testing.
Path: test_output.csv
"""

import csv
import os
from datetime import datetime, timezone

from src.monitoring.logger import log
from src.utils.retry import retry_with_backoff

# Column order for CSV output
CSV_FIELDS = [
    "timestamp",
    "event_id",
    "section",
    "row",
    "seats",
    "qty",
    "total_price",
    "list_price",
    "face_value",
    "currency",
    "total_fees",
    "type",
    "seller_notes",
    "offer_id",
    "listing_id",
]


@retry_with_backoff(max_retries=3, base_delay=1.0, retryable=(OSError,))
def upload_listings(event_id: str, compact_listings: list[dict]) -> str:
    """Save listings to a local CSV file for testing.

    Args:
        event_id: TM event ID.
        compact_listings: List of offer dicts from page_scraper.

    Returns:
        The output file path.
    """
    if not compact_listings:
        log.warning(f"No listings to save for event {event_id}")
        return ""

    file_path = "test_output.csv"
    file_exists = os.path.isfile(file_path)
    timestamp = datetime.now(timezone.utc).isoformat()

    try:
        with open(file_path, 'a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction='ignore')

            if not file_exists:
                writer.writeheader()

            for item in compact_listings:
                row = {
                    "timestamp": timestamp,
                    "event_id": event_id,
                    **item,
                }
                writer.writerow(row)

        log.info(
            f"CSV save OK: {file_path} "
            f"({len(compact_listings)} listings for event {event_id})"
        )
        return file_path
    except Exception as e:
        log.error(f"Failed to write CSV for event {event_id}: {e}")
        raise
