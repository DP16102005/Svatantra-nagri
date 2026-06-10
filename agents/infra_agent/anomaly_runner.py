"""Anomaly runner — orchestrates 3-layer detection for infra agent."""

from __future__ import annotations

from typing import Any

from agents.shared.city_context import CityContext
from models.infrastructure.anomaly_detector import AnomalyDetector
from models.infrastructure.health_scorer import compute_health_score


class AnomalyRunner:
    """Orchestrates anomaly detection for the infra agent."""

    def __init__(self, city_context: CityContext) -> None:
        self.city_context = city_context
        self.detector = AnomalyDetector()

    def detect(
        self,
        readings: list[dict[str, Any]],
        structure_config: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Run full anomaly detection pipeline."""
        return self.detector.detect(readings, structure_config)

    def compute_health(
        self,
        concerns: list[dict[str, Any]],
    ) -> tuple[str, int, float]:
        """Compute health score from concerns."""
        return compute_health_score(concerns)
