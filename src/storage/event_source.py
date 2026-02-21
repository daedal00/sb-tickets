"""Load event IDs to scrape from JSON/CSV file."""

import csv
import json
import random
from dataclasses import dataclass
from pathlib import Path

from src.monitoring.logger import log


@dataclass
class EventToScrape:
    event_id: str
    name: str = ""


def load_events(file_path: str, shuffle: bool = True) -> list[EventToScrape]:
    """Load events from a JSON or CSV file.

    JSON format: [{"eventId": "...", "name": "..."}, ...]
    CSV format: eventId column (+ optional name column)

    Events are shuffled by default to avoid sequential patterns.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Event file not found: {file_path}")

    suffix = path.suffix.lower()
    if suffix == ".json":
        events = _load_json(path)
    elif suffix == ".csv":
        events = _load_csv(path)
    else:
        raise ValueError(f"Unsupported event file format: {suffix} (use .json or .csv)")

    if not events:
        raise ValueError(f"No events found in {file_path}")

    if shuffle:
        random.shuffle(events)

    log.info(f"Loaded {len(events)} events from {file_path}")
    return events


def _load_json(path: Path) -> list[EventToScrape]:
    with open(path) as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError("JSON event file must be an array")

    events = []
    for item in data:
        if isinstance(item, str):
            events.append(EventToScrape(event_id=item))
        elif isinstance(item, dict):
            eid = item.get("eventId") or item.get("event_id") or item.get("id", "")
            name = item.get("name", "")
            if eid:
                events.append(EventToScrape(event_id=str(eid), name=name))
    return events


def _load_csv(path: Path) -> list[EventToScrape]:
    events = []
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            eid = row.get("eventId") or row.get("event_id") or row.get("id", "")
            name = row.get("name", "")
            if eid:
                events.append(EventToScrape(event_id=str(eid).strip(), name=name))
    return events
