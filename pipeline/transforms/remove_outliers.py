"""Z-score outlier filter — per sensor_id, 30-min rolling window."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import apache_beam as beam
import numpy as np
import structlog

logger = structlog.get_logger(__name__)

ZSCORE_THRESHOLD = 3.0


class ZScoreFilter(beam.DoFn):
    """Remove outliers using Z-score on a rolling window."""

    def __init__(self, window_minutes: int = 30) -> None:
        self.window_minutes = window_minutes
        self._history: dict[str, list[float]] = defaultdict(list)

    def process(self, element: dict[str, Any]) -> list[dict[str, Any]]:
        """Filter a single reading using Z-score."""
        sensor_id = element.get("sensor_id", "")
        # Use density_pct for traffic, strain for infra, pm25 for env
        value = (
            element.get("density_pct")
            or element.get("strain_microstrain")
            or element.get("pm25_ugm3")
            or 0.0
        )

        history = self._history[sensor_id]
        history.append(float(value))

        # Keep only recent readings (approximate)
        max_readings = self.window_minutes * 60  # 1 per second estimate
        if len(history) > max_readings:
            history = history[-max_readings:]
            self._history[sensor_id] = history

        if len(history) < 5:
            return [element]

        mean = float(np.mean(history))
        std = float(np.std(history))

        if std == 0:
            return [element]

        zscore = abs((float(value) - mean) / std)
        if zscore > ZSCORE_THRESHOLD:
            logger.info("outlier_removed", sensor_id=sensor_id, zscore=round(zscore, 2))
            return []

        return [element]
