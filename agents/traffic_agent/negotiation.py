"""Traffic Agent negotiation — calls Infra /clearance + Env /headroom.

Both must approve for reroute_advisory to proceed.
If either denies: fallback to 'alternative_route_no_bridge' or 'green_wave'.
"""

from __future__ import annotations

import os
from typing import Any

import httpx
import structlog

from agents.shared.city_context import CityContext
from agents.shared.negotiation_contracts import (
    AirQualityHeadroomRequest,
    AirQualityHeadroomResponse,
    BridgeClearanceRequest,
    BridgeClearanceResponse,
)

logger = structlog.get_logger(__name__)

INFRA_AGENT_URL = os.environ.get("INFRA_AGENT_URL", "http://localhost:8081")
ENV_AGENT_URL = os.environ.get("ENV_AGENT_URL", "http://localhost:8082")


async def negotiate_reroute(
    corridor_id: str,
    target_bridge_id: str | None,
    near_peenya: bool,
    city_context: CityContext,
) -> tuple[bool, str]:
    """Negotiate reroute with Infra and Env agents.

    Returns (approved: bool, final_action: str).
    Calls Infra Agent /clearance if reroute uses a bridge.
    Calls Env Agent /headroom if reroute increases traffic near Peenya.
    Both must approve for reroute_advisory to proceed.
    If either denies: fall back to 'alternative_route_no_bridge' or 'green_wave'.

    Args:
        corridor_id: Corridor requesting reroute.
        target_bridge_id: Bridge ID if reroute uses a bridge.
        near_peenya: Whether corridor is near Peenya district.
        city_context: City context for config.

    Returns:
        Tuple of (approved, final_action_string).
    """
    bridge_approved = True
    env_approved = True

    async with httpx.AsyncClient(timeout=5.0) as client:
        # Check bridge clearance
        if target_bridge_id:
            try:
                request = BridgeClearanceRequest(
                    structure_id=target_bridge_id,
                    corridor_id=corridor_id,
                    expected_additional_veh_per_hour=200,
                    duration_minutes=30,
                    current_density_pct=0.92,
                )
                response = await client.post(
                    f"{INFRA_AGENT_URL}/clearance",
                    json=request.model_dump(mode="json"),
                )
                if response.status_code == 200:
                    clearance = BridgeClearanceResponse.model_validate(response.json())
                    bridge_approved = clearance.approved
                    logger.info(
                        "bridge_clearance_result",
                        structure_id=target_bridge_id,
                        approved=bridge_approved,
                        health=clearance.current_health,
                        reasoning=clearance.reasoning,
                    )
                else:
                    logger.warning(
                        "bridge_clearance_failed",
                        status=response.status_code,
                    )
                    bridge_approved = False
            except Exception as exc:
                logger.error(
                    "bridge_clearance_error",
                    error=str(exc),
                )
                bridge_approved = False

        # Check air quality headroom
        if near_peenya:
            try:
                request_env = AirQualityHeadroomRequest(
                    district="peenya",
                    corridor_id=corridor_id,
                    expected_veh_increase_pct=15.0,
                )
                response = await client.post(
                    f"{ENV_AGENT_URL}/headroom",
                    json=request_env.model_dump(mode="json"),
                )
                if response.status_code == 200:
                    headroom = AirQualityHeadroomResponse.model_validate(response.json())
                    env_approved = headroom.approved
                    logger.info(
                        "env_headroom_result",
                        district="peenya",
                        approved=env_approved,
                        pm25_forecast=headroom.pm25_forecast_4h,
                        reasoning=headroom.reasoning,
                    )
                else:
                    logger.warning(
                        "env_headroom_failed",
                        status=response.status_code,
                    )
                    env_approved = False
            except Exception as exc:
                logger.error(
                    "env_headroom_error",
                    error=str(exc),
                )
                env_approved = False

    # Decision logic
    if bridge_approved and env_approved:
        logger.info("reroute_approved", corridor_id=corridor_id)
        return True, "reroute_advisory"

    if not bridge_approved:
        logger.warning(
            "reroute_blocked_bridge",
            corridor_id=corridor_id,
            bridge_id=target_bridge_id,
        )
        return False, "alternative_route_no_bridge"

    if not env_approved:
        logger.warning(
            "reroute_blocked_env",
            corridor_id=corridor_id,
        )
        return False, "green_wave"

    return False, "green_wave"
