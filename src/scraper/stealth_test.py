"""Bot detection verification against sannysoft and other test sites."""

import time

from seleniumbase import Driver

from src.monitoring.logger import log
from src.proxy.proxy_manager import ProxyManager, ProxySession
from src.scraper.browser_pool import create_driver, close_driver
from src.scraper.fingerprint import generate_fingerprint


def run_stealth_test(proxy_session: ProxySession | None = None) -> dict:
    """Run stealth test against bot.sannysoft.com.

    Returns dict with test results and screenshot path.
    """
    fingerprint = generate_fingerprint()

    if proxy_session:
        driver = create_driver(proxy_session, fingerprint, headless=True, verify_ip=False)
    else:
        # No proxy -- direct connection for testing
        driver = Driver(
            uc=True,
            uc_cdp=True,
            agent=fingerprint.user_agent,
            headless2=True,
        )

    results = {"passed": False, "details": {}}

    try:
        log.info("Running stealth test against bot.sannysoft.com...")
        driver.uc_open_with_reconnect("https://bot.sannysoft.com/", reconnect_time=4)
        time.sleep(3)

        # Check key detection points
        checks = {
            "webdriver": _check_element_text(driver, "#webdriver-result"),
            "chrome": _check_element_text(driver, "#chrome-result"),
            "permissions": _check_element_text(driver, "#permissions-result"),
            "plugins_length": _check_element_text(driver, "#plugins-length-result"),
            "languages": _check_element_text(driver, "#languages-result"),
        }

        results["details"] = checks

        # Count failures
        failures = [k for k, v in checks.items() if v and "FAIL" in v.upper()]
        results["passed"] = len(failures) == 0
        results["failures"] = failures

        if results["passed"]:
            log.info("Stealth test PASSED -- all checks green")
        else:
            log.warning(f"Stealth test had failures: {failures}")

        # Save screenshot for manual review
        try:
            driver.save_screenshot("stealth_test_result.png")
            results["screenshot"] = "stealth_test_result.png"
            log.info("Screenshot saved to stealth_test_result.png")
        except Exception:
            pass

    except Exception as e:
        log.error(f"Stealth test error: {e}")
        results["error"] = str(e)
    finally:
        close_driver(driver)

    return results


def _check_element_text(driver: Driver, selector: str) -> str:
    """Extract text from an element, return empty string if not found."""
    try:
        el = driver.find_element("css selector", selector)
        return el.text.strip() if el else ""
    except Exception:
        return ""


if __name__ == "__main__":
    # Run standalone stealth test
    result = run_stealth_test()
    print(f"\nStealth test result: {'PASS' if result['passed'] else 'FAIL'}")
    for k, v in result.get("details", {}).items():
        print(f"  {k}: {v}")
