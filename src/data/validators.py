"""Sanity checks before S3 upload -- prevent bad data from causing false repricing."""

from src.monitoring.logger import log


class ValidationError(Exception):
    pass


def validate_compact_listings(
    listings: list[dict],
    event_id: str,
) -> list[dict]:
    """Validate and filter compact listings. Returns clean listings.

    Checks:
    - Price > 0 and < $100,000
    - Section is non-empty
    - Start seat <= end seat (when both present)
    - Skips parking tickets
    - Warns on suspiciously low counts
    """
    valid = []
    skipped_parking = 0
    skipped_invalid = 0

    for ticket in listings:
        # Skip parking tickets
        if _is_parking(ticket):
            skipped_parking += 1
            continue

        # Price validation
        price = ticket.get("p", 0)
        if not isinstance(price, (int, float)) or price <= 0 or price > 100_000:
            log.debug(
                f"Event {event_id}: invalid price {price} for listing {ticket.get('id')}"
            )
            skipped_invalid += 1
            continue

        # Section must be non-empty
        section = ticket.get("s", "")
        if not section or not str(section).strip():
            log.debug(
                f"Event {event_id}: empty section for listing {ticket.get('id')}"
            )
            skipped_invalid += 1
            continue

        # Seat range validation
        ss = ticket.get("ss", 0)
        se = ticket.get("se", 0)
        if ss and se and ss > se:
            log.debug(
                f"Event {event_id}: start seat {ss} > end seat {se} "
                f"for listing {ticket.get('id')}"
            )
            skipped_invalid += 1
            continue

        valid.append(ticket)

    if skipped_parking:
        log.info(f"Event {event_id}: skipped {skipped_parking} parking tickets")
    if skipped_invalid:
        log.warning(f"Event {event_id}: skipped {skipped_invalid} invalid listings")

    # Warn if suspiciously low
    if 0 < len(valid) < 5:
        log.warning(
            f"Event {event_id}: only {len(valid)} valid listings -- may be incomplete"
        )

    return valid


def _is_parking(ticket: dict) -> bool:
    """Check if a ticket is a parking pass (should be excluded)."""
    check_fields = [
        str(ticket.get("s", "")),
        str(ticket.get("r", "")),
        str(ticket.get("n", "")),
    ]
    for val in check_fields:
        if "park" in val.lower():
            return True
    return False
