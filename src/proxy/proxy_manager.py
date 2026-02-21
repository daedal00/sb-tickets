"""StarVPN residential proxy rotation with session-based IPs."""

import random
import string

from src.config import config
from src.monitoring.logger import log


def _random_session_id() -> str:
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=10))


class ProxySession:
    """Represents a single proxy session with a unique residential IP."""

    def __init__(self, session_id: str):
        self.session_id = session_id
        self.host = config.PROXY_HOST
        self.port = config.PROXY_PORT
        self.proxy_type = config.PROXY_TYPE

        # StarVPN uses session-based user strings for sticky IPs:
        # user-SESSION_ID or user_session-SESSION_ID depending on provider
        self.user = f"{config.PROXY_USER}-session-{session_id}"
        self.password = config.PROXY_PASS

    @property
    def url(self) -> str:
        return (
            f"{self.proxy_type}://{self.user}:{self.password}"
            f"@{self.host}:{self.port}"
        )

    @property
    def selenium_proxy(self) -> str:
        """Format for SeleniumBase --proxy flag: user:pass@host:port"""
        return f"{self.user}:{self.password}@{self.host}:{self.port}"

    def __repr__(self) -> str:
        return f"ProxySession(id={self.session_id})"


class ProxyManager:
    """Manages rotating proxy sessions. Each event gets a fresh session/IP."""

    def __init__(self):
        self._active_sessions: dict[str, ProxySession] = {}

    def get_session(self, event_id: str | None = None) -> ProxySession:
        """Get a fresh proxy session. Each call returns a new residential IP."""
        session_id = _random_session_id()
        session = ProxySession(session_id)

        if event_id:
            self._active_sessions[event_id] = session

        log.debug(f"New proxy session: {session}")
        return session

    def release_session(self, event_id: str) -> None:
        """Release a proxy session after use."""
        self._active_sessions.pop(event_id, None)

    @property
    def active_count(self) -> int:
        return len(self._active_sessions)
