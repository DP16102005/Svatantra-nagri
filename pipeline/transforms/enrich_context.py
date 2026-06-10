"""Event calendar enrichment transform."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import apache_beam as beam


class EventCalendarEnricher(beam.DoFn):
    """Enrich sensor readings with event context from city calendar."""

    def __init__(self, city_id: str) -> None:
        self.city_id = city_id
        self._calendar: dict[str, Any] = {}

    def setup(self) -> None:
        """Load event calendar at worker startup."""
        path = Path("cities") / self.city_id / "event_calendar.json"
        if path.exists():
            with open(path, encoding="utf-8") as f:
                self._calendar = json.load(f)

    def process(self, element: dict[str, Any]) -> list[dict[str, Any]]:
        """Add event context to element."""
        element["event_calendar_loaded"] = bool(self._calendar)
        return [element]
