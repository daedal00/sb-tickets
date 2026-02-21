"""Manages SeleniumBase UC CDP driver instances."""

from seleniumbase import Driver

from src.monitoring.logger import log
from src.proxy.ip_guard import verify_proxy_ip
from src.proxy.proxy_manager import ProxySession


def create_driver(
    proxy_session: ProxySession,
    headless: bool = True,
    verify_ip: bool = True,
) -> Driver:
    """Create a fresh SeleniumBase UC CDP driver.

    Each driver gets a fresh cookie/storage context.
    SeleniumBase UC mode handles fingerprint stealth automatically.

    Args:
        proxy_session: Proxy session for this driver.
        headless: Use CDP-based headless mode.
        verify_ip: Run IP guard check before creating driver.

    Returns:
        Configured SeleniumBase Driver instance.
    """
    from src.config import config
    
    # Determine if we should use a proxy
    use_proxy = bool(config.PROXY_HOST)

    if verify_ip and use_proxy:
        verify_proxy_ip(proxy_session.url)

    proxy_display = proxy_session.host if use_proxy else "LOCAL"
    log.info(f"Creating driver: proxy={proxy_display}, headless={headless}")

    driver_args = {
        "uc": True,
        "uc_cdp": True,
        "headless2": headless,
    }
    
    if use_proxy:
        driver_args["proxy"] = proxy_session.selenium_proxy

    driver = Driver(**driver_args)

    return driver


def close_driver(driver: Driver) -> None:
    """Safely close a driver instance."""
    try:
        driver.quit()
    except Exception as e:
        log.warning(f"Error closing driver: {e}")
