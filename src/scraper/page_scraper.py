"""Single event scrape orchestration."""

import time
from dataclasses import dataclass

from src.config import config
from src.monitoring.logger import log
from src.proxy.proxy_manager import ProxyManager, ProxySession
from src.scraper.browser_pool import create_driver, close_driver
from src.scraper.fingerprint import generate_fingerprint
from src.scraper.network_interceptor import NetworkInterceptor
from src.utils.timing import pre_navigation_delay, post_load_delay


@dataclass
class ScrapeResult:
    event_id: str
    success: bool
    listings: list[dict]
    elapsed_s: float
    error: str = ""
    proxy_ip: str = ""


def scrape_event(
    event_id: str,
    proxy_session: ProxySession,
    verify_ip: bool = True,
) -> ScrapeResult:
    """Scrape a single TM event page and capture listing data.

    Flow:
    1. Create fresh driver with unique fingerprint + proxy
    2. Enable CDP network interception
    3. Navigate to TM event page (SB handles Akamai challenge)
    4. Wait for and capture listing API responses
    5. Extract listing data from captured responses
    6. Close driver (fresh context per event)
    """
    start = time.time()
    fingerprint = generate_fingerprint()
    driver = None

    try:
        driver = create_driver(
            proxy_session,
            fingerprint,
            headless=True,
            verify_ip=verify_ip,
        )

        # Enable CDP network interception before navigation
        interceptor = NetworkInterceptor(driver=driver)
        interceptor.enable()

        # Enable performance logging for CDP events
        driver.execute_cdp_cmd(
            "Performance.enable",
            {},
        )

        # Human-like pre-navigation delay
        pre_navigation_delay()

        # Navigate to TM event page
        url = f"https://www.ticketmaster.com/event/{event_id}"
        log.info(f"Navigating to {url}")

        try:
            driver.uc_open_with_reconnect(url, reconnect_time=6)
        except Exception as e:
            log.warning(f"Navigation error for {event_id}, trying standard get: {e}")
            driver.get(url)

        # Post-load delay (human-like)
        post_load_delay()

        # Simulate minimal human interaction
        _simulate_human_behavior(driver)

        # Poll for listing API responses
        captured = interceptor.poll_responses(timeout_s=config.PAGE_TIMEOUT_S)
        listings = interceptor.get_all_listings()

        interceptor.disable()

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


def _simulate_human_behavior(driver) -> None:
    """Minimal human-like interaction to appear natural."""
    try:
        # Small scroll to simulate reading
        driver.execute_script("window.scrollBy(0, Math.random() * 300 + 100);")
        time.sleep(0.5 + 0.5 * __import__("random").random())
    except Exception:
        pass
