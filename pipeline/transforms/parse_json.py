"""JSON parsing and validation transform."""

from __future__ import annotations

import json
from typing import Any

import apache_beam as beam
import structlog

logger = structlog.get_logger(__name__)

REQUIRED_FIELDS = {
    "traffic": ["sensor_id", "city_id", "corridor_id", "timestamp"],
    "infra": ["sensor_id", "city_id", "structure_id", "timestamp"],
    "env": ["sensor_id", "city_id", "district", "timestamp"],
}


class ParseJSON(beam.DoFn):
    """Parse raw Pub/Sub messages to dicts, drop malformed."""

    def __init__(self, schema: str) -> None:
        self.schema = schema

    def process(self, element: bytes) -> list[dict[str, Any]]:
        """Parse and validate a single message."""
        try:
            data = json.loads(element.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            logger.warning("parse_failed", schema=self.schema)
            return []

        required = REQUIRED_FIELDS.get(self.schema, [])
        for field in required:
            if field not in data:
                logger.warning("missing_field", field=field, schema=self.schema)
                return []

        return [data]
