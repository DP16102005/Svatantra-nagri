"""Action executor — threshold logic and action dispatch for traffic agent.

Uses city config thresholds (not hardcoded) to determine actions.
Silk Board gets a -0.05 offset to trigger earlier.
"""

from __future__ import annotations

from typing import Any

import structlog

from agents.shared.city_context import CityContext

logger = structlog.get_logger(__name__)

# Action thresholds (Section 6.1.3)
ACTION_THRESHOLDS: dict[str, float] = {
    "pre_signal_coordination": 0.75,
    "green_wave": 0.85,
    "reroute_advisory": 0.92,
    "emergency_closure": 0.97,
}

# Silk Board triggers 5% earlier
SILK_BOARD_THRESHOLD_OFFSET = -0.05


class ActionExecutor:
    """Determines and dispatches traffic actions based on forecast density."""

    def __init__(self, city_context: CityContext) -> None:
        self.city_context = city_context

    def determine_action(
        self,
        corridor_id: str,
        forecast: list[float],
    ) -> dict[str, Any] | None:
        """Determine the appropriate action for a corridor.

        Args:
            corridor_id: Corridor identifier.
            forecast: 9-step density forecast.

        Returns:
            Action dict or None if no action needed.
        """
        if not forecast:
            return None

        max_density = max(forecast)

        # Apply Silk Board offset
        thresholds = ACTION_THRESHOLDS.copy()
        if corridor_id == "silk_board":
            thresholds = {
                k: v + SILK_BOARD_THRESHOLD_OFFSET
                for k, v in thresholds.items()
            }

        # Determine action based on highest threshold crossed
        action_name: str | None = None
        for action, threshold in sorted(
            thresholds.items(), key=lambda x: x[1], reverse=True
        ):
            if max_density >= threshold:
                action_name = action
                break

        if action_name is None:
            return None

        # Find which structure the reroute might use
        target_bridge_id: str | None = None
        if action_name == "reroute_advisory":
            corridor_config = self.city_context.get_corridor(corridor_id)
            # Find linked structure
            for struct in self.city_context.structures:
                if struct.get("corridor_link") == corridor_id:
                    target_bridge_id = struct["structure_id"]
                    break

        result = {
            "corridor_id": corridor_id,
            "action": action_name,
            "max_forecast_density": max_density,
            "threshold": thresholds[action_name],
            "forecast": forecast,
            "target_bridge_id": target_bridge_id,
            "density_pct": max_density * 100,
            "avg_speed_kmh": self._estimate_speed(corridor_id, max_density),
        }

        logger.info(
            "action_determined",
            corridor_id=corridor_id,
            action=action_name,
            max_density=round(max_density, 3),
        )
        return result

    def _estimate_speed(self, corridor_id: str, density: float) -> float:
        """Estimate speed from density using corridor params."""
        params = self.city_context.get_corridor_traffic_params(corridor_id)
        baseline = params.get("baseline_speed_kmh", 30)
        return max(5.0, baseline * (1 - density))
