"""Tests for infra agent modules."""

from __future__ import annotations

import numpy as np

from models.infrastructure.anomaly_detector import AnomalyDetector
from models.infrastructure.fft_analyzer import detect_frequency_anomaly
from models.infrastructure.health_scorer import compute_health_score
from models.infrastructure.physics_rules import check_physics_rules


class TestInfraAgent:
    """Test infrastructure agent detection logic."""

    def test_zscore_detection(self) -> None:
        """Z-score spike detection works."""
        detector = AnomalyDetector()
        readings = [
            {"strain_microstrain": 300, "sensor_id": "SG-001", "timestamp": "2026-01-01"}
            for _ in range(20)
        ]
        # Add spike
        readings.append({"strain_microstrain": 2000, "sensor_id": "SG-001", "timestamp": "2026-01-01"})
        concerns = detector._zscore_detection(readings)
        assert len(concerns) > 0
        assert concerns[0]["type"] == "ZSCORE_SPIKE"

    def test_physics_rules_strain_critical(self) -> None:
        """Strain > 1800 triggers CRITICAL."""
        reading = {"strain_microstrain": 2000, "sensor_id": "SG-001", "timestamp": ""}
        concerns = check_physics_rules(reading, {"structure_id": "TEST"})
        assert any(c["severity"] == "CRITICAL" for c in concerns)

    def test_physics_rules_strain_impossible(self) -> None:
        """Strain > 3500 flags as sensor fault."""
        reading = {"strain_microstrain": 4000, "sensor_id": "SG-001", "timestamp": ""}
        concerns = check_physics_rules(reading, {"structure_id": "TEST"})
        assert any(c["type"] == "SENSOR_FAULT" for c in concerns)

    def test_fft_detects_frequency_drop(self) -> None:
        """FFT detects 8% frequency drop as fatigue risk."""
        baseline_hz = 4.2
        # Generate signal at 92% of baseline (8% drop)
        signal = np.sin(2 * np.pi * (baseline_hz * 0.92) * np.arange(256))
        result = detect_frequency_anomaly(signal, baseline_hz)
        assert result["fatigue_risk"]
        assert result["drop_pct"] > 0.05

    def test_health_scorer_critical(self) -> None:
        """4+ concerns → Critical health."""
        concerns = [
            {"severity": "CRITICAL"},
            {"severity": "HIGH"},
            {"severity": "HIGH"},
            {"severity": "MEDIUM"},
            {"severity": "MEDIUM"},
        ]
        status, count, _ = compute_health_score(concerns)
        assert status == "Critical"

    def test_health_scorer_excellent(self) -> None:
        """0 concerns → Excellent health."""
        status, count, _ = compute_health_score([])
        assert status == "Excellent"
        assert count == 0

    def test_crack_critical_threshold(self) -> None:
        """Crack > 0.30mm triggers CRITICAL."""
        reading = {"crack_width_mm": 0.35, "sensor_id": "SG-001", "timestamp": ""}
        concerns = check_physics_rules(reading, {"structure_id": "TEST"})
        assert any(c["severity"] == "CRITICAL" and c["rule"] == "crack_critical" for c in concerns)
