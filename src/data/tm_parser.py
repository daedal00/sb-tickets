"""Parse TM consumer API response shapes into normalized listing dicts."""

from src.monitoring.logger import log


def parse_tm_listing(raw: dict) -> dict | None:
    """Parse a single TM consumer API listing into a normalized dict.

    Handles multiple response shapes from different TM internal endpoints.
    Returns None if the listing can't be parsed.
    """
    try:
        return {
            "section": _extract_section(raw),
            "row": _extract_row(raw),
            "price": _extract_price(raw),
            "listing_id": _extract_listing_id(raw),
            "note": _derive_note(raw),
            "delivery_type": _extract_delivery_type(raw),
            "in_hand_date": _extract_in_hand_date(raw),
            "seat_start": _extract_seat_start(raw),
            "seat_end": _extract_seat_end(raw),
            "quantity": _extract_quantity(raw),
            "type": raw.get("type", ""),
        }
    except Exception as e:
        log.debug(f"Failed to parse listing: {e}")
        return None


def parse_tm_listings(raw_listings: list[dict]) -> list[dict]:
    """Parse a list of raw TM listings, skipping unparseable ones."""
    parsed = []
    for raw in raw_listings:
        result = parse_tm_listing(raw)
        if result is not None:
            parsed.append(result)
    return parsed


def _extract_section(raw: dict) -> str:
    """Extract section name, trying multiple response shapes."""
    # Shape 1: { "area": { "name": "Section 103" } }
    area = raw.get("area", {})
    if isinstance(area, dict):
        name = area.get("name", "")
        if name:
            return name

    # Shape 2: { "section": "103" }
    section = raw.get("section", "")
    if section:
        return str(section)

    # Shape 3: { "sectionName": "Section 103" }
    return raw.get("sectionName", "")


def _extract_row(raw: dict) -> str:
    row = raw.get("row", "")
    if not row:
        row = raw.get("rowName", "")
    return str(row)


def _extract_price(raw: dict) -> float:
    """Extract the total buyer-pays price."""
    # Direct totalPrice field
    price = raw.get("totalPrice")
    if price is not None:
        return float(price)

    # Nested in priceLevels
    price_levels = raw.get("priceLevels", [])
    if price_levels and isinstance(price_levels, list):
        level = price_levels[0]
        if isinstance(level, dict):
            tp = level.get("totalPrice")
            if tp is not None:
                return float(tp)

    # Fallback to "price"
    price = raw.get("price")
    if price is not None:
        return float(price)

    # Nested pricing object
    pricing = raw.get("pricing", {})
    if isinstance(pricing, dict):
        tp = pricing.get("total") or pricing.get("totalPrice")
        if tp is not None:
            return float(tp)

    return 0.0


def _extract_listing_id(raw: dict) -> int:
    """Extract listing ID as integer."""
    for key in ("listingId", "offerId", "id"):
        val = raw.get(key)
        if val is not None:
            try:
                return int(val)
            except (ValueError, TypeError):
                continue
    return 0


def _derive_note(raw: dict) -> str:
    """Derive note field -- 'XFER' for resale transfers."""
    listing_type = raw.get("type", "").lower()
    delivery = raw.get("deliveryType", "").lower()
    note = raw.get("note", "") or raw.get("notes", "")

    if listing_type == "resale" or "transfer" in delivery:
        return "XFER"
    if note:
        return str(note)
    return ""


def _extract_delivery_type(raw: dict) -> str:
    dt = raw.get("deliveryType", "")
    if not dt:
        delivery = raw.get("delivery", {})
        if isinstance(delivery, dict):
            dt = delivery.get("type", "")
    return str(dt).lower()


def _extract_in_hand_date(raw: dict) -> str:
    """Extract in-hand date as yyyy-MM-dd string."""
    ihd = raw.get("inHandDate", "") or raw.get("in_hand_date", "")
    if ihd and len(str(ihd)) >= 10:
        return str(ihd)[:10]
    return ""


def _extract_seat_start(raw: dict) -> int:
    """Extract start seat number."""
    # Shape 1: { "seats": { "start": "1" } }
    seats = raw.get("seats", {})
    if isinstance(seats, dict):
        start = seats.get("start") or seats.get("from")
        if start is not None:
            return _safe_int(start)

    # Shape 2: { "seatFrom": "1" }
    sf = raw.get("seatFrom") or raw.get("startSeat")
    if sf is not None:
        return _safe_int(sf)

    # Shape 3: seatsAvailable array
    sa = raw.get("seatsAvailable", [])
    if sa and isinstance(sa, list):
        return _safe_int(sa[0])

    return 0


def _extract_seat_end(raw: dict) -> int:
    """Extract end seat number."""
    seats = raw.get("seats", {})
    if isinstance(seats, dict):
        end = seats.get("end") or seats.get("to")
        if end is not None:
            return _safe_int(end)

    se = raw.get("seatTo") or raw.get("endSeat")
    if se is not None:
        return _safe_int(se)

    sa = raw.get("seatsAvailable", [])
    if sa and isinstance(sa, list):
        return _safe_int(sa[-1])

    return 0


def _extract_quantity(raw: dict) -> int:
    qty = raw.get("quantity") or raw.get("qty")
    if qty is not None:
        return _safe_int(qty)
    return 0


def _safe_int(val) -> int:
    try:
        return int(val)
    except (ValueError, TypeError):
        return 0
