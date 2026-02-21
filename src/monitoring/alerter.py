"""Alerts via Slack webhook on failures."""

import json
import urllib.request

from src.config import config
from src.monitoring.logger import log


def send_alert(message: str) -> None:
    """Send an alert message to Slack (if webhook configured)."""
    webhook_url = config.SLACK_WEBHOOK_URL
    if not webhook_url:
        log.warning(f"ALERT (no Slack configured): {message}")
        return

    payload = json.dumps({"text": f":warning: *TM Scraper Alert*\n{message}"}).encode()
    req = urllib.request.Request(
        webhook_url,
        data=payload,
        headers={"Content-Type": "application/json"},
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status == 200:
                log.info("Slack alert sent")
            else:
                log.warning(f"Slack alert returned status {resp.status}")
    except Exception as e:
        log.error(f"Failed to send Slack alert: {e}")
