"""Manages SeleniumBase UC CDP driver instances with fingerprint diversity."""

from seleniumbase import Driver

from src.monitoring.logger import log
from src.proxy.ip_guard import verify_proxy_ip
from src.proxy.proxy_manager import ProxySession
from src.scraper.fingerprint import Fingerprint, generate_fingerprint


def create_driver(
    proxy_session: ProxySession,
    fingerprint: Fingerprint | None = None,
    headless: bool = True,
    verify_ip: bool = True,
) -> Driver:
    """Create a fresh SeleniumBase UC CDP driver with unique fingerprint.

    Each driver gets:
    - Unique proxy session (different residential IP)
    - Unique User-Agent from curated pool
    - Unique screen resolution
    - Fresh cookie/storage context

    Args:
        proxy_session: StarVPN proxy session for this driver.
        fingerprint: Browser fingerprint. Generated if not provided.
        headless: Use CDP-based headless mode (not --headless flag).
        verify_ip: Run IP guard check before creating driver.

    Returns:
        Configured SeleniumBase Driver instance.
    """
    if fingerprint is None:
        fingerprint = generate_fingerprint()

    if verify_ip:
        verify_proxy_ip(proxy_session.url)

    log.info(
        f"Creating driver: proxy={proxy_session.session_id}, "
        f"ua={fingerprint.user_agent[:50]}..., "
        f"res={fingerprint.screen_width}x{fingerprint.screen_height}"
    )

    driver = Driver(
        uc=True,
        uc_cdp=True,
        proxy=proxy_session.selenium_proxy,
        agent=fingerprint.user_agent,
        headless2=headless,  # CDP-based headless, not --headless flag
    )

    # Set window size to match fingerprint resolution
    driver.set_window_size(fingerprint.screen_width, fingerprint.screen_height)

    # Override timezone and platform via CDP
    try:
        driver.execute_cdp_cmd(
            "Emulation.setTimezoneOverride",
            {"timezoneId": fingerprint.timezone},
        )
    except Exception as e:
        log.warning(f"Could not set timezone override: {e}")

    try:
        driver.execute_cdp_cmd(
            "Emulation.setLocaleOverride",
            {"locale": fingerprint.locale},
        )
    except Exception as e:
        log.debug(f"Locale override not supported: {e}")

    return driver


def close_driver(driver: Driver) -> None:
    """Safely close a driver instance."""
    try:
        driver.quit()
    except Exception as e:
        log.warning(f"Error closing driver: {e}")
