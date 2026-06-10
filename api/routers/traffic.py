"""Traffic router — GET /traffic/forecast, /traffic/corridors."""

from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, Query

from agents.shared.city_context import CityContext
from agents.shared.redis_client import RedisClient

router = APIRouter()

CITY_ID = os.environ.get("CITY_ID", "bengaluru")


@router.get("/forecast/{corridor_id}")
async def get_traffic_forecast(
    corridor_id: str,
    city: str = Query(default=CITY_ID),
) -> dict[str, Any]:
    """Get 90-min traffic density forecast for a corridor."""
    redis = RedisClient()
    state = redis.get_twin_state(city)

    if state is None or corridor_id not in state.traffic:
        return {"corridor_id": corridor_id, "forecast": [], "status": "no_data"}

    segment = state.traffic[corridor_id]
    return {
        "corridor_id": corridor_id,
        "density_pct": segment.density_pct,
        "avg_speed_kmh": segment.avg_speed_kmh,
        "forecast_30min": segment.forecast_30min,
        "last_action": segment.last_action,
        "action_timestamp": segment.action_timestamp.isoformat() if segment.action_timestamp else None,
    }


@router.get("/corridors")
async def get_all_corridors(
    city: str = Query(default=CITY_ID),
) -> list[dict[str, Any]]:
    """Get all corridors with current status."""
    ctx = CityContext.load(city)
    redis = RedisClient()
    state = redis.get_twin_state(city)

    corridors: list[dict[str, Any]] = []
    for corridor in ctx.corridors:
        cid = corridor["corridor_id"]
        segment = state.traffic.get(cid) if state else None
        corridors.append({
            "corridor_id": cid,
            "display_name": corridor["display_name"],
            "coordinates": corridor["coordinates"],
            "density_pct": segment.density_pct if segment else 0,
            "avg_speed_kmh": segment.avg_speed_kmh if segment else corridor["baseline_speed_kmh"],
            "last_action": segment.last_action if segment else None,
        })

    return corridors
