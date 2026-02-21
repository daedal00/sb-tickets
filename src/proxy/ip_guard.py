"""Kill-switch: verify proxy IP != home IP before every scrape."""

import requests

from src.config import config
from src.monitoring.logger import log


class IPLeakError(Exception):
    """Raised when traffic would go through a home IP."""


def get_current_ip(proxy_url: str = "") -> str:
    """Get the external IP seen by the internet, optionally through a proxy."""
    proxies = {}
    if proxy_url:
        proxies = {
            "http": proxy_url,
            "https": proxy_url,
        }

    try:
        resp = requests.get(
            "https://api.ipify.org",
            headers={"User-Agent": "Mozilla/5.0"},
            proxies=proxies,
            timeout=15
        )
        resp.raise_for_status()
        return resp.text.strip()
    except Exception as e:
        log.error(f"Failed to check IP via ipify.org: {e}")
        raise


def verify_proxy_ip(proxy_url: str) -> str:
    """Verify that the proxy IP is NOT one of our home IPs.

    Returns the proxy's external IP on success.
    Raises IPLeakError if the IP matches a home IP.
    """
    if not config.HOME_IPS:
        log.warning("HOME_IPS not configured -- IP guard check skipped")
        return ""

    ip = get_current_ip(proxy_url)
    if ip in config.HOME_IPS:
        msg = f"IP LEAK DETECTED: proxy resolved to home IP {ip}. Halting."
        log.error(msg)
        raise IPLeakError(msg)

    log.info(f"IP guard OK: proxy IP is {ip}")
    return ip


def startup_check() -> None:
    """Run IP guard at startup. Verifies proxy is working and safe."""
    if not config.PROXY_HOST:
        log.warning("No proxy configured -- bypass mode enabled. Scraping from local IP.")
        return

    proxy_url = config.proxy_url
    verify_proxy_ip(proxy_url)
    log.info("Startup IP guard check passed")
