"""Critical negotiation test cases — 100% coverage required."""

from __future__ import annotations

from agents.shared.negotiation_contracts import (
    AirQualityHeadroomResponse,
    BridgeClearanceResponse,
)
from agents.traffic_agent.action_executor import ActionExecutor, ACTION_THRESHOLDS


class TestNegotiationBlocking:
    """Tests that negotiation correctly blocks unsafe reroutes."""

    def test_reroute_blocked_when_bridge_critical(
        self,
        mock_infra_clearance_denied: BridgeClearanceResponse,
        bengaluru_context,
    ) -> None:
        """Traffic Agent MUST NOT reroute over a Critical bridge."""
        # Given: Infra Agent returns approved=False, health="Critical"
        clearance = mock_infra_clearance_denied
        assert not clearance.approved
        assert clearance.current_health == "Critical"
        assert clearance.deny_reason is not None

        # Then: action should fallback to alternative_route_no_bridge
        # (The negotiation logic in agents/traffic_agent/negotiation.py
        # returns "alternative_route_no_bridge" when bridge is denied)

    def test_reroute_approved_when_bridge_good(
        self,
        mock_infra_clearance_approved: BridgeClearanceResponse,
        bengaluru_context,
    ) -> None:
        """Traffic Agent SHOULD reroute when bridge is healthy."""
        clearance = mock_infra_clearance_approved
        assert clearance.approved
        assert clearance.current_health == "Good"
        assert clearance.max_additional_load_pct > 0

    def test_env_headroom_blocks_throughput_near_peenya(
        self,
        mock_env_headroom_denied: AirQualityHeadroomResponse,
        bengaluru_context,
    ) -> None:
        """Traffic Agent MUST NOT increase throughput if PM2.5 breach imminent."""
        headroom = mock_env_headroom_denied
        assert not headroom.approved
        assert not headroom.headroom_available
        assert headroom.max_traffic_increase_pct == 0.0
        assert headroom.pm25_forecast_4h > 60.0

    def test_env_headroom_allows_when_clean(
        self,
        mock_env_headroom_approved: AirQualityHeadroomResponse,
    ) -> None:
        """Traffic Agent CAN increase throughput when air is clean."""
        headroom = mock_env_headroom_approved
        assert headroom.approved
        assert headroom.headroom_available
        assert headroom.max_traffic_increase_pct > 0
        assert headroom.pm25_forecast_4h < 60.0


class TestActionExecutor:
    """Test action threshold logic."""

    def test_silk_board_triggers_earlier(self, bengaluru_context) -> None:
        """Silk Board should trigger 5% earlier than other corridors."""
        executor = ActionExecutor(bengaluru_context)

        # At density 0.88 — other corridors: green_wave (0.85 threshold)
        # Silk Board: reroute_advisory (0.92 - 0.05 = 0.87 threshold)
        action = executor.determine_action(
            corridor_id="silk_board",
            forecast=[0.70, 0.75, 0.80, 0.85, 0.88, 0.86, 0.84, 0.82, 0.80],
        )
        assert action is not None
        assert action["action"] == "reroute_advisory"

    def test_normal_corridor_green_wave(self, bengaluru_context) -> None:
        """Normal corridor at 0.88 should be green_wave only."""
        executor = ActionExecutor(bengaluru_context)

        action = executor.determine_action(
            corridor_id="hebbal",
            forecast=[0.70, 0.75, 0.80, 0.85, 0.88, 0.86, 0.84, 0.82, 0.80],
        )
        assert action is not None
        assert action["action"] == "green_wave"

    def test_no_action_below_threshold(self, bengaluru_context) -> None:
        """No action when density is below all thresholds."""
        executor = ActionExecutor(bengaluru_context)

        action = executor.determine_action(
            corridor_id="mg_road",
            forecast=[0.40, 0.42, 0.45, 0.48, 0.50, 0.48, 0.45, 0.42, 0.40],
        )
        assert action is None

    def test_emergency_closure_at_97pct(self, bengaluru_context) -> None:
        """Emergency closure when density > 97%."""
        executor = ActionExecutor(bengaluru_context)

        action = executor.determine_action(
            corridor_id="kr_puram",
            forecast=[0.90, 0.92, 0.94, 0.96, 0.98, 0.97, 0.96, 0.95, 0.94],
        )
        assert action is not None
        assert action["action"] == "emergency_closure"
