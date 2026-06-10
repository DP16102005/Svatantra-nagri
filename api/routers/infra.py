"""Infra router — GET /infra/health, /infra/structures."""

from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, Query

from agents.shared.city_context import CityContext
from agents.shared.redis_client import RedisClient

router = APIRouter()

CITY_ID = os.environ.get("CITY_ID", "bengaluru")


@router.get("/health/{structure_id}")
async def get_structure_health(
    structure_id: str,
    city: str = Query(default=CITY_ID),
) -> dict[str, Any]:
    """Get full health report for a structure."""
    redis = RedisClient()
    state = redis.get_twin_state(city)

    if state is None or structure_id not in state.structures:
        return {"structure_id": structure_id, "status": "no_data"}

    health = state.structures[structure_id]
    return health.model_dump()


@router.get("/structures")
async def get_all_structures(
    city: str = Query(default=CITY_ID),
) -> list[dict[str, Any]]:
    """Get all structures with current health status."""
    ctx = CityContext.load(city)
    redis = RedisClient()
    state = redis.get_twin_state(city)

    structures: list[dict[str, Any]] = []
    for struct in ctx.structures:
        sid = struct["structure_id"]
        health = state.structures.get(sid) if state else None
        structures.append({
            "structure_id": sid,
            "display_name": struct["display_name"],
            "type": struct["type"],
            "coordinates": struct["coordinates"],
            "health_status": health.health_status if health else "Unknown",
            "active_concerns": health.active_concerns if health else 0,
            "baseline_hz": struct.get("baseline_vibration_hz", 0),
        })

    return structures
