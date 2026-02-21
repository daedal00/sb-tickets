"""CDP-based network response capture for TM internal API responses."""

import json
import time
import threading
from dataclasses import dataclass, field

from seleniumbase import Driver

from src.monitoring.logger import log


# URL patterns that match TM's internal listing/offer API endpoints
_LISTING_URL_PATTERNS = [
    "/api/v2/offers",
    "/api/ismds/event/",
    "offerata",
]


@dataclass
class CapturedResponse:
    """A captured network response containing ticket data."""
    url: str
    status: int
    body: dict | list
    request_id: str


@dataclass
class NetworkInterceptor:
    """Captures XHR/fetch responses from TM's internal APIs via CDP.

    Enables the CDP Network domain, listens for responses matching
    TM listing endpoints, and collects the JSON response bodies.
    """
    driver: Driver
    captured: list[CapturedResponse] = field(default_factory=list)
    _pending_requests: dict[str, str] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def enable(self) -> None:
        """Enable CDP network interception."""
        self.driver.execute_cdp_cmd("Network.enable", {})
        log.debug("CDP Network.enable activated")

    def disable(self) -> None:
        """Disable CDP network interception."""
        try:
            self.driver.execute_cdp_cmd("Network.disable", {})
        except Exception:
            pass

    def poll_responses(self, timeout_s: float = 45.0) -> list[CapturedResponse]:
        """Poll for captured listing responses until timeout.

        Uses CDP to get performance log entries and match response URLs
        against known TM listing API patterns.

        Returns list of captured responses with ticket data.
        """
        start = time.time()
        poll_interval = 0.5

        while time.time() - start < timeout_s:
            self._process_network_logs()

            # Check if we have any listing responses
            with self._lock:
                if self.captured:
                    log.info(
                        f"Captured {len(self.captured)} listing response(s) "
                        f"in {time.time() - start:.1f}s"
                    )
                    return list(self.captured)

            time.sleep(poll_interval)

        log.warning(f"No listing responses captured within {timeout_s}s timeout")
        return []

    def _process_network_logs(self) -> None:
        """Process CDP network events to find listing API responses."""
        try:
            # Get all network response received events via performance logs
            logs = self.driver.get_log("performance")
        except Exception:
            logs = []

        for entry in logs:
            try:
                msg = json.loads(entry["message"])["message"]
                method = msg.get("method", "")
                params = msg.get("params", {})

                if method == "Network.responseReceived":
                    self._handle_response_received(params)

            except (json.JSONDecodeError, KeyError):
                continue

    def _handle_response_received(self, params: dict) -> None:
        """Handle a Network.responseReceived CDP event."""
        response = params.get("response", {})
        url = response.get("url", "")
        status = response.get("status", 0)
        request_id = params.get("requestId", "")

        if not _is_listing_url(url):
            return

        if status != 200:
            log.debug(f"Listing endpoint returned {status}: {url}")
            return

        # Fetch the response body via CDP
        try:
            body_result = self.driver.execute_cdp_cmd(
                "Network.getResponseBody",
                {"requestId": request_id},
            )
            body_text = body_result.get("body", "")
            if not body_text:
                return

            body = json.loads(body_text)

            captured = CapturedResponse(
                url=url,
                status=status,
                body=body,
                request_id=request_id,
            )

            with self._lock:
                self.captured.append(captured)

            log.info(f"Captured listing response from: {url[:100]}")

        except Exception as e:
            log.debug(f"Could not get response body for {url[:80]}: {e}")

    def get_all_listings(self) -> list[dict]:
        """Extract all listing objects from captured responses."""
        all_listings = []
        for resp in self.captured:
            listings = _extract_listings(resp.body)
            all_listings.extend(listings)
        return all_listings


def _is_listing_url(url: str) -> bool:
    """Check if a URL matches known TM listing API patterns."""
    return any(pattern in url for pattern in _LISTING_URL_PATTERNS)


def _extract_listings(body: dict | list) -> list[dict]:
    """Extract listing objects from various TM API response shapes."""
    if isinstance(body, list):
        return body

    if isinstance(body, dict):
        # Shape 1: { "_embedded": { "offer": [...] } }
        embedded = body.get("_embedded", {})
        if isinstance(embedded, dict):
            offers = embedded.get("offer", [])
            if isinstance(offers, list) and offers:
                return offers

        # Shape 2: { "offers": [...] }
        offers = body.get("offers", [])
        if isinstance(offers, list) and offers:
            return offers

        # Shape 3: { "items": [...] }
        items = body.get("items", [])
        if isinstance(items, list) and items:
            return items

        # Shape 4: { "data": [...] }
        data = body.get("data", [])
        if isinstance(data, list) and data:
            return data

    return []
