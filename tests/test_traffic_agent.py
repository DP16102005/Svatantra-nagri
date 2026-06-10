"""Tests for traffic agent modules."""

from __future__ import annotations

from agents.shared.city_twin_state import CityTwinState
from agents.traffic_agent.action_executor import ActionExecutor


class TestTrafficAgent:
    """Test traffic agent logic."""

    def test_action_executor_init(self, bengaluru_context) -> None:
        """ActionExecutor initializes with city context."""
        executor = ActionExecutor(bengaluru_context)
        assert executor.city_context.city_id == "bengaluru"

    def test_forecast_below_threshold_no_action(self, bengaluru_context) -> None:
        """No action below all thresholds."""
        executor = ActionExecutor(bengaluru_context)
        action = executor.determine_action(
            "mg_road",
            [0.3, 0.35, 0.4, 0.42, 0.45, 0.43, 0.4, 0.38, 0.35],
        )
        assert action is None

    def test_pre_signal_coordination(self, bengaluru_context) -> None:
        """Pre-signal coordination at 0.75+ density."""
        executor = ActionExecutor(bengaluru_context)
        action = executor.determine_action(
            "hebbal",
            [0.60, 0.65, 0.70, 0.75, 0.78, 0.76, 0.74, 0.72, 0.70],
        )
        assert action is not None
        assert action["action"] == "pre_signal_coordination"
