import logging
import sys
from datetime import datetime, timezone


class _Formatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        return f"[{ts}] [{record.levelname}] {record.getMessage()}"


def _build_logger() -> logging.Logger:
    logger = logging.getLogger("tmscrape")
    logger.setLevel(logging.DEBUG)

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(_Formatter())
        logger.addHandler(handler)

    return logger


log = _build_logger()
