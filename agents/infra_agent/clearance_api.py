"""FastAPI POST /clearance endpoint for Infra Agent.

Called by Traffic Agent during negotiation to check bridge structural clearance.
"""

from __future__ import annotations

from typing import Any

import structlog
from fastapi import APIRouter, Depends

from agents.shared.city_context import CityContext
from agents.shared.city_twin_state import CityTwinState
from agents.shared.negotiation_contracts import (
    BridgeClearanceRequest,
    BridgeClearanceResponse,
)
from agents.shared.redis_client import RedisClient

logger = structlog.get_logger(__name__)

router = APIRouter()


def get_redis() -> RedisClient:
    """Dependency injection for Redis client."""
    return RedisClient()


@router.post("/clearance", response_model=BridgeClearanceResponse)
async def check_clearance(
    request: BridgeClearanceRequest,
    redis: RedisClient = Depends(get_redis),
) -> BridgeClearanceResponse:
    """Check structural clearance for traffic rerouting.

    Returns approval/denial based on current structure health status.
    Critical or Poor health → denied. Good or Excellent → approved.
    """
    city_id = request.corridor_id.split("-")[0] if "-" in request.corridor_id else "bengaluru"

    # Get current twin state
    twin_state = redis.get_twin_state(city_id)

    if twin_state is None:
        logger.warning("no_twin_state", city_id=city_id)
        return BridgeClearanceResponse(
            approved=False,
            structure_id=request.structure_id,
            current_health="Unknown",
            max_additional_load_pct=0.0,
            reasoning="Twin state not available",
            deny_reason="NO_TWIN_STATE",
        )

    structure = twin_state.structures.get(request.structure_id)

    if structure is None:
        # No health data — cautiously approve
        return BridgeClearanceResponse(
            approved=True,
            structure_id=request.structure_id,
            current_health="Unknown",
            max_additional_load_pct=0.10,
            reasoning="No health data available, cautiously approved with low load limit",
        )

    # Decision logic
    if structure.health_status in ("Critical", "Poor"):
        logger.warning(
            "clearance_denied",
            structure_id=request.structure_id,
            health=structure.health_status,
            concerns=structure.active_concerns,
        )
        return BridgeClearanceResponse(
            approved=False,
            structure_id=request.structure_id,
            current_health=structure.health_status,
            max_additional_load_pct=0.0,
            reasoning=f"Structure health is {structure.health_status} with {structure.active_concerns} active concerns",
            deny_reason=f"HEALTH_{structure.health_status.upper()}: {structure.active_concerns} active concerns",
        )

    # Compute safe additional load
    max_additional = 0.20 if structure.health_status == "Excellent" else 0.10

    logger.info(
        "clearance_approved",
        structure_id=request.structure_id,
        health=structure.health_status,
        max_additional_load_pct=max_additional,
    )

    return BridgeClearanceResponse(
        approved=True,
        structure_id=request.structure_id,
        current_health=structure.health_status,
        max_additional_load_pct=max_additional,
        reasoning=f"Structure is {structure.health_status}. Safe for additional traffic.",
    )
