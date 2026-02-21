"""Single event scrape orchestration — fast DOM-based extraction."""

import time
from dataclasses import dataclass

from src.config import config
from src.monitoring.logger import log
from src.proxy.proxy_manager import ProxySession
from src.scraper.browser_pool import create_driver, close_driver
from src.scraper.network_interceptor import NetworkInterceptor, CapturedOffer


@dataclass
class ScrapeResult:
    event_id: str
    success: bool
    listings: list[dict]
    elapsed_s: float
    error: str = ""


def scrape_event(
    event_id: str,
    proxy_session: ProxySession,
    verify_ip: bool = True,
) -> ScrapeResult:
    """Scrape a single TM event page and extract ticket data from the DOM.

    Flow:
    1. Create fresh UC driver (clean fingerprint)
    2. Navigate to TM event page
    3. Wait for DOM to render quick-picks ticket elements
    4. Extract section, row, price, fees from DOM
    5. Close driver
    """
    start = time.time()
    driver = None

    try:
        driver = create_driver(
            proxy_session,
            headless=False,
            verify_ip=verify_ip,
        )

        interceptor = NetworkInterceptor(driver=driver)

        # Navigate directly
        url = f"https://www.ticketmaster.com/event/{event_id}"
        log.info(f"Navigating to {url}")
        driver.get(url)

        # Poll DOM for ticket elements (polls every 1s, times out at PAGE_TIMEOUT_S)
        offers = interceptor.poll_and_parse(timeout_s=config.PAGE_TIMEOUT_S)

        # Convert CapturedOffer objects to dicts for CSV output
        listings = [_offer_to_dict(o) for o in offers]

        elapsed = time.time() - start
        log.info(
            f"Event {event_id}: captured {len(listings)} listings in {elapsed:.1f}s"
        )

        return ScrapeResult(
            event_id=event_id,
            success=len(listings) > 0,
            listings=listings,
            elapsed_s=elapsed,
        )

    except Exception as e:
        elapsed = time.time() - start
        log.error(f"Event {event_id}: scrape failed after {elapsed:.1f}s: {e}")
        return ScrapeResult(
            event_id=event_id,
            success=False,
            listings=[],
            elapsed_s=elapsed,
            error=str(e),
        )

    finally:
        if driver:
            close_driver(driver)


def _offer_to_dict(offer: CapturedOffer) -> dict:
    """Convert a CapturedOffer to a flat dict for CSV output."""
    seats = ""
    if offer.seat_from and offer.seat_to:
        seats = f"{offer.seat_from}-{offer.seat_to}"
    elif offer.seat_from:
        seats = offer.seat_from

    return {
        "section": offer.section,
        "row": offer.row,
        "seats": seats,
        "qty": offer.qty,
        "total_price": offer.total_price,
        "list_price": offer.list_price,
        "face_value": offer.face_value,
        "currency": offer.currency,
        "total_fees": round(offer.total_fees, 2),
        "type": offer.inventory_type,
        "seller_notes": offer.seller_notes,
        "offer_id": offer.offer_id,
        "listing_id": offer.listing_id,
    }
