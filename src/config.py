import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # Proxy
    PROXY_HOST: str = os.getenv("PROXY_HOST", "")
    PROXY_PORT: int = int(os.getenv("PROXY_PORT", "1080"))
    PROXY_USER: str = os.getenv("PROXY_USER", "")
    PROXY_PASS: str = os.getenv("PROXY_PASS", "")
    PROXY_TYPE: str = os.getenv("PROXY_TYPE", "socks5")

    # StarVPN IP Rotation API
    STARVPN_EMAIL: str = os.getenv("STARVPN_EMAIL", "")
    STARVPN_AUTH_TOKEN: str = os.getenv("STARVPN_AUTH_TOKEN", "")
    STARVPN_SLOT_PORT: str = os.getenv("STARVPN_SLOT_PORT", "")
    STARVPN_IP_TYPE: str = os.getenv("STARVPN_IP_TYPE", "")

    # S3
    S3_BUCKET: str = os.getenv("S3_BUCKET", "vk-ticket-api-history")
    S3_REGION: str = os.getenv("S3_REGION", "us-west-2")
    S3_PREFIX: str = "tmscrape"

    # Scraper
    WORKERS: int = int(os.getenv("WORKERS", "10"))
    PAGE_TIMEOUT_S: int = int(os.getenv("PAGE_TIMEOUT_S", "45"))
    MAX_RETRIES: int = int(os.getenv("MAX_RETRIES", "3"))

    # Safety
    HOME_IPS: list[str] = [
        ip.strip()
        for ip in os.getenv("HOME_IPS", "").split(",")
        if ip.strip()
    ]

    # Event source
    EVENT_FILE: str = os.getenv("EVENT_FILE", "events.json")

    # Alerting
    SLACK_WEBHOOK_URL: str = os.getenv("SLACK_WEBHOOK_URL", "")

    @property
    def proxy_url(self) -> str:
        if not self.PROXY_HOST:
            return ""
        return f"{self.PROXY_TYPE}://{self.PROXY_USER}:{self.PROXY_PASS}@{self.PROXY_HOST}:{self.PROXY_PORT}"

    @property
    def proxy_url_for_selenium(self) -> str:
        """SeleniumBase expects host:port format with auth handled separately."""
        if not self.PROXY_HOST:
            return ""
        return f"{self.PROXY_HOST}:{self.PROXY_PORT}"


config = Config()
