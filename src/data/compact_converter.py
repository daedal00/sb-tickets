"""Convert parsed TM listings to compact S3 format.

Replicates ConvertFormatZhapiForS3() from EiMarketplaceApiComponent.cs:997-1045.

Compact format: {s, r, p, id, n, nb, sm, ihd, ss, se}
"""

import re

from src.monitoring.logger import log

# Map TM delivery types to shipping method integers
# matching the existing system's conventions
_SHIPPING_METHOD_MAP = {
    "electronic": 1,
    "mobile": 1,
    "eticket": 1,
    "instant": 2,
    "ups": 3,
    "fedex": 3,
    "willcall": 4,
    "will_call": 4,
    "flash": 5,
    "transfer": 1,
}

_SECTION_PREFIX_RE = re.compile(r"^(?:Section|Sec\.?|SEC)\s+", re.IGNORECASE)


def to_compact(parsed: dict) -> dict:
    """Convert a parsed TM listing to compact S3 format.

    Args:
        parsed: Normalized listing dict from tm_parser.parse_tm_listing().

    Returns:
        Compact dict with keys: s, r, p, id, n, nb, sm, ihd, ss, se
    """
    section = _strip_section_prefix(parsed.get("section", ""))
    delivery = parsed.get("delivery_type", "")
    sm = _SHIPPING_METHOD_MAP.get(delivery, 0)

    return {
        "s": section,
        "r": parsed.get("row", ""),
        "p": parsed.get("price", 0),
        "id": parsed.get("listing_id", 0),
        "n": parsed.get("note", ""),
        "nb": "",  # Consumer scrape has no broker notes
        "sm": sm,
        "ihd": parsed.get("in_hand_date", ""),
        "ss": parsed.get("seat_start", 0),
        "se": parsed.get("seat_end", 0),
    }


def to_compact_list(parsed_listings: list[dict]) -> list[dict]:
    """Convert a list of parsed listings to compact format."""
    result = []
    for parsed in parsed_listings:
        try:
            compact = to_compact(parsed)
            result.append(compact)
        except Exception as e:
            log.debug(f"Failed to convert listing to compact: {e}")
    return result


def _strip_section_prefix(section: str) -> str:
    """Strip 'Section ' prefix from section names. 'Section 103' -> '103'."""
    return _SECTION_PREFIX_RE.sub("", section).strip()
