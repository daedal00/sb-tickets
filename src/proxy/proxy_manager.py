"""StarVPN static residential proxy wrapper and IP rotation via API."""

import requests
import time
from src.config import config
from src.monitoring.logger import log

class ProxySession:
    """Represents the static proxy connection."""

    def __init__(self):
        self.host = config.PROXY_HOST
        self.port = config.PROXY_PORT
        self.proxy_type = config.PROXY_TYPE
        self.user = config.PROXY_USER
        self.password = config.PROXY_PASS

    @property
    def url(self) -> str:
        if self.user and self.password:
            return f"{self.proxy_type}://{self.user}:{self.password}@{self.host}:{self.port}"
        return f"{self.proxy_type}://{self.host}:{self.port}"

    @property
    def selenium_proxy(self) -> str:
        """Format for SeleniumBase --proxy flag."""
        if self.user and self.password:
            return f"{self.user}:{self.password}@{self.host}:{self.port}"
        return f"{self.host}:{self.port}"

    def __repr__(self) -> str:
        return f"ProxySession({self.host}:{self.port})"


class ProxyManager:
    """Manages the proxy session and rotates IP via StarVPN API."""

    def __init__(self):
        self._session = ProxySession()
        self._active_sessions: dict[str, ProxySession] = {}

    def rotate_ip(self) -> bool:
        """Rotates the IP for the Static Residential slot via StarVPN API."""
        log.info("Requesting new IP from StarVPN API...")
        payload = {
            "email": config.STARVPN_EMAIL,
            "auth_token": config.STARVPN_AUTH_TOKEN,
            "custom": 1,
            "command": "ip_update_now",
            "port": config.STARVPN_SLOT_PORT,
            "ip_type": config.STARVPN_IP_TYPE,
        }
        
        try:
            response = requests.post("https://api.starhome.io", json=payload, timeout=15)
            response.raise_for_status()
            # The API response is often plain text/json, adjust dynamically
            log.info(f"IP rotation response: {response.text}")
            log.info("IP rotation requested successfully. Waiting for propagation... (5s)")
            time.sleep(5)  # Wait for new IP to take effect
            return True
        except Exception as e:
            log.error(f"Error calling StarVPN IP rotation API: {e}")
            return False

    def get_session(self, event_id: str | None = None) -> ProxySession:
        """Get the current static proxy session."""
        if event_id:
            self._active_sessions[event_id] = self._session

        log.debug(f"Using proxy session for event {event_id}: {self._session}")
        return self._session

    def release_session(self, event_id: str) -> None:
        """Release a proxy session after use."""
        self._active_sessions.pop(event_id, None)

    @property
    def active_count(self) -> int:
        return len(self._active_sessions)
