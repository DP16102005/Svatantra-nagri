"""Health scoring for infrastructure structures.

Maps weighted concern counts to health status strings.
"""

from __future__ import annotations

from typing import Any

import structlog

logger = structlog.get_logger(__name__)

SEVERITY_WEIGHTS: dict[str, float] = {
    "IMPOSSIBLE": 0.0,  # Sensor fault — excluded from scoring
    "CRITICAL": 2.0,
    "HIGH": 1.0,
    "MEDIUM": 0.5,
}

HEALTH_STATUS: dict[int, str] = {
    0: "Excellent",
    1: "Good",
    2: "Fair",
    3: "Poor",
}


def compute_health_score(
    concerns: list[dict[str, Any]],
) -> tuple[str, int, float]:
    """Compute health status from active concerns.

    Args:
        concerns: List of concern dicts from anomaly detector.

    Returns:
        Tuple of (health_status, active_concern_count, weighted_score).
    """
    # Filter out sensor faults (IMPOSSIBLE severity)
    valid_concerns = [
        c for c in concerns if c.get("severity") != "IMPOSSIBLE"
    ]

    active_count = len(valid_concerns)
    weighted_score = sum(
        SEVERITY_WEIGHTS.get(c.get("severity", "MEDIUM"), 0.5)
        for c in valid_concerns
    )

    # 4+ active concerns or weighted score >= 6 → Critical
    if active_count >= 4 or weighted_score >= 6:
        return "Critical", active_count, weighted_score

    # Map weighted score to status
    score_int = min(3, int(weighted_score))
    status = HEALTH_STATUS.get(score_int, "Poor")

    logger.info(
        "health_score_computed",
        status=status,
        active_concerns=active_count,
        weighted_score=round(weighted_score, 2),
    )

    return status, active_count, weighted_score
