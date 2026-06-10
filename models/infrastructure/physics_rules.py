"""Physics-based threshold rule engine for infrastructure monitoring.

Layer 2 of the three-layer detection stack. Applies deterministic
engineering rules to identify impossible, critical, and high readings.
"""

from __future__ import annotations

from typing import Any

import structlog

logger = structlog.get_logger(__name__)


def check_physics_rules(
    reading: dict[str, Any],
    structure_config: dict[str, Any],
) -> list[dict[str, Any]]:
    """Apply physics-based rules to a single sensor reading.

    Args:
        reading: Sensor reading dict.
        structure_config: Structure configuration from city context.

    Returns:
        List of concern dicts triggered by rule violations.
    """
    concerns: list[dict[str, Any]] = []
    sensor_id = reading.get("sensor_id", "")
    structure_id = structure_config.get("structure_id", "")
    timestamp = reading.get("timestamp", "")

    # --- Strain rules ---
    strain = reading.get("strain_microstrain", 0.0)
    if strain > 3500:
        concerns.append({
            "type": "SENSOR_FAULT",
            "severity": "IMPOSSIBLE",
            "rule": "strain_impossible",
            "metric": "strain_microstrain",
            "value": strain,
            "threshold": 3500,
            "sensor_id": sensor_id,
            "structure_id": structure_id,
            "timestamp": timestamp,
        })
    elif strain > 1800:
        concerns.append({
            "type": "STRAIN_CRITICAL",
            "severity": "CRITICAL",
            "rule": "strain_critical",
            "metric": "strain_microstrain",
            "value": strain,
            "threshold": 1800,
            "sensor_id": sensor_id,
            "structure_id": structure_id,
            "timestamp": timestamp,
        })
    elif strain > 1200:
        concerns.append({
            "type": "STRAIN_HIGH",
            "severity": "HIGH",
            "rule": "strain_high",
            "metric": "strain_microstrain",
            "value": strain,
            "threshold": 1200,
            "sensor_id": sensor_id,
            "structure_id": structure_id,
            "timestamp": timestamp,
        })

    # --- Crack width rules ---
    crack = reading.get("crack_width_mm", 0.0)
    if crack > 0.30:
        concerns.append({
            "type": "CRACK_CRITICAL",
            "severity": "CRITICAL",
            "rule": "crack_critical",
            "metric": "crack_width_mm",
            "value": crack,
            "threshold": 0.30,
            "sensor_id": sensor_id,
            "structure_id": structure_id,
            "timestamp": timestamp,
        })
    elif crack > 0.20:
        concerns.append({
            "type": "CRACK_HIGH",
            "severity": "HIGH",
            "rule": "crack_high",
            "metric": "crack_width_mm",
            "value": crack,
            "threshold": 0.20,
            "sensor_id": sensor_id,
            "structure_id": structure_id,
            "timestamp": timestamp,
        })
    elif crack > 0.10:
        concerns.append({
            "type": "CRACK_WATCH",
            "severity": "MEDIUM",
            "rule": "crack_watch",
            "metric": "crack_width_mm",
            "value": crack,
            "threshold": 0.10,
            "sensor_id": sensor_id,
            "structure_id": structure_id,
            "timestamp": timestamp,
        })

    # --- Load percentage rules ---
    load_pct = reading.get("load_pct_rated", 0.0)
    if load_pct > 0.90:
        concerns.append({
            "type": "LOAD_CRITICAL",
            "severity": "CRITICAL",
            "rule": "load_critical",
            "metric": "load_pct_rated",
            "value": load_pct,
            "threshold": 0.90,
            "sensor_id": sensor_id,
            "structure_id": structure_id,
            "timestamp": timestamp,
        })
    elif load_pct > 0.80:
        concerns.append({
            "type": "LOAD_HIGH",
            "severity": "HIGH",
            "rule": "load_high",
            "metric": "load_pct_rated",
            "value": load_pct,
            "threshold": 0.80,
            "sensor_id": sensor_id,
            "structure_id": structure_id,
            "timestamp": timestamp,
        })

    # --- Vibration frequency fatigue check ---
    vibration = reading.get("vibration_hz", 0.0)
    baseline_hz = structure_config.get("baseline_vibration_hz", 4.0)
    if baseline_hz > 0 and vibration > 0:
        drop_pct = (baseline_hz - vibration) / baseline_hz
        if drop_pct > 0.05:
            concerns.append({
                "type": "FREQUENCY_FATIGUE",
                "severity": "HIGH",
                "rule": "frequency_fatigue",
                "metric": "vibration_hz",
                "value": vibration,
                "baseline": baseline_hz,
                "drop_pct": round(drop_pct, 4),
                "sensor_id": sensor_id,
                "structure_id": structure_id,
                "timestamp": timestamp,
            })

    return concerns
