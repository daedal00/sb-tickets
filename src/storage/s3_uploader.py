"""Gzip + upload compact listings to S3.

Matches S3Helper.UploadApiResponseToS3() pattern from s3Helper.cs:112-161.
Path: tmscrape/{yyyy-MM-dd}/{eventId}/{HHmmss}.json.gz
"""

import gzip
import json
from datetime import datetime, timezone

import boto3
from botocore.exceptions import ClientError

from src.config import config
from src.monitoring.logger import log
from src.utils.retry import retry_with_backoff


_s3_client = None


def _get_s3_client():
    global _s3_client
    if _s3_client is None:
        _s3_client = boto3.client("s3", region_name=config.S3_REGION)
    return _s3_client


def build_s3_key(event_id: str, now: datetime | None = None) -> str:
    """Build S3 key: tmscrape/{yyyy-MM-dd}/{eventId}/{HHmmss}.json.gz"""
    if now is None:
        now = datetime.now(timezone.utc)
    date_str = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%H%M%S")
    return f"{config.S3_PREFIX}/{date_str}/{event_id}/{time_str}.json.gz"


@retry_with_backoff(max_retries=3, base_delay=1.0, retryable=(ClientError, OSError))
def upload_listings(event_id: str, compact_listings: list[dict]) -> str:
    """Gzip compress and upload compact listings to S3.

    Args:
        event_id: TM event ID.
        compact_listings: List of compact format dicts.

    Returns:
        S3 key of uploaded object.
    """
    s3_key = build_s3_key(event_id)

    json_bytes = json.dumps(compact_listings).encode("utf-8")
    gzipped = gzip.compress(json_bytes)

    _get_s3_client().put_object(
        Bucket=config.S3_BUCKET,
        Key=s3_key,
        Body=gzipped,
        Metadata={
            "event_id": event_id,
            "source": "tmscrape",
            "listing_count": str(len(compact_listings)),
        },
    )

    log.info(
        f"S3 upload OK: s3://{config.S3_BUCKET}/{s3_key} "
        f"({len(compact_listings)} listings, {len(gzipped)} bytes)"
    )
    return s3_key
