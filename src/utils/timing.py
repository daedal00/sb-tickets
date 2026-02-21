import random
import time


def human_delay(min_s: float = 1.0, max_s: float = 4.0) -> None:
    """Sleep for a random duration drawn from a normal-ish distribution."""
    mean = (min_s + max_s) / 2
    std = (max_s - min_s) / 4
    delay = max(min_s, min(max_s, random.gauss(mean, std)))
    time.sleep(delay)


def inter_event_delay() -> None:
    """Delay between scraping consecutive events (3-8s)."""
    human_delay(3.0, 8.0)


def pre_navigation_delay() -> None:
    """Delay before navigating to a page (1-4s)."""
    human_delay(1.0, 4.0)


def post_load_delay() -> None:
    """Delay after page load before extracting data (2-5s)."""
    human_delay(2.0, 5.0)


def jitter(base_s: float, variance: float = 0.3) -> float:
    """Add jitter to a base delay value. Returns the total delay."""
    return base_s + random.uniform(0, base_s * variance)
