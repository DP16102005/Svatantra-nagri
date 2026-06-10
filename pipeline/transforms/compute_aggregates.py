"""5-min tumbling window aggregate transform."""

from __future__ import annotations

from typing import Any

import apache_beam as beam
import numpy as np


class TrafficAggregator(beam.CombineFn):
    """Aggregates traffic readings within a 5-min window."""

    def create_accumulator(self) -> dict[str, list[float]]:
        """Create empty accumulator."""
        return {"speed": [], "density": [], "count": []}

    def add_input(
        self, accumulator: dict[str, list[float]], element: dict[str, Any]
    ) -> dict[str, list[float]]:
        """Add a reading to the accumulator."""
        accumulator["speed"].append(element.get("avg_speed_kmh", 0))
        accumulator["density"].append(element.get("density_pct", 0))
        accumulator["count"].append(element.get("vehicle_count", 0))
        return accumulator

    def merge_accumulators(
        self, accumulators: list[dict[str, list[float]]]
    ) -> dict[str, list[float]]:
        """Merge multiple accumulators."""
        merged: dict[str, list[float]] = {"speed": [], "density": [], "count": []}
        for acc in accumulators:
            merged["speed"].extend(acc["speed"])
            merged["density"].extend(acc["density"])
            merged["count"].extend(acc["count"])
        return merged

    def extract_output(self, accumulator: dict[str, list[float]]) -> dict[str, float]:
        """Compute aggregate stats."""
        return {
            "avg_speed_kmh": float(np.mean(accumulator["speed"])) if accumulator["speed"] else 0,
            "avg_density_pct": float(np.mean(accumulator["density"])) if accumulator["density"] else 0,
            "total_vehicles": float(np.sum(accumulator["count"])),
            "reading_count": float(len(accumulator["speed"])),
        }
