"""Three-layer anomaly detection orchestrator.

Runs Z-score → Physics Rules → Isolation Forest in order.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import numpy as np
import structlog

from models.infrastructure.fft_analyzer import detect_frequency_anomaly
from models.infrastructure.physics_rules import check_physics_rules

logger = structlog.get_logger(__name__)

ZSCORE_THRESHOLD = 3.0
WINDOW_MINUTES = 30

METRICS = ["strain_microstrain", "vibration_hz", "corrosion_mv", "crack_width_mm", "load_pct_rated"]


class AnomalyDetector:
    """Three-layer anomaly detection for infrastructure sensors."""

    def __init__(self, isolation_forest_models: dict[str, Any] | None = None) -> None:
        self._if_models = isolation_forest_models or {}

    def detect(
        self,
        readings: list[dict[str, Any]],
        structure_config: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Run all three detection layers on a batch of readings.

        Args:
            readings: List of sensor reading dicts.
            structure_config: Structure config from city context.

        Returns:
            List of concern dicts.
        """
        concerns: list[dict[str, Any]] = []

        # Layer 1: Z-score anomaly detection
        zscore_concerns = self._zscore_detection(readings)
        concerns.extend(zscore_concerns)

        # Layer 2: Physics-based rules
        for reading in readings:
            physics_concerns = check_physics_rules(reading, structure_config)
            concerns.extend(physics_concerns)

        # Layer 3: Isolation Forest (if model available)
        structure_id = structure_config.get("structure_id", "")
        if structure_id in self._if_models:
            if_concerns = self._isolation_forest_detection(
                readings, self._if_models[structure_id]
            )
            concerns.extend(if_concerns)

        # Run FFT on vibration data
        vibration_values = [
            r.get("vibration_hz", 0.0) for r in readings if "vibration_hz" in r
        ]
        if len(vibration_values) >= 256:
            baseline_hz = structure_config.get("baseline_vibration_hz", 4.0)
            fft_result = detect_frequency_anomaly(
                np.array(vibration_values[-256:]),
                baseline_hz=baseline_hz,
            )
            if fft_result["fatigue_risk"]:
                concerns.append({
                    "type": "FREQUENCY_FATIGUE",
                    "severity": "CRITICAL",
                    "structure_id": structure_id,
                    "details": fft_result,
                    "timestamp": datetime.utcnow().isoformat(),
                })

        logger.info(
            "anomaly_detection_complete",
            structure_id=structure_id,
            total_concerns=len(concerns),
            readings_count=len(readings),
        )
        return concerns

    def _zscore_detection(self, readings: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Layer 1: Z-score spike detection per metric."""
        concerns: list[dict[str, Any]] = []

        if len(readings) < 5:
            return concerns

        for metric in METRICS:
            values = [r.get(metric, 0.0) for r in readings if metric in r]
            if len(values) < 5:
                continue

            mean = float(np.mean(values))
            std = float(np.std(values))

            if std == 0:
                continue

            latest = values[-1]
            zscore = abs((latest - mean) / std)

            if zscore > ZSCORE_THRESHOLD:
                concerns.append({
                    "type": "ZSCORE_SPIKE",
                    "severity": "MEDIUM",
                    "metric": metric,
                    "value": latest,
                    "zscore": round(zscore, 2),
                    "mean": round(mean, 2),
                    "std": round(std, 2),
                    "sensor_id": readings[-1].get("sensor_id", ""),
                    "timestamp": readings[-1].get("timestamp", ""),
                })

        return concerns

    def _isolation_forest_detection(
        self,
        readings: list[dict[str, Any]],
        model: Any,
    ) -> list[dict[str, Any]]:
        """Layer 3: Isolation Forest anomaly detection."""
        concerns: list[dict[str, Any]] = []

        if len(readings) < 10:
            return concerns

        feature_names = [
            "strain_microstrain",
            "vibration_hz",
            "corrosion_mv",
            "crack_width_mm",
            "load_pct_rated",
        ]

        features = []
        for r in readings[-10:]:
            row = [r.get(f, 0.0) for f in feature_names]
            features.append(row)

        feature_array = np.array(features)
        predictions = model.predict(feature_array)

        for i, pred in enumerate(predictions):
            if pred == -1:  # Anomaly
                concerns.append({
                    "type": "ISOLATION_FOREST_ANOMALY",
                    "severity": "HIGH",
                    "reading_index": i,
                    "features": dict(zip(feature_names, features[i])),
                    "sensor_id": readings[-(10 - i)].get("sensor_id", ""),
                    "timestamp": readings[-(10 - i)].get("timestamp", ""),
                })

        return concerns
